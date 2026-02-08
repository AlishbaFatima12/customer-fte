/**
 * Support Form component.
 * T045: Form with name, email, subject, category, priority, message fields.
 * Includes validation, loading/success/error states, and character counter.
 */

import { useState, FormEvent, ChangeEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { submitForm, SupportFormData, TicketCreatedResponse } from '../services/api'

const MAX_MESSAGE_LENGTH = 5000
const CATEGORIES = [
  { value: '', label: 'Select a category' },
  { value: 'general', label: 'General Inquiry' },
  { value: 'technical', label: 'Technical Support' },
  { value: 'billing', label: 'Billing & Payments' },
  { value: 'feedback', label: 'Feedback' },
  { value: 'bug_report', label: 'Bug Report' },
]
const PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
]

interface FormErrors {
  email?: string
  message?: string
  general?: string
}

export default function SupportForm() {
  const navigate = useNavigate()
  const [formData, setFormData] = useState<SupportFormData>({
    email: '',
    message: '',
    name: '',
    subject: '',
    category: '',
    priority: 'medium',
  })
  const [errors, setErrors] = useState<FormErrors>({})
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitResult, setSubmitResult] = useState<TicketCreatedResponse | null>(null)

  const handleChange = (
    e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>
  ) => {
    const { name, value } = e.target
    setFormData(prev => ({ ...prev, [name]: value }))
    // Clear error when user types
    if (errors[name as keyof FormErrors]) {
      setErrors(prev => ({ ...prev, [name]: undefined }))
    }
  }

  const validateForm = (): boolean => {
    const newErrors: FormErrors = {}

    // Email validation
    if (!formData.email) {
      newErrors.email = 'Email is required'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = 'Please enter a valid email address'
    }

    // Message validation
    if (!formData.message) {
      newErrors.message = 'Message is required'
    } else if (formData.message.length < 10) {
      newErrors.message = 'Message must be at least 10 characters'
    } else if (formData.message.length > MAX_MESSAGE_LENGTH) {
      newErrors.message = `Message must not exceed ${MAX_MESSAGE_LENGTH} characters`
    }

    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()

    if (!validateForm()) return

    setIsSubmitting(true)
    setErrors({})

    try {
      const result = await submitForm(formData)
      setSubmitResult(result)
    } catch (error) {
      setErrors({
        general: error instanceof Error ? error.message : 'Submission failed. Please try again.',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  const messageLength = formData.message.length
  const charCountClass =
    messageLength > MAX_MESSAGE_LENGTH
      ? 'error'
      : messageLength > MAX_MESSAGE_LENGTH * 0.9
      ? 'warning'
      : ''

  // Success state
  if (submitResult) {
    return (
      <div className="card success-card">
        <div className="success-icon">✓</div>
        <h2>Request Submitted!</h2>
        <p className="message">{submitResult.message}</p>
        <div className="ticket-id">
          Ticket ID: {submitResult.ticket_id.substring(0, 8)}
        </div>
        <p className="message">
          We'll send a response to <strong>{formData.email}</strong> shortly.
        </p>
        <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center' }}>
          <button
            className="btn btn-primary"
            onClick={() => navigate(`/ticket/${submitResult.ticket_id}`)}
          >
            View Ticket Status
          </button>
          <button
            className="btn btn-secondary"
            onClick={() => {
              setSubmitResult(null)
              setFormData({
                email: '',
                message: '',
                name: '',
                subject: '',
                category: '',
                priority: 'medium',
              })
            }}
          >
            Submit Another
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="card">
      <div className="header">
        <div className="logo">CF</div>
        <h1>CloudFlow Support</h1>
        <p>How can we help you today?</p>
      </div>

      {errors.general && (
        <div className="error-message" style={{ marginBottom: '1rem', textAlign: 'center' }}>
          {errors.general}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-row">
          <div className="form-group">
            <label htmlFor="name">Name</label>
            <input
              type="text"
              id="name"
              name="name"
              className="form-input"
              value={formData.name}
              onChange={handleChange}
              placeholder="Your name"
              disabled={isSubmitting}
            />
          </div>
          <div className="form-group">
            <label htmlFor="email">
              Email <span className="required">*</span>
            </label>
            <input
              type="email"
              id="email"
              name="email"
              className={`form-input ${errors.email ? 'error' : ''}`}
              value={formData.email}
              onChange={handleChange}
              placeholder="you@example.com"
              required
              disabled={isSubmitting}
            />
            {errors.email && <div className="error-message">{errors.email}</div>}
          </div>
        </div>

        <div className="form-group">
          <label htmlFor="subject">Subject</label>
          <input
            type="text"
            id="subject"
            name="subject"
            className="form-input"
            value={formData.subject}
            onChange={handleChange}
            placeholder="Brief description of your issue"
            disabled={isSubmitting}
          />
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="category">Category</label>
            <select
              id="category"
              name="category"
              className="form-select"
              value={formData.category}
              onChange={handleChange}
              disabled={isSubmitting}
            >
              {CATEGORIES.map(cat => (
                <option key={cat.value} value={cat.value}>
                  {cat.label}
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="priority">Priority</label>
            <select
              id="priority"
              name="priority"
              className="form-select"
              value={formData.priority}
              onChange={handleChange}
              disabled={isSubmitting}
            >
              {PRIORITIES.map(pri => (
                <option key={pri.value} value={pri.value}>
                  {pri.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="form-group">
          <label htmlFor="message">
            Message <span className="required">*</span>
          </label>
          <textarea
            id="message"
            name="message"
            className={`form-textarea ${errors.message ? 'error' : ''}`}
            value={formData.message}
            onChange={handleChange}
            placeholder="Please describe your issue or question in detail..."
            required
            disabled={isSubmitting}
          />
          <div className={`char-count ${charCountClass}`}>
            {messageLength.toLocaleString()} / {MAX_MESSAGE_LENGTH.toLocaleString()} characters
          </div>
          {errors.message && <div className="error-message">{errors.message}</div>}
        </div>

        <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
          {isSubmitting ? 'Submitting...' : 'Submit Request'}
        </button>
      </form>

      <p style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: '#6b7280' }}>
        Already submitted a request?{' '}
        <a href="/status" style={{ color: '#2563eb' }}>
          Check ticket status
        </a>
      </p>
    </div>
  )
}
