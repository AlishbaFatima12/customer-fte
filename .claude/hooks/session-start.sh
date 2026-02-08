#!/bin/bash
# Hook: SessionStart - Initialize environment when Claude Code launches
# Triggers: When session begins
# Purpose: Load environment, verify connections, display status

echo "======================================"
echo "  CloudFlow Customer Success FTE"
echo "  Session Started: $(date -u +"%Y-%m-%d %H:%M:%S UTC")"
echo "======================================"
echo ""

# Check environment variables
MISSING_VARS=""

check_var() {
  if [ -z "${!1}" ]; then
    MISSING_VARS+="  - $1\n"
  fi
}

check_var "OPENAI_API_KEY"
check_var "DATABASE_URL"
check_var "KAFKA_BOOTSTRAP_SERVERS"

if [ -n "$MISSING_VARS" ]; then
  echo "WARNING: Missing environment variables:"
  echo -e "$MISSING_VARS"
  echo "Some features may not work correctly."
  echo ""
fi

# Display project info
PROJECT_DIR=$(pwd)
echo "Project: $PROJECT_DIR"
echo ""

# Check if context files exist
echo "Context Files Status:"
if [ -f "context/company-profile.md" ]; then
  echo "  [OK] company-profile.md"
else
  echo "  [MISSING] company-profile.md"
fi

if [ -f "context/product-docs.md" ]; then
  echo "  [OK] product-docs.md"
else
  echo "  [MISSING] product-docs.md"
fi

if [ -f "context/sample-tickets.json" ]; then
  TICKET_COUNT=$(jq '.sample_tickets | length' context/sample-tickets.json 2>/dev/null || echo "0")
  echo "  [OK] sample-tickets.json ($TICKET_COUNT tickets)"
else
  echo "  [MISSING] sample-tickets.json"
fi

echo ""

# Display skills status
echo "Skills Loaded:"
for skill_dir in .claude/skills/*/; do
  if [ -f "${skill_dir}SKILL.md" ]; then
    skill_name=$(basename "$skill_dir")
    echo "  [OK] $skill_name"
  fi
done

echo ""
echo "Ready to process customer inquiries!"
echo "======================================"

exit 0
