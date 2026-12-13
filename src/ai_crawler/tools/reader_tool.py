
from pathlib import Path
import re
from threading import Lock

from langchain_core.tools import tool

from ai_crawler.reader.pdf_reader import PDFReader
from ai_crawler.tools.browser_tool import DEFAULT_SESSION_ID
from ai_crawler.tools.downloader_tool import get_download_history


# --------------------------------------------------
# EXTRACTED DOCUMENT CACHE
# --------------------------------------------------

_extracted_documents = {}
_cache_lock = Lock()


def store_extracted_document(session_id: str, document: dict):
    """Store extracted PDF text internally."""

    with _cache_lock:

        documents = _extracted_documents.setdefault(
            session_id, []
        )

        # Replace an existing document with the same path.
        documents[:] = [
            item for item in documents
            if item.get("file_path") != document.get("file_path")
        ]

        documents.append(document)


def get_extracted_documents(session_id: str):
    """Retrieve internally stored extracted documents."""

    with _cache_lock:
        return list(_extracted_documents.get(session_id, []))


# --------------------------------------------------
# GET AVAILABLE PDF PATH
# --------------------------------------------------

def get_available_path(download: dict) -> str | None:
    """Prefer project copy and fall back to Edge Downloads."""

    paths = [
        download.get("project_file_path"),
        download.get("file_path"),
        download.get("edge_file_path"),
    ]

    for path in paths:

        if path and Path(path).is_file():
            return str(Path(path))

    return None


# --------------------------------------------------
# RESOLVE PDF REFERENCE
# --------------------------------------------------

def resolve_pdf_path(
    pdf_reference: str,
    history: list[dict],
) -> str | None:

    reference = str(pdf_reference).strip()

    if not reference:
        return None

    direct_path = Path(reference)

    if direct_path.is_file():
        return str(direct_path)

    number_match = re.fullmatch(
        r"(?:pdf\s*)?(\d+)(?:st|nd|rd|th)?",
        reference.lower(),
    )

    if number_match:

        index = int(number_match.group(1)) - 1

        if 0 <= index < len(history):
            return get_available_path(history[index])

    for item in history:

        title = item.get("title", "")

        if title and reference.lower() in title.lower():
            return get_available_path(item)

    for item in history:

        for key in (
            "project_file_path",
            "edge_file_path",
            "file_path",
        ):

            stored_path = item.get(key)

            if (
                stored_path
                and reference.lower() == stored_path.lower()
            ):
                return get_available_path(item)

    return None


# --------------------------------------------------
# EXTRACT PDF TEXT TOOL
# --------------------------------------------------

@tool
def extract_pdf_text(
    pdf_paths: list[str] | None = None,
) -> dict:
    """
    Extract text from downloaded PDFs.

    Full extracted text is stored internally and is not
    returned to the conversational LLM.

    Accepts PDF titles, paths, or download numbers.
    If no reference is provided, uses the latest download.
    """

    session_id = DEFAULT_SESSION_ID

    print("\n========== PDF READER TOOL ==========")

    history = get_download_history(session_id)

    if not history:

        return {
            "status": "failed",
            "message": "No previously downloaded PDFs were found.",
            "extracted_documents": [],
        }

    if not pdf_paths:

        latest_pdf = history[-1]

        pdf_paths = [
            latest_pdf.get("title")
            or latest_pdf.get("project_file_path")
            or latest_pdf.get("file_path")
            or ""
        ]

    extracted_documents = []

    for pdf_reference in pdf_paths:

        print(f"\n[READER] Processing: {pdf_reference}")

        try:

            resolved_path = resolve_pdf_path(
                pdf_reference,
                history,
            )

            if not resolved_path:

                extracted_documents.append({
                    "file_path": pdf_reference,
                    "status": "failed",
                    "message": "PDF not found in download history.",
                })

                continue

            result = PDFReader.extract_text(resolved_path)

            if not result:

                extracted_documents.append({
                    "file_path": resolved_path,
                    "status": "failed",
                    "message": "No extraction result returned.",
                })

                continue

            document = {
                "file_path": resolved_path,
                "file_name": result.get("file_name", ""),
                "status": result.get("status", "failed"),
                "total_pages": result.get("total_pages", 0),
                "total_characters": result.get(
                    "character_count",
                    result.get("total_characters", 0),
                ),
                "full_text": result.get("full_text", ""),
                "message": result.get("message", ""),
            }

            if (
                document["status"] == "success"
                and document["full_text"].strip()
            ):

                # Store full text inside backend.
                store_extracted_document(
                    session_id,
                    document,
                )

                # Return metadata only.
                extracted_documents.append({
                    "file_path": resolved_path,
                    "file_name": document["file_name"],
                    "status": "success",
                    "total_pages": document["total_pages"],
                    "total_characters": document["total_characters"],
                    "message": "PDF text extracted and stored successfully.",
                })

                print("[SUCCESS] Text stored internally.")

            else:

                extracted_documents.append({
                    "file_path": resolved_path,
                    "status": "failed",
                    "message": document["message"]
                    or "No text available.",
                })

        except Exception as error:

            extracted_documents.append({
                "file_path": pdf_reference,
                "status": "failed",
                "message": str(error),
            })

            print("[READER ERROR]", str(error))

    successful = sum(
        1 for document in extracted_documents
        if document.get("status") == "success"
    )

    failed = len(extracted_documents) - successful

    return {
        "status": "success" if successful else "failed",
        "message": (
            f"Extracted text from {successful} out of "
            f"{len(extracted_documents)} PDFs. "
            "Full text is stored internally and ready for summarization."
        ),
        "successful_extractions": successful,
        "failed_extractions": failed,
        "extracted_documents": extracted_documents,
    }
