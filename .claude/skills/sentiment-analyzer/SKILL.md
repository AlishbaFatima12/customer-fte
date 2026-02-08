---
name: "sentiment-analyzer"
description: "Analyze customer message sentiment to detect frustration, satisfaction, or neutral tone. Use on EVERY incoming customer message to track sentiment and trigger escalation when sentiment is negative (<0.3)."
---

## When to Use

**ALWAYS** activate this skill when:
- Any customer message is received (required for every message)
- Need to track sentiment trends in a conversation
- Need to determine if escalation is required

## Procedure

1. **Analyze Message**
   ```bash
   python scripts/analyze-sentiment.py --message "{message}" --conversation-id "{conversation_id}"
   ```

2. **Interpret Score**
   | Score Range | Interpretation | Action |
   |-------------|----------------|--------|
   | 0.0 - 0.3 | Negative/Angry | ESCALATE |
   | 0.3 - 0.5 | Frustrated | Monitor closely |
   | 0.5 - 0.7 | Neutral | Normal response |
   | 0.7 - 1.0 | Positive/Happy | Match energy |

3. **Track Trend**
   - Compare with previous messages in conversation
   - Determine trend: `improving`, `stable`, `declining`
   - Declining trend over 3+ messages = escalation consideration

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| message | Yes | Customer message text |
| conversation_id | No | For trend tracking |
| include_history | No | Include previous sentiment scores |

## Output Format

```json
{
  "success": true,
  "sentiment": {
    "score": 0.25,
    "label": "negative",
    "confidence": 0.89,
    "triggers_escalation": true,
    "escalation_reason": "negative_sentiment"
  },
  "trend": {
    "direction": "declining",
    "previous_scores": [0.65, 0.45, 0.25],
    "message_count": 3
  },
  "indicators": {
    "profanity_detected": false,
    "frustration_keywords": ["terrible", "unacceptable"],
    "urgency_level": "high"
  }
}
```

## Escalation Triggers

Automatically flag for escalation when:
- Sentiment score < 0.3
- Profanity detected
- Keywords: furious, angry, terrible, worst, hate, unacceptable, ridiculous, lawsuit, lawyer
- 3+ messages with declining trend

## Integration with MCP

Compiles these MCP operations:
- `openai_sentiment_analysis` (or local model)
- `postgresql_update` (for storing scores)

Token savings: ~85% vs inline sentiment prompts
- Direct prompting: ~2,000 tokens per analysis
- Compiled skill: ~80 tokens loaded once
