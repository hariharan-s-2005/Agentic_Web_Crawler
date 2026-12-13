from urllib.parse import urljoin, urlparse, urldefrag
from playwright.sync_api import Page


class ResourceLinkExtractor:
    """
    Extract relevant resource-page URLs from the original webpage.
    """

    RESOURCE_KEYWORDS = [
        "resource",
        "document",
        "publication",
        "report",
        "research",
        "paper",
        "guideline",
        "guidance",
        "technical",
        "download",
        "sample",
        "library",
        "article",
        "whitepaper",
    ]

    EXCLUDED_EXTENSIONS = (
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".webp",
        ".css",
        ".js",
        ".ico",
        ".zip",
        ".rar",
        ".mp4",
        ".mp3",
        ".xml",
        ".json",
    )

    @staticmethod
    def extract_links(page: Page) -> list[dict]:

        resource_links = []
        seen_urls = set()

        current_url = page.url
        current_parsed = urlparse(current_url)

        current_domain = current_parsed.netloc.lower()

        links = page.locator("a[href]").all()

        for link in links:

            href = link.get_attribute("href")

            if not href:
                continue

            absolute_url = urljoin(current_url, href)

            absolute_url, _ = urldefrag(absolute_url)

            parsed_url = urlparse(absolute_url)

            # Only HTTP and HTTPS links.
            if parsed_url.scheme not in ("http", "https"):
                continue

            # Avoid external websites.
            if parsed_url.netloc.lower() != current_domain:
                continue

            # Avoid the current webpage.
            if absolute_url == current_url:
                continue

            path = parsed_url.path.lower()

            # Exclude direct files and static assets.
            if path.endswith(ResourceLinkExtractor.EXCLUDED_EXTENSIONS):
                continue

            # Avoid duplicate URLs.
            if absolute_url in seen_urls:
                continue

            try:
                title = link.inner_text().strip()
            except Exception:
                title = ""

            searchable_text = (
                path + " " + title.lower()
            )

            # Accept links containing resource-related keywords.
            is_resource_link = any(
                keyword in searchable_text
                for keyword in ResourceLinkExtractor.RESOURCE_KEYWORDS
            )

            if not is_resource_link:
                continue

            seen_urls.add(absolute_url)

            resource_links.append({
                "title": title or "Untitled Resource",
                "url": absolute_url,
            })

        return resource_links