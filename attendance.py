import pandas as pd

attendance = pd.read_csv("data/attendance.csv")


def get_attendance(name):

    student = attendance[
        attendance["Name"].str.lower() == name.lower()
    ]

    if student.empty:
        return "Student not found"

    return student.iloc[0].to_dict()