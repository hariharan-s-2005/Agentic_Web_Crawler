from ai_crawler.core.user_input import UserInputHandler


def main():

    # Display welcome message
    UserInputHandler.display_welcome()

    # Get and validate webpage URL
    url = UserInputHandler.get_webpage_url()

    print("\nURL received successfully!")
    print("Website URL:", url)


if __name__ == "__main__":
    main()