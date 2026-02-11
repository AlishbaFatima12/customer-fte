"""Agent tools for the Customer Success agent.

T040: Function tools for the OpenAI Agents SDK.
6 tools: search_knowledge_base, create_ticket, get_customer_history,
analyze_sentiment, escalate_to_human, send_response
"""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from agents import function_tool

from src.agent.skills.knowledge_retrieval import KnowledgeRetrievalSkill
from src.agent.skills.sentiment_analysis import SentimentAnalysisSkill
from src.agent.skills.escalation_decision import EscalationDecisionSkill
from src.agent.skills.customer_identification import CustomerIdentificationSkill
from src.agent.skills.channel_adaptation import ChannelAdaptationSkill
from src.schemas.escalation import EscalationReason

logger = logging.getLogger(__name__)

# Initialize skills
knowledge_skill = KnowledgeRetrievalSkill()
sentiment_skill = SentimentAnalysisSkill()
escalation_skill = EscalationDecisionSkill()
customer_skill = CustomerIdentificationSkill()
channel_skill = ChannelAdaptationSkill()


@function_tool
async def search_knowledge_base(
    query: str,
    category: Optional[str] = None,
) -> str:
    """
    Search CloudFlow product documentation for relevant information.

    Use this tool to find answers to customer questions about:
    - Product features (dashboards, widgets, data sources)
    - Account management (password reset, team invites)
    - Technical guidance (API, integrations)
    - Troubleshooting (common errors, solutions)
    - Billing information (plans, subscriptions)

    Args:
        query: The search query based on customer's question
        category: Optional category filter (features, technical, billing, troubleshooting)

    Returns:
        Relevant documentation content to help answer the customer's question
    """
    try:
        context = await knowledge_skill.get_context_for_response(
            query=query,
            category=category,
        )
        logger.info(f"Knowledge search for: {query[:50]}...")
        return context
    except Exception as e:
        logger.error(f"Knowledge search failed: {e}")
        return "Unable to search knowledge base. Please provide general guidance."


