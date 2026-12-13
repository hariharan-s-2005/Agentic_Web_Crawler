import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from ai_crawler.tools.browser_tool import (
    open_browser,
    check_browser_verification,
)

from ai_crawler.tools.crawler_tool import (
    extract_page_pdfs,
    extract_resource_links,
    crawl_resource_pdfs,
)

from ai_crawler.tools.downloader_tool import (
    download_selected_pdfs,
)

from ai_crawler.tools.reader_tool import (
    extract_pdf_text,
)

from ai_crawler.tools.summarizer_tool import (
    summarize_documents,
)


load_dotenv()


def create_agent():
    """
    Initialize the Qwen model through Velona
    and register project tools.
    """

    api_key = os.getenv("VELONA_API_KEY")

    if not api_key:
        raise ValueError(
            "VELONA_API_KEY is missing from .env"
        )

    model_name = os.getenv(
        "VELONA_AGENT_MODEL",
        "YOUR_QWEN_MODEL_ID",
    )

    base_url = os.getenv(
        "VELONA_BASE_URL",
        "https://velona.in/v1",
    )

    # Initialize Qwen through Velona.
    llm = ChatOpenAI(
        model=model_name,
        temperature=0,
        api_key=api_key,
        base_url=base_url,
        max_tokens=2048,
        timeout=120,
        max_retries=2,
    )

    # Register available tools.
    tools = [
        open_browser,
        check_browser_verification,

        # PDF discovery tools.
        extract_page_pdfs,
        extract_resource_links,
        crawl_resource_pdfs,

        # PDF processing tools.
        download_selected_pdfs,
        extract_pdf_text,
        summarize_documents,
    ]

    # Disable parallel tool calls.
    # Browser operations should execute sequentially.
    agent = llm.bind_tools(
        tools,
        parallel_tool_calls=False,
    )

    return agent, tools