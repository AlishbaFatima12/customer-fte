#!/usr/bin/env python
"""
Email Queue Worker

Processes emails from Redis queue and sends them via SMTP.
Run this as a separate process alongside the main API.

Usage:
    python email_worker.py
"""

import asyncio
import logging
import sys

# Add project to path
sys.path.insert(0, ".")

from src.queue.email_queue import process_email_queue

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


async def main():
    """Run the email queue worker."""
    logger.info("Starting email queue worker...")
    logger.info("Waiting for emails in Redis queue...")

    try:
        await process_email_queue()
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error(f"Worker failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