@function_tool
async def create_ticket(
    customer_id: str,
    subject: str,
    category: Optional[str] = None,
    priority: str = "medium",
    initial_message: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a support ticket for tracking this customer interaction.

    Every customer interaction should have an associated ticket.
    Use this tool at the start of each new conversation.

    Args:
        customer_id: The customer's UUID
        subject: Brief description of the issue
        category: Issue category (features, technical, billing, account, troubleshooting)
        priority: Priority level (low, medium, high, urgent)
        initial_message: The customer's initial message

    Returns:
        Ticket details including ticket_id
    """
    from src.services import ticket_service
    from src.schemas.ticket import TicketCreate, TicketCategory, TicketPriority
    from src.database import queries

    try:
        # Create conversation first
        conversation = await queries.create_conversation(
            customer_id=UUID(customer_id),
            channel="agent",
        )

        # Parse category and priority
        ticket_category = None
        if category:
            try:
                ticket_category = TicketCategory(category)
            except ValueError:
                pass

        ticket_priority = TicketPriority.MEDIUM
        try:
            ticket_priority = TicketPriority(priority)
        except ValueError:
            pass

        ticket_data = TicketCreate(
            customer_id=UUID(customer_id),
            conversation_id=conversation["id"],
            source_channel="agent",
            subject=subject,
            category=ticket_category,
            priority=ticket_priority,
        )

        ticket = await ticket_service.create_ticket(ticket_data)

        # Store initial message if provided
        if initial_message:
            await queries.create_message(
                conversation_id=conversation["id"],
                role="user",
                content=initial_message,
                channel="agent",
            )

        logger.info(f"Created ticket {ticket.id} for customer {customer_id}")

        return {
            "ticket_id": str(ticket.id),
            "status": ticket.status,
            "created_at": str(ticket.created_at),
        }
    except Exception as e:
        logger.error(f"Failed to create ticket: {e}")
        return {"error": str(e)}


@function_tool
async def get_customer_history(
    customer_id: str,
) -> Dict[str, Any]:
    """
    Get the customer's interaction history across all channels.

    Use this tool to understand:
    - Previous issues the customer has had
    - Channels they've used before
    - Overall sentiment and satisfaction
    - Number of past interactions

    Args:
        customer_id: The customer's UUID

    Returns:
        Customer history summary
    """
    try:
        context = await customer_skill.get_customer_context(UUID(customer_id))
        logger.info(f"Retrieved history for customer {customer_id}")
        return context
    except Exception as e:
        logger.error(f"Failed to get customer history: {e}")
        return {"error": str(e), "total_tickets": 0}


@function_tool
async def analyze_sentiment(
    message: str,
) -> Dict[str, Any]:
    """
    Analyze the sentiment of a customer message.

    Use this tool to understand the customer's emotional state.
    This helps determine:
    - Whether the customer is frustrated and needs extra care
    - If escalation to human support is warranted
    - How to adjust your tone in the response

    Args:
        message: The customer's message text

    Returns:
        Sentiment analysis with score and explanation
    """
    try:
        sentiment, score, explanation = await sentiment_skill.analyze(message)

        result = {
            "sentiment": sentiment,
            "score": score,
            "explanation": explanation,
            "should_escalate": sentiment_skill.should_escalate(score),
        }

        logger.info(f"Sentiment analysis: {sentiment} ({score:.2f})")
        return result
    except Exception as e:
        logger.error(f"Sentiment analysis failed: {e}")
        return {
            "sentiment": "neutral",
            "score": 0.5,
            "explanation": "Analysis unavailable",
            "should_escalate": False,
        }


@function_tool
async def escalate_to_human(
    ticket_id: str,
    customer_id: str,
    reason: str,
    context_summary: str,
    urgency: str = "normal",
) -> Dict[str, Any]:
    """
    Escalate this conversation to human support.

    Use this tool when:
    - Customer explicitly requests human assistance
    - Billing, pricing, or refund issues arise
    - Legal or compliance concerns are raised
    - Customer is very frustrated (negative sentiment)
    - Issue is too complex for automated resolution
    - Customer has contacted 3+ times about same issue

    Args:
        ticket_id: The ticket UUID
        customer_id: The customer UUID
        reason: Escalation reason (human_requested, pricing_billing, refund_request,
                legal_compliance, negative_sentiment, account_security,
                complex_technical, repeated_contact)
        context_summary: Brief summary of the issue and conversation
        urgency: Urgency level (low, normal, high, critical)

    Returns:
        Escalation confirmation
    """
    from src.database import queries
    from src.schemas.escalation import EscalationCreate

    try:
        # Map reason string to enum
        try:
            escalation_reason = EscalationReason(reason)
        except ValueError:
            escalation_reason = EscalationReason.HUMAN_REQUESTED

        escalation_data = EscalationCreate(
            ticket_id=UUID(ticket_id),
            reason=escalation_reason,
            context_summary=context_summary,
            urgency=urgency,
        )

        escalation = await queries.create_escalation(
            ticket_id=UUID(ticket_id),
            reason=escalation_reason.value,
            context_summary=context_summary,
            urgency=urgency,
        )

        # Produce to escalation Kafka topic
        from src.kafka.producer import KafkaProducer
        from src.kafka.topics import ESCALATIONS

        producer = KafkaProducer()
        await producer.send_and_wait(
            ESCALATIONS,
            {
                "escalation_id": str(escalation["id"]),
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "reason": reason,
                "context_summary": context_summary,
                "urgency": urgency,
            },
        )

        logger.info(f"Escalated ticket {ticket_id} for reason: {reason}")

        return {
            "escalation_id": str(escalation["id"]),
            "status": "pending",
            "message": "Escalation created. A human agent will respond shortly.",
        }
    except Exception as e:
        logger.error(f"Escalation failed: {e}")
        return {"error": str(e)}


@function_tool
async def send_response(
    ticket_id: str,
    customer_email: str,
    response: str,
    channel: str,
    customer_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Send a formatted response to the customer.

    Use this tool after formulating your response to actually deliver it.
    The response will be formatted appropriately for the channel.

    Args:
        ticket_id: The ticket UUID
        customer_email: Customer's email address
        response: Your response text (will be formatted for channel)
        channel: Target channel (email, whatsapp, web_form)
        customer_name: Customer's name for personalization

    Returns:
        Delivery confirmation
    """
    try:
        # Format response for channel
        formatted = channel_skill.format_for_channel(
            response=response,
            channel=channel,
            customer_name=customer_name,
            ticket_id=ticket_id,
        )

        # Send via appropriate channel
        if channel in ("email", "web_form"):
            from src.channels.gmail_handler import GmailHandler
            gmail = GmailHandler()
            success = await gmail.send_email(
                to_email=customer_email,
                subject=f"Re: Your CloudFlow Support Request [#{ticket_id[:8]}]",
                body=formatted,
                ticket_id=UUID(ticket_id),
            )
        elif channel == "whatsapp":
            from src.channels.whatsapp_handler import WhatsAppHandler
            whatsapp = WhatsAppHandler()
            success = await whatsapp.send_response(
                recipient=customer_email,  # Actually phone for WhatsApp
                message=formatted,
                ticket_id=UUID(ticket_id),
            )
        else:
            success = False

        if success:
            # Mark first response time
            from src.services.ticket_service import mark_first_response
            await mark_first_response(UUID(ticket_id))

            # Store response message
            from src.database import queries
            ticket = await queries.get_ticket_by_id(UUID(ticket_id))
            if ticket and ticket.get("conversation_id"):
                await queries.create_message(
                    conversation_id=ticket["conversation_id"],
                    role="assistant",
                    content=response,
                    channel=channel,
                    direction="outbound",
                )

        logger.info(f"Sent response for ticket {ticket_id} via {channel}")

        return {
            "sent": success,
            "channel": channel,
            "formatted_length": len(formatted),
        }
    except Exception as e:
        logger.error(f"Failed to send response: {e}")
        return {"sent": False, "error": str(e)}


# Export all tools for agent registration
ALL_TOOLS = [
    search_knowledge_base,
    create_ticket,
    get_customer_history,
    analyze_sentiment,
    escalate_to_human,
    send_response,
]
