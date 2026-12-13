"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const API_URL = "http://127.0.0.1:8000";
const SESSION_ID = "demo_user";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface WorkflowTask {
  type: string;
  message?: string;
  url?: string;
}

interface PDFLink {
  pdf_title?: string;
  pdf_url?: string;
  title?: string;
  url?: string;
  resource_title?: string;
  resource_url?: string;
}

export default function Home() {
  const [url, setUrl] = useState("");
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [task, setTask] = useState<WorkflowTask | null>(null);

  // Store all discovered PDF documents.
  const [pdfLinks, setPdfLinks] = useState<PDFLink[]>([]);

  // IDENTIFY INTERNAL VERIFICATION MESSAGES

  function isVerificationMessage(content: string): boolean {
    const text = content.toLowerCase();

    const verificationPatterns = [
      "website security verification is required",
      "complete verification in microsoft edge",
      "security verification step",
      "the page is protected by a security verification",
      "the page is currently showing a security verification",
      "please complete the verification manually",
      "performing security verification",
      "once you've finished the check",
      "once you have finished the check",
      'cloudflare "just a moment"',
      "cloudflare just a moment",
    ];

    return verificationPatterns.some((pattern) =>
      text.includes(pattern)
    );
  }

  // REMOVE OLD VERIFICATION MESSAGES

  function removeVerificationMessages() {
    setMessages((prev) =>
      prev.filter(
        (item) =>
          item.role === "user" ||
          !isVerificationMessage(item.content)
      )
    );
  }

  // ADD ASSISTANT MESSAGE

  function addAssistantMessage(content: string) {
    if (!content || isVerificationMessage(content)) {
      return;
    }

    setMessages((prev) => [
      ...prev,
      {
        role: "assistant",
        content,
      },
    ]);
  }

  // HANDLE BACKEND RESPONSE

  function handleResponse(data: any) {
    console.log("[API RESPONSE]", data);

    removeVerificationMessages();

    // Receive all discovered PDFs from the backend.
    if (Array.isArray(data.pdf_links)) {
      setPdfLinks(data.pdf_links);

      console.log(
        "[PDF LINKS RECEIVED]",
        data.pdf_links.length
      );
    }

    if (data.status === "waiting_for_user") {
      const interrupt = data.interrupt;

      if (
        interrupt &&
        typeof interrupt === "object"
      ) {
        setTask(interrupt);
        return;
      }

      setTask(null);

      addAssistantMessage(
        "The workflow is waiting for input, but the backend did not return valid interrupt information."
      );

      return;
    }

    setTask(null);

    const responseMessage =
      data.response ||
      data.message ||
      "Workflow completed.";

    addAssistantMessage(responseMessage);
  }

  // SEND CHAT MESSAGE

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();

    if (loading || task) return;

    if (!message.trim() && !url.trim()) return;

    const requestMessage = url.trim()
      ? `Website URL: ${url.trim()}\nUser request: ${
          message.trim() || "Explore this website"
        }`
      : message.trim();

    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content:
          message.trim() || `Explore ${url.trim()}`,
      },
    ]);

    setMessage("");
    setLoading(true);

    try {
      const response = await fetch(
        `${API_URL}/api/chat`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            session_id: SESSION_ID,
            message: requestMessage,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Backend request failed."
        );
      }

      handleResponse(data);
    } catch (error) {
      addAssistantMessage(
        error instanceof Error
          ? error.message
          : "Unable to connect to the backend."
      );
    } finally {
      setLoading(false);
    }
  }

  // RESUME BROWSER VERIFICATION

  async function handleContinue() {
    if (!task || loading) return;

    setLoading(true);

    try {
      const response = await fetch(
        `${API_URL}/api/continue`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            session_id: SESSION_ID,
            resume_data: {
              confirmed: true,
            },
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail ||
            "Unable to continue workflow."
        );
      }

      handleResponse(data);
    } catch (error) {
      addAssistantMessage(
        error instanceof Error
          ? error.message
          : "Workflow continuation failed."
      );
    } finally {
      setLoading(false);
    }
  }

  // RENDER

  return (
    <main className="min-h-screen bg-gray-100 px-4 py-10">

      <div className="mx-auto max-w-4xl">

        {/* HEADER */}

        <h1 className="mb-8 text-center text-4xl font-bold text-gray-900">
          AI Crawler
        </h1>

        {/* WEBSITE URL */}

        <label className="mb-2 block font-semibold text-gray-700">
          Website URL
        </label>

        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="Enter website URL..."
          disabled={loading || !!task}
          className="mb-5 w-full rounded-lg border bg-white p-3 text-gray-900 disabled:opacity-60"
        />

        {/* OUTPUT */}

        <div className="mt-5 rounded-lg border bg-white p-5 shadow-sm">

          <h2 className="mb-4 text-xl font-bold text-gray-900">
            Output
          </h2>

          <div className="max-h-[600px] space-y-4 overflow-y-auto">

            {messages.length === 0 && (
              <p className="text-gray-400">
                Your conversation will appear here.
              </p>
            )}

            {messages.map((item, index) => (

              <div
                key={index}
                className={`rounded-lg p-4 ${
                  item.role === "user"
                    ? "bg-blue-50 text-blue-900"
                    : "bg-gray-100 text-gray-800"
                }`}
              >

                <strong>
                  {item.role === "user"
                    ? "You:"
                    : "AI Crawler:"}
                </strong>

                <div className="mt-2 break-words text-sm leading-7">

                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{

                      a: ({ ...props }) => (
                        <a
                          {...props}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="break-all text-blue-600 underline hover:text-blue-800"
                        />
                      ),

                      table: ({ ...props }) => (
                        <div className="my-3 overflow-x-auto">
                          <table
                            {...props}
                            className="w-full border-collapse border border-gray-300"
                          />
                        </div>
                      ),

                      th: ({ ...props }) => (
                        <th
                          {...props}
                          className="border border-gray-300 bg-gray-200 p-2 text-left font-semibold"
                        />
                      ),

                      td: ({ ...props }) => (
                        <td
                          {...props}
                          className="border border-gray-300 p-2"
                        />
                      ),

                      ul: ({ ...props }) => (
                        <ul
                          {...props}
                          className="my-2 list-disc space-y-1 pl-6"
                        />
                      ),

                      ol: ({ ...props }) => (
                        <ol
                          {...props}
                          className="my-2 list-decimal space-y-1 pl-6"
                        />
                      ),

                      h1: ({ ...props }) => (
                        <h1
                          {...props}
                          className="my-3 text-xl font-bold"
                        />
                      ),

                      h2: ({ ...props }) => (
                        <h2
                          {...props}
                          className="my-3 text-lg font-bold"
                        />
                      ),

                      h3: ({ ...props }) => (
                        <h3
                          {...props}
                          className="my-2 text-base font-bold"
                        />
                      ),

                      p: ({ ...props }) => (
                        <p
                          {...props}
                          className="my-2"
                        />
                      ),

                      code: ({ ...props }) => (
                        <code
                          {...props}
                          className="rounded bg-gray-200 px-1 py-0.5 text-sm"
                        />
                      ),

                    }}
                  >
                    {item.content}
                  </ReactMarkdown>

                </div>

              </div>

            ))}

            {/* LOADING */}

            {loading && (
              <p className="animate-pulse text-gray-500">
                AI Crawler is working...
              </p>
            )}

          </div>

        </div>

        {/* DISCOVERED PDF DOCUMENTS */}

        {pdfLinks.length > 0 && (
          <div className="mt-5 rounded-lg border bg-white p-5 shadow-sm">

            <div className="mb-4 flex items-center justify-between">

              <h2 className="text-xl font-bold text-gray-900">
                Discovered PDF Documents
              </h2>

              <span className="rounded-full bg-blue-100 px-3 py-1 text-sm font-semibold text-blue-800">
                {pdfLinks.length} PDFs
              </span>

            </div>

            <div className="max-h-[600px] space-y-3 overflow-y-auto">

              {pdfLinks.map((pdf, index) => {

                const title =
                  pdf.pdf_title ||
                  pdf.title ||
                  `PDF Document ${index + 1}`;

                const pdfUrl =
                  pdf.pdf_url ||
                  pdf.url;

                return (
                  <div
                    key={pdfUrl || index}
                    className="rounded-lg border border-gray-200 p-3 hover:bg-gray-50"
                  >

                    <p className="font-medium text-gray-900">
                      {index + 1}. {title}
                    </p>

                    {pdfUrl && (
                      <a
                        href={pdfUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-2 inline-block break-all text-sm text-blue-600 underline hover:text-blue-800"
                      >
                        View PDF
                      </a>
                    )}

                    {pdf.resource_title && (
                      <p className="mt-1 text-xs text-gray-500">
                        Source: {pdf.resource_title}
                      </p>
                    )}

                  </div>
                );
              })}

            </div>

          </div>
        )}

        {/* BROWSER VERIFICATION */}

        {task?.type === "browser_verification" && (

          <div className="mt-5 rounded-lg border border-yellow-300 bg-yellow-50 p-4">

            <h2 className="mb-2 font-semibold text-yellow-900">
              Website Verification Required
            </h2>

            <p className="mb-4 text-sm text-yellow-800">
              Complete the security verification in
              Microsoft Edge. Return here and click
              Continue to check the website again.
            </p>

            <button
              type="button"
              onClick={handleContinue}
              disabled={loading}
              className="rounded-lg bg-green-600 px-5 py-2 text-white hover:bg-green-700 disabled:opacity-50"
            >
              {loading
                ? "Checking verification..."
                : "Continue"}
            </button>

          </div>

        )}

        {/* CHAT INPUT - BELOW OUTPUT */}

        <form onSubmit={handleSend} className="mt-6">

          <label className="mb-2 block font-semibold text-gray-700">
            Chat
          </label>

          <div className="flex gap-2">

            <input
              type="text"
              value={message}
              onChange={(e) =>
                setMessage(e.target.value)
              }
              placeholder="Ask AI Crawler..."
              disabled={loading || !!task}
              className="flex-1 rounded-lg border bg-white p-3 text-gray-900 disabled:opacity-60"
            />

            <button
              type="submit"
              disabled={
                loading ||
                !!task ||
                (!message.trim() && !url.trim())
              }
              className="rounded-lg bg-blue-600 px-6 text-white hover:bg-blue-700 disabled:opacity-50"
            >
              Send
            </button>

          </div>

        </form>

      </div>

    </main>
  );
}