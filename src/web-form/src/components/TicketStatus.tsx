/**
 * Ticket Status component.
 * T046: Displays ticket status and conversation history.
 */

import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { getTicketStatus, formatDate, formatStatus, TicketDetail } from '../services/api'

export default function TicketStatus() {
  const { ticketId } = useParams<{ ticketId: string }>()
  const [ticket, setTicket] = useState<TicketDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!ticketId) {
      setError('No ticket ID provided')
      setLoading(false)
      return
    }

    const fetchTicket = async () => {
      try {
        const data = await getTicketStatus(ticketId)
        setTicket(data)
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load ticket')
      } finally {
        setLoading(false)
      }
    }

    fetchTicket()

    // Poll for updates every 30 seconds
    const interval = setInterval(fetchTicket, 30000)
    return () => clearInterval(interval)
  }, [ticketId])

  if (loading) {
    return (
      <div className="card loading">
        <div className="spinner" />
        <p>Loading ticket...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="card">
        <div className="header">
          <div className="logo">CF</div>
          <h1>Ticket Not Found</h1>
          <p style={{ color: '#dc2626' }}>{error}</p>
        </div>
        <div style={{ textAlign: 'center' }}>
          <Link to="/" className="btn btn-primary" style={{ display: 'inline-block' }}>
            Submit New Request
          </Link>
          <Link
            to="/status"
            className="btn btn-secondary"
            style={{ display: 'inline-block', marginLeft: '1rem' }}
          >
            Try Another ID
          </Link>
        </div>
      </div>
    )
  }

  if (!ticket) {
    return null
  }

  return (
    <div className="card ticket-status">
      <div className="ticket-header">
        <div>
          <h2>Ticket #{ticket.id.substring(0, 8)}</h2>
          {ticket.subject && <p style={{ color: '#6b7280' }}>{ticket.subject}</p>}
        </div>
        <span className={`status-badge ${ticket.status}`}>{formatStatus(ticket.status)}</span>
      </div>

      <div className="ticket-info">
        <p>
          <strong>Created:</strong> {formatDate(ticket.created_at)}
        </p>
        {ticket.first_response_at && (
          <p>
            <strong>First Response:</strong> {formatDate(ticket.first_response_at)}
          </p>
        )}
        {ticket.resolved_at && (
          <p>
            <strong>Resolved:</strong> {formatDate(ticket.resolved_at)}
          </p>
        )}
        {ticket.category && (
          <p>
            <strong>Category:</strong> {formatStatus(ticket.category)}
          </p>
        )}
        <p>
          <strong>Priority:</strong> {formatStatus(ticket.priority)}
        </p>
        <p>
          <strong>Channel:</strong> {formatStatus(ticket.source_channel)}
        </p>
        {ticket.tags.length > 0 && (
          <p>
            <strong>Tags:</strong> {ticket.tags.join(', ')}
          </p>
        )}
      </div>

      {ticket.resolution_notes && (
        <div style={{ marginBottom: '1.5rem' }}>
          <h3 style={{ fontSize: '1rem', marginBottom: '0.5rem' }}>Resolution</h3>
          <p style={{ background: '#f0fdf4', padding: '1rem', borderRadius: '8px' }}>
            {ticket.resolution_notes}
          </p>
        </div>
      )}

      {ticket.satisfaction_score && (
        <div style={{ marginBottom: '1.5rem' }}>
          <h3 style={{ fontSize: '1rem', marginBottom: '0.5rem' }}>Satisfaction Rating</h3>
          <p>
            {'⭐'.repeat(ticket.satisfaction_score)}
            {'☆'.repeat(5 - ticket.satisfaction_score)}
            <span style={{ marginLeft: '0.5rem', color: '#6b7280' }}>
              ({ticket.satisfaction_score}/5)
            </span>
          </p>
        </div>
      )}

      <div className="conversation">
        <h3>Conversation History</h3>
        {ticket.messages.length === 0 ? (
          <p style={{ color: '#6b7280', textAlign: 'center', padding: '2rem' }}>
            No messages yet. We're working on your request.
          </p>
        ) : (
          ticket.messages.map((msg, index) => (
            <div key={index} className={`message ${msg.role}`}>
              <div className="message-header">
                <span className="role">{msg.role === 'user' ? 'You' : 'Support'}</span>
                <span className="time">{formatDate(msg.created_at)}</span>
              </div>
              <div className="message-content">{msg.content}</div>
            </div>
          ))
        )}
      </div>

      <div style={{ marginTop: '1.5rem', textAlign: 'center' }}>
        <Link to="/" className="btn btn-secondary">
          Submit New Request
        </Link>
      </div>
    </div>
  )
}
