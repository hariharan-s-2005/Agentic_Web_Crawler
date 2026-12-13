from typing import Optional
from urllib.parse import urlparse, urldefrag

from ai_crawler.crawler.pdf_link_extractor import (
    PDFLinkExtractor,
)

from ai_crawler.browser.access_checker import (
    AccessChecker,
)


class ResourcePDFCrawler:

    def __init__(self, page):
        self.page = page

    # ========================================================
    # 1. VALIDATE PDF URL
    # ========================================================

    def validate_pdf_url(
        self,
        pdf_url: str,
        resource_url: str,
    ) -> dict:

        print("[VALIDATING PDF]", pdf_url)

        try:

            response = self.page.context.request.get(
                pdf_url,
                headers={
                    "Referer": resource_url,
                    "Range": "bytes=0-7",
                    "Accept": "application/pdf,*/*",
                },
                timeout=30000,
                fail_on_status_code=False,
            )

            status = response.status

            headers = response.headers

            # Check HTTP status.
            if status >= 400:

                print(f"[INVALID] HTTP status: {status}")

                return {
                    "valid": False,
                    "message": f"HTTP {status}",
                }

            content_type = headers.get(
                "content-type",
                "",
            ).lower()

            # Check PDF file signature.
            body = response.body()

            is_pdf = body.startswith(b"%PDF-")

            if not is_pdf:

                print("[INVALID] Response is not a PDF.")

                return {
                    "valid": False,
                    "message": (
                        "Response does not contain "
                        "a valid PDF signature."
                    ),
                }

            # Get final URL after redirects.
            final_url = response.url

            print("[VALID] PDF confirmed.")

            print("[FINAL URL]", final_url)

            return {
                "valid": True,
                "url": final_url,
                "content_type": content_type,
                "status": status,
            }

        except Exception as error:

            print("[VALIDATION ERROR]", str(error))

            return {
                "valid": False,
                "message": str(error),
            }

    # ========================================================
    # 2. NORMALIZE PDF URL FOR DUPLICATE CHECKING
    # ========================================================

    @staticmethod
    def normalize_url(url: str) -> str:

        if not url:
            return ""

        # Remove URL fragments.
        url, _ = urldefrag(url.strip())

        return url

    # ========================================================
    # 3. CRAWL RESOURCE PAGES AND EXTRACT PDFs
    # ========================================================

    def crawl(
        self,
        resource_links: list[dict],
        max_pdfs: Optional[int] = None,
        existing_pdfs: Optional[list[dict]] = None,
    ) -> list[dict]:

        # ----------------------------------------------------
        # INITIALIZATION
        # ----------------------------------------------------

        all_pdfs = []

        visited_pages = 0

        failed_pages = 0

        invalid_pdfs = 0

        seen_pdf_urls = set()

        original_url = self.page.url

        existing_pdfs = existing_pdfs or []

        # ----------------------------------------------------
        # ADD EXISTING DIRECT PDFs
        # ----------------------------------------------------

        for pdf in existing_pdfs:

            pdf_url = self.normalize_url(
                pdf.get("pdf_url", "")
            )

            if not pdf_url:
                continue

            if pdf_url in seen_pdf_urls:
                continue

            seen_pdf_urls.add(pdf_url)

            all_pdfs.append(pdf)

        print("\n========== RESOURCE PDF CRAWLER ==========")

        print(
            "[REQUESTED PDF LIMIT]",
            max_pdfs if max_pdfs is not None else "ALL",
        )

        print(
            "[EXISTING PDF COUNT]",
            len(all_pdfs),
        )

        # ----------------------------------------------------
        # VALIDATE PDF LIMIT
        # ----------------------------------------------------

        if max_pdfs is not None and max_pdfs <= 0:

            print("[WARNING] Invalid PDF limit.")

            return []

        # ----------------------------------------------------
        # CHECK WHETHER LIMIT IS ALREADY REACHED
        # ----------------------------------------------------

        if (
            max_pdfs is not None
            and len(all_pdfs) >= max_pdfs
        ):

            print(
                "[STOP] Requested PDF limit already reached."
            )

            return all_pdfs[:max_pdfs]

        # ----------------------------------------------------
        # CHECK RESOURCE LINKS
        # ----------------------------------------------------

        if not resource_links:

            print("[INFO] No resource pages available.")

            return all_pdfs

        # ----------------------------------------------------
        # START CRAWLING
        # ----------------------------------------------------

        try:

            for index, resource in enumerate(
                resource_links,
                start=1,
            ):

                # --------------------------------------------
                # STOP IF REQUESTED PDF COUNT IS REACHED
                # --------------------------------------------

                if (
                    max_pdfs is not None
                    and len(all_pdfs) >= max_pdfs
                ):

                    print(
                        "\n[STOP] Requested PDF limit reached."
                    )

                    break

                resource_title = resource.get(
                    "title",
                    "Untitled Resource",
                )

                resource_url = resource.get(
                    "url",
                    "",
                )

                if not resource_url:

                    print("[SKIPPED] Empty resource URL.")

                    failed_pages += 1

                    continue

                print(
                    f"\n[{index}/{len(resource_links)}]"
                )

                print("Resource:", resource_title)

                print("URL:", resource_url)

                # ============================================
                # VISIT RESOURCE PAGE
                # ============================================

                try:

                    response = self.page.goto(
                        resource_url,
                        wait_until="domcontentloaded",
                        timeout=60000,
                    )

                    if response and response.status >= 400:

                        print(
                            f"[FAILED] HTTP status: {response.status}"
                        )

                        failed_pages += 1

                        continue

                    self.page.wait_for_timeout(2000)

                    # ========================================
                    # CLOUDFLARE VERIFICATION
                    # ========================================

                    access_result = AccessChecker.check_access(
                        self.page
                    )

                    while (
                        access_result["status"]
                        == "verification_required"
                    ):

                        print(
                            "\n========== VERIFICATION REQUIRED =========="
                        )

                        print(access_result["message"])

                        input(
                            "\nComplete verification in Edge, "
                            "then press ENTER to continue..."
                        )

                        access_result = AccessChecker.check_access(
                            self.page
                        )

                    if access_result["status"] != "accessible":

                        print("[ACCESS DENIED]")

                        print(access_result["message"])

                        failed_pages += 1

                        continue

                    # ========================================
                    # EXTRACT PDF LINKS
                    # ========================================

                    pdf_links = PDFLinkExtractor.extract_links(
                        self.page
                    )

                    visited_pages += 1

                    if not pdf_links:

                        print(
                            "[INFO] No PDFs found on this page."
                        )

                        continue

                    print(
                        f"[INFO] Discovered {len(pdf_links)} PDF link(s)."
                    )

                    # ========================================
                    # PROCESS EACH PDF
                    # ========================================

                    for pdf_index, pdf in enumerate(
                        pdf_links,
                        start=1,
                    ):

                        # ------------------------------------
                        # CHECK PDF LIMIT
                        # ------------------------------------

                        if (
                            max_pdfs is not None
                            and len(all_pdfs) >= max_pdfs
                        ):

                            print(
                                "[STOP] Requested PDF limit reached."
                            )

                            break

                        pdf_url = self.normalize_url(
                            pdf.get("url", "")
                        )

                        pdf_title = pdf.get(
                            "title",
                            "",
                        ).strip()

                        if not pdf_url:

                            print("[SKIPPED] Empty PDF URL.")

                            invalid_pdfs += 1

                            continue

                        # ------------------------------------
                        # VALIDATE URL SCHEME
                        # ------------------------------------

                        parsed_url = urlparse(pdf_url)

                        if parsed_url.scheme not in (
                            "http",
                            "https",
                        ):

                            print(
                                "[SKIPPED] Invalid URL scheme."
                            )

                            invalid_pdfs += 1

                            continue

                        # ------------------------------------
                        # CHECK DUPLICATE ORIGINAL URL
                        # ------------------------------------

                        if pdf_url in seen_pdf_urls:

                            print("[SKIPPED] Duplicate PDF.")

                            continue

                        print(
                            f"\n[PDF {len(all_pdfs) + 1}]"
                        )

                        # ------------------------------------
                        # VALIDATE PDF
                        # ------------------------------------

                        validation = self.validate_pdf_url(
                            pdf_url,
                            resource_url,
                        )

                        if not validation["valid"]:

                            print("[REJECTED]", pdf_url)

                            print(validation["message"])

                            invalid_pdfs += 1

                            continue

                        validated_url = self.normalize_url(
                            validation["url"]
                        )

                        # ------------------------------------
                        # CHECK DUPLICATE FINAL URL
                        # ------------------------------------

                        if validated_url in seen_pdf_urls:

                            print(
                                "[SKIPPED] Duplicate final URL."
                            )

                            continue

                        # Save both original and redirected URLs.
                        seen_pdf_urls.add(pdf_url)

                        seen_pdf_urls.add(validated_url)

                        # ------------------------------------
                        # SET PDF TITLE
                        # ------------------------------------

                        if pdf_title.lower() in (
                            "en",
                            "download",
                            "",
                        ):

                            pdf_title = resource_title

                        # ------------------------------------
                        # CREATE PDF RESULT
                        # ------------------------------------

                        pdf_result = {
                            "resource_title": resource_title,
                            "resource_url": resource_url,
                            "pdf_title": pdf_title,
                            "pdf_url": validated_url,
                        }

                        all_pdfs.append(pdf_result)

                        print(
                            "[SUCCESS] Valid PDF discovered."
                        )

                        print("Title:", pdf_title)

                        print("URL:", validated_url)

                        print(
                            f"[PROGRESS] {len(all_pdfs)}"
                            f"/{max_pdfs if max_pdfs is not None else 'ALL'}"
                        )

                        # ------------------------------------
                        # STOP IMMEDIATELY AFTER LIMIT
                        # ------------------------------------

                        if (
                            max_pdfs is not None
                            and len(all_pdfs) >= max_pdfs
                        ):

                            print(
                                "[STOP] Requested PDF limit reached."
                            )

                            break

                # ============================================
                # HANDLE INDIVIDUAL RESOURCE PAGE ERRORS
                # ============================================

                except Exception as error:

                    failed_pages += 1

                    print(
                        "[RESOURCE PAGE ERROR]",
                        resource_url,
                        str(error),
                    )

                    continue

        # ================================================
        # HANDLE OVERALL CRAWLER ERRORS
        # ================================================

        except Exception as error:

            failed_pages += 1

            print(
                "[CRAWLER ERROR]",
                str(error),
            )

        # ================================================
        # RESTORE ORIGINAL WEBPAGE
        # ================================================

        finally:

            try:

                self.page.goto(
                    original_url,
                    wait_until="domcontentloaded",
                    timeout=60000,
                )

                print(
                    "\n[SESSION] Original webpage restored."
                )

            except Exception as error:

                print(
                    "[WARNING] Could not restore original webpage:",
                    error,
                )

        # ================================================
        # CRAWLING SUMMARY
        # ================================================

        print(
            "\n========== CRAWLING SUMMARY =========="
        )

        print(
            "Total resource pages:",
            len(resource_links),
        )

        print(
            "Successfully visited:",
            visited_pages,
        )

        print(
            "Failed pages:",
            failed_pages,
        )

        print(
            "Invalid PDF links:",
            invalid_pdfs,
        )

        print(
            "Total valid PDFs discovered:",
            len(all_pdfs),
        )

        return all_pdfs