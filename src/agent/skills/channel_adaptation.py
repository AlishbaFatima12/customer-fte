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
            return format_for_whatsapp(response)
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
    formatted += truncate_to_word_limit(content, 450)  # Leave room for greeting/signature

    # Add ticket reference if available
    if ticket_id:
        formatted += f"\n\nReference: Ticket #{str(ticket_id)[:8]}"

    # Add signature
    formatted += add_email_signature()

    return formatted


def format_for_whatsapp(content: str) -> str:
    """
    Format response for WhatsApp.

    Per FR-016: WhatsApp responses are concise, <160 chars preferred.
    """
    # Remove markdown formatting
    cleaned = remove_markdown(content)

    # Remove excessive whitespace
    cleaned = re.sub(r'\n\s*\n', '\n\n', cleaned)
    cleaned = re.sub(r' +', ' ', cleaned)

    # Try to keep under 160 chars for ideal WhatsApp experience
    if len(cleaned) <= 160:
        return cleaned.strip()

    # If longer, truncate intelligently
    # First try to find a good break point
    if len(cleaned) > 4096:  # WhatsApp absolute limit
        cleaned = cleaned[:4000] + "..."

    # For medium-length messages, just return as-is
    return cleaned.strip()


def format_for_web(
    content: str,
    ticket_id: Optional[str] = None,
) -> str:
    """
    Format response for web form display.

    Semi-formal, max 300 words.
    """
    # Truncate to word limit
    formatted = truncate_to_word_limit(content, 300)

    # Add ticket reference if available
    if ticket_id:
        formatted += f"\n\nYour ticket reference: #{str(ticket_id)[:8]}"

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
