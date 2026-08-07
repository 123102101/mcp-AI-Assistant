from pdf_reader import read_pdf

notes = read_pdf()


def search_notes(keyword):

    results = []

    for line in notes.split("\n"):

        if keyword.lower() in line.lower():
            results.append(line)

    if len(results) == 0:
        return "No matching notes found."

    return "\n".join(results[:10])