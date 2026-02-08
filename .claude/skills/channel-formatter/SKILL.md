---
name: "channel-formatter"
description: "Format agent responses appropriately for the target channel (email, WhatsApp, web form). Use BEFORE sending ANY response to ensure proper formatting, length limits, and tone."
---

## When to Use

**ALWAYS** activate this skill before sending any response:
- Format response for email (formal, detailed)
- Format response for WhatsApp (concise, conversational)
- Format response for web form (semi-formal)

## Channel Specifications

### Email (Gmail)
| Attribute | Value |
|-----------|-------|
| Tone | Professional, formal |
| Max Length | 500 words |
| Greeting | Required (Hi {name},) |
| Signature | Required |
| Structure | Paragraphs, numbered lists OK |

### WhatsApp
| Attribute | Value |
|-----------|-------|
| Tone | Conversational, friendly |
| Max Length | 160 chars preferred, 1600 max |
| Greeting | Optional, brief |
| Signature | Not needed |
| Structure | Short sentences, minimal formatting |

### Web Form
| Attribute | Value |
|-----------|-------|
| Tone | Semi-formal, helpful |
| Max Length | 300 words |
| Greeting | Brief acknowledgment |
| Signature | Brief sign-off |
| Structure | Clear paragraphs |

## Procedure

1. **Identify Channel**
   ```bash
   python scripts/format-response.py \
     --channel "{channel}" \
     --content "{raw_response}" \
     --customer-name "{name}"
   ```

2. **Apply Formatting Rules**
   - Truncate if exceeding limit
   - Add greeting/signature per channel
   - Adjust tone and vocabulary
   - Split long WhatsApp messages

3. **Validate Output**
   - Check length compliance
   - Verify required elements present
   - Ensure no prohibited content

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| channel | Yes | `email`, `whatsapp`, `web_form` |
| content | Yes | Raw response to format |
| customer_name | No | For personalized greeting |
| include_ticket_id | No | Add ticket reference |

## Output Format

```json
{
  "success": true,
  "formatted_response": "Hi Sarah,\n\nThanks for reaching out...\n\nBest regards,\nCloudFlow Support",
  "channel": "email",
  "metadata": {
    "word_count": 125,
    "character_count": 687,
    "within_limits": true,
    "greeting_added": true,
    "signature_added": true
  }
}
```

## Templates

### Email Template
```
Hi {name},

{acknowledgment}

{main_content}

{additional_info}

{closing}

Best regards,
CloudFlow Support Team
support@cloudflow.io | help.cloudflow.io
```

### WhatsApp Template
```
{brief_answer} {emoji_if_appropriate}

{instructions_if_needed}

Let me know if you need anything else!
```

### Web Form Template
```
Thanks for contacting CloudFlow Support!

{main_content}

Your ticket ID is {ticket_id}. You can check status at cloudflow.io/support/status.

- CloudFlow Support
```

## Token Savings

- Direct formatting logic: ~1,500 tokens per response
- Compiled skill: ~50 tokens loaded once
- Savings: ~97%
