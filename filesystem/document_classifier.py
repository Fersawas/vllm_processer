import fitz
import re
from docx import Document


class DocumentClassifier:
    def __init__(self, output_dir, file_validator):
        self.output_dir = output_dir
        self.scans = []
        self.file_validator = file_validator

    def check_pdf_content(self, document):
        content = ""
        with fitz.open(document) as doc:
            for page in doc:
                page_text = page.get_text()
                content += page_text + "\n"
        if self.check_is_scan(content):
            return None
        return content

    def check_docx_content(self, document):
        doc = Document(document)
        content = ""
        for paragraph in doc.paragraphs:
            content += paragraph.text + "\n"
        return content

    def check_doc_content(self, document):
        if document.suffix.lower() == ".pdf":
            return self.check_pdf_content(document)
        elif document.suffix.lower() == ".docx":
            return self.check_docx_content(document)

    def check_is_scan(self, content):
        if not content or len(content.strip()) == 0:
            return True

        clean_text = content.strip()
        text_length = len(clean_text)

        word_count = len(re.findall(r"\b\w+\b", clean_text))
        line_count = len(clean_text.split("\n"))
        avg_word_length = text_length / max(word_count, 1)

        is_scan = (
            text_length < 100
            or word_count < 20
            or (line_count > 50 and word_count < 100)
            or avg_word_length > 15
        )
        return is_scan

    def main_checker(self, files_to_classificate):
        already_processed = []
        for i, file in enumerate(files_to_classificate, 1):
            marker, zdp_name, already_processed = self.file_validator(
                file, already_processed
            )
            if marker:
                content = self.check_doc_content(file)
                if content:
                    with open(
                        f"{self.output_dir}/{zdp_name}__{file.stem}_{i}.txt", "w"
                    ) as f:
                        f.write(content)
                else:
                    self.scans.append(file)
        return self.scans
