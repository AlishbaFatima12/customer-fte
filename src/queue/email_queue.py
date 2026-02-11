"""Redis-based email queue for async email sending.

Provides fast form submission by queuing emails to Redis,
then processing them in background.
"""

import asyncio
import json
import logging
from typing import Optional

import redis.asyncio as redis

from src.config import settings

logger = logging.getLogger(__name__)

# Redis connection
_redis_client: Optional[redis.Redis] = None

QUEUE_NAME = "email_queue"


async def get_redis() -> redis.Redis:
    """Get or create Redis connection."""
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            # Test connection
            await _redis_client.ping()
            logger.info("Redis connected successfully")
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
            _redis_client = None
            raise
    return _redis_client


async def queue_email(
    to_email: str,
    subject: str,
    body: str,
    ticket_id: Optional[str] = None,
) -> bool:
    """
    Add email to queue for async sending.

    Returns True if queued successfully, False otherwise.
    """
    try:
        client = await get_redis()

        email_task = json.dumps({
            "to_email": to_email,
            "subject": subject,
            "body": body,
            "ticket_id": ticket_id,
        })

        await client.rpush(QUEUE_NAME, email_task)
        logger.info(f"Email queued for {to_email}")
        return True

    except Exception as e:
        logger.warning(f"Failed to queue email: {e}")
        return False


async def process_email_queue():
    """
    Background worker to process email queue.

    Run this as a separate process or in background task.
    """
    from src.channels.gmail_handler import GmailHandler

    gmail = GmailHandler()
    logger.info("Email queue worker started")

    while True:
        try:
            client = await get_redis()

            # Block until email available (timeout 5s)
            result = await client.blpop(QUEUE_NAME, timeout=5)

            if result:
                _, email_json = result
                email_task = json.loads(email_json)

                logger.info(f"Processing email to {email_task['to_email']}")

                try:
                    await gmail.send_email(
                        to_email=email_task["to_email"],
                        subject=email_task["subject"],
                        body=email_task["body"],
                        ticket_id=email_task.get("ticket_id"),
                    )
                    logger.info(f"Email sent to {email_task['to_email']}")
                except Exception as e:
                    logger.error(f"Failed to send email: {e}")
                    # Re-queue failed email (optional retry logic)

        except Exception as e:
            logger.error(f"Queue worker error: {e}")
            await asyncio.sleep(5)  # Wait before retry


async def close_redis():
    """Close Redis connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis connection closed")
