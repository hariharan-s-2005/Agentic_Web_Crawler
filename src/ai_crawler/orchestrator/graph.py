import json
from urllib.parse import urldefrag

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command

from langchain_core.messages import SystemMessage, ToolMessage

from ai_crawler.orchestrator.state import CrawlerState
from ai_crawler.orchestrator.agent import create_agent
from ai_crawler.orchestrator.prompts import get_system_prompt

from ai_crawler.tools.browser_tool import (
    get_browser_session,
    DEFAULT_SESSION_ID,
)


# --------------------------------------------------
# INITIALIZE AGENT AND TOOLS
# --------------------------------------------------

agent, tools = create_agent()

tool_map = {
    selected_tool.name: selected_tool
    for selected_tool in tools
}


# --------------------------------------------------
# PDF DEDUPLICATION
# --------------------------------------------------

def merge_pdf_links(
    existing_links: list[dict],
    new_links: list[dict],
) -> list[dict]:

    merged_links = []
    seen_urls = set()

    for pdf in existing_links + new_links:

        pdf_url = pdf.get("pdf_url") or pdf.get("url")

        if not pdf_url:
            continue

        # Remove whitespace and URL fragments.
        pdf_url = urldefrag(pdf_url.strip())[0]

        if not pdf_url:
            continue

        if pdf_url in seen_urls:
            continue

        seen_urls.add(pdf_url)
        merged_links.append(pdf)

    return merged_links


# --------------------------------------------------
# AGENT NODE
# --------------------------------------------------

def call_agent(state: CrawlerState):

    messages = state["messages"]

    if not messages or not isinstance(
        messages[0],
        SystemMessage,
    ):

        messages = [
            SystemMessage(content=get_system_prompt())
        ] + messages

    response = agent.invoke(messages)

    return {
        "messages": [response]
    }


# --------------------------------------------------
# SEQUENTIAL TOOL EXECUTION
# --------------------------------------------------

