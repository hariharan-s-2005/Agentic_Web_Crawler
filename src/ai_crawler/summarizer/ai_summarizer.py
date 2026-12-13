import os
import time
from collections import deque

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_text_splitters import RecursiveCharacterTextSplitter


class AISummarizer:
    """
    AI-powered document summarizer using Gemini through Velona.

    Features:
    - Chunk-based summarization
    - Hierarchical Map-Reduce summarization
    - Conservative TPM rate limiting
    - Token usage tracking
    - Smaller requests to reduce HTTP 413 errors
    """

    def __init__(self):

        load_dotenv()

        api_key = os.getenv("VELONA_API_KEY")

        if not api_key:
            raise ValueError(
                "VELONA_API_KEY not found. Check your .env file."
            )

        model = os.getenv(
            "VELONA_SUMMARIZER_MODEL",
            "YOUR_GEMINI_MODEL_ID"
        )

        base_url = os.getenv(
            "VELONA_BASE_URL",
            "https://velona.in/v1"
        )

        # Initialize Gemini through Velona.
        self.llm = ChatOpenAI(
            model=model,
            temperature=0.3,
            max_tokens=512,
            api_key=api_key,
            base_url=base_url,
            timeout=120,
            max_retries=2
        )

        # Chunk size is measured in characters, not tokens.
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=2000,
            chunk_overlap=150,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

        # Token usage tracking.
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_tokens = 0

        # Rolling-window rate limiter.
        self.request_history = deque()
        self.token_limit = 6500
        self.window_seconds = 60
        self.max_output_tokens = 512

    # --------------------------------------------------
    # RESET TOKEN USAGE
    # --------------------------------------------------

    def reset_usage(self):

        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_tokens = 0

    # --------------------------------------------------
    # ESTIMATE TOKENS
    # --------------------------------------------------

    def estimate_tokens(self, messages):

        input_text = " ".join(
            str(message.content)
            for message in messages
        )

        # Conservative character-based approximation.
        return max(1, len(input_text) // 3)

    # --------------------------------------------------
    # RATE LIMITER
    # --------------------------------------------------

    def wait_for_rate_limit(self, estimated_tokens: int):

        while True:

            current_time = time.monotonic()

            # Remove expired requests.
            while (
                self.request_history
                and current_time - self.request_history[0][0]
                >= self.window_seconds
            ):

                self.request_history.popleft()

            used_tokens = sum(
                tokens
                for _, tokens in self.request_history
            )

            if used_tokens + estimated_tokens <= self.token_limit:
                break

            wait_time = (
                self.request_history[0][0]
                + self.window_seconds
                - current_time
            )

            if wait_time > 0:

                print(
                    f"\n[RATE LIMIT] Waiting "
                    f"{wait_time:.1f} seconds..."
                )

                time.sleep(wait_time + 1)

        self.request_history.append(
            (time.monotonic(), estimated_tokens)
        )

    # --------------------------------------------------
    # INVOKE LLM
    # --------------------------------------------------

    def invoke_llm(self, messages):

        estimated_input = self.estimate_tokens(messages)

        estimated_tokens = (
            estimated_input + self.max_output_tokens
        )

        self.wait_for_rate_limit(estimated_tokens)

        response = self.llm.invoke(messages)

        # Read token usage from LangChain response metadata.
        usage = (
            getattr(response, "usage_metadata", None)
            or {}
        )

        if not usage:

            usage = response.response_metadata.get(
                "token_usage",
                {}
            )

        input_tokens = usage.get(
            "input_tokens",
            usage.get("prompt_tokens", 0)
        )

        output_tokens = usage.get(
            "output_tokens",
            usage.get("completion_tokens", 0)
        )

        total_tokens = usage.get(
            "total_tokens",
            input_tokens + output_tokens
        )

        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_tokens += total_tokens

        return response.content

    # --------------------------------------------------
    # SUMMARIZE INDIVIDUAL CHUNK
    # --------------------------------------------------

    def summarize_chunk(self, chunk: str):

        messages = [

            SystemMessage(
                content=(
                    "You are an expert document summarization assistant. "
                    "Summarize the provided section accurately. "
                    "Preserve important facts, technical terms, "
                    "numbers, and key findings. "
                    "Avoid unnecessary details. "
                    "Do not invent information."
                )
            ),

            HumanMessage(
                content=(
                    "Summarize this document section:\n\n"
                    f"{chunk}"
                )
            )

        ]

        return self.invoke_llm(messages)

    # --------------------------------------------------
    # COMBINE SUMMARIES
    # --------------------------------------------------

    def combine_summaries(self, summaries: list[str]):

        combined_text = "\n\n".join(summaries)

        messages = [

            SystemMessage(
                content=(
                    "You are an expert document summarization assistant. "
                    "Combine the provided section summaries into one "
                    "clear and accurate summary. "
                    "Remove repeated information while preserving "
                    "important facts, technical terms, numbers, "
                    "and key findings. "
                    "Do not invent information. "
                    "Keep the result concise."
                )
            ),

            HumanMessage(
                content=(
                    "Combine these section summaries:\n\n"
                    f"{combined_text}"
                )
            )

        ]

        return self.invoke_llm(messages)

    # --------------------------------------------------
    # HIERARCHICAL REDUCTION
    # --------------------------------------------------

    def reduce_summaries(self, summaries: list[str]):

        current_summaries = summaries
        level = 1

        while len(current_summaries) > 1:

            print(
                f"\n========== REDUCTION LEVEL {level} =========="
            )

            next_summaries = []

            # Process two summaries at a time.
            for index in range(
                0,
                len(current_summaries),
                2
            ):

                group = current_summaries[
                    index:index + 2
                ]

                print(
                    f"Combining summaries "
                    f"{index + 1}-"
                    f"{index + len(group)}..."
                )

                if len(group) == 1:

                    combined = group[0]

                else:

                    combined = self.combine_summaries(
                        group
                    )

                next_summaries.append(combined)

            current_summaries = next_summaries
            level += 1

        return current_summaries[0]

    # --------------------------------------------------
    # MAIN SUMMARIZATION
    # --------------------------------------------------

    def summarize(self, text: str) -> dict:

        if not text or not text.strip():

            return {
                "status": "failed",
                "message": "No text available for summarization."
            }

        self.reset_usage()

        try:

            # Step 1: Split document into smaller chunks.
            chunks = self.text_splitter.split_text(text)

            print(
                f"\nTotal text chunks: {len(chunks)}"
            )

            # Step 2: Summarize each chunk.
            chunk_summaries = []

            for index, chunk in enumerate(
                chunks,
                start=1
            ):

                print(
                    f"\nSummarizing chunk "
                    f"{index}/{len(chunks)}..."
                )

                summary = self.summarize_chunk(chunk)

                chunk_summaries.append(summary)

                print(
                    f"[SUCCESS] Chunk {index} summarized."
                )

            # Step 3: Combine chunk summaries.
            if len(chunk_summaries) == 1:

                final_summary = chunk_summaries[0]

            else:

                print(
                    "\nCombining chunk summaries..."
                )

                final_summary = self.reduce_summaries(
                    chunk_summaries
                )

            # Step 4: Display token usage.
            print(
                "\n========== TOKEN USAGE =========="
            )

            print(
                "Input tokens:",
                self.total_input_tokens
            )

            print(
                "Output tokens:",
                self.total_output_tokens
            )

            print(
                "Total tokens:",
                self.total_tokens
            )

            return {
                "status": "success",
                "summary": final_summary,
                "total_chunks": len(chunks),
                "token_usage": {
                    "input_tokens": self.total_input_tokens,
                    "output_tokens": self.total_output_tokens,
                    "total_tokens": self.total_tokens
                }
            }

        except Exception as error:

            print(
                "\n[SUMMARIZATION ERROR]",
                str(error)
            )

            return {
                "status": "failed",
                "message": str(error),
                "token_usage": {
                    "input_tokens": self.total_input_tokens,
                    "output_tokens": self.total_output_tokens,
                    "total_tokens": self.total_tokens
                }
            }