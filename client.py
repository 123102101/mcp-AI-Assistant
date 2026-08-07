from groq import Groq
from dotenv import load_dotenv
import os
import re

from attendance import get_attendance
from marks import average_marks
from notes import search_notes
from rules import college_rules

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

while True:

    question = input("\nAsk : ")

    if question.lower() == "exit":
        break

    lower = question.lower()

    # ---------------- Attendance ----------------

    if "attendance" in lower:

        names = [
            "rahul","priya","arjun","sneha",
            "rohan","ananya","vikram",
            "kiran","deepa","nikhil"
        ]

        found = None

        for n in names:

            if n in lower:
                found = n.title()
                break

        if found:

            print(get_attendance(found))

        else:

            print("Please mention the student's name.")

    # ---------------- Marks ----------------

    elif "marks" in lower or "average" in lower:

        names = [
            "rahul","priya","arjun","sneha",
            "rohan","ananya","vikram",
            "kiran","deepa","nikhil"
        ]

        found = None

        for n in names:

            if n in lower:
                found = n.title()
                break

        if found:

            print("Average =", average_marks(found))

        else:

            print("Please mention the student's name.")

    # ---------------- Rules ----------------

    elif "rule" in lower:

        print(college_rules())

    # ---------------- Notes ----------------

    elif "note" in lower or "search" in lower:

        keyword = input("Keyword : ")

        print(search_notes(keyword))

    # ---------------- Calculator ----------------

    elif "calculate" in lower:

        expr = question.lower().replace("calculate","").strip()

        try:
            print(eval(expr))
        except:
            print("Invalid expression")

    # ---------------- Groq ----------------

    else:

        response = client.chat.completions.create(

            model="llama-3.3-70b-versatile",

            messages=[
                {
                    "role":"user",
                    "content":question
                }
            ]
        )

        print(response.choices[0].message.content)