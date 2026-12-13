from pydantic import BaseModel
from typing import Optional, Any


class ChatResponse(BaseModel):

    status: str

    response: Optional[str] = None

    message: Optional[str] = None

    interrupt: Optional[dict[str, Any]] = None

    data: Optional[dict[str, Any]] = None

    pdf_links: list[dict[str, Any]] = []

    total_pdf_count: int = 0