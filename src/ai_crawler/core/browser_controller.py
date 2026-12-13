from ai_crawler.browser.edge_manager import EdgeBrowserManager
from ai_crawler.browser.access_checker import AccessChecker


class BrowserController:

    def __init__(self):

        self.browser = EdgeBrowserManager()
        self.page = None
        self.access_result = None
        self.current_url = None
        self.task_active = False

    # --------------------------------------------------
    # OPEN WEBSITE - START NEW TASK
    # --------------------------------------------------

    def open_webpage(self, url: str) -> dict:

        try:

            print("\n[NEW TASK] Opening webpage in Microsoft Edge...")

            # A fresh browser context is created for every new URL.
            self.page = self.browser.open_page(url)

            self.current_url = url
            self.task_active = True

            print("\n[CHECK] Checking website accessibility...")

            self.access_result = AccessChecker.check_access(
                self.page
            )

            status = self.access_result.get("status")

            if status == "accessible":

                print("\n[SUCCESS] Website is accessible!")

            elif status == "verification_required":

                print("\n[VERIFICATION REQUIRED]")
                print(self.access_result["message"])

                print(
                    "\nComplete the verification in Microsoft Edge."
                )

            elif status == "access_denied":

                print("\n[ACCESS DENIED]")

            else:

                print("\n[WARNING] Website accessibility could not be confirmed.")

            return self.access_result

        except Exception as error:

            print("\n[BROWSER ERROR]", str(error))

            self.task_active = False

            return {
                "status": "failed",
                "message": str(error),
                "url": url
            }

    # --------------------------------------------------
    # RECHECK VERIFICATION
    # --------------------------------------------------

    def check_verification(self) -> dict:

        try:

            if not self.page or self.page.is_closed():

                return {
                    "status": "failed",
                    "message": "Browser page is no longer available."
                }

            print("\n[CHECK] Checking verification status...")

            # Do not open a new page or create a new context.
            # Continue using the existing verified task session.

            self.page.wait_for_timeout(2000)

            self.access_result = AccessChecker.check_access(
                self.page
            )

            status = self.access_result.get("status")

            if status == "accessible":

                print("\n[SUCCESS] Verification completed!")
                print("[SESSION] Existing browser session preserved.")

            elif status == "verification_required":

                print("\n[WAITING] Verification is still pending.")

            elif status == "access_denied":

                print("\n[ACCESS DENIED] Website access was denied.")

            return self.access_result

        except Exception as error:

            print("\n[VERIFICATION ERROR]", str(error))

            return {
                "status": "failed",
                "message": str(error)
            }

    # --------------------------------------------------
    # WAIT FOR MANUAL VERIFICATION - TERMINAL
    # --------------------------------------------------

    def wait_for_user(self):

        if not self.page or self.page.is_closed():

            return {
                "status": "failed",
                "message": "No active browser page is available."
            }

        input(
            "\nComplete verification in Microsoft Edge "
            "and press ENTER to continue..."
        )

        return self.check_verification()

    # --------------------------------------------------
    # GET CURRENT PAGE
    # --------------------------------------------------

    def get_current_page(self):

        if not self.page or self.page.is_closed():

            return None

        return self.page

    # --------------------------------------------------
    # FINISH CURRENT TASK
    # --------------------------------------------------

    def finish_task(self):

        print("\n[SESSION] Finishing current webpage task...")

        # Close only the current task context.
        # Keep the Edge and Playwright connection available.

        self.browser.close_task_context()

        self.page = None
        self.current_url = None
        self.task_active = False
        self.access_result = None

        print("[SUCCESS] Current task session closed.")

    # --------------------------------------------------
    # CLOSE BROWSER CONNECTION
    # --------------------------------------------------

    def close(self):

        self.browser.close()

        self.page = None
        self.current_url = None
        self.task_active = False
        self.access_result = None

        print("\nBrowser controller closed.")