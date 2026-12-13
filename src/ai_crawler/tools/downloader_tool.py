from threading import Lock

from langchain_core.tools import tool

from ai_crawler.tools.browser_tool import (
    get_browser_session,
    DEFAULT_SESSION_ID,
)

from ai_crawler.downloader.pdf_downloader import PDFDownloader


# Store downloaded PDF details for the browser session.
download_history: dict[str, list[dict]] = {}

# Protect shared download history.
history_lock = Lock()


# --------------------------------------------------
# DOWNLOAD SELECTED PDFs
# --------------------------------------------------

@tool
def download_selected_pdfs(
    selected_pdfs: list[dict]
) -> dict:
    """
    Download user-selected PDF files.

    Save each PDF in both:
    1. Project downloaded_files folder
    2. Microsoft Edge Downloads folder

    Remember successful downloads for later reading
    and summarization.
    """

    session_id = DEFAULT_SESSION_ID

    print("\n========== PDF DOWNLOADER TOOL ==========")

    print(f"[SESSION] Using browser session: {session_id}")

    controller = get_browser_session(session_id)

    # Check browser session.
    if not controller or not controller.page:
        return {
            "status": "failed",
            "message": "Browser session or page not found.",
            "download_results": [],
        }

    # Check browser page.
    try:
        if controller.page.is_closed():
            return {
                "status": "failed",
                "message": "Browser page is closed.",
                "download_results": [],
            }

    except Exception as error:
        return {
            "status": "failed",
            "message": str(error),
            "download_results": [],
        }

    # Check selection.
    if not selected_pdfs:
        return {
            "status": "failed",
            "message": "No PDFs were selected.",
            "download_results": [],
        }

    try:
        downloader = PDFDownloader()

        download_results = []

        # Download PDFs sequentially.
        for index, pdf in enumerate(selected_pdfs, start=1):

            print(f"\n[DOWNLOAD] Processing PDF {index}")
            print(f"[TITLE] {pdf.get('title', 'Unknown PDF')}")
            print(f"[URL] {pdf.get('url', 'Unknown URL')}")

            result = downloader.download_pdf(
                controller.page,
                pdf,
            )

            download_results.append(result)

            # Remember successful downloads.
            if result.get("status") == "success":

                with history_lock:

                    download_history.setdefault(
                        session_id,
                        [],
                    ).append(result)

                print("[SUCCESS] PDF downloaded.")

            else:
                print(
                    "[FAILED]",
                    result.get("message", "Download failed."),
                )

        # Calculate results.
        successful = sum(
            1
            for result in download_results
            if result.get("status") == "success"
        )

        failed = len(download_results) - successful

        return {
            "status": "success" if successful > 0 else "failed",
            "message": (
                f"Downloaded {successful} out of "
                f"{len(selected_pdfs)} PDFs successfully."
            ),
            "successful_downloads": successful,
            "failed_downloads": failed,
            "download_results": download_results,
        }

    except Exception as error:

        print("[DOWNLOAD ERROR]", str(error))

        return {
            "status": "failed",
            "message": str(error),
            "download_results": (
                download_results
                if "download_results" in locals()
                else []
            ),
        }


# --------------------------------------------------
# GET DOWNLOAD HISTORY
# --------------------------------------------------

def get_download_history(
    session_id: str = DEFAULT_SESSION_ID,
) -> list[dict]:
    """
    Return previously downloaded PDFs.
    """

    with history_lock:

        return list(
            download_history.get(session_id, [])
        )


# --------------------------------------------------
# CLEAR DOWNLOAD HISTORY
# --------------------------------------------------

def clear_download_history(
    session_id: str = DEFAULT_SESSION_ID,
):
    """
    Clear downloaded PDF history.
    """

    with history_lock:

        download_history.pop(session_id, None)

        print(
            f"[HISTORY] Cleared downloads for {session_id}"
        )