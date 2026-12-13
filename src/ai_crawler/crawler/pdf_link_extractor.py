from urllib.parse import urljoin, urlparse, urldefrag
from playwright.sync_api import Page


class PDFLinkExtractor:
    """
    Extract PDF links from webpages or recognize direct PDF URLs.
    """

    @staticmethod
    def extract_links(page: Page) -> list[dict]:

        pdf_links = []
        seen_urls = set()

        # Case 1: Check whether the current URL is a direct PDF
        current_url = page.url
        parsed_url = urlparse(current_url)

        if parsed_url.path.lower().endswith(".pdf"):

            pdf_links.append({
                "title": parsed_url.path.split("/")[-1],
                "url": current_url
            })

            return pdf_links

        # Case 2: Extract PDF links from webpage
        links = page.locator("a[href]").all()

        for link in links:

            href = link.get_attribute("href")

            if not href:
                continue

            absolute_url = urljoin(page.url, href)
            absolute_url, _ = urldefrag(absolute_url)

            parsed_url = urlparse(absolute_url)

            if parsed_url.scheme not in ("http", "https"):
                continue

            if not parsed_url.path.lower().endswith(".pdf"):
                continue

            if absolute_url in seen_urls:
                continue

            seen_urls.add(absolute_url)

            try:
                title = link.inner_text().strip()
            except Exception:
                title = ""

            pdf_links.append({
                "title": title or "Untitled PDF",
                "url": absolute_url
            })

        return pdf_links