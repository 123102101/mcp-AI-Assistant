from mcp.server import MCPServer

from attendance import get_attendance
from marks import average_marks
from rules import college_rules
from notes import search_notes

# Create MCP Server
mcp = MCPServer("Student Assistant")


@mcp.tool()
def calculator(expression: str) -> str:
    """
    Evaluate a mathematical expression.
    Example: 45*12+5
    """
    try:
        return str(eval(expression))
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def attendance_tool(name: str) -> str:
    """
    Get attendance details of a student.
    """
    return str(get_attendance(name))


@mcp.tool()
def marks_tool(name: str) -> str:
    """
    Calculate the average marks of a student.
    """
    return str(average_marks(name))


@mcp.tool()
def notes_tool(keyword: str) -> str:
    """
    Search a keyword inside notes.pdf.
    """
    return str(search_notes(keyword))


@mcp.tool()
def rules_tool() -> str:
    """
    Return all college rules.
    """
    return college_rules()


if __name__ == "__main__":
    mcp.run()