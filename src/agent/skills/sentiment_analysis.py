"""Sentiment analysis skill for detecting customer emotions.

Part of T040: Agent tools for sentiment analysis.
"""

import logging
import re
from typing import Optional, Tuple

import httpx

from src.config import settings

logger = logging.getLogger(__name__)


class SentimentAnalysisSkill:
    """
    Skill for analyzing customer message sentiment.

    Per FR-023: Detect negative sentiment for escalation triggering.
    Uses OpenAI for sentiment classification.
    """

    # Keywords that indicate frustration or urgency
    NEGATIVE_KEYWORDS = [
        "frustrated", "angry", "upset", "terrible", "horrible", "worst",
        "unacceptable", "ridiculous", "outrageous", "furious", "disgusted",
        "disappointed", "annoyed", "fed up", "sick of", "hate", "awful",
        "useless", "broken", "doesn't work", "never works", "still waiting",
        "no response", "ignored", "incompetent", "scam", "fraud", "sue",
        "lawyer", "attorney", "legal action", "bbb", "complaint",
    ]

    POSITIVE_KEYWORDS = [
        "thank", "thanks", "great", "excellent", "amazing", "wonderful",
        "helpful", "appreciate", "love", "perfect", "awesome", "fantastic",
        "impressed", "happy", "satisfied", "resolved", "worked", "fixed",
    ]

    def __init__(self, use_llm: bool = True):
        """
        Initialize sentiment analysis.

        Args:
            use_llm: Whether to use LLM for complex analysis (vs. keyword only)
        """
        self.use_llm = use_llm

    async def analyze(self, message: str) -> Tuple[str, float, str]:
        """
        Analyze message sentiment.

        Args:
            message: Customer message text

        Returns:
            Tuple of (sentiment, score, explanation)
            - sentiment: "positive", "negative", or "neutral"
            - score: 0.0 to 1.0 (0 = very negative, 1 = very positive)
            - explanation: Brief description of detected sentiment
        """
        # Quick keyword check first
        keyword_result = self._keyword_analysis(message)

        # If clearly negative based on keywords, return immediately
        if keyword_result[1] < 0.3:
            return keyword_result

        # If using LLM and not clearly positive/negative, do deeper analysis
        if self.use_llm and 0.3 <= keyword_result[1] <= 0.7:
            try:
                return await self._llm_analysis(message)
            except Exception as e:
                logger.warning(f"LLM sentiment analysis failed: {e}")
                return keyword_result

        return keyword_result

    def _keyword_analysis(self, message: str) -> Tuple[str, float, str]:
        """Perform keyword-based sentiment analysis."""
        message_lower = message.lower()

        negative_count = sum(
            1 for kw in self.NEGATIVE_KEYWORDS if kw in message_lower
        )
        positive_count = sum(
            1 for kw in self.POSITIVE_KEYWORDS if kw in message_lower
        )

        # Check for urgency indicators
        has_caps = len(re.findall(r'[A-Z]{3,}', message)) > 2
        has_exclamation = message.count('!') > 2
        has_question_marks = message.count('?') > 3

        # Calculate score
        if negative_count > positive_count:
            # Negative sentiment
            intensity = min(negative_count / 3, 1.0)  # Normalize
            if has_caps or has_exclamation:
                intensity = min(intensity + 0.2, 1.0)
            score = max(0.1, 0.4 - (intensity * 0.3))
            return ("negative", score, f"Detected {negative_count} frustration indicators")

        elif positive_count > negative_count:
            # Positive sentiment
            score = min(0.6 + (positive_count / 5 * 0.4), 1.0)
            return ("positive", score, f"Detected {positive_count} positive indicators")

        else:
            # Neutral or unclear
            if has_question_marks:
                return ("neutral", 0.5, "Customer seeking information")
            return ("neutral", 0.5, "Neutral tone detected")

    async def _llm_analysis(self, message: str) -> Tuple[str, float, str]:
        """Use LLM for detailed sentiment analysis."""
        prompt = f"""Analyze the sentiment of this customer support message.

Message: "{message}"

Respond with exactly three lines:
1. Sentiment: positive, negative, or neutral
2. Score: a number from 0.0 (very negative) to 1.0 (very positive)
3. Explanation: brief explanation (max 10 words)

Example:
Sentiment: negative
Score: 0.2
Explanation: Customer frustrated with repeated login issues"""

        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                    "temperature": 0,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Parse response
            lines = content.strip().split("\n")
            sentiment = "neutral"
            score = 0.5
            explanation = "LLM analysis"

            for line in lines:
                if line.lower().startswith("sentiment:"):
                    sentiment = line.split(":", 1)[1].strip().lower()
                elif line.lower().startswith("score:"):
                    try:
                        score = float(line.split(":", 1)[1].strip())
                    except ValueError:
                        pass
                elif line.lower().startswith("explanation:"):
                    explanation = line.split(":", 1)[1].strip()

            return (sentiment, score, explanation)

    def should_escalate(self, score: float) -> bool:
        """
        Determine if sentiment score warrants escalation.

        Per FR-023: Escalate when sentiment is negative.
        """
        return score < 0.3
