from typing import Optional
from urllib.parse import urldefrag

from langchain_core.tools import tool

from ai_crawler.tools.browser_tool import (
    get_browser_session,
    DEFAULT_SESSION_ID,
    is_session_active,
)

from ai_crawler.crawler.pdf_link_extractor import (
    PDFLinkExtractor,
)

from ai_crawler.crawler.resource_link_extractor import (
    ResourceLinkExtractor,
)

from ai_crawler.crawler.resource_pdf_crawler import (
    ResourcePDFCrawler,
)


# ============================================================
# COMMON HELPER FUNCTIONS
# ============================================================

def normalize_url(url: str) -> str:
    """
    Remove URL fragments for consistent duplicate checking.
    """

    if not url:
        return ""

    url, _ = urldefrag(url.strip())

    return url


def deduplicate_pdfs(
    pdf_links: list[dict],
) -> list[dict]:
    """
    Remove duplicate PDFs using their normalized URLs.
    """

    unique_pdfs = []

    seen_urls = set()

    for pdf in pdf_links:

        pdf_url = normalize_url(
            pdf.get("pdf_url", "")
        )

        if not pdf_url:
            continue

        if pdf_url in seen_urls:
            continue

        seen_urls.add(pdf_url)

        unique_pdfs.append(pdf)

    return unique_pdfs


# ============================================================
# 1. EXTRACT DIRECT PDF LINKS FROM ORIGINAL WEBPAGE
# ============================================================

@tool
def extract_page_pdfs(
    max_pdfs: Optional[int] = None,
) -> dict:
    """
    Extract and validate PDF links directly from the
    currently opened webpage.

    max_pdfs:
        Maximum number of direct PDFs to validate.

        None means no limit.
    """

    print("\n========== DIRECT PDF EXTRACTION ==========")

    controller = get_browser_session(
        DEFAULT_SESSION_ID
    )

    if not controller or not is_session_active(controller):

        return {
            "status": "failed",
            "message": "Active browser session or page not found.",
            "pdf_links": [],
            "total_pdf_count": 0,
        }

    if max_pdfs is not None and max_pdfs <= 0:

        return {
            "status": "success",
            "message": "PDF limit is zero. No PDFs requested.",
            "pdf_links": [],
            "total_pdf_count": 0,
            "max_pdfs": max_pdfs,
        }

    try:

        page = controller.get_current_page()

        extractor = PDFLinkExtractor()

        pdf_links = extractor.extract_links(page)

        if not pdf_links:

            return {
                "status": "success",
                "message": (
                    "No direct PDF links found on the original webpage."
                ),
                "pdf_links": [],
                "total_pdf_count": 0,
                "max_pdfs": max_pdfs,
            }

        print(
            f"[INFO] Found {len(pdf_links)} potential PDF links."
        )

        crawler = ResourcePDFCrawler(page)

        valid_pdfs = []

        seen_pdf_urls = set()

        # ----------------------------------------------------
        # VALIDATE DIRECT PDF LINKS
        # ----------------------------------------------------

        for index, pdf in enumerate(
            pdf_links,
            start=1,
        ):

            # Stop when the requested limit is reached.
            if (
                max_pdfs is not None
                and len(valid_pdfs) >= max_pdfs
            ):

                print("[STOP] Direct PDF limit reached.")

                break

            pdf_url = normalize_url(
                pdf.get("url", "")
            )

            pdf_title = pdf.get(
                "title",
                "",
            ).strip()

            if not pdf_url:
                continue

            if pdf_url in seen_pdf_urls:
                continue

            print(
                f"\n[DIRECT PDF {index}/{len(pdf_links)}]"
            )

            print("[URL]", pdf_url)

            # Validate PDF.
            validation = crawler.validate_pdf_url(
                pdf_url,
                page.url,
            )

            if not validation.get("valid"):

                print("[REJECTED]", pdf_url)

                continue

            validated_url = normalize_url(
                validation["url"]
            )

            # Check both original and redirected URLs.
            if validated_url in seen_pdf_urls:

                print("[SKIPPED] Duplicate PDF.")

                continue

            seen_pdf_urls.add(pdf_url)

            seen_pdf_urls.add(validated_url)

            # Store PDF information.
            valid_pdfs.append({
                "resource_title": "Original Webpage",
                "resource_url": page.url,
                "pdf_title": pdf_title or "Untitled PDF",
                "pdf_url": validated_url,
            })

        print(
            f"\n[SUCCESS] Valid direct PDFs: {len(valid_pdfs)}"
        )

        return {
            "status": "success",
            "message": (
                f"Found {len(valid_pdfs)} valid direct PDF documents."
            ),
            "pdf_links": valid_pdfs,
            "total_pdf_count": len(valid_pdfs),
            "max_pdfs": max_pdfs,
        }

    except Exception as error:

        print(
            "[DIRECT PDF EXTRACTION ERROR]",
            str(error),
        )

        return {
            "status": "failed",
            "message": str(error),
            "pdf_links": [],
            "total_pdf_count": 0,
        }


# ============================================================
# 2. EXTRACT RESOURCE PAGE LINKS
# ============================================================

