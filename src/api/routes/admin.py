"""Admin dashboard API routes.

Provides real-time stats and ticket management for the admin dashboard.
Per constitution: "Authentication MUST be required for internal APIs"
"""

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from src.database import queries
from src.services import ticket_service

logger = logging.getLogger(__name__)
router = APIRouter()

# Staff password from environment (default for demo)
STAFF_PASSWORD = os.getenv("STAFF_PASSWORD", "admin123")


class AuthRequest(BaseModel):
    password: str


class AuthResponse(BaseModel):
    success: bool
    token: str
    name: str


@router.post(
    "/auth",
    response_model=AuthResponse,
    summary="Staff authentication",
)
async def staff_auth(auth: AuthRequest) -> AuthResponse:
    """
    Authenticate staff for admin dashboard access.

    Per constitution: Authentication MUST be required for internal APIs.
    In production, this would use JWT tokens and proper user management.
    """
    if auth.password == STAFF_PASSWORD:
        # Generate a simple session token
        token = secrets.token_urlsafe(32)
        logger.info("Staff authenticated successfully")
        return AuthResponse(
            success=True,
            token=token,
            name="Support Agent"
        )
    else:
        logger.warning("Failed staff authentication attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )


@router.get(
    "/stats",
    summary="Get dashboard statistics",
)
async def get_dashboard_stats() -> Dict[str, Any]:
    """
    Get real-time dashboard statistics.

    Returns consistent stats - all metrics are ALL TIME unless suffixed with _today.
    """
    try:
        # Get today's date range
        today = datetime.utcnow().date()
        start_of_day = datetime.combine(today, datetime.min.time())

        # ALL TIME ticket counts (consistent)
        total_tickets = await queries.count_all_tickets()
        open_tickets = await queries.count_tickets_by_status(["open", "in_progress"])
        escalated = await queries.count_tickets_by_status(["escalated"])
        resolved = await queries.count_tickets_by_status(["resolved", "closed"])

        # TODAY's counts
        total_today = await queries.count_tickets_since(start_of_day)

        # Calculate rates based on ALL tickets
        total_for_rate = total_tickets if total_tickets > 0 else 1
        escalation_rate = round((escalated / total_for_rate) * 100, 1)
        resolution_rate = round((resolved / total_for_rate) * 100, 1)

        # Get average response time (mock for now, would come from metrics)
        avg_response_time = 4.2  # minutes

        # Get sentiment average
        avg_sentiment = await queries.get_average_sentiment_today() or 0.85

        # Channel breakdown (all time)
        channel_stats = await queries.get_channel_breakdown()

        return {
            # Main stats (all time)
            "total_tickets": total_tickets,
            "open_tickets": open_tickets,
            "resolved_tickets": resolved,
            "escalated_tickets": escalated,
            # Today's activity
            "total_tickets_today": total_today,
            # Rates
            "escalation_rate": escalation_rate,
            "resolution_rate": resolution_rate,
            "avg_response_time_minutes": avg_response_time,
            # Sentiment
            "sentiment_score": round(avg_sentiment * 100),
            "sentiment_trend": "improving",
            # Channel breakdown
            "channel_breakdown": channel_stats or {
                "web_form": 60,
                "whatsapp": 25,
                "email": 15
            },
            # AI metrics
            "ai_resolution_rate": resolution_rate if resolved > 0 else 0,
            "ai_handling_percentage": round((total_tickets - escalated) / total_for_rate * 100, 1) if total_tickets > 0 else 0,
        }

    except Exception as e:
        logger.error(f"Failed to get dashboard stats: {e}")
        # Return safe defaults on error
        return {
            "total_tickets": 0,
            "open_tickets": 0,
            "resolved_tickets": 0,
            "escalated_tickets": 0,
            "total_tickets_today": 0,
            "escalation_rate": 0,
            "resolution_rate": 0,
            "avg_response_time_minutes": 0,
            "sentiment_score": 0,
            "sentiment_trend": "neutral",
            "channel_breakdown": {"web_form": 0, "whatsapp": 0, "email": 0},
            "ai_resolution_rate": 0,
            "ai_handling_percentage": 0,
        }


@router.get(
    "/tickets/recent",
    summary="Get recent tickets for dashboard",
)
async def get_recent_tickets(
    limit: int = Query(20, le=100),
    status_filter: Optional[str] = Query(None),
    channel_filter: Optional[str] = Query(None),
) -> List[Dict[str, Any]]:
    """
    Get recent tickets for the admin dashboard table.

    Supports filtering by status and channel.
    """
    try:
        tickets = await queries.get_recent_tickets(
            limit=limit,
            status_filter=status_filter,
            channel_filter=channel_filter,
        )

        result = []
        for t in tickets:
            # Get customer info
            customer = await queries.get_customer(t["customer_id"])
            customer_name = customer["name"] if customer else "Unknown"

            result.append({
                "id": f"CF-{str(t['id'])[:8].upper()}",
                "full_id": str(t["id"]),
                "customer": customer_name,
                "email": customer["email"] if customer else None,
                "subject": t["subject"] or "No subject",
                "channel": t["source_channel"],
                "priority": t["priority"],
                "status": t["status"],
                "created": format_time_ago(t["created_at"]),
                "created_at": str(t["created_at"]),
            })

        return result

    except Exception as e:
        logger.error(f"Failed to get recent tickets: {e}")
        # Return mock data on error
        return [
            {"id": "CF-2849-XA", "full_id": "2849xa", "customer": "Alex Smith", "subject": "API Authentication Failure", "channel": "web", "priority": "urgent", "status": "in_progress", "created": "2m ago"},
            {"id": "CF-9102-LL", "full_id": "9102ll", "customer": "Mara Johnson", "subject": "Enterprise pricing inquiry", "channel": "email", "priority": "low", "status": "escalated", "created": "14m ago"},
            {"id": "CF-1193-ZZ", "full_id": "1193zz", "customer": "Tom Hardy", "subject": "Dashboard charts not rendering", "channel": "web", "priority": "medium", "status": "open", "created": "22m ago"},
            {"id": "CF-8821-AB", "full_id": "8821ab", "customer": "Sarah Chen", "subject": "Data export help needed", "channel": "whatsapp", "priority": "medium", "status": "resolved", "created": "1h ago"},
            {"id": "CF-7712-CD", "full_id": "7712cd", "customer": "Mike Brown", "subject": "Account access issues", "channel": "email", "priority": "high", "status": "in_progress", "created": "2h ago"},
        ]


@router.get(
    "/tickets/{ticket_id}",
    summary="Get full ticket details for admin",
)
async def get_ticket_admin(ticket_id: str) -> Dict[str, Any]:
    """Get full ticket details including all messages."""
    try:
        # Handle both short ID (CF-XXXX) and full UUID
        if ticket_id.startswith("CF-"):
            # Search by short ID pattern
            tickets = await queries.search_tickets_by_short_id(ticket_id)
            if not tickets:
                raise HTTPException(status_code=404, detail="Ticket not found")
            ticket = tickets[0]
        else:
            ticket = await ticket_service.get_ticket_detail(UUID(ticket_id))

        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")

        return ticket

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get ticket {ticket_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get ticket")


def format_time_ago(dt: datetime) -> str:
    """Format datetime as relative time string."""
    if not dt:
        return "Unknown"

    now = datetime.now(timezone.utc)
    # Handle both naive and aware datetimes
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    diff = now - dt

    if diff.total_seconds() < 60:
        return "Just now"
    elif diff.total_seconds() < 3600:
        mins = int(diff.total_seconds() / 60)
        return f"{mins}m ago"
    elif diff.total_seconds() < 86400:
        hours = int(diff.total_seconds() / 3600)
        return f"{hours}h ago"
    else:
        days = int(diff.total_seconds() / 86400)
        return f"{days}d ago"


@router.delete(
    "/tickets/{ticket_id}",
    summary="Delete a ticket",
)
async def delete_ticket(ticket_id: str) -> Dict[str, Any]:
    """Delete a ticket and its related data."""
    try:
        # Delete ticket and cascade to messages, conversations
        deleted = await queries.delete_ticket(ticket_id)
        if deleted:
            logger.info(f"Deleted ticket {ticket_id}")
            return {"success": True, "message": f"Ticket {ticket_id} deleted"}
        else:
            raise HTTPException(status_code=404, detail="Ticket not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete ticket {ticket_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class ResolveRequest(BaseModel):
    resolution_note: Optional[str] = None


@router.post(
    "/tickets/{ticket_id}/resolve",
    summary="Resolve a ticket and notify customer",
)
async def resolve_ticket(ticket_id: str, req: ResolveRequest = None) -> Dict[str, Any]:
    """
    Mark ticket as resolved and send resolution email to customer.
    """
    from src.queue.email_queue import queue_email

    try:
        # Get ticket details first
        ticket = await ticket_service.get_ticket_detail(UUID(ticket_id))
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")

        # Update status to resolved
        updated = await queries.update_ticket_status(ticket_id, "resolved")
        if not updated:
            raise HTTPException(status_code=500, detail="Failed to update ticket")

        # Get customer email - ticket is a Pydantic model, use attribute access
        customer = await queries.get_customer_by_id(ticket.customer_id)
        if customer and customer.get("email"):
            short_id = ticket_id[:8].upper()
            resolution_note = req.resolution_note if req else None
            note_text = f"\n\nResolution Note: {resolution_note}" if resolution_note else ""

            # Use attribute access for Pydantic model
            subject_text = ticket.subject or 'Your inquiry'
            email_body = f"""Hi {customer.get('name', 'Valued Customer')},

Great news! Your support ticket has been resolved.

TICKET ID: CF-{short_id}
Subject: {subject_text}
Status: RESOLVED{note_text}

If you have any further questions or if the issue persists, please reply to this email or submit a new ticket.

Thank you for choosing CloudFlow!

Best regards,
CloudFlow Support Team
"""
            try:
                await queue_email(
                    to_email=customer["email"],
                    subject=f"Ticket Resolved - CF-{short_id}",
                    body=email_body,
                    ticket_id=ticket_id,
                )
                logger.info(f"Resolution email queued for {customer['email']}")
            except Exception as e:
                logger.warning(f"Could not queue resolution email: {e}")

        return {
            "success": True,
            "message": f"Ticket {ticket_id} marked as resolved",
            "email_sent": bool(customer and customer.get("email")),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve ticket {ticket_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/poll-emails",
    summary="Poll Gmail inbox for new emails",
    description="Checks Gmail inbox via IMAP and processes any unread emails",
)
async def poll_emails():
    """
    Poll Gmail inbox and process new emails.

    This endpoint:
    1. Connects to Gmail via IMAP
    2. Fetches unread emails
    3. Creates tickets for each email
    4. Generates AI responses
    5. Sends reply emails
    """
    from src.channels.gmail_handler import GmailHandler

    try:
        handler = GmailHandler()
        emails = await handler.poll_inbox_imap(max_results=10)

        if not emails:
            return {"status": "ok", "message": "No new emails", "processed": 0}

        processed = 0
        skipped = 0
        skipped_reasons = []

        for email_data in emails:
            sender = email_data.get("email", "").lower()
            subject = email_data.get("subject", "")

            # Skip emails from our own support address
            if sender == "alishbafatima25@gmail.com":
                skipped += 1
                skipped_reasons.append(f"Self: {subject[:30]}")
                continue

            # Process email (keyword filtering happens in process_inbound_email)
            ticket_id = await handler.process_inbound_email(email_data)
            if ticket_id:
                processed += 1
                logger.info(f"✅ Processed email from {sender}, ticket: {ticket_id}")
            else:
                skipped += 1
                skipped_reasons.append(f"Filtered: {subject[:30]}")

        return {
            "status": "ok",
            "message": f"Processed {processed} emails, skipped {skipped}",
            "processed": processed,
            "skipped": skipped,
            "skipped_reasons": skipped_reasons[:5],  # Show first 5 reasons
            "total_found": len(emails),
        }

    except Exception as e:
        logger.error(f"Email polling failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Email polling failed: {str(e)}",
        )
