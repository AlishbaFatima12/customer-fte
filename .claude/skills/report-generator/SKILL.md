---
name: "report-generator"
description: "Generate daily sentiment reports with channel metrics, escalation rates, and top topics. Use for scheduled daily reports at midnight UTC or on-demand report requests."
---

## When to Use

Activate this skill when:
- Midnight UTC (scheduled daily report)
- Manager requests metrics/report
- Need to analyze sentiment trends
- Weekly/monthly aggregation needed

## Report Types

### 1. Daily Sentiment Report
Complete daily metrics with channel breakdown

### 2. Channel Performance Report
Focused on specific channel metrics

### 3. Escalation Analysis Report
Detailed escalation patterns and reasons

### 4. Customer Satisfaction Report
Resolution rates and satisfaction scores

## Procedure

1. **Gather Metrics**
   ```bash
   python scripts/generate-report.py \
     --type "{report_type}" \
     --date "{date}" \
     --format "{json|markdown}"
   ```

2. **Calculate Aggregations**
   - Total conversations
   - Average sentiment score
   - Escalation rate
   - Resolution rate
   - Response times
   - Channel breakdown

3. **Identify Trends**
   - Compare to previous day/week
   - Flag anomalies (>20% change)
   - Top topics extraction

4. **Store Report**
   - Insert into `daily_reports` table
   - Archive for historical analysis

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| type | No | `daily`, `channel`, `escalation`, `satisfaction` |
| date | No | Report date (default: yesterday) |
| format | No | `json` or `markdown` |
| channel | No | Filter by specific channel |

## Output Format

```json
{
  "success": true,
  "report": {
    "report_date": "2026-02-01",
    "total_conversations": 150,
    "total_messages": 487,
    "avg_sentiment_score": 0.72,
    "escalation_count": 18,
    "escalation_rate": 0.12,
    "resolution_rate": 0.89,
    "avg_response_time_ms": 2340,
    "channel_breakdown": {
      "email": {
        "count": 50,
        "avg_sentiment": 0.75,
        "avg_response_time_ms": 2100,
        "escalation_rate": 0.10
      },
      "whatsapp": {
        "count": 80,
        "avg_sentiment": 0.68,
        "avg_response_time_ms": 1500,
        "escalation_rate": 0.15
      },
      "web_form": {
        "count": 20,
        "avg_sentiment": 0.78,
        "avg_response_time_ms": 3400,
        "escalation_rate": 0.08
      }
    },
    "top_topics": [
      {"topic": "password_reset", "count": 25},
      {"topic": "billing", "count": 18},
      {"topic": "api_usage", "count": 15}
    ],
    "sentiment_trend": "stable",
    "comparison": {
      "vs_yesterday": {
        "sentiment_change": +0.05,
        "volume_change": -10
      },
      "vs_week_avg": {
        "sentiment_change": +0.02,
        "volume_change": +5
      }
    }
  },
  "generated_at": "2026-02-02T00:05:00Z"
}
```

## Markdown Report Format

```markdown
# Daily Sentiment Report: 2026-02-01

## Summary
- **Total Conversations**: 150
- **Total Messages**: 487
- **Average Sentiment**: 0.72 (Neutral-Positive)
- **Escalation Rate**: 12%
- **Resolution Rate**: 89%

## Channel Performance

| Channel | Volume | Sentiment | Escalation |
|---------|--------|-----------|------------|
| WhatsApp | 80 | 0.68 | 15% |
| Email | 50 | 0.75 | 10% |
| Web Form | 20 | 0.78 | 8% |

## Top Topics
1. Password Reset (25)
2. Billing (18)
3. API Usage (15)

## Trends
- Sentiment: Stable (+0.05 vs yesterday)
- Volume: Down 10 vs yesterday
```

## Scheduled Execution

The report generator runs automatically:
- **Daily**: Midnight UTC
- **Weekly**: Sunday midnight UTC
- **Monthly**: 1st of month midnight UTC

## Token Savings

Compiles MCP tools:
- `postgresql_aggregate` (complex queries)
- `postgresql_insert` (report storage)
- `kafka_produce` (metrics topic)

Savings: ~92%
- Direct aggregation: ~3,000+ tokens
- Compiled skill: ~150 tokens
