import pandas as pd

marks = pd.read_csv("data/marks.csv")


def average_marks(name):

    student = marks[
        marks["Name"].str.lower() == name.lower()
    ]

    if student.empty:
        return "Student not found"

    row = student.iloc[0]

    avg = (
        row["Math"] +
        row["Physics"] +
        row["Chemistry"] +
        row["Java"] +
        row["Python"]
    ) / 5

    return round(avg, 2)