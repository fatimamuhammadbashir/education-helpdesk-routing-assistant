import { Link } from 'react-router-dom'
import { ArrowLeft, Compass } from 'lucide-react'

export default function NotFound() {
  return (
    <section className="empty-state not-found">
      <span className="empty-icon" aria-hidden="true">
        <Compass size={24} />
      </span>
      <span className="eyebrow">404</span>
      <h3>That page is not on the desk.</h3>
      <p>
        The link may be out of date. Return to the routing workspace or inspect
        the review queue.
      </p>
      <div className="not-found-actions">
        <Link to="/" className="button button-primary">
          <ArrowLeft size={15} /> Back to the workspace
        </Link>
        <Link to="/queue" className="button button-secondary">
          Review queue
        </Link>
      </div>
    </section>
  )
}
