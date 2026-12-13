from typing import Optional
from langgraph.graph import MessagesState


class CrawlerState(MessagesState, total=False):

    # User request
    user_request: str
    session_id: str
    target_url: str

    # Browser
    browser_status: str
    access_result: dict

    # Crawling
    resource_links: list[dict]
    pdf_links: list[dict]

    # PDF selection
    max_pdfs: Optional[int]  # Maximum number of PDFs requested
    selected_pdfs: list[dict]
    needs_pdf_selection: bool

    # Downloading
    download_results: list[dict]

    # PDF processing
    extracted_documents: list[dict]
    summaries: list[dict]

    # Workflow
    final_summary: str
    current_step: str
    status: str
    error: Optional[str]