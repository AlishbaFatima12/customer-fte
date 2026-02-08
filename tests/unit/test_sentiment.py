"""Unit tests for sentiment analysis.

T067: Score calculation (0.0-1.0), trend tracking, negative threshold detection.
"""

import pytest
from unittest.mock import AsyncMock, patch

from src.agent.skills.sentiment_analysis import SentimentAnalysisSkill


class TestSentimentAnalysis:
    """Test sentiment analysis skill."""

    @pytest.fixture
    def skill(self):
        return SentimentAnalysisSkill(use_llm=False)

    @pytest.mark.asyncio
    async def test_positive_sentiment(self, skill):
        """Test positive message detection."""
        message = "Thank you so much! This is exactly what I needed!"
        sentiment, score, _ = await skill.analyze(message)

        assert sentiment == "positive"
        assert score >= 0.6

    @pytest.mark.asyncio
    async def test_negative_sentiment(self, skill):
        """Test negative message detection."""
        message = "This is terrible! I'm so frustrated with your service!"
        sentiment, score, _ = await skill.analyze(message)

        assert sentiment == "negative"
        assert score < 0.4

    @pytest.mark.asyncio
    async def test_neutral_sentiment(self, skill):
        """Test neutral message detection."""
        message = "How do I reset my password?"
        sentiment, score, _ = await skill.analyze(message)

        assert sentiment == "neutral"
        assert 0.4 <= score <= 0.6

    @pytest.mark.asyncio
    async def test_score_range(self, skill):
        """Test score is always 0.0-1.0."""
        messages = [
            "I hate everything about this!",
            "It's okay I guess",
            "This is amazing wonderful perfect!",
        ]

        for msg in messages:
            _, score, _ = await skill.analyze(msg)
            assert 0.0 <= score <= 1.0

    def test_escalation_threshold(self, skill):
        """Test escalation threshold at 0.3."""
        assert skill.should_escalate(0.2) is True
        assert skill.should_escalate(0.3) is False
        assert skill.should_escalate(0.5) is False

    @pytest.mark.asyncio
    async def test_caps_increase_negative_intensity(self, skill):
        """Test ALL CAPS increases negative intensity."""
        normal = "I am frustrated"
        caps = "I AM FRUSTRATED THIS IS UNACCEPTABLE"

        _, normal_score, _ = await skill.analyze(normal)
        _, caps_score, _ = await skill.analyze(caps)

        assert caps_score <= normal_score
