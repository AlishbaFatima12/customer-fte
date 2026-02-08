#!/bin/bash
# Hook: PreToolUse - Validate operations before execution
# Triggers: Before send_response, escalate_to_human
# Purpose: Ensure channel consistency and ticket existence

# Read JSON input from stdin
INPUT=$(cat)

TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty')
TOOL_INPUT=$(echo "$INPUT" | jq -r '.tool_input // empty')

# Validation rules
case "$TOOL_NAME" in
  "send_response")
    # Check if ticket_id is provided
    TICKET_ID=$(echo "$TOOL_INPUT" | jq -r '.ticket_id // empty')
    if [ -z "$TICKET_ID" ]; then
      echo "ERROR: Cannot send response without ticket_id. Create ticket first!" >&2
      exit 2  # Exit code 2 = block action
    fi

    # Check channel is specified
    CHANNEL=$(echo "$TOOL_INPUT" | jq -r '.channel // empty')
    if [ -z "$CHANNEL" ]; then
      echo "ERROR: Channel not specified for response" >&2
      exit 2
    fi

    # Validate channel value
    if [[ ! "$CHANNEL" =~ ^(email|whatsapp|web_form)$ ]]; then
      echo "ERROR: Invalid channel '$CHANNEL'. Must be email, whatsapp, or web_form" >&2
      exit 2
    fi
    ;;

  "escalate_to_human")
    # Check reason is provided
    REASON=$(echo "$TOOL_INPUT" | jq -r '.reason // empty')
    if [ -z "$REASON" ]; then
      echo "ERROR: Escalation reason required" >&2
      exit 2
    fi

    # Check context is provided
    CONTEXT=$(echo "$TOOL_INPUT" | jq -r '.context // empty')
    if [ -z "$CONTEXT" ]; then
      echo "WARNING: Escalation without context. Consider adding conversation history." >&2
      # Don't block, just warn
    fi
    ;;
esac

# Validation passed
echo "Validation passed for $TOOL_NAME"
exit 0
