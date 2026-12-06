import ast
import json
import operator
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv
from groq import Groq

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

load_dotenv(BASE_DIR / ".env")

from attendance import attendance as attendance_df, get_attendance  # noqa: E402
from marks import average_marks, marks as marks_df  # noqa: E402
from notes import search_notes  # noqa: E402
from rules import college_rules  # noqa: E402

WEB_INDEX = BASE_DIR / "web" / "index.html"

_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval_ast_node(node: ast.AST) -> float | int:
    """Recursively evaluate a safe arithmetic AST node."""
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_ast_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _BINARY_OPS[type(node.op)](_eval_ast_node(node.left), right)
    raise ValueError("Unsupported expression")


def safe_calculate(expression: str) -> str:
    """Safely evaluate a mathematical expression without arbitrary code execution."""
    cleaned = expression.strip()
    if not cleaned:
        raise ValueError("Empty expression")
    tree = ast.parse(cleaned, mode="eval")
    result = _eval_ast_node(tree)
    if isinstance(result, float) and result.is_integer():
        return str(int(result))
    return str(result)


def _known_student_names() -> list[str]:
    """Return student names loaded from the attendance dataset."""
    return [str(name) for name in attendance_df["Name"].dropna().tolist()]


def _find_student_in_text(text: str) -> str | None:
    """Find the first known student name mentioned in text (case-insensitive)."""
    lowered = text.lower()
    for name in _known_student_names():
        if re.search(rf"\b{re.escape(name.lower())}\b", lowered):
            return name
    return None


def _get_marks_detail(name: str) -> dict:
    """Return subject marks and average for a student."""
    matched = marks_df[marks_df["Name"].str.lower() == name.lower()]
    if matched.empty:
        return {"error": "Student not found"}
    row = matched.iloc[0].to_dict()
    for key, val in list(row.items()):
        if hasattr(val, "item"):
            row[key] = val.item()
    row["Average"] = average_marks(name)
    return row


def _extract_notes_keyword(question: str) -> str:
    """Extract a search keyword from natural-language notes queries."""
    patterns = [
        r"(?:search\s+notes\s+(?:for|about)|notes\s+(?:for|about|on)|search\s+(?:for|about))\s+(.+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, question, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip(" ?!.\"'")
    cleaned = re.sub(r"\b(search|notes|note|for|in|from|about|the|find)\b", "", question, flags=re.IGNORECASE)
    return cleaned.strip(" ?!.\"'")


def _ask_groq(question: str) -> str:
    """Forward a general question to Groq Llama 3.3 70B when configured."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or "your_" in api_key.lower():
        return "Groq fallback is unavailable because GROQ_API_KEY is not configured with a valid key in .env."
    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": question}],
        )
        return response.choices[0].message.content or ""
    except Exception as exc:
        return f"Groq API error: {exc}"


def route_question(question: str) -> dict:
    """Route a user question to the matching local tool or Groq fallback."""
    text = question.strip()
    if not text:
        return {"tool": "System", "answer": "Please enter a question."}

    lower = text.lower()
    if "attendance" in lower:
        student = _find_student_in_text(text)
        if not student:
            return {"tool": "Attendance", "answer": "Please mention the student's name (e.g. Rahul, Priya)."}
        record = get_attendance(student)
        return {"tool": "Attendance", "data": record, "answer": str(record)}

    if "marks" in lower or "average" in lower:
        student = _find_student_in_text(text)
        if not student:
            return {"tool": "Marks", "answer": "Please mention the student's name (e.g. Rahul, Priya)."}
        detail = _get_marks_detail(student)
        return {
            "tool": "Marks",
            "data": detail,
            "answer": f"Average = {detail.get('Average', 'N/A')}" if "error" not in detail else detail["error"],
        }

    if "rule" in lower:
        return {"tool": "College Rules", "answer": college_rules()}

    if "note" in lower or "search" in lower:
        keyword = _extract_notes_keyword(text)
        if not keyword:
            return {"tool": "Notes Search", "answer": "Please provide a keyword to search in notes (e.g. Search notes for Java)."}
        return {"tool": "Notes Search", "keyword": keyword, "answer": search_notes(keyword)}

    if "calculate" in lower or re.fullmatch(r"[\d\s+\-*/().%]+", text):
        expr = re.sub(r"\bcalculate\b", "", text, flags=re.IGNORECASE).strip()
        try:
            return {"tool": "Calculator", "expression": expr, "answer": safe_calculate(expr)}
        except Exception:
            return {"tool": "Calculator", "answer": "Invalid expression"}

    return {"tool": "Groq LLM", "answer": _ask_groq(text)}


def _build_overview() -> dict:
    """Assemble student roster, attendance, marks, and rules for the dashboard."""
    students = []
    for name in _known_student_names():
        att = get_attendance(name)
        if isinstance(att, dict):
            for k, v in list(att.items()):
                if hasattr(v, "item"):
                    att[k] = v.item()
        students.append({"attendance": att, "marks": _get_marks_detail(name)})
    return {"students": students, "rules": college_rules()}


class StudentAssistantHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the web UI and Student Assistant JSON API."""

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/":
            html = WEB_INDEX.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if parsed.path == "/api/overview":
            self._send_json(_build_overview())
            return

        if parsed.path == "/api/attendance":
            name = query.get("name", [""])[0]
            record = get_attendance(name)
            if isinstance(record, dict):
                record = {k: (v.item() if hasattr(v, "item") else v) for k, v in record.items()}
            self._send_json({"result": record})
            return

        if parsed.path == "/api/marks":
            name = query.get("name", [""])[0]
            self._send_json({"result": _get_marks_detail(name)})
            return

        if parsed.path == "/api/notes":
            keyword = query.get("keyword", [""])[0].strip()
            result = search_notes(keyword) if keyword else "Please enter a search keyword."
            self._send_json({"keyword": keyword, "result": result})
            return

        if parsed.path == "/api/rules":
            self._send_json({"rules": college_rules()})
            return

        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self._read_json_body()
        except Exception:
            self._send_json({"error": "Invalid JSON body"}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/ask":
            self._send_json(route_question(str(payload.get("question", ""))))
            return

        if parsed.path == "/api/calculate":
            expr = str(payload.get("expression", ""))
            try:
                self._send_json({"expression": expr, "result": safe_calculate(expr)})
            except Exception:
                self._send_json({"error": "Invalid mathematical expression"}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)


def run_server() -> None:
    """Start the Student Assistant HTTP server."""
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), StudentAssistantHandler)
    print(f"Student Assistant Web UI running at http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    run_server()
