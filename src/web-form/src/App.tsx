/**
 * Main App component for CloudFlow Support Form.
 * T048: Routes between SupportForm and TicketStatus views.
 */

import { Routes, Route, Navigate } from 'react-router-dom'
import SupportForm from './components/SupportForm'
import TicketStatus from './components/TicketStatus'

function App() {
  return (
    <div className="container">
      <Routes>
        <Route path="/" element={<SupportForm />} />
        <Route path="/ticket/:ticketId" element={<TicketStatus />} />
        <Route path="/status" element={<TicketLookup />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  )
}

/**
 * Simple ticket lookup form for checking status by ID.
 */
function TicketLookup() {
  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const formData = new FormData(e.currentTarget)
    const ticketId = formData.get('ticketId') as string
    if (ticketId) {
      window.location.href = `/ticket/${ticketId}`
    }
  }

  return (
    <div className="card">
      <div className="header">
        <div className="logo">CF</div>
        <h1>Check Ticket Status</h1>
        <p>Enter your ticket ID to view status and conversation history</p>
      </div>
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="ticketId">Ticket ID</label>
          <input
            type="text"
            id="ticketId"
            name="ticketId"
            className="form-input"
            placeholder="e.g., abc12345"
            required
          />
        </div>
        <button type="submit" className="btn btn-primary">
          Check Status
        </button>
      </form>
    </div>
  )
}

export default App