def execute_tools(state: CrawlerState):

    messages = state["messages"]
    last_message = messages[-1]

    tool_calls = getattr(
        last_message,
        "tool_calls",
        [],
    )

    tool_messages = []

    browser_status = state.get("browser_status", "")
    access_result = state.get("access_result", {})

    # Preserve previously discovered results.
    pdf_links = state.get("pdf_links", [])
    resource_links = state.get("resource_links", [])

    # Previously stored PDF limit.
    max_pdfs = state.get("max_pdfs")

    # ========================================================
    # HELPER: VALIDATE PDF LIMIT
    # ========================================================

    def normalize_pdf_limit(value):

        if value is None:
            return None

        if isinstance(value, bool):
            raise ValueError(
                "PDF limit must be an integer or None."
            )

        try:
            value = int(value)

        except (TypeError, ValueError):

            raise ValueError(
                f"Invalid PDF limit: {value}"
            )

        if value < 0:

            raise ValueError(
                "PDF limit cannot be negative."
            )

        return value

    # ========================================================
    # EXECUTE TOOL CALLS
    # ========================================================

    for tool_call in tool_calls:

        tool_name = tool_call["name"]

        tool_args = dict(tool_call["args"])

        tool_call_id = tool_call["id"]

        print("\n========== TOOL EXECUTION ==========")
        print("[TOOL]", tool_name)

        # ====================================================
        # EARLY STOP: CHECK WHETHER PDF LIMIT IS REACHED
        # ====================================================

        if (
            max_pdfs is not None
            and len(pdf_links) >= max_pdfs
            and tool_name in (
                "extract_resource_links",
                "crawl_resource_pdfs",
            )
        ):

            result = {
                "status": "skipped",
                "message": (
                    f"Requested PDF limit reached: "
                    f"{len(pdf_links)}/{max_pdfs}. "
                    "Further resource crawling is unnecessary."
                ),
                "pdf_links": pdf_links,
                "total_pdf_count": len(pdf_links),
                "max_pdfs": max_pdfs,
            }

            print(
                "[SKIPPED]",
                tool_name,
                "- PDF limit reached."
            )

            tool_messages.append(
                ToolMessage(
                    content=json.dumps(
                        result,
                        ensure_ascii=False,
                        default=str,
                    ),
                    tool_call_id=tool_call_id,
                    name=tool_name,
                )
            )

            continue

        # ====================================================
        # FIND TOOL
        # ====================================================

        selected_tool = tool_map.get(tool_name)

        if selected_tool is None:

            result = {
                "status": "failed",
                "message": f"Unknown tool: {tool_name}",
            }

        else:

            try:

                # ==========================================
                # HANDLE PDF LIMIT
                # ==========================================

                if tool_name in (
                    "extract_page_pdfs",
                    "crawl_resource_pdfs",
                ):

                    if "max_pdfs" in tool_args:

                        requested_limit = tool_args["max_pdfs"]

                    else:

                        requested_limit = max_pdfs

                    requested_limit = normalize_pdf_limit(
                        requested_limit
                    )

                    max_pdfs = requested_limit

                    tool_args["max_pdfs"] = requested_limit

                    print(
                        "[REQUESTED PDF LIMIT]",
                        max_pdfs if max_pdfs is not None else "ALL",
                    )

                # ==========================================
                # RESOURCE CRAWLING ARGUMENTS
                # ==========================================

                if tool_name == "crawl_resource_pdfs":

                    # Pass previously discovered direct PDFs.
                    tool_args["existing_pdfs"] = pdf_links

                    print(
                        "[EXISTING PDF COUNT]",
                        len(pdf_links),
                    )

                # ==========================================
                # EXECUTE TOOL
                # ==========================================

                result = selected_tool.invoke(tool_args)

                # ==========================================
                # OPEN BROWSER
                # ==========================================

                if tool_name == "open_browser":

                    browser_status = result.get(
                        "status",
                        "unknown",
                    )

                    access_result = result.get(
                        "access_result",
                        result,
                    )

                # ==========================================
                # CHECK BROWSER VERIFICATION
                # ==========================================

                elif tool_name == "check_browser_verification":

                    browser_status = result.get(
                        "status",
                        "unknown",
                    )

                    access_result = result

                # ==========================================
                # EXTRACT RESOURCE LINKS
                # ==========================================

                elif tool_name == "extract_resource_links":

                    if result.get("status") == "success":

                        resource_links = result.get(
                            "resource_links",
                            [],
                        )

                        print(
                            "[RESOURCE LINKS SAVED]",
                            len(resource_links),
                        )

                # ==========================================
                # EXTRACT DIRECT WEBPAGE PDFs
                # ==========================================

                elif tool_name == "extract_page_pdfs":

                    if result.get("status") == "success":

                        direct_pdfs = result.get(
                            "pdf_links",
                            [],
                        )

                        # Merge direct PDFs with existing results.
                        pdf_links = merge_pdf_links(
                            pdf_links,
                            direct_pdfs,
                        )

                        # Apply requested limit.
                        if max_pdfs is not None:

                            pdf_links = pdf_links[:max_pdfs]

                        print(
                            "[DIRECT PDF LINKS FOUND]",
                            len(direct_pdfs),
                        )

                        print(
                            "[TOTAL UNIQUE PDF LINKS]",
                            len(pdf_links),
                        )

                        result["pdf_links"] = pdf_links

                        result["total_pdf_count"] = len(pdf_links)

                        result["max_pdfs"] = max_pdfs

                # ==========================================
                # CRAWL RESOURCE PAGE PDFs
                # ==========================================

                elif tool_name == "crawl_resource_pdfs":

                    combined_pdfs = result.get(
                        "pdf_links",
                        [],
                    )

                    if result.get("status") == "success":

                        # Resource crawler returns:
                        # Existing direct PDFs + resource PDFs.

                        pdf_links = merge_pdf_links(
                            [],
                            combined_pdfs,
                        )

                        # Apply requested limit defensively.
                        if max_pdfs is not None:

                            pdf_links = pdf_links[:max_pdfs]

                        print(
                            "[RESOURCE CRAWLING COMPLETED]"
                        )

                        print(
                            "[TOTAL UNIQUE PDF LINKS]",
                            len(pdf_links),
                        )

                        print(
                            "[REQUESTED PDF LIMIT]",
                            max_pdfs,
                        )

                        result["pdf_links"] = pdf_links

                        result["total_pdf_count"] = len(pdf_links)

                        result["max_pdfs"] = max_pdfs

                    else:

                        # Preserve existing direct PDFs
                        # if resource crawling fails.

                        print(
                            "[WARNING] Resource crawling failed."
                        )

                        print(
                            "[PRESERVING EXISTING PDFs]",
                            len(pdf_links),
                        )

                        result["pdf_links"] = pdf_links

                        result["total_pdf_count"] = len(pdf_links)

                        result["max_pdfs"] = max_pdfs

            except Exception as error:

                print(
                    "[TOOL EXECUTION ERROR]",
                    tool_name,
                    str(error),
                )

                result = {
                    "status": "failed",
                    "message": str(error),
                }

                if tool_name == "open_browser":

                    browser_status = "failed"

        # ====================================================
        # CREATE TOOL MESSAGE
        # ====================================================

        content = json.dumps(
            result,
            ensure_ascii=False,
            default=str,
        )

        tool_messages.append(
            ToolMessage(
                content=content,
                tool_call_id=tool_call_id,
                name=tool_name,
            )
        )

        print(
            "[TOOL COMPLETED]",
            tool_name,
        )

        # ====================================================
        # PRESERVE CLOUDFLARE VERIFICATION WORKFLOW
        # ====================================================

        if browser_status == "verification_required":

            break

    # ========================================================
    # FINAL STATE
    # ========================================================

    print("\n========== FINAL TOOL STATE ==========")

    print(
        "[TOTAL PDF LINKS]",
        len(pdf_links),
    )

    print(
        "[TOTAL RESOURCE LINKS]",
        len(resource_links),
    )

    print(
        "[MAX PDF LIMIT]",
        max_pdfs if max_pdfs is not None else "ALL",
    )

    return {
        "messages": tool_messages,
        "browser_status": browser_status,
        "access_result": access_result,
        "resource_links": resource_links,
        "pdf_links": pdf_links,
        "max_pdfs": max_pdfs,
    }

