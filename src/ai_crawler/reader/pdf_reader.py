
import pymupdf
from pathlib import Path


class PDFReader:
    """
    Read PDF files and extract text page by page.
    """

    @staticmethod
    def extract_text(pdf_path: str) -> dict:
        """
        Extract text from a PDF file.
        """

        file_path = Path(pdf_path)

        # Check whether the file exists
        if not file_path.exists():
            return {
                "status": "failed",
                "message": "PDF file does not exist."
            }

        try:
            pages = []
            full_text = []

            # Open PDF document safely
            with pymupdf.open(file_path) as document:

                # Extract text from each page
                for page_number, page in enumerate(document, start=1):

                    text = page.get_text("text").strip()

                    pages.append({
                        "page_number": page_number,
                        "text": text
                    })

                    if text:
                        full_text.append(text)

                total_pages = len(document)

            extracted_text = "\n\n".join(full_text)

            # Check whether text was extracted
            if not extracted_text.strip():
                return {
                    "status": "no_text",
                    "file_name": file_path.name,
                    "message": (
                        "No extractable text found. "
                        "This PDF may contain scanned images."
                    ),
                    "total_pages": total_pages,
                    "pages": pages,
                    "full_text": ""
                }

            return {
                "status": "success",
                "file_name": file_path.name,
                "total_pages": total_pages,
                "pages": pages,
                "full_text": extracted_text,
                "character_count": len(extracted_text)
            }

        except Exception as error:

            return {
                "status": "failed",
                "file_name": file_path.name,
                "message": str(error)
            }
