from langchain_core.tools import tool
from langgraph.types import interrupt


@tool
def request_pdf_selection(pdf_links: list[dict]) -> dict:
    """
    Ask the user to select PDFs before downloading.

    Args:
        pdf_links: List of discovered PDF documents.

    Returns:
        User-selected PDF documents.
    """

    if not pdf_links:
        return {
            "status": "failed",
            "message": "No PDF documents available.",
            "selected_pdfs": []
        }

    # Prepare PDF information for the frontend
    pdf_options = []

    for index, pdf in enumerate(pdf_links, start=1):
        pdf_options.append({
            "index": index,
            "title": pdf.get("pdf_title")
                     or pdf.get("title", "Untitled PDF"),
            "url": pdf.get("pdf_url")
                   or pdf.get("url", "")
        })

    # Pause execution and request user selection
    while True:

        selection = interrupt({
            "type": "pdf_selection",
            "message": "Select the PDF documents you want to download.",
            "pdfs": pdf_options
        })

        # Accept either a list or a dictionary from the frontend
        if isinstance(selection, dict):
            selected_indices = selection.get("selected_indices", [])
        else:
            selected_indices = selection

        if not isinstance(selected_indices, list):
            continue

        if not selected_indices:
            continue

        if not all(
            isinstance(index, int)
            and not isinstance(index, bool)
            and 1 <= index <= len(pdf_links)
            for index in selected_indices
        ):
            continue

        # Remove duplicate selections
        selected_indices = list(dict.fromkeys(selected_indices))

        selected_pdfs = [
            pdf_links[index - 1]
            for index in selected_indices
        ]

        return {
            "status": "success",
            "message": f"Selected {len(selected_pdfs)} PDF documents.",
            "selected_pdfs": selected_pdfs
        }