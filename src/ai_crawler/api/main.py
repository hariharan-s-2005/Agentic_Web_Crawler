import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_crawler.config import settings
from ai_crawler.orchestrator.graph import run_agent, resume_agent
from ai_crawler.api.schemas.request import ChatRequest
from ai_crawler.api.schemas.response import ChatResponse


# --------------------------------------------------
# SINGLE WORKER
# --------------------------------------------------

# Keeps browser and LangGraph operations serialized.
graph_executor = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="ai-crawler-worker"
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class ContinueRequest(BaseModel):
    session_id: str
    resume_data: Optional[Any] = None


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="AI Crawler API",
    description="Agentic PDF Discovery and Summarization Assistant",
    version="1.0.0"
)


# --------------------------------------------------
# SERVE DOWNLOADED PDF FILES
# --------------------------------------------------

# All files inside downloaded_files/ are accessible
# through http://127.0.0.1:8000/downloads/<filename>

settings.download_dir.mkdir(
    parents=True,
    exist_ok=True
)

app.mount(
    "/downloads",
    StaticFiles(
        directory=str(settings.download_dir)
    ),
    name="downloads"
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://10.151.216.223:3000",
        "http://10.83.5.88:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# HOME ROUTE
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "Welcome to AI Crawler API",
        "status": "running"
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


# --------------------------------------------------
# CHAT API
# --------------------------------------------------

@app.post(
    "/api/chat",
    response_model=ChatResponse
)
async def chat(request: ChatRequest):

    try:

        loop = asyncio.get_running_loop()

        result = await loop.run_in_executor(
            graph_executor,
            run_agent,
            request.message,
            request.session_id
        )

        return result

    except Exception as error:
     print("\n========== CHAT API ERROR ==========")
     print("Error type:", type(error).__name__)
     print("Error:", repr(error))

     if hasattr(error, "response"):
        print("Response status:", error.response.status_code)
        print("Response body:", error.response.text)

     import traceback
     traceback.print_exc()

  

    raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------------------------
# CONTINUE BROWSER VERIFICATION
# --------------------------------------------------

@app.post(
    "/api/continue",
    response_model=ChatResponse
)
async def continue_workflow(request: ContinueRequest):

    try:

        loop = asyncio.get_running_loop()

        resume_data = (
            request.resume_data
            if request.resume_data is not None
            else {"confirmed": True}
        )

        result = await loop.run_in_executor(
            graph_executor,
            resume_agent,
            resume_data,
            request.session_id
        )

        return result

    except Exception as error:

        print("[CONTINUE API ERROR]", str(error))

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------------------------
# SHUTDOWN
# --------------------------------------------------

@app.on_event("shutdown")
def shutdown_executor():

    graph_executor.shutdown(
        wait=True,
        cancel_futures=False
    )