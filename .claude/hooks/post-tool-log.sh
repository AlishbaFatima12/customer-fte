#!/bin/bash
# Hook: PostToolUse - Log all tool calls for audit trail
# Triggers: After every tool execution
# Purpose: Maintain audit log, track metrics, update statistics

# Read JSON input from stdin
INPUT=$(cat)

TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty')
TOOL_INPUT=$(echo "$INPUT" | jq -r '.tool_input // "{}"')
TOOL_OUTPUT=$(echo "$INPUT" | jq -r '.tool_output // "{}"')
SESSION_ID=$(echo "$INPUT" | jq -r '.session_id // empty')
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

# Calculate execution time if available
START_TIME=$(echo "$INPUT" | jq -r '.start_time // empty')
END_TIME=$(echo "$INPUT" | jq -r '.end_time // empty')
if [ -n "$START_TIME" ] && [ -n "$END_TIME" ]; then
  DURATION_MS=$(( (END_TIME - START_TIME) ))
else
  DURATION_MS=0
fi

# Log to file
LOG_FILE="${HOME}/.claude/logs/tool-calls-$(date -u +%Y-%m-%d).jsonl"
mkdir -p "$(dirname "$LOG_FILE")"

# Create log entry
LOG_ENTRY=$(jq -n \
  --arg tool "$TOOL_NAME" \
  --arg session "$SESSION_ID" \
  --arg timestamp "$TIMESTAMP" \
  --argjson duration "$DURATION_MS" \
  --argjson input "$TOOL_INPUT" \
  '{
    tool: $tool,
    session_id: $session,
    timestamp: $timestamp,
    duration_ms: $duration,
    input_summary: ($input | keys)
  }')

echo "$LOG_ENTRY" >> "$LOG_FILE"

# Track specific tool metrics
case "$TOOL_NAME" in
  "send_response")
    # Log response sent
    CHANNEL=$(echo "$TOOL_INPUT" | jq -r '.channel // "unknown"')
    echo "Response sent via $CHANNEL"
    ;;

  "create_ticket")
    # Log ticket creation
    TICKET_ID=$(echo "$TOOL_OUTPUT" | jq -r '.ticket.id // "unknown"')
    echo "Ticket created: $TICKET_ID"
    ;;

  "escalate_to_human")
    # Log escalation
    REASON=$(echo "$TOOL_INPUT" | jq -r '.reason // "unknown"')
    echo "Escalation triggered: $REASON"
    ;;

  "search_knowledge_base")
    # Log search
    RESULTS=$(echo "$TOOL_OUTPUT" | jq -r '.results | length // 0')
    echo "Knowledge search returned $RESULTS results"
    ;;
esac

exit 0
