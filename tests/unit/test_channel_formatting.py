"""Unit tests for channel response formatting.

T031: Tests for email format, word limit compliance.
"""

import pytest

from src.agent.skills.channel_adaptation import (
    ChannelFormatter,
    format_for_email,
    format_for_whatsapp,
    format_for_web,
    truncate_to_word_limit,
    add_email_signature,
    add_email_greeting,
)


class TestChannelFormatter:
    """Test suite for ChannelFormatter class."""

    @pytest.fixture
    def formatter(self):
        """Create a ChannelFormatter instance."""
        return ChannelFormatter()

    @pytest.fixture
    def sample_response(self):
        """Sample agent response text."""
        return (
            "To reset your password, please follow these steps:\n\n"
            "1. Navigate to cloudflow.io/login\n"
            "2. Click on 'Forgot Password'\n"
            "3. Enter your registered email address\n"
            "4. Check your inbox for the reset link\n"
            "5. Click the link and create a new password\n\n"
            "The reset link is valid for 24 hours. If it expires, "
            "you can request a new one by repeating these steps."
        )

    def test_format_for_email_has_greeting(self, formatter, sample_response):
        """Test email format includes greeting."""
        customer_name = "Alice"
        formatted = formatter.format_for_channel(
            response=sample_response,
            channel="email",
            customer_name=customer_name,
        )

        assert "Alice" in formatted or "Hi" in formatted or "Hello" in formatted

    def test_format_for_email_has_signature(self, formatter, sample_response):
        """Test email format includes signature."""
        formatted = formatter.format_for_channel(
            response=sample_response,
            channel="email",
        )

        assert any(
            phrase in formatted
            for phrase in ["Best regards", "Sincerely", "CloudFlow", "Support Team"]
        )

    def test_format_for_email_word_limit(self, formatter):
        """Test email format respects 500 word limit."""
        # Create a very long response
        long_response = " ".join(["word"] * 600)

        formatted = formatter.format_for_channel(
            response=long_response,
            channel="email",
        )

        # Count words (excluding greeting/signature which add some)
        word_count = len(formatted.split())
        # Allow some buffer for greeting and signature
        assert word_count <= 550

    def test_format_for_whatsapp_concise(self, formatter, sample_response):
        """Test WhatsApp format is concise."""
        formatted = formatter.format_for_channel(
            response=sample_response,
            channel="whatsapp",
        )

        # WhatsApp should be more concise
        assert len(formatted) <= 4096  # WhatsApp API limit
        # Preferred length is under 160 chars, but allowed up to 4096
        # Check that it's reasonably short
        assert len(formatted) < len(sample_response) * 2

    def test_format_for_whatsapp_no_formal_greeting(self, formatter, sample_response):
        """Test WhatsApp format doesn't have formal email-style greeting."""
        formatted = formatter.format_for_channel(
            response=sample_response,
            channel="whatsapp",
        )

        assert "Dear" not in formatted
        assert "Best regards" not in formatted
        assert "Sincerely" not in formatted

    def test_format_for_web_semi_formal(self, formatter, sample_response):
        """Test web format is semi-formal."""
        formatted = formatter.format_for_channel(
            response=sample_response,
            channel="web_form",
        )

        assert formatted is not None
        # Web is semi-formal, should be under 300 words
        word_count = len(formatted.split())
        assert word_count <= 350

    def test_format_preserves_numbered_list(self, formatter):
        """Test formatting preserves numbered lists."""
        response = "Steps:\n1. First step\n2. Second step\n3. Third step"

        for channel in ["email", "web_form"]:
            formatted = formatter.format_for_channel(
                response=response,
                channel=channel,
            )
            assert "1." in formatted or "1)" in formatted or "First" in formatted


class TestEmailFormatting:
    """Test standalone email formatting functions."""

    def test_add_email_greeting_with_name(self):
        """Test greeting includes customer name."""
        greeting = add_email_greeting("Alice")
        assert "Alice" in greeting

    def test_add_email_greeting_without_name(self):
        """Test greeting works without customer name."""
        greeting = add_email_greeting(None)
        assert greeting  # Should still have a greeting
        assert "there" in greeting.lower() or "hello" in greeting.lower()

    def test_add_email_signature(self):
        """Test signature includes company info."""
        signature = add_email_signature()
        assert any(
            phrase in signature
            for phrase in ["CloudFlow", "Support", "Team", "regards"]
        )

    def test_format_for_email_complete(self):
        """Test complete email formatting."""
        content = "Here is your answer about the feature."
        formatted = format_for_email(content, customer_name="Bob")

        # Should have greeting, content, and signature
        assert "Bob" in formatted
        lines = formatted.split("\n")
        assert len(lines) > 3  # At least greeting + content + signature


class TestWhatsAppFormatting:
    """Test WhatsApp-specific formatting."""

    def test_format_for_whatsapp_short_message(self):
        """Test short messages stay short."""
        content = "Your password has been reset."
        formatted = format_for_whatsapp(content)
        assert len(formatted) <= 160

    def test_format_for_whatsapp_long_message_truncated(self):
        """Test long messages are appropriately handled."""
        content = " ".join(["word"] * 500)
        formatted = format_for_whatsapp(content)
        # Should be reasonably sized for WhatsApp
        assert len(formatted) <= 4096

    def test_format_for_whatsapp_removes_markdown(self):
        """Test WhatsApp format handles markdown."""
        content = "**Bold text** and *italic* and [link](http://example.com)"
        formatted = format_for_whatsapp(content)
        # Should not have markdown syntax
        assert "**" not in formatted
        assert "*italic*" not in formatted


class TestWebFormatting:
    """Test web form response formatting."""

    def test_format_for_web_preserves_structure(self):
        """Test web format preserves content structure."""
        content = "Step 1: Do this\nStep 2: Do that\nStep 3: Done"
        formatted = format_for_web(content)
        assert "Step" in formatted

    def test_format_for_web_word_limit(self):
        """Test web format respects word limit."""
        content = " ".join(["word"] * 400)
        formatted = format_for_web(content)
        word_count = len(formatted.split())
        assert word_count <= 350


class TestTruncation:
    """Test word limit truncation utility."""

    def test_truncate_under_limit(self):
        """Test no truncation when under limit."""
        text = "This is a short message"
        truncated = truncate_to_word_limit(text, 100)
        assert truncated == text

    def test_truncate_over_limit(self):
        """Test truncation when over limit."""
        text = " ".join(["word"] * 100)
        truncated = truncate_to_word_limit(text, 50)
        word_count = len(truncated.split())
        assert word_count <= 50

    def test_truncate_adds_ellipsis(self):
        """Test truncation adds continuation indicator."""
        text = " ".join(["word"] * 100)
        truncated = truncate_to_word_limit(text, 50)
        assert truncated.endswith("...") or truncated.endswith("[continued]")

    def test_truncate_preserves_sentence_boundaries(self):
        """Test truncation tries to end at sentence boundaries."""
        text = "First sentence. Second sentence. Third sentence. Fourth sentence."
        truncated = truncate_to_word_limit(text, 5)
        # Should end cleanly
        assert truncated.rstrip().endswith(".") or truncated.endswith("...")