@tool
def extract_resource_links() -> dict:
    """
    Extract resource-page links from the currently
    active browser session.
    """

    print("\n========== RESOURCE LINK EXTRACTION ==========")

    controller = get_browser_session(
        DEFAULT_SESSION_ID
    )

    if not controller or not is_session_active(controller):

        return {
            "status": "failed",
            "message": "Active browser session or page not found.",
            "resource_links": [],
            "total_resource_count": 0,
        }

    try:

        page = controller.get_current_page()

        extractor = ResourceLinkExtractor()

        resource_links = extractor.extract_links(page)

        print(
            f"[SUCCESS] Found {len(resource_links)} resource links."
        )

        return {
            "status": "success",
            "message": (
                f"Found {len(resource_links)} resource links."
            ),
            "resource_links": resource_links,
            "total_resource_count": len(resource_links),
        }

    except Exception as error:

        print(
            "[RESOURCE EXTRACTION ERROR]",
            str(error),
        )

        return {
            "status": "failed",
            "message": str(error),
            "resource_links": [],
            "total_resource_count": 0,
        }


# ============================================================
# 3. CRAWL RESOURCE PAGES AND DISCOVER PDFs
# ============================================================

@tool
def crawl_resource_pdfs(
    resource_links: list[dict],
    max_pdfs: Optional[int] = None,
    existing_pdfs: Optional[list[dict]] = None,
) -> dict:
    """
    Visit resource pages and discover valid PDF links.

    Arguments:

        resource_links:
            Resource pages discovered on the original webpage.

        max_pdfs:
            Maximum total number of unique valid PDFs.

            4    -> Discover up to 4 PDFs.
            10   -> Discover up to 10 PDFs.
            None -> Discover all available PDFs.

        existing_pdfs:
            PDFs already discovered on the original webpage.
            These count toward the requested PDF limit.
    """

    print("\n========== RESOURCE PDF CRAWLING ==========")

    print(
        "[REQUESTED PDF LIMIT]",
        max_pdfs if max_pdfs is not None else "ALL",
    )

    # --------------------------------------------------------
    # PREPARE EXISTING PDFs
    # --------------------------------------------------------

    existing_pdfs = existing_pdfs or []

    existing_pdfs = deduplicate_pdfs(
        existing_pdfs
    )

    print(
        "[EXISTING PDF COUNT]",
        len(existing_pdfs),
    )

    # --------------------------------------------------------
    # VALIDATE PDF LIMIT
    # --------------------------------------------------------

    if max_pdfs is not None and max_pdfs <= 0:

        return {
            "status": "success",
            "message": "PDF limit is zero. No PDFs requested.",
            "pdf_links": [],
            "total_pdf_count": 0,
            "max_pdfs": max_pdfs,
        }

    # --------------------------------------------------------
    # APPLY LIMIT TO EXISTING PDFs
    # --------------------------------------------------------

    if max_pdfs is not None:

        existing_pdfs = existing_pdfs[:max_pdfs]

    # --------------------------------------------------------
    # CHECK BROWSER SESSION
    # --------------------------------------------------------

    controller = get_browser_session(
        DEFAULT_SESSION_ID
    )

    if not controller or not is_session_active(controller):

        return {
            "status": "failed",
            "message": "Active browser session or page not found.",
            "pdf_links": existing_pdfs,
            "total_pdf_count": len(existing_pdfs),
            "max_pdfs": max_pdfs,
        }

    # --------------------------------------------------------
    # CHECK WHETHER LIMIT IS ALREADY REACHED
    # --------------------------------------------------------

    if (
        max_pdfs is not None
        and len(existing_pdfs) >= max_pdfs
    ):

        return {
            "status": "success",
            "message": (
                "Requested PDF limit already reached "
                "using direct webpage PDFs."
            ),
            "pdf_links": existing_pdfs,
            "total_pdf_count": len(existing_pdfs),
            "max_pdfs": max_pdfs,
        }

    # --------------------------------------------------------
    # HANDLE EMPTY RESOURCE LINKS
    # --------------------------------------------------------

    if not resource_links:

        return {
            "status": "success",
            "message": (
                "No resource pages were provided for crawling."
            ),
            "pdf_links": existing_pdfs,
            "total_pdf_count": len(existing_pdfs),
            "max_pdfs": max_pdfs,
        }

    # --------------------------------------------------------
    # START RESOURCE CRAWLING
    # --------------------------------------------------------

    try:

        page = controller.get_current_page()

        crawler = ResourcePDFCrawler(page)

        pdf_links = crawler.crawl(
            resource_links=resource_links,
            max_pdfs=max_pdfs,
            existing_pdfs=existing_pdfs,
        )

        # Deduplicate final results.
        pdf_links = deduplicate_pdfs(
            pdf_links
        )

        # Ensure the final list respects the requested limit.
        if max_pdfs is not None:

            pdf_links = pdf_links[:max_pdfs]

        print(
            "\n========== RESOURCE CRAWLING COMPLETED =========="
        )

        print(
            "[TOTAL UNIQUE VALID PDFs]",
            len(pdf_links),
        )

        print(
            "[REQUESTED PDF LIMIT]",
            max_pdfs if max_pdfs is not None else "ALL",
        )

        return {
            "status": "success",
            "message": (
                f"Found {len(pdf_links)} unique valid PDF documents."
            ),
            "pdf_links": pdf_links,
            "total_pdf_count": len(pdf_links),
            "max_pdfs": max_pdfs,
        }

    except Exception as error:

        print(
            "[PDF CRAWLER ERROR]",
            str(error),
        )

        return {
            "status": "failed",
            "message": str(error),
            "pdf_links": existing_pdfs,
            "total_pdf_count": len(existing_pdfs),
            "max_pdfs": max_pdfs,
        }