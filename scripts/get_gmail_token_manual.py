"""Get Gmail OAuth refresh token - Manual method."""

import urllib.parse
import requests

CLIENT_ID = "93511397967-hljg86cnprgj44222352a7gpho148bi6.apps.googleusercontent.com"
CLIENT_SECRET = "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"
REDIRECT_URI = "urn:ietf:wg:oauth:2.0:oob"  # Manual copy/paste method

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.modify',
]

def main():
    print("=" * 70)
    print("Gmail OAuth Token Generator (Manual Method)")
    print("=" * 70)
    print()

    # Step 1: Generate auth URL
    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": " ".join(SCOPES),
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
    })

    print("STEP 1: Open this URL in your browser:")
    print()
    print(auth_url)
    print()
    print("-" * 70)
    print()
    print("STEP 2: Sign in, click 'Advanced' > 'Go to CloudFlow Gmail (unsafe)'")
    print("        Then click 'Continue' to allow access.")
    print()
    print("STEP 3: Copy the authorization code shown on the page.")
    print()

    # Step 2: Get code from user
    code = input("Paste the authorization code here: ").strip()

    if not code:
        print("No code provided. Exiting.")
        return

    # Step 3: Exchange code for tokens
    print()
    print("Exchanging code for tokens...")

    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
        }
    )

    if response.status_code == 200:
        tokens = response.json()
        print()
        print("=" * 70)
        print("SUCCESS! Here is your refresh token:")
        print("=" * 70)
        print()
        print(f"GMAIL_REFRESH_TOKEN={tokens.get('refresh_token')}")
        print()
        print("Add this to your .env file!")
    else:
        print(f"Error: {response.status_code}")
        print(response.text)

if __name__ == "__main__":
    main()
