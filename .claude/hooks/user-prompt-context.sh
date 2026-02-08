#!/bin/bash
# Hook: UserPromptSubmit - Inject customer context on every message
# Triggers: When user submits a prompt (simulating incoming customer message)
# Purpose: Auto-load customer history for cross-channel continuity

# Read JSON input from stdin
INPUT=$(cat)

MESSAGE=$(echo "$INPUT" | jq -r '.message // empty')
SESSION_DATA=$(echo "$INPUT" | jq -r '.session_data // "{}"')

# Extract potential customer identifiers from message
# Email pattern
EMAIL=$(echo "$MESSAGE" | grep -oE '[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}' | head -1)

# Phone pattern (international format)
PHONE=$(echo "$MESSAGE" | grep -oE '\+?[0-9]{10,15}' | head -1)

# Check session data for channel info
CHANNEL=$(echo "$SESSION_DATA" | jq -r '.current_channel // "unknown"')

# Build context injection
CONTEXT=""

if [ -n "$EMAIL" ]; then
  # Simulate customer lookup (in production, call actual script)
  CONTEXT="[Customer Context]\n"
  CONTEXT+="- Identified by email: $EMAIL\n"
  CONTEXT+="- Auto-loading customer history...\n"

  # In production:
  # HISTORY=$(python scripts/identify-customer.py --email "$EMAIL" --format brief)
  # CONTEXT+="$HISTORY"
fi

if [ -n "$PHONE" ]; then
  CONTEXT+="[Customer Context]\n"
  CONTEXT+="- Identified by phone: $PHONE\n"
  CONTEXT+="- Channel: WhatsApp\n"
fi

# If no identifiers found, note this
if [ -z "$EMAIL" ] && [ -z "$PHONE" ]; then
  CONTEXT="[Note: No customer identifier detected in this message]"
fi

# Output context to be injected
if [ -n "$CONTEXT" ]; then
  echo -e "$CONTEXT"
fi

exit 0
