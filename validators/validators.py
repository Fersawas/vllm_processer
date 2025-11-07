from pathlib import Path
import fitz
from config import MIN_PAGES_PDF, MIN_WORDS_DOCX
from docx import Document
import re


def check_pdf_pages(document):
    try:
        with fitz.open(document) as doc:
            return len(doc) >= MIN_PAGES_PDF
    except:
        return False


def check_docx_words(document):
    try:
        doc = Document(document)
        words = 0
        for par in doc.paragraphs:
            words += len(par.text.split())
            if words >= MIN_WORDS_DOCX:
                return True
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for par in cell.paragraphs:
                        words += len(par.text.split())
                        if words >= MIN_WORDS_DOCX:
                            return True
        return words >= MIN_WORDS_DOCX
    except Exception:
        return False


def is_valid_document(document):
    suffix = document.suffix.lower()
    match suffix:
        case ".pdf":
            return check_pdf_pages(document)
        case ".docx":
            return check_docx_words(document)
        case _:
            return False


def error_maker_process():
    with open("PROCESSED_FILES.txt", "r") as file:
        f = file.read()
        files = f.split(",")
    return files


def save_processed_files(files):
    with open("PROCESSED_FILES.txt", "a") as file:
        file.write(",".join(files))


def file_validator(file, processed_files):
    zdp_match = re.search(r"ZDP_\d+", file.as_posix())
    if zdp_match:
        zdp_name = zdp_match.group(0)
        if zdp_name not in processed_files:
            processed_files.append(zdp_name)
        return True, zdp_name, processed_files
    return False, zdp_name, processed_files
