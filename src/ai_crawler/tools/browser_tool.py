from threading import Lock

from langchain_core.tools import tool

from ai_crawler.core.browser_controller import BrowserController


# Single browser session for the current MVP
DEFAULT_SESSION_ID = "default"

browser_sessions: dict[str, BrowserController] = {}

session_locks: dict[str, Lock] = {}

session_locks_guard = Lock()


# --------------------------------------------------
# SESSION LOCK
# --------------------------------------------------

def get_session_lock(session_id: str) -> Lock:

    with session_locks_guard:

        if session_id not in session_locks:
            session_locks[session_id] = Lock()

        return session_locks[session_id]


# --------------------------------------------------
# CHECK SESSION STATUS
# --------------------------------------------------

def is_session_active(controller: BrowserController) -> bool:

    try:

        if not controller.page:
            return False

        if controller.page.is_closed():
            return False

        if not controller.browser.browser:
            return False

        if not controller.browser.browser.is_connected():
            return False

        return True

    except Exception:
        return False


# --------------------------------------------------
# OPEN BROWSER TOOL
# --------------------------------------------------

@tool
def open_browser(url: str) -> dict:
    """
    Open a new webpage task in Microsoft Edge.

    Every new URL gets a fresh browser context.
    The same context remains active throughout that task.
    """

    session_id = DEFAULT_SESSION_ID

    print("\n========== BROWSER TOOL ==========")
    print(f"[BROWSER TOOL] Session ID: {session_id}")
    print(f"[BROWSER TOOL] Requested URL: {url}")

    lock = get_session_lock(session_id)

    with lock:

        try:

            controller = browser_sessions.get(session_id)

            # ------------------------------------------
            # REUSE CONTROLLER FOR A NEW TASK
            # ------------------------------------------

            if controller and is_session_active(controller):

                print("[BROWSER TOOL] Existing controller found.")
                print("[BROWSER TOOL] Starting a fresh webpage task.")

                # This creates a fresh context and opens the URL.
                # The previous task context is closed by EdgeManager.
                result = controller.open_webpage(url)

            else:

                # --------------------------------------
                # CREATE NEW CONTROLLER
                # --------------------------------------

                if controller:

                    print("[BROWSER TOOL] Previous browser session is inactive.")

                    try:
                        controller.close()
                    except Exception:
                        pass

                    browser_sessions.pop(session_id, None)

                print("[BROWSER TOOL] Creating BrowserController...")

                controller = BrowserController()

                browser_sessions[session_id] = controller

                result = controller.open_webpage(url)

            return {
                "session_id": session_id,
                "url": result.get("url", url),
                "status": result.get("status", "unknown"),
                "message": result.get("message", ""),
                "access_result": result,
            }

        except Exception as error:

            print("[BROWSER TOOL ERROR]", str(error))

            return {
                "session_id": session_id,
                "url": url,
                "status": "failed",
                "message": str(error),
            }


# --------------------------------------------------
# CHECK VERIFICATION TOOL
# --------------------------------------------------

@tool
def check_browser_verification() -> dict:
    """
    Check whether manual website verification is complete.

    Reuses the existing browser page and context.
    Does not create a new browser session.
    """

    session_id = DEFAULT_SESSION_ID

    print("\n========== VERIFICATION TOOL ==========")

    lock = get_session_lock(session_id)

    with lock:

        controller = browser_sessions.get(session_id)

        if not controller:

            return {
                "status": "failed",
                "message": "No active browser session found.",
            }

        if not is_session_active(controller):

            return {
                "status": "failed",
                "message": "Browser session is no longer active.",
            }

        result = controller.check_verification()

        return {
            "session_id": session_id,
            "url": result.get("url", controller.page.url),
            "status": result.get("status", "unknown"),
            "message": result.get("message", ""),
            "access_result": result,
        }


# --------------------------------------------------
# GET EXISTING BROWSER SESSION
# --------------------------------------------------

def get_browser_session(session_id: str = DEFAULT_SESSION_ID):

    return browser_sessions.get(session_id)


# --------------------------------------------------
# CLOSE BROWSER SESSION
# --------------------------------------------------

def close_browser_session(session_id: str = DEFAULT_SESSION_ID):

    lock = get_session_lock(session_id)

    with lock:

        controller = browser_sessions.pop(session_id, None)

        if controller:

            try:
                controller.close()

            except Exception as error:

                print("[BROWSER CLOSE ERROR]", str(error))

            return {
                "status": "success",
                "message": "Browser session closed.",
            }

        return {
            "status": "not_found",
            "message": "Browser session does not exist.",
        }