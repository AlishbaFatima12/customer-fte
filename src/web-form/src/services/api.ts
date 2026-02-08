/**
 * API service for CloudFlow Support Form.
 * T047: API client for form submission and ticket status.
 */

const API_BASE = '/api'

export interface SupportFormData {
  email: string
  message: string
  name?: string
  subject?: string
  category?: string
  priority?: string
}

export interface TicketCreatedResponse {
  success: boolean
  ticket_id: string
  status: string
  message: string
}

export interface MessageSummary {
  role: 'user' | 'assistant'
  content: string
  channel: string
  created_at: string
}

export interface TicketDetail {
  id: string
  conversation_id: string | null
  customer_id: string
  source_channel: string
  subject: string | null
  category: string | null
  priority: string
  status: string
  created_at: string
  updated_at: string
  first_response_at: string | null
  resolved_at: string | null
  resolution_notes: string | null
  satisfaction_score: number | null
  tags: string[]
  messages: MessageSummary[]
}

export interface ApiError {
  detail: string | { errors: string[] }
}

/**
 * Submit a support form request.
 */
export async function submitForm(data: SupportFormData): Promise<TicketCreatedResponse> {
  const response = await fetch(`${API_BASE}/support/submit`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })

  if (!response.ok) {
    const error: ApiError = await response.json()
    if (typeof error.detail === 'object' && 'errors' in error.detail) {
      throw new Error(error.detail.errors.join(', '))
    }
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Submission failed')
  }

  return response.json()
}

/**
 * Get ticket status and conversation history.
 */
export async function getTicketStatus(ticketId: string): Promise<TicketDetail> {
  const response = await fetch(`${API_BASE}/support/ticket/${ticketId}`)

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error('Ticket not found')
    }
    const error: ApiError = await response.json()
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Failed to fetch ticket')
  }

  return response.json()
}

/**
 * Format a date for display.
 */
export function formatDate(dateString: string): string {
  const date = new Date(dateString)
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/**
 * Format status for display.
 */
export function formatStatus(status: string): string {
  return status.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
