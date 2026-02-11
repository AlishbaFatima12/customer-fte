"""Customer Success Agent using OpenAI Agents SDK.

T041: Main agent implementation with system prompt and tools.
"""

import logging
import os
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.config import settings

# Set OpenAI API key before importing agents SDK
if settings.openai_api_key:
    os.environ["OPENAI_API_KEY"] = settings.openai_api_key

from agents import Agent, Runner

from src.agent.prompts import SYSTEM_PROMPT, get_channel_instruction
from src.agent.tools import ALL_TOOLS

logger = logging.getLogger(__name__)


class CustomerSuccessAgent:
    """
    AI Customer Success Agent for CloudFlow.

    Handles customer inquiries across multiple channels using:
    - OpenAI Agents SDK with gpt-4o-mini
    - 6 specialized tools for knowledge, tickets, sentiment, escalation
    - Channel-aware response formatting
    - Continuous learning from successful resolutions
    """

    def __init__(self, model: str = "gpt-4o-mini"):
        """
        Initialize the Customer Success Agent.

        Args:
            model: OpenAI model to use (default: gpt-4o-mini for cost efficiency)
        """
        self.model = model
        self.agent = Agent(
            name="CloudFlow Customer Success Agent",
            instructions=SYSTEM_PROMPT,
            model=self.model,
            tools=ALL_TOOLS,
        )
        self.runner = Runner()
        logger.info(f"Initialized Customer Success Agent with model {model}")

    async def run(
        self,
        message: str,
        customer_id: str,
        ticket_id: str,
        channel: str,
        customer_name: Optional[str] = None,
        customer_email: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        skip_send_response: bool = False,
    ) -> str:
        """
        Process a customer message and generate a response.

        Implements the 12-step ticket-first workflow:
        1. Customer identification (done before calling agent)
        2. Ticket creation (done before calling agent)
        3. Knowledge base search
        4. Sentiment analysis
        5. Escalation check
        6. Response generation
        7. Channel formatting
        8. Response delivery
        9. Conversation logging
        10. Ticket update
        11. Metrics tracking
        12. Learning capture

        Args:
            message: Customer's message
            customer_id: Customer UUID
            ticket_id: Ticket UUID
            channel: Source channel (email, whatsapp, web_form)
            customer_name: Optional customer name
            customer_email: Optional customer email
            context: Optional additional context

        Returns:
            Agent's response text
        """
        # Build context message for the agent
        context_str = self._build_context(
            customer_id=customer_id,
            ticket_id=ticket_id,
            channel=channel,
            customer_name=customer_name,
            customer_email=customer_email,
            context=context,
        )

        # Add channel formatting instructions
        channel_instructions = get_channel_instruction(channel)

        # Construct the full prompt - conditionally include send_response instruction
        if skip_send_response:
            action_instructions = """Please help this customer. Remember to:
1. Search the knowledge base for relevant information
2. Analyze sentiment to understand their emotional state
3. Check if escalation is needed
4. Provide a helpful, accurate response directly - DO NOT use the send_response tool

IMPORTANT: Just output your helpful response text directly. The calling system will handle delivery."""
        else:
            action_instructions = """Please help this customer. Remember to:
1. Search the knowledge base for relevant information
2. Analyze sentiment to understand their emotional state
3. Check if escalation is needed
4. Provide a helpful, accurate response
5. Send the response via the appropriate channel"""

        full_message = f"""
{context_str}

Customer Message:
{message}

{channel_instructions}

{action_instructions}
"""

        try:
            # Run the agent
            result = await self.runner.run(
                self.agent,
                full_message,
            )

            response = result.final_output if hasattr(result, 'final_output') else str(result)
            logger.info(f"Agent generated response for ticket {ticket_id}")

            return response

        except Exception as e:
            logger.error(f"Agent run failed: {e}")
            # Return a safe fallback response
            return self._get_fallback_response(channel)

    def _build_context(
        self,
        customer_id: str,
        ticket_id: str,
        channel: str,
        customer_name: Optional[str] = None,
        customer_email: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Build context string for the agent."""
        parts = [
            f"Customer ID: {customer_id}",
            f"Ticket ID: {ticket_id}",
            f"Channel: {channel}",
        ]

        if customer_name:
            parts.append(f"Customer Name: {customer_name}")
        if customer_email:
            parts.append(f"Customer Email: {customer_email}")

        if context:
            if context.get("previous_tickets"):
                parts.append(f"Previous Tickets: {context['previous_tickets']}")
            if context.get("sentiment_history"):
                parts.append(f"Recent Sentiment: {context['sentiment_history']}")

        return "Context:\n" + "\n".join(parts)

    def _get_fallback_response(self, channel: str) -> str:
        """Get a safe fallback response when agent fails."""
        fallback = (
            "I apologize, but I'm experiencing a temporary issue. "
            "Your request has been logged and a team member will follow up shortly. "
            "If this is urgent, please email support@cloudflow.io directly."
        )

        if channel == "whatsapp":
            return (
                "Sorry, I'm having a temporary issue. "
                "Please try again or email support@cloudflow.io"
            )

        return fallback


class AgentRunner:
    """
    Convenience class for running the agent with common patterns.
    """

    def __init__(self):
        self.agent = CustomerSuccessAgent()

    async def process_web_form(
        self,
        message: str,
        email: str,
        name: Optional[str] = None,
        ticket_id: Optional[str] = None,
        customer_id: Optional[str] = None,
    ) -> str:
        """Process a web form submission."""
        from src.services.customer_service import find_or_create_by_email
        from src.channels.webform_handler import create_ticket_from_form

        # Get or create customer
        if not customer_id:
            customer = await find_or_create_by_email(email, name)
            customer_id = str(customer.id)

        # Create ticket if not provided
        if not ticket_id:
            ticket = await create_ticket_from_form({
                "email": email,
                "name": name,
                "message": message,
            })
            ticket_id = str(ticket.id)

        return await self.agent.run(
            message=message,
            customer_id=customer_id,
            ticket_id=ticket_id,
            channel="web_form",
            customer_name=name,
            customer_email=email,
        )

    async def process_whatsapp(
        self,
        message: str,
        phone: str,
        ticket_id: str,
        customer_id: str,
    ) -> str:
        """Process a WhatsApp message."""
        return await self.agent.run(
            message=message,
            customer_id=customer_id,
            ticket_id=ticket_id,
            channel="whatsapp",
        )

    async def process_email(
        self,
        message: str,
        email: str,
        ticket_id: str,
        customer_id: str,
        customer_name: Optional[str] = None,
    ) -> str:
        """Process an email message."""
        return await self.agent.run(
            message=message,
            customer_id=customer_id,
            ticket_id=ticket_id,
            channel="email",
            customer_name=customer_name,
            customer_email=email,
        )
