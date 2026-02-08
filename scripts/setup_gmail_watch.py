#!/usr/bin/env python3
"""Gmail Pub/Sub watch setup script.

T060: Configure Gmail mailbox watch with Pub/Sub topic.

Usage:
    python -m scripts.setup_gmail_watch --setup
    python -m scripts.setup_gmail_watch --stop
    python -m scripts.setup_gmail_watch --status
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from src.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Gmail API scopes
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]

# Token file location
TOKEN_FILE = Path(__file__).parent.parent / "credentials" / "gmail_token.json"
CREDENTIALS_FILE = Path(__file__).parent.parent / "credentials" / "gmail_credentials.json"


def get_credentials():
    """Get or refresh OAuth credentials."""
    creds = None

    # Check for existing token
    if TOKEN_FILE.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        except Exception as e:
            logger.warning(f"Failed to load existing token: {e}")

    # If no valid credentials, run OAuth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                logger.error(
                    f"Credentials file not found: {CREDENTIALS_FILE}\n"
                    "Download OAuth credentials from Google Cloud Console and save as:\n"
                    f"  {CREDENTIALS_FILE}"
                )
                sys.exit(1)

            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )
            creds = flow.run_local_server(port=8080)

        # Save token for future use
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

        logger.info(f"Token saved to {TOKEN_FILE}")

    return creds


def get_gmail_service():
    """Get authenticated Gmail API service."""
    creds = get_credentials()
    return build("gmail", "v1", credentials=creds)


def setup_watch(topic_name: str):
    """
    Set up Gmail push notifications via Pub/Sub.

    Args:
        topic_name: Full Pub/Sub topic name (projects/PROJECT/topics/TOPIC)
    """
    service = get_gmail_service()

    try:
        # Stop any existing watch first
        try:
            service.users().stop(userId="me").execute()
            logger.info("Stopped existing watch")
        except Exception:
            pass  # No existing watch

        # Set up new watch
        request = {
            "topicName": topic_name,
            "labelIds": ["INBOX"],
            "labelFilterBehavior": "INCLUDE",
        }

        result = service.users().watch(userId="me", body=request).execute()

        logger.info("Gmail watch configured successfully!")
        logger.info(f"  History ID: {result.get('historyId')}")
        logger.info(f"  Expiration: {result.get('expiration')}")

        # Save watch info
        watch_file = Path(__file__).parent.parent / "credentials" / "gmail_watch.json"
        with open(watch_file, "w") as f:
            json.dump(result, f, indent=2)

        logger.info(f"Watch info saved to {watch_file}")

        return result

    except Exception as e:
        logger.error(f"Failed to set up watch: {e}")
        raise


def stop_watch():
    """Stop Gmail push notifications."""
    service = get_gmail_service()

    try:
        service.users().stop(userId="me").execute()
        logger.info("Gmail watch stopped successfully")

        # Remove watch file
        watch_file = Path(__file__).parent.parent / "credentials" / "gmail_watch.json"
        if watch_file.exists():
            watch_file.unlink()

    except Exception as e:
        logger.error(f"Failed to stop watch: {e}")
        raise


def check_status():
    """Check current Gmail watch status."""
    service = get_gmail_service()

    try:
        # Get profile to verify connection
        profile = service.users().getProfile(userId="me").execute()
        logger.info(f"Connected as: {profile.get('emailAddress')}")
        logger.info(f"Messages total: {profile.get('messagesTotal')}")
        logger.info(f"Threads total: {profile.get('threadsTotal')}")

        # Check for watch info
        watch_file = Path(__file__).parent.parent / "credentials" / "gmail_watch.json"
        if watch_file.exists():
            with open(watch_file) as f:
                watch_info = json.load(f)
            logger.info(f"Active watch expires: {watch_info.get('expiration')}")
        else:
            logger.info("No active watch configured")

    except Exception as e:
        logger.error(f"Failed to check status: {e}")
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Manage Gmail Pub/Sub push notifications"
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Set up Gmail watch with Pub/Sub",
    )
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Stop Gmail watch",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Check current watch status",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=os.environ.get("GMAIL_PUBSUB_TOPIC"),
        help="Pub/Sub topic name (projects/PROJECT/topics/TOPIC)",
    )

    args = parser.parse_args()

    if args.setup:
        if not args.topic:
            logger.error(
                "Pub/Sub topic required. Set GMAIL_PUBSUB_TOPIC env var or use --topic"
            )
            sys.exit(1)
        setup_watch(args.topic)
    elif args.stop:
        stop_watch()
    elif args.status:
        check_status()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
