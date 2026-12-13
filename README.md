AI Crawler — Agentic PDF Discovery, Download & Summarization Assistant

An end-to-end agentic web crawling and document processing pipeline that automates PDF discovery, downloading, text extraction, and AI summarization from live websites. Built with LangGraph, FastAPI, Playwright (Microsoft Edge CDP), PyMuPDF, and a Next.js chat interface, the system handles dynamic webpages, nested resource links, and human-in-the-loop security verification seamlessly.

Tech Stack Used :

1.Backend & API: Python >=3.12, FastAPI, Uvicorn, Pydantic v2, python-dotenv

2.Agent & Orchestration: LangGraph (StateGraph, MemorySaver, interrupt / Command),LangChain (langchain-core, langchain-openai, langchain-text-splitters), Velona OpenAI-compatible API

3.Browser Automation & Crawling: Playwright (Microsoft Edge via Chrome DevTools Protocol), Requests, BeautifulSoup4, Selenium

4.PDF Parsing & Extraction: PyMuPDF (pymupdf), pypdf

5.Frontend Web UI: Next.js 16, React 19, TypeScript, Tailwind CSS 4, react-markdown, remark-gfm

6.Package Management & Tooling: uv, npm, ESLint, pytest, rich





LangGraph Agent & Workflow Orchestration (src/ai_crawler/orchestrator/) :

...LLM Agent (agent.py, prompts.py): Initializes a tool-calling LLM via Velona (VELONA_AGENT_MODEL) with sequential tool execution (parallel_tool_calls=False) to keep browser operations thread-safe.

...Stateful Graph & Human-in-the-Loop (graph.py, state.py): Compiles a StateGraph backed by MemorySaver checkpointing (CrawlerState). Automatically pauses via interrupt() at verification_node when manual browser verification is needed and resumes via Command(resume=...). Supports dynamic PDF count limits parsed from user prompts (e.g., "first 5 PDFs" or "all PDFs").



Workflow Summary :

1.Open & Verify: User submits a target URL and prompt in the Next.js UI → open_browser launches/connects to Microsoft Edge and checks site accessibility.

2.Human-in-the-Loop Pause (if needed): If Cloudflare/bot verification is detected, LangGraph interrupts and waits until the user completes the check in Edge and clicks Continue (/api/continue).

3.Discover & Crawl: The agent runs extract_page_pdfs, extract_resource_links, and crawl_resource_pdfs (respecting any requested max_pdfs limit).

4.Download & Extract: Selected PDFs are downloaded via download_selected_pdfs and parsed page-by-page with extract_pdf_text.

5.Summarize: summarize_documents runs chunked map-reduce summarization and returns structured Markdown summaries with token usage metrics.


ai_crawler/
├── src/
│   └── ai_crawler/
│       ├── api/
│       │   ├── schemas/
│       │   │   ├── request.py          # ChatRequest Pydantic model
│       │   │   └── response.py         # ChatResponse Pydantic model
│       │   └── main.py        # FastAPI app, /api/chat, /api/continue & /downloads mount
│       ├── browser/
│       │   ├── access_checker.py       # Cloudflare & access-status detection
│       │   └── edge_manager.py         # Microsoft Edge CDP launcher & Playwright context manager
│       ├── core/
│       │   ├── browser_controller.py   # High-level webpage open & verification recheck logic
│       │   └── user_input.py           # CLI input handler
│       ├── crawler/
│       │   ├── pdf_link_extractor.py   # Direct webpage PDF link scraper
│       │   ├── resource_link_extractor.py # Same-domain resource subpage finder
│       │   └── resource_pdf_crawler.py # Subpage crawler & %PDF- signature validator
│       ├── downloader/
│       │   └── pdf_downloader.py       # Playwright PDF downloader (project + ~/Downloads)
│       ├── orchestrator/
│       │   ├── agent.py                # Velona ChatOpenAI agent & tool binding
│       │   ├── graph.py                # LangGraph StateGraph, MemorySaver & interrupt handling
│       │   ├── prompts.py              # System prompt definitions
│       │   └── state.py                # CrawlerState schema
│       ├── reader/
│       │   └── pdf_reader.py           # PyMuPDF page-by-page text extractor
│       ├── summarizer/
│       │   └── ai_summarizer.py        # Map-reduce chunk summarizer & TPM rate limiter
│       ├── tools/                      # LangChain @tool wrappers (browser, crawler, downloader, reader, selection, summarizer)
│       ├── config.py                   # Project paths, settings & environment loading
│       └── main.py                     # CLI entry point
├── frontend/
│   ├── app/
│   │   ├── globals.css                 # Tailwind CSS styles
│   │   ├── layout.tsx                  # Next.js root layout
│   │   └── page.tsx                    # Chat UI, verification resume & Markdown output
│   ├── package.json                    # Next.js 16 & React 19 dependencies
│   └── next.config.ts                  # Next.js configuration
├── downloaded_files/                   # Downloaded PDFs served at /downloads
├── browser_profiles/                   # Persistent Edge automation profile
├── pyproject.toml                      # Python dependencies & uv_build configuration
├── uv.lock                             # Locked Python dependency tree
└── .env                                # Environment variables (API keys & model IDs)