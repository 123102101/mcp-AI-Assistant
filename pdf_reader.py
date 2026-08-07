from pypdf import PdfReader

def read_pdf():

    reader = PdfReader("data/notes.pdf")

    text = ""

    for page in reader.pages:
        page_text = page.extract_text()

        if page_text:
            text += page_text + "\n"

    return text