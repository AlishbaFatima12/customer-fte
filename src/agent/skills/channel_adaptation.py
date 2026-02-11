"""Channel adaptation skill for response formatting.

T037: Format responses for target channels (email, WhatsApp, web form).
"""

import re
from typing import Optional


class ChannelAdaptationSkill:
    """
    Skill for adapting responses to different communication channels.

    Per requirements:
    - Email: Formal with greeting/signature (FR-017), max 500 words
    - WhatsApp: Concise, <160 chars preferred (FR-016)
    - Web: Semi-formal, <300 words
    """

    def format_for_channel(
        self,
        response: str,
        channel: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[str] = None,
    ) -> str:
        """Format response for the specified channel."""
        if channel == "email":
            return format_for_email(response, customer_name, ticket_id)
        elif channel == "whatsapp":
            return format_for_whatsapp(response, ticket_id)
        elif channel == "web_form":
            return format_for_web(response, ticket_id)
        else:
            return format_for_web(response, ticket_id)


class ChannelFormatter:
    """Alias for ChannelAdaptationSkill for compatibility."""

    def __init__(self):
        self._skill = ChannelAdaptationSkill()

    def format_for_channel(
        self,
        response: str,
        channel: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[str] = None,
    ) -> str:
        return self._skill.format_for_channel(
            response, channel, customer_name, ticket_id
        )


def add_email_greeting(customer_name: Optional[str] = None) -> str:
    """Generate email greeting."""
    if customer_name:
        return f"Hi {customer_name},\n\n"
    return "Hello,\n\n"


def add_email_signature() -> str:
    """Generate email signature."""
    return (
        "\n\nBest regards,\n"
        "CloudFlow Support Team\n"
        "support@cloudflow.io"
    )


def format_for_email(
    content: str,
    customer_name: Optional[str] = None,
    ticket_id: Optional[str] = None,
) -> str:
    """
    Format response for email delivery.

    Per FR-017: Email responses include greeting and signature.
    Max 500 words.
    """
    # Start with greeting
    formatted = add_email_greeting(customer_name)

    # Add content (truncated if needed)
    formatted += truncate_to_word_limit(content, 400)  # Leave room for tracking info

    # Add ticket reference and tracking link
    if ticket_id:
        short_id = str(ticket_id)[:8].upper()
        formatted += f"\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        formatted += f"\n📋 Your Ticket: CF-{short_id}"
        formatted += f"\n🔗 Track Status: https://cloudflow.io/track/{ticket_id}"
        formatted += f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # Add signature
    formatted += add_email_signature()

    return formatted


def format_for_whatsapp(content: str, ticket_id: Optional[str] = None) -> str:
    """
    Format response for WhatsApp.

    Per FR-016: WhatsApp responses are concise.
    Due to Twilio sandbox 5-message limit, combine all info in ONE message:
    - Ticket number
    - Guidance
    - Tracking link
    """
    # Remove markdown formatting
    cleaned = remove_markdown(content)

    # Remove excessive whitespace
    cleaned = re.sub(r'\n\s*\n', '\n\n', cleaned)
    cleaned = re.sub(r' +', ' ', cleaned)

    # Truncate content if too long (leave room for ticket info)
    if len(cleaned) > 800:
        cleaned = cleaned[:800] + "..."

    # Add ticket info and tracking link (critical for WhatsApp due to 5-msg limit)
    if ticket_id:
        short_id = str(ticket_id)[:8].upper()
        cleaned += f"\n\n📋 *Ticket:* CF-{short_id}"
        cleaned += f"\n🔗 *Track:* cloudflow.io/track/{ticket_id}"

    # WhatsApp absolute limit is 4096
    if len(cleaned) > 4096:
        cleaned = cleaned[:4000] + "..."

    return cleaned.strip()


def format_for_web(
    content: str,
    ticket_id: Optional[str] = None,
) -> str:
    """
    Format response for web form display.

    Semi-formal, max 300 words.
    Include ticket reference and tracking info.
    """
    # Truncate to word limit
    formatted = truncate_to_word_limit(content, 280)  # Leave room for tracking info

    # Add ticket reference and tracking info
    if ticket_id:
        short_id = str(ticket_id)[:8].upper()
        formatted += f"\n\n━━━━━━━━━━━━━━━━━━━━━━"
        formatted += f"\n📋 Your Ticket: CF-{short_id}"
        formatted += f"\n🔗 Track your ticket status anytime using the 'Track Ticket' page above."

    return formatted


def truncate_to_word_limit(text: str, limit: int) -> str:
    """
    Truncate text to word limit while preserving sentence boundaries.

    Adds ellipsis if truncated.
    """
    words = text.split()

    if len(words) <= limit:
        return text

    # Find last complete sentence within limit
    truncated_words = words[:limit]
    truncated = " ".join(truncated_words)

    # Try to end at sentence boundary
    last_period = truncated.rfind(".")
    last_question = truncated.rfind("?")
    last_exclaim = truncated.rfind("!")

    last_sentence_end = max(last_period, last_question, last_exclaim)

    if last_sentence_end > len(truncated) * 0.5:  # At least halfway through
        truncated = truncated[: last_sentence_end + 1]
    else:
        truncated += "..."

    return truncated


def remove_markdown(text: str) -> str:
    """Remove markdown formatting from text."""
    # Remove bold/italic
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'_(.+?)_', r'\1', text)

    # Remove links but keep text
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)

    # Remove headers
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)

    # Remove code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`(.+?)`', r'\1', text)

    return text