# --------------------------------------------------
# BROWSER VERIFICATION NODE
# --------------------------------------------------

def verification_node(state: CrawlerState):

    print("\n========== BROWSER VERIFICATION ==========")

    interrupt({

        "type": "browser_verification",

        "message": (
            "Website security verification is required. "
            "Complete verification in Microsoft Edge "
            "and click Continue."
        ),

        "url": state.get(
            "access_result",
            {},
        ).get("url", ""),

    })

    print("\n[RESUMED] Checking existing browser session...")

    controller = get_browser_session(DEFAULT_SESSION_ID)

    if not controller:

        print("[ERROR] Browser session was lost.")

        return {
            "browser_status": "failed",

            "access_result": {
                "status": "failed",
                "message": "Browser session was lost.",
            },

            "messages": [
                SystemMessage(
                    content=(
                        "The browser session was lost. "
                        "The website verification cannot be "
                        "continued. Inform the user about this error."
                    )
                )
            ],
        }

    # Check the existing browser session.
    result = controller.check_verification()

    verification_status = result.get(
        "status",
        "unknown",
    )

    print("[VERIFICATION STATUS]", verification_status)

    # Verification is still pending.
    if verification_status == "verification_required":

        print("\n[WAITING] Verification is still pending.")

        return {
            "browser_status": "verification_required",
            "access_result": result,
        }

    # Verification completed successfully.
    if verification_status == "accessible":

        print("\n[SUCCESS] Verification completed!")

        print("[SESSION] Existing browser session preserved.")

        return {
            "browser_status": "accessible",

            "access_result": result,

            "messages": [
                SystemMessage(
                    content=(
                        "IMPORTANT BROWSER STATUS UPDATE:\n"
                        "The user has successfully completed the "
                        "website security verification in Microsoft Edge.\n"
                        "The existing browser session is accessible.\n"
                        "The previous verification_required result is "
                        "now outdated and must not be treated as current.\n"
                        "DO NOT ask the user to complete verification again.\n"
                        "Continue the original user request using the "
                        "existing browser session. If the user requested "
                        "PDF discovery, extract PDFs from the original "
                        "webpage, discover resource links, and crawl "
                        "those resource pages."
                    )
                )
            ],
        }

    # Any other result.
    print("[WARNING] Verification returned:", verification_status)

    return {
        "browser_status": verification_status,

        "access_result": result,

        "messages": [
            SystemMessage(
                content=(
                    "The browser verification check did not return "
                    "an accessible status. Report the actual browser "
                    "status to the user. Do not claim verification "
                    "was successful."
                )
            )
        ],
    }


# --------------------------------------------------
# ROUTING AFTER AGENT
# --------------------------------------------------

