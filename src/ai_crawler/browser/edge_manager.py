import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import (
    sync_playwright,
    Browser,
    BrowserContext,
    Page,
)


class EdgeBrowserManager:

    def __init__(self):
        self.playwright = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

        self.edge_process = None

        # Microsoft Edge installation paths
        possible_paths = [
            Path(
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
            ),
            Path(
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
            ),
            Path.home()
            / "AppData/Local/Microsoft/Edge/Application/msedge.exe",
        ]

        self.edge_path = next(
            (str(path) for path in possible_paths if path.exists()),
            None,
        )

        # Remote debugging configuration
        self.debugging_port = 9222
        self.cdp_url = (
            f"http://127.0.0.1:{self.debugging_port}"
        )

        # Dedicated Edge profile
        project_root = Path(__file__).resolve().parents[3]

        self.profile_dir = (
            project_root
            / "browser_profiles"
            / "normal_edge_profile"
        )

    # --------------------------------------------------
    # CHECK EDGE DEBUGGING ENDPOINT
    # --------------------------------------------------

    def is_debugging_available(self):

        try:
            with urllib.request.urlopen(
                f"{self.cdp_url}/json/version",
                timeout=2,
            ) as response:

                return response.status == 200

        except Exception:
            return False

    # --------------------------------------------------
    # CONNECT PLAYWRIGHT TO EDGE
    # --------------------------------------------------

    def connect_to_edge(self):

        if self.playwright is None:
            self.playwright = sync_playwright().start()

        if (
            self.browser is None
            or not self.browser.is_connected()
        ):

            self.browser = (
                self.playwright.chromium.connect_over_cdp(
                    self.cdp_url
                )
            )

        return self.browser

    # --------------------------------------------------
    # START EDGE IF REQUIRED
    # --------------------------------------------------

    def start_edge(self):

        if not self.edge_path:
            raise FileNotFoundError(
                "Microsoft Edge executable was not found."
            )

        self.profile_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        if self.is_debugging_available():

            print(
                "[EDGE] Existing dedicated Edge instance detected."
            )

        else:

            print(
                "[EDGE] Starting Microsoft Edge..."
            )

            command = [
                self.edge_path,
                f"--remote-debugging-port={self.debugging_port}",
                f"--user-data-dir={self.profile_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--new-window",
                "about:blank",
            ]

            self.edge_process = subprocess.Popen(command)

            # Wait for debugging endpoint
            for attempt in range(30):

                if self.is_debugging_available():
                    break

                print(
                    f"[WAITING] Edge startup {attempt + 1}/30"
                )

                time.sleep(1)

            else:

                raise RuntimeError(
                    "Edge did not start its remote debugging endpoint."
                )

        print("[PLAYWRIGHT] Connecting to Edge...")

        self.connect_to_edge()

    # --------------------------------------------------
    # CREATE A FRESH TASK CONTEXT
    # --------------------------------------------------

    def create_task_context(self):

        if (
            self.context
            and not self.context.pages[0].is_closed()
            if self.context and self.context.pages
            else False
        ):

            print(
                "[SESSION] Closing previous task context..."
            )

            self.context.close()

        elif self.context:

            try:
                self.context.close()
            except Exception:
                pass

        print(
            "[SESSION] Creating a fresh browser context..."
        )

        # New isolated context for the current URL task
        self.context = self.browser.new_context(
            accept_downloads=True
        )

        self.page = self.context.new_page()

        return self.page

    # --------------------------------------------------
    # OPEN A NEW URL TASK
    # --------------------------------------------------

    def start(self, url: str):

        self.start_edge()

        # Create a fresh context for this task
        self.create_task_context()

        print(
            f"[EDGE] Opening requested URL: {url}"
        )

        self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=60000,
        )

        print("[SUCCESS] Website opened.")

        print(
            "Page title:",
            self.page.title()
        )

        print(
            "Current URL:",
            self.page.url
        )

        return self.page

    # --------------------------------------------------
    # OPEN NEW TASK
    # --------------------------------------------------

    def open_page(self, url: str):

        print(
            "\n[NEW TASK] Starting a new webpage session."
        )

        # Connect if the browser connection is missing
        if (
            self.browser is None
            or not self.browser.is_connected()
        ):

            self.start_edge()

        # Every new URL gets a fresh context
        self.create_task_context()

        print(
            f"[EDGE] Navigating to: {url}"
        )

        self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=60000,
        )

        print("[SUCCESS] New task page opened.")

        print(
            "Page title:",
            self.page.title()
        )

        print(
            "Current URL:",
            self.page.url
        )

        return self.page

    # --------------------------------------------------
    # WAIT FOR MANUAL VERIFICATION
    # --------------------------------------------------

    def wait_for_user(self):

        if not self.page or self.page.is_closed():

            raise RuntimeError(
                "No active browser page."
            )

        input(
            "\nComplete verification in Microsoft Edge "
            "and press ENTER here..."
        )

        self.page.wait_for_timeout(2000)

        print(
            "Current URL:",
            self.page.url
        )

        print(
            "Current title:",
            self.page.title()
        )

    # --------------------------------------------------
    # CLOSE CURRENT TASK CONTEXT
    # --------------------------------------------------

    def close_task_context(self):

        if self.context:

            try:
                self.context.close()

                print(
                    "[SESSION] Task browser context closed."
                )

            except Exception as error:

                print(
                    "[WARNING] Could not close context:",
                    error
                )

        self.context = None
        self.page = None

    # --------------------------------------------------
    # CLOSE PLAYWRIGHT CONNECTION
    # --------------------------------------------------

    def close(self):

        self.close_task_context()

        if self.playwright:

            self.playwright.stop()

            self.playwright = None

        self.browser = None

        print(
            "\nPlaywright connection closed."
        )