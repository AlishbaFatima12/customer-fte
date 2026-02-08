#!/bin/bash
# Hook: SessionEnd - Cleanup and metrics when session closes
# Triggers: When session ends
# Purpose: Save session metrics, cleanup resources, generate summary

SESSION_ID=$(echo "$1" | jq -r '.session_id // "unknown"')
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
DATE=$(date -u +"%Y-%m-%d")

echo "======================================"
echo "  Session Ending: $TIMESTAMP"
echo "======================================"

# Count tool calls from today's log
LOG_FILE="${HOME}/.claude/logs/tool-calls-${DATE}.jsonl"
if [ -f "$LOG_FILE" ]; then
  TOTAL_CALLS=$(wc -l < "$LOG_FILE" | tr -d ' ')

  # Count by tool type
  RESPONSES=$(grep -c '"tool":"send_response"' "$LOG_FILE" 2>/dev/null || echo "0")
  TICKETS=$(grep -c '"tool":"create_ticket"' "$LOG_FILE" 2>/dev/null || echo "0")
  ESCALATIONS=$(grep -c '"tool":"escalate_to_human"' "$LOG_FILE" 2>/dev/null || echo "0")
  SEARCHES=$(grep -c '"tool":"search_knowledge_base"' "$LOG_FILE" 2>/dev/null || echo "0")

  echo ""
  echo "Session Summary:"
  echo "  Total Tool Calls: $TOTAL_CALLS"
  echo "  - Responses Sent: $RESPONSES"
  echo "  - Tickets Created: $TICKETS"
  echo "  - Escalations: $ESCALATIONS"
  echo "  - KB Searches: $SEARCHES"

  # Calculate escalation rate
  if [ "$TICKETS" -gt 0 ]; then
    ESCALATION_RATE=$(echo "scale=2; $ESCALATIONS * 100 / $TICKETS" | bc 2>/dev/null || echo "N/A")
    echo "  - Escalation Rate: ${ESCALATION_RATE}%"
  fi
else
  echo ""
  echo "No tool call log found for today."
fi

# Save session summary
SUMMARY_FILE="${HOME}/.claude/logs/session-summaries.jsonl"
mkdir -p "$(dirname "$SUMMARY_FILE")"

SUMMARY=$(jq -n \
  --arg session "$SESSION_ID" \
  --arg timestamp "$TIMESTAMP" \
  --argjson responses "${RESPONSES:-0}" \
  --argjson tickets "${TICKETS:-0}" \
  --argjson escalations "${ESCALATIONS:-0}" \
  '{
    session_id: $session,
    ended_at: $timestamp,
    metrics: {
      responses: $responses,
      tickets: $tickets,
      escalations: $escalations
    }
  }')

echo "$SUMMARY" >> "$SUMMARY_FILE"

echo ""
echo "Session data saved."
echo "======================================"

exit 0
