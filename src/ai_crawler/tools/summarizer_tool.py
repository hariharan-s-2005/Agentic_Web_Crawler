
from langchain_core.tools import tool

from ai_crawler.summarizer.ai_summarizer import AISummarizer

from ai_crawler.tools.browser_tool import DEFAULT_SESSION_ID

from ai_crawler.tools.reader_tool import (
    get_extracted_documents,
    extract_pdf_text,
)


@tool
def summarize_documents(
    pdf_references: list[str] | None = None,
) -> dict:
    """
    Automatically extract and summarize downloaded PDFs.

    If text has not already been extracted, extraction is
    performed automatically.

    Args:
        pdf_references: Optional PDF titles, paths, or numbers.
        If omitted, the most recently extracted PDF is summarized.
    """

    session_id = DEFAULT_SESSION_ID

    print("\n========== PDF SUMMARIZER TOOL ==========")

    # --------------------------------------------------
    # STEP 1: GET EXTRACTED DOCUMENTS
    # --------------------------------------------------

    documents = get_extracted_documents(session_id)

    # Automatically extract if no cached documents exist.
    if not documents:

        print("[AUTO WORKFLOW] Extracting downloaded PDFs...")

        extraction_result = extract_pdf_text.invoke({})

        if extraction_result.get("status") != "success":

            return {
                "status": "failed",
                "message": extraction_result.get(
                    "message",
                    "PDF text extraction failed."
                ),
                "summaries": [],
            }

        documents = get_extracted_documents(session_id)

    # --------------------------------------------------
    # STEP 2: FILTER SUCCESSFUL DOCUMENTS
    # --------------------------------------------------

    documents = [
        document
        for document in documents
        if (
            document.get("status") == "success"
            and document.get("full_text", "").strip()
        )
    ]

    if not documents:

        return {
            "status": "failed",
            "message": (
                "No readable PDF text was found. "
                "The PDF may contain scanned images and "
                "may require OCR."
            ),
            "summaries": [],
        }

    # --------------------------------------------------
    # STEP 3: SELECT DOCUMENTS
    # --------------------------------------------------

    if pdf_references:

        selected_documents = []

        for reference in pdf_references:

            reference = str(reference).strip().lower()

            if reference.isdigit():

                index = int(reference) - 1

                if 0 <= index < len(documents):
                    selected_documents.append(documents[index])

                continue

            for document in documents:

                title = (
                    document.get("file_name", "") or ""
                ).lower()

                path = (
                    document.get("file_path", "") or ""
                ).lower()

                if reference in title or reference in path:

                    selected_documents.append(document)
                    break

        documents = selected_documents

    else:

        # Default to the latest extracted PDF.
        documents = [documents[-1]]

    if not documents:

        return {
            "status": "failed",
            "message": "Requested PDF was not found.",
            "summaries": [],
        }

    # --------------------------------------------------
    # STEP 4: SUMMARIZE DOCUMENTS
    # --------------------------------------------------

    summarizer = AISummarizer()

    summaries = []

    for index, document in enumerate(documents, start=1):

        file_path = document.get("file_path", "")
        full_text = document.get("full_text", "")

        print(
            f"\n[SUMMARIZING] "
            f"{index}/{len(documents)}: {file_path}"
        )

        try:

            result = summarizer.summarize(full_text)

            summaries.append({
                "file_path": file_path,
                "file_name": document.get("file_name", ""),
                "status": result.get("status", "failed"),
                "summary": result.get("summary", ""),
                "total_chunks": result.get("total_chunks", 0),
                "token_usage": result.get("token_usage", {}),
                "message": result.get("message", ""),
            })

        except Exception as error:

            print("[SUMMARIZATION ERROR]", str(error))

            summaries.append({
                "file_path": file_path,
                "status": "failed",
                "message": str(error),
            })

    # --------------------------------------------------
    # STEP 5: RETURN RESULTS
    # --------------------------------------------------

    successful = sum(
        1
        for summary in summaries
        if summary.get("status") == "success"
    )

    failed = len(summaries) - successful

    return {
        "status": "success" if successful > 0 else "failed",
        "message": (
            f"Successfully summarized {successful} "
            f"out of {len(summaries)} documents. "
            f"Failed: {failed}."
        ),
        "summaries": summaries,
    }
