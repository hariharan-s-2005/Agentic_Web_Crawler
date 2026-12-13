from playwright.sync_api import Page


class AccessChecker:
    """
    Check whether a webpage is accessible,
    requires manual verification, or denies access.
    """

    VERIFICATION_KEYWORDS = [
        "just a moment",
        "checking your browser",
        "verify you are human",
        "security verification",
        "performing security verification",
        "checking if the site connection is secure",
        "attention required",
        "verifying you are human",
        "complete the security check",
        "please wait while we verify",
    ]

    BLOCKED_KEYWORDS = [
        "access denied",
        "403 forbidden",
        "you have been blocked",
        "request blocked",
    ]

    # Common Cloudflare challenge elements.
    CHALLENGE_SELECTORS = [
        "#challenge-running",
        "#challenge-stage",
        ".cf-browser-verification",
        'iframe[src*="challenges.cloudflare.com"]',
        'input[name="cf-turnstile-response"]',
    ]

    @staticmethod
    def check_access(page: Page) -> dict:

        result = {
            "url": "",
            "title": "",
            "status": "accessible",
            "message": "Page appears accessible.",
        }

        try:
            result["url"] = page.url

            if page.is_closed():
                result["status"] = "failed"
                result["message"] = "Browser page is closed."
                return result

            # Retrieve page title safely.
            try:
                result["title"] = page.title()
            except Exception:
                result["title"] = ""

            title = result["title"].lower()

            # Retrieve visible page text.
            try:
                page_text = page.locator("body").inner_text(
                    timeout=10000
                ).lower()
            except Exception:
                page_text = ""

            # Check Cloudflare challenge elements.
            challenge_detected = False

            for selector in AccessChecker.CHALLENGE_SELECTORS:

                try:
                    if page.locator(selector).count() > 0:
                        challenge_detected = True
                        break

                except Exception:
                    continue

            # Check verification keywords.
            verification_detected = any(
                keyword in title or keyword in page_text
                for keyword in AccessChecker.VERIFICATION_KEYWORDS
            )

            # Verification required.
            if challenge_detected or verification_detected:

                result["status"] = "verification_required"

                result["message"] = (
                    "Website security verification detected. "
                    "Please complete the verification manually "
                    "in Microsoft Edge."
                )

                print("[ACCESS CHECK] Verification required.")

                return result

            # Check blocked website indicators.
            blocked_detected = any(
                keyword in title or keyword in page_text
                for keyword in AccessChecker.BLOCKED_KEYWORDS
            )

            if blocked_detected:

                result["status"] = "access_denied"

                result["message"] = (
                    "The website has denied access to this request."
                )

                print("[ACCESS CHECK] Access denied.")

                return result

            # Check whether the page has loaded enough to inspect.
            if not page_text.strip() and not title.strip():

                result["status"] = "page_loading"

                result["message"] = (
                    "The webpage has not loaded enough content "
                    "to determine its accessibility. "
                    "Please wait and check again."
                )

                print("[ACCESS CHECK] Page is still loading.")

                return result

            print("[ACCESS CHECK] Website appears accessible.")

            return result

        except Exception as error:

            result["status"] = "failed"

            result["message"] = (
                f"Unable to check website accessibility: {error}"
            )

            print("[ACCESS CHECK ERROR]", str(error))

            return result