from urllib.parse import urlparse


class UserInputHandler:
    """
    Collect and validate user inputs.
    """

    @staticmethod
    def display_welcome():
        print("\n" + "=" * 45)
        print("              AI CRAWLER")
        print("=" * 45)

    @staticmethod
    def validate_url(url: str) -> bool:
        """
        Validate the webpage URL.
        """

        try:
            parsed_url = urlparse(url)

            return (
                parsed_url.scheme in ("http", "https")
                and bool(parsed_url.netloc)
                and "." in parsed_url.netloc
            )

        except Exception:
            return False

    @classmethod
    def get_webpage_url(cls) -> str:
        """
        Get a valid webpage URL from the user.
        """

        while True:

            url = input("\nEnter webpage URL: ").strip()

            if not url:
                print("URL cannot be empty. Please try again.")
                continue

            if not cls.validate_url(url):
                print("Invalid URL. Enter a valid HTTP or HTTPS URL.")
                continue

            print("\nValid webpage URL received!")
            return url