def route_after_agent(state: CrawlerState):

    last_message = state["messages"][-1]

    if getattr(last_message, "tool_calls", []):

        return "tools"

    return END


# --------------------------------------------------
# ROUTING AFTER TOOLS
# --------------------------------------------------

def route_after_tools(state: CrawlerState):

    if state.get("browser_status") == "verification_required":

        return "verification"

    return "agent"


# --------------------------------------------------
# ROUTING AFTER VERIFICATION
# --------------------------------------------------

def route_after_verification(state: CrawlerState):

    if state.get("browser_status") == "verification_required":

        print("\n[WAITING] Verification is still pending.")

        return "verification"

    return "agent"


# --------------------------------------------------
# CREATE WORKFLOW
# --------------------------------------------------

workflow = StateGraph(CrawlerState)

workflow.add_node("agent", call_agent)

workflow.add_node("tools", execute_tools)

workflow.add_node("verification", verification_node)

workflow.add_edge(START, "agent")


workflow.add_conditional_edges(
    "agent",
    route_after_agent,
    {
        "tools": "tools",
        END: END,
    },
)


workflow.add_conditional_edges(
    "tools",
    route_after_tools,
    {
        "verification": "verification",
        "agent": "agent",
    },
)


workflow.add_conditional_edges(
    "verification",
    route_after_verification,
    {
        "verification": "verification",
        "agent": "agent",
    },
)


# --------------------------------------------------
# MEMORY AND CHECKPOINTING
# --------------------------------------------------

memory = MemorySaver()

graph = workflow.compile(
    checkpointer=memory,
)


# --------------------------------------------------
# SESSION CONFIGURATION
# --------------------------------------------------

def get_config(session_id: str):

    return {
        "configurable": {
            "thread_id": session_id,
        }
    }

import re


def extract_pdf_limit(user_message: str):
    text = user_message.lower()

    # Explicit request for all PDFs
    if re.search(r"\ball\s+(?:the\s+)?pdfs?\b", text):
        return None

    # Match: first 7 PDFs, up to 7th PDF, upto 7 PDF
    patterns = [
        r"\bfirst\s+(\d+)\s+pdfs?\b",
        r"\b(?:up\s+to|upto|until)\s+(\d+)(?:st|nd|rd|th)?\s+pdfs?\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            return int(match.group(1))

    # No new limit specified
    return "UNCHANGED"
# --------------------------------------------------
# RUN AGENT
# --------------------------------------------------

def run_agent(
    user_message: str,
    session_id: str,
):

    # Extract the limit from the NEW user request.
    new_limit = extract_pdf_limit(user_message)

    # Build the input state.
    input_state = {
        "messages": [
            ("user", user_message),
        ],
        "session_id": session_id,
    }

    # Update max_pdfs only when the user explicitly
    # specifies a new PDF count.
    if new_limit != "UNCHANGED":
        input_state["max_pdfs"] = new_limit

        print("\n========== PDF REQUEST ==========")
        print("[NEW USER REQUEST]", user_message)
        print("[UPDATED PDF LIMIT]", new_limit)

    result = graph.invoke(
        input_state,
        config=get_config(session_id),
    )

    return format_result(result)

# --------------------------------------------------
# RESUME AGENT
# --------------------------------------------------

def resume_agent(
    selection,
    session_id: str,
):

    result = graph.invoke(
        Command(resume=selection),
        config=get_config(session_id),
    )

    return format_result(result)


# --------------------------------------------------
# FORMAT RESULT
# --------------------------------------------------

def format_result(result: dict):

    # Get all discovered PDF links from LangGraph state.
    pdf_links = result.get("pdf_links", [])

    total_pdf_count = len(pdf_links)

    interrupts = result.get("__interrupt__", [])

    if interrupts:

        interrupt_data = interrupts[0].value

        return {
            "status": "waiting_for_user",
            "interrupt": interrupt_data,
            "pdf_links": pdf_links,
            "total_pdf_count": total_pdf_count,
        }

    messages = result.get("messages", [])

    # Return the latest assistant response.
    response = ""

    for message in reversed(messages):

        if message.type == "ai" and message.content:

            response = message.content

            break

    return {
        "status": "completed",
        "response": response,
        "pdf_links": pdf_links,
        "total_pdf_count": total_pdf_count,
    }