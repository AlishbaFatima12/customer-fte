"""Authentication middleware for webhook validation.

Twilio signature verification and Gmail OAuth token validation.
"""

import hashlib
import hmac
import logging
from base64 import b64encode
from typing import Optional
from urllib.parse import urlencode

from fastapi import HTTPException, Request, status

from src.config import settings

logger = logging.getLogger(__name__)


def validate_twilio_signature(
    request_url: str,
    params: dict,
    signature: str,
    auth_token: Optional[str] = None,
) -> bool:
    """
    Validate Twilio webhook signature (HMAC-SHA1).

    Args:
        request_url: Full URL of the request
        params: POST parameters
        signature: X-Twilio-Signature header value
        auth_token: Twilio auth token (defaults to settings)

    Returns:
        True if signature is valid
    """
    token = auth_token or settings.twilio_auth_token
    if not token:
        logger.warning("Twilio auth token not configured")
        return False

    # Build the signature input
    # Sort params and append to URL
    sorted_params = sorted(params.items())
    data = request_url + urlencode(sorted_params)

    # Calculate expected signature
    expected = b64encode(
        hmac.new(
            token.encode("utf-8"),
            data.encode("utf-8"),
            hashlib.sha1,
        ).digest()
    ).decode("utf-8")

    return hmac.compare_digest(signature, expected)


async def verify_twilio_request(request: Request) -> bool:
    """
    Verify Twilio webhook request.

    Raises HTTPException if validation fails.
    """
    signature = request.headers.get("X-Twilio-Signature")
    if not signature:
        logger.warning("Missing X-Twilio-Signature header")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing Twilio signature",
        )

    # Get request URL (reconstruct full URL)
    request_url = str(request.url)

    # Get form data
    form_data = await request.form()
    params = dict(form_data)

    if not validate_twilio_signature(request_url, params, signature):
        logger.warning("Invalid Twilio signature")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Twilio signature",
        )

    return True


def validate_gmail_oauth_token(token: str) -> bool:
    """
    Validate Gmail OAuth token.

    In production, this would verify with Google's token endpoint.
    For now, we do basic validation.

    Args:
        token: OAuth access token

    Returns:
        True if token appears valid
    """
    # Basic validation - token exists and has reasonable length
    if not token or len(token) < 20:
        return False

    # In production, verify with:
    # https://oauth2.googleapis.com/tokeninfo?access_token={token}
    return True


async def verify_gmail_request(request: Request) -> bool:
    """
    Verify Gmail Pub/Sub webhook request.

    Gmail webhooks come from Pub/Sub with a specific format.
    In production, verify the push subscription URL is correct.
    """
    # Check for Pub/Sub headers
    content_type = request.headers.get("Content-Type", "")
    if "application/json" not in content_type:
        logger.warning(f"Invalid content type for Gmail webhook: {content_type}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid content type",
        )

    # Verify the request body structure
    try:
        body = await request.json()
        if "message" not in body or "data" not in body.get("message", {}):
            logger.warning("Invalid Pub/Sub message structure")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Pub/Sub message format",
            )
    except Exception as e:
        logger.warning(f"Failed to parse Gmail webhook body: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request body",
        )

    return True


class WebhookAuthDependency:
    """Dependency for webhook authentication."""

    def __init__(self, channel: str):
        self.channel = channel

    async def __call__(self, request: Request) -> bool:
        """Verify webhook based on channel."""
        if self.channel == "whatsapp":
            return await verify_twilio_request(request)
        elif self.channel == "gmail":
            return await verify_gmail_request(request)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown channel: {self.channel}",
            )


# Dependency instances
twilio_auth = WebhookAuthDependency("whatsapp")
gmail_auth = WebhookAuthDependency("gmail")
