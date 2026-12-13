import re
import hashlib
import shutil

from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError


class PDFDownloader:
    """
    Download PDFs through Microsoft Edge and save copies in:

    1. Windows Downloads folder
    2. Project downloaded_files folder
    """

    def __init__(
        self,
        download_dir: str = "downloaded_files",
        edge_download_dir: str = None
    ):

        # Project download directory
        self.download_dir = Path(download_dir).resolve()

        # Windows Downloads directory
        if edge_download_dir is None:
            self.edge_download_dir = Path.home() / "Downloads"
        else:
            self.edge_download_dir = Path(edge_download_dir)

        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.edge_download_dir.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # GENERATE SAFE FILENAME
    # --------------------------------------------------

    def generate_filename(self, title: str, url: str) -> str:

        safe_title = re.sub(
            r'[<>:"/\\|?*]',
            "_",
            title
        )

        safe_title = safe_title.strip(" .")

        if not safe_title:
            safe_title = "Untitled_PDF"

        if not safe_title.lower().endswith(".pdf"):
            safe_title += ".pdf"

        filename = safe_title

        project_path = self.download_dir / filename
        edge_path = self.edge_download_dir / filename

        # Avoid overwriting existing files in either location
        if project_path.exists() or edge_path.exists():

            url_hash = hashlib.md5(
                url.encode("utf-8")
            ).hexdigest()[:8]

            filename = (
                f"{Path(safe_title).stem}_{url_hash}.pdf"
            )

        return filename

    # --------------------------------------------------
    # DOWNLOAD PDF
    # --------------------------------------------------

    def download_pdf(self, page: Page, pdf_info: dict) -> dict:

        title = pdf_info.get("title", "Untitled PDF")
        url = pdf_info.get("url")

        if not url:
            return {
                "status": "failed",
                "message": "PDF URL is missing."
            }

        edge_path = None
        project_path = None

        try:

            filename = self.generate_filename(title, url)

            # Both destinations
            edge_path = self.edge_download_dir / filename
            project_path = self.download_dir / filename

            print("\n========== PDF DOWNLOAD ==========")
            print("[PDF] Title:", title)
            print("[PDF] URL:", url)

            print("[EDGE DOWNLOAD]", edge_path)
            print("[PROJECT DOWNLOAD]", project_path)

        
            with page.expect_download(timeout=60000) as download_info:

                page.evaluate(
                    """
                    (url) => {
                        const link = document.createElement("a");

                        link.href = url;
                        link.download = "";
                        link.style.display = "none";

                        document.body.appendChild(link);
                        link.click();
                        link.remove();
                    }
                    """,
                    url
                )

            download = download_info.value

            # Save the actual Edge download
            download.save_as(str(edge_path))

            # Validate downloaded PDF
            with open(edge_path, "rb") as pdf_file:
                signature = pdf_file.read(5)

            if signature != b"%PDF-":

                edge_path.unlink(missing_ok=True)

                return {
                    "status": "failed",
                    "message": "Downloaded file is not a valid PDF.",
                    "url": url
                }

            # Copy the same PDF into project directory
            shutil.copy2(
                edge_path,
                project_path
            )

            # Get file size
            file_size = edge_path.stat().st_size

            print("\n[SUCCESS] PDF downloaded successfully!")
            print("[EDGE FILE]", edge_path)
            print("[PROJECT FILE]", project_path)
            print("[SIZE]", file_size, "bytes")

            # Return download information
            return {
                "status": "success",
                "title": title,
                "url": url,
                "filename": filename,

                # Local project file path
                "file_path": str(project_path),

                # Both saved locations
                "project_file_path": str(project_path),
                "edge_file_path": str(edge_path),

                # File size
                "size_bytes": file_size,
                "size_kb": round(file_size / 1024, 2),

                # Frontend download link
                "download_url": (
                    f"http://127.0.0.1:8000/downloads/{quote(filename)}"
                )
            }

        except PlaywrightTimeoutError:

            return {
                "status": "failed",
                "message": "Edge browser download timed out.",
                "url": url
            }

        except Exception as error:

            print("[DOWNLOAD ERROR]", str(error))

            # Remove incomplete project copy if present
            if project_path and project_path.exists():
                project_path.unlink(missing_ok=True)

            return {
                "status": "failed",
                "message": str(error),
                "url": url
            }