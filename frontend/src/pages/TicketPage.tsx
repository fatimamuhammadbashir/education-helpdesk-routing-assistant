import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  ClipboardList,
  GitBranch,
  History,
  Route,
  Scale,
  ShieldAlert,
  Sparkles,
  UserRound,
} from 'lucide-react'
import { api, ApiError } from '../api'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { ErrorState, LoadingState } from '../components/States'
import { useToast } from '../components/ToastProvider'
import { useCategories, useTicket } from '../hooks/useApiResources'
import type { TicketRecord } from '../types'
import {
  confidencePercent,
  decisionLabel,
  decisionTone,
  formatTimestamp,
  humanise,
  pluralise,
  priorityTone,
  reviewLabel,
  reviewTone,
  routeStatusLabel,
} from '../utils'

export default function TicketPage() {
  const { ticketId = '' } = useParams()
  const ticket = useTicket(ticketId)
  const categories = useCategories()
  const { pushToast } = useToast()
  const [record, setRecord] = useState<TicketRecord | null>(null)
  const [reviewCategory, setReviewCategory] = useState('')
  const [reviewNote, setReviewNote] = useState('')
  const [overrideCategory, setOverrideCategory] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [reviewer, setReviewer] = useState(() => {
    try {
      return localStorage.getItem('triage-desk-reviewer') || ''
    } catch {
      return ''
    }
  })
  const [reviewing, setReviewing] = useState(false)
  const [overriding, setOverriding] = useState(false)
  const [reviewError, setReviewError] = useState<string | null>(null)
  const [overrideError, setOverrideError] = useState<string | null>(null)

  useEffect(() => {
    if (ticket.data) setRecord(ticket.data)
  }, [ticket.data])

  useEffect(() => {
    try {
      if (reviewer) localStorage.setItem('triage-desk-reviewer', reviewer)
    } catch {
      // Reviewing still works when storage is unavailable.
    }
  }, [reviewer])

  useEffect(() => {
    if (!record) return
    setReviewCategory(
      record.route.suggested_category_id ?? record.route.category_id ?? '',
    )
    setOverrideCategory(
      record.route.category_id ?? record.route.suggested_category_id ?? '',
    )
  }, [record])

  const categoriesById = useMemo(() => {
    const map = new Map<
      string,
      { name: string; department: string; prompt: string }
    >()
    for (const item of categories.data?.categories ?? []) {
      map.set(item.id, {
        name: item.name,
        department: item.department,
        prompt: item.prompt,
      })
    }
    return map
  }, [categories.data])

  if (ticket.loading && !record) {
    return (
      <>
        <Link to="/queue" className="back-link">
          <ArrowLeft size={15} /> Review queue
        </Link>
        <LoadingState label="Opening the ticket" rows={5} />
      </>
    )
  }

  if (ticket.error || !record) {
    return (
      <>
        <Link to="/queue" className="back-link">
          <ArrowLeft size={15} /> Review queue
        </Link>
        <ErrorState
          title="That ticket could not be opened"
          message={ticket.error ?? 'The ticket was not found.'}
          onRetry={ticket.reload}
        />
      </>
    )
  }

  async function submitReview() {
    if (!record) return
    if (!reviewer.trim()) {
      setReviewError('Add the name of the person resolving this review.')
      return
    }
    if (!reviewCategory) {
      setReviewError('Choose the category that should receive this ticket.')
      return
    }
    setReviewing(true)
    setReviewError(null)
    try {
      const updated = await api.review(record.ticket.ticket_id, {
        category_id: reviewCategory,
        reviewer: reviewer.trim(),
        note: reviewNote.trim(),
      })
      setRecord(updated)
      setReviewNote('')
      pushToast(
        'success',
        'Review resolved',
        `${updated.ticket.ticket_id} routed to ${updated.route.department}.`,
      )
    } catch (cause) {
      setReviewError(
        cause instanceof ApiError
          ? cause.message
          : 'The review could not be saved.',
      )
    } finally {
      setReviewing(false)
    }
  }

  async function submitOverride() {
    if (!record) return
    if (!reviewer.trim()) {
      setOverrideError('Add the name of the person making the override.')
      return
    }
    if (!overrideCategory) {
      setOverrideError('Choose the category you are overriding to.')
      return
    }
    if (!overrideReason.trim()) {
      setOverrideError('A written reason is required for every override.')
      return
    }
    setOverriding(true)
    setOverrideError(null)
    try {
      const updated = await api.override(record.ticket.ticket_id, {
        category_id: overrideCategory,
        reviewer: reviewer.trim(),
        reason: overrideReason.trim(),
      })
      setRecord(updated)
      setOverrideReason('')
      pushToast(
        'success',
        'Route overridden',
        `${updated.ticket.ticket_id} moved to ${updated.route.department}.`,
      )
    } catch (cause) {
      setOverrideError(
        cause instanceof ApiError
          ? cause.message
          : 'The override could not be saved.',
      )
    } finally {
      setOverriding(false)
    }
  }

  const classification = record.classification
  const topScores = classification.scores.slice(0, 5)
  const otherScores = classification.scores.slice(5)
  const reviewPending = record.review.status === 'pending'

  return (
    <div className="page-stack">
      <Link to="/queue" className="back-link">
        <ArrowLeft size={15} /> Review queue
      </Link>

      <PageHeader
        eyebrow={`Ticket ${record.ticket.ticket_id}`}
        title={record.ticket.subject}
        description={
          <>
            {record.ticket.requester_name || 'Requester not recorded'}
            {record.ticket.requester_role
              ? ` · ${humanise(record.ticket.requester_role)}`
              : ''}
            {record.ticket.school ? ` · ${record.ticket.school}` : ''} ·{' '}
            {record.ticket.channel.replaceAll('_', ' ')} · submitted{' '}
            {formatTimestamp(record.ticket.submitted_at)}
          </>
        }
        action={
          <div className="ticket-pill-row">
            <Pill tone={decisionTone(classification.decision)}>
              {decisionLabel(classification.decision)}
            </Pill>
            <Pill tone={priorityTone(record.route.priority)}>
              {humanise(record.route.priority)}
            </Pill>
            <Pill tone={reviewTone(record.review.status)}>
              {reviewLabel(record.review.status)}
            </Pill>
          </div>
        }
      />

      <section className="stats-strip" aria-label="Classification summary">
        <div className="stat">
          <span>Confidence</span>
          <strong>{confidencePercent(classification.confidence)}</strong>
          <em>{classification.confidence_label} confidence</em>
        </div>
        <div className="stat">
          <span>Category margin</span>
          <strong>{confidencePercent(classification.margin)}</strong>
          <em>Separation from the next category</em>
        </div>
        <div className="stat">
          <span>Route status</span>
          <strong>{routeStatusLabel(record.route.status)}</strong>
          <em>{record.route.source}</em>
        </div>
        <div className="stat">
          <span>Follow-up questions</span>
          <strong>{record.follow_up_questions.length}</strong>
          <em>Prompts for the reviewing person</em>
        </div>
      </section>

      <div className="ticket-layout">
        <div className="ticket-main">
          <section className="rail-card route-summary-card" aria-labelledby="route-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Routing decision</span>
                <h2 id="route-title">{record.route.department}</h2>
              </div>
              <GitBranch size={20} className="rail-icon" aria-hidden="true" />
            </div>
            <p className="route-reason">{record.route.route_reason}</p>
            <div className="route-facts">
              <div>
                <span>Category</span>
                <strong>{record.route.category_name ?? 'Unassigned'}</strong>
              </div>
              <div>
                <span>Suggested category</span>
                <strong>
                  {record.route.suggested_category_id
                    ? categoriesById.get(record.route.suggested_category_id)
                        ?.name ?? record.route.suggested_category_id
                    : 'None'}
                </strong>
              </div>
              <div>
                <span>Decision source</span>
                <strong>{humanise(record.route.source)}</strong>
              </div>
              <div>
                <span>Review</span>
                <strong>{reviewLabel(record.review.status)}</strong>
              </div>
            </div>
            <ConfidenceBar
              value={classification.confidence}
              label={classification.confidence_label}
              threshold={classification.thresholds.auto_route}
            />
            <p className="route-explanation">{classification.explanation}</p>
            {record.override ? (
              <div className="override-record">
                <ShieldAlert size={16} aria-hidden="true" />
                <div>
                  <strong>This route was overridden by a person.</strong>
                  <p>
                    {record.override.reviewer} moved it from{' '}
                    {record.override.previous_department ?? 'unassigned'} to{' '}
                    {record.override.new_department}. Reason:{' '}
                    {record.override.reason}
                  </p>
                </div>
              </div>
            ) : null}
          </section>

          <section className="rail-card" aria-labelledby="scores-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Evidence</span>
                <h2 id="scores-title">How the classifier scored it</h2>
              </div>
              <Scale size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <p className="muted-note">
              Phrase matches weigh more than keywords; negative phrases reduce a
              category score. The score is deterministic and inspectable.
            </p>
            <ol className="score-list">
              {topScores.map((score) => (
                <li key={score.category_id}>
                  <div className="score-head">
                    <div>
                      <strong>{score.category_name}</strong>
                      <span>{score.department}</span>
                    </div>
                    <div className="score-value">
                      <strong>{score.score}</strong>
                      <span>{confidencePercent(score.share)} share</span>
                    </div>
                  </div>
                  <div className="score-track" aria-hidden="true">
                    <span style={{ width: `${Math.round(score.share * 100)}%` }} />
                  </div>
                  {score.matched_signals.length > 0 ? (
                    <div className="signal-list">
                      {score.matched_signals.map((signal) => (
                        <Pill
                          key={`${score.category_id}-${signal.kind}-${signal.text}`}
                          tone={
                            signal.kind === 'negative'
                              ? 'danger'
                              : signal.kind === 'phrase'
                                ? 'success'
                                : 'info'
                          }
                        >
                          {signal.kind}: {signal.text} ({signal.weight > 0 ? '+' : ''}
                          {signal.weight})
                        </Pill>
                      ))}
                    </div>
                  ) : (
                    <p className="score-empty">No category signals matched.</p>
                  )}
                </li>
              ))}
            </ol>
            {otherScores.length > 0 ? (
              <details className="score-details">
                <summary>
                  Show the other {pluralise(otherScores.length, 'category', 'categories')}
                </summary>
                <ul className="score-compact">
                  {otherScores.map((score) => (
                    <li key={score.category_id}>
                      <span>{score.category_name}</span>
                      <strong>{score.score}</strong>
                    </li>
                  ))}
                </ul>
              </details>
            ) : null}
            {classification.alternative_categories.length > 0 ? (
              <div className="alternative-box">
                <h3>Plausible alternatives</h3>
                <div className="signal-list">
                  {classification.alternative_categories.map((item) => (
                    <Pill key={item.category_id} tone="warning">
                      {item.category_name} · {confidencePercent(item.share)}
                    </Pill>
                  ))}
                </div>
              </div>
            ) : null}
          </section>

          {record.follow_up_questions.length > 0 ? (
            <section className="rail-card" aria-labelledby="followups-title">
              <div className="rail-card-head">
                <div>
                  <span className="eyebrow">Before deciding</span>
                  <h2 id="followups-title">Questions worth asking</h2>
                </div>
                <ClipboardList size={19} className="rail-icon" aria-hidden="true" />
              </div>
              <ol className="followup-list">
                {record.follow_up_questions.map((question) => (
                  <li key={question}>{question}</li>
                ))}
              </ol>
            </section>
          ) : null}

          <section className="rail-card" aria-labelledby="request-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Original request</span>
                <h2 id="request-title">What the requester wrote</h2>
              </div>
              <UserRound size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <dl className="request-meta">
              <div>
                <dt>Requester</dt>
                <dd>{record.ticket.requester_name || 'Not recorded'}</dd>
              </div>
              <div>
                <dt>Role</dt>
                <dd>{humanise(record.ticket.requester_role)}</dd>
              </div>
              <div>
                <dt>School</dt>
                <dd>{record.ticket.school || 'Not recorded'}</dd>
              </div>
              <div>
                <dt>Urgency</dt>
                <dd>{humanise(record.ticket.urgency)}</dd>
              </div>
            </dl>
            <div className="request-body">
              {record.ticket.body.split(/\n{2,}/).map((paragraph, index) => (
                <p key={index}>{paragraph}</p>
              ))}
            </div>
          </section>

          <section className="rail-card" aria-labelledby="history-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Audit trail</span>
                <h2 id="history-title">Decision history</h2>
              </div>
              <History size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <ol className="timeline">
              {record.history.map((entry, index) => (
                <li key={`${entry.timestamp_utc}-${index}`}>
                  <span className="timeline-dot" aria-hidden="true" />
                  <div>
                    <strong>{humanise(entry.action)}</strong>
                    <span>
                      {formatTimestamp(entry.timestamp_utc)} · {entry.actor}
                    </span>
                    {entry.department ? (
                      <em>
                        {entry.department}
                        {entry.confidence != null
                          ? ` · ${confidencePercent(entry.confidence)} confidence`
                          : ''}
                      </em>
                    ) : null}
                    {entry.note ? <p>{entry.note}</p> : null}
                    {entry.reason ? <p>{entry.reason}</p> : null}
                  </div>
                </li>
              ))}
            </ol>
            <p className="rail-footnote">
              <Sparkles size={13} aria-hidden="true" /> The audit log records
              outcomes and identifiers, not the request text.
            </p>
          </section>
        </div>

        <aside className="ticket-rail" aria-label="Ticket decisions">
          <section className="rail-card decision-card" aria-labelledby="review-title">
            <span className="eyebrow">Human gate</span>
            <h2 id="review-title">
              {reviewPending ? 'Resolve the review' : 'Review state'}
            </h2>
            {reviewPending ? (
              <>
                <p className="muted-note">
                  Choose the final category. This records the reviewer and
                  resolves the queue item.
                </p>
                <div className="field">
                  <label htmlFor="review-category">Final category</label>
                  <select
                    id="review-category"
                    value={reviewCategory}
                    onChange={(event) => setReviewCategory(event.target.value)}
                  >
                    <option value="">Choose a category</option>
                    {(categories.data?.categories ?? []).map((category) => (
                      <option key={category.id} value={category.id}>
                        {category.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="reviewer">Reviewer</label>
                  <input
                    id="reviewer"
                    value={reviewer}
                    onChange={(event) => setReviewer(event.target.value)}
                    placeholder="Your name"
                    maxLength={120}
                  />
                </div>
                <div className="field">
                  <label htmlFor="review-note">Note (optional)</label>
                  <textarea
                    id="review-note"
                    value={reviewNote}
                    onChange={(event) => setReviewNote(event.target.value)}
                    rows={3}
                    placeholder="Why this category is correct"
                  />
                </div>
                {reviewError ? (
                  <p className="form-error" role="alert">
                    <AlertTriangle size={15} aria-hidden="true" />
                    {reviewError}
                  </p>
                ) : null}
                <button
                  type="button"
                  className="button button-primary"
                  onClick={() => void submitReview()}
                  disabled={reviewing || categories.loading}
                >
                  <CheckCircle2 size={15} />
                  {reviewing ? 'Resolving' : 'Resolve review'}
                </button>
              </>
            ) : (
              <div className="review-complete">
                <CheckCircle2 size={20} aria-hidden="true" />
                <p>
                  {record.review.status === 'resolved'
                    ? `Resolved by ${record.review.reviewer ?? 'a reviewer'}${
                        record.review.resolved_at
                          ? ` on ${formatTimestamp(record.review.resolved_at)}`
                          : ''
                      }.`
                    : 'This ticket cleared the auto-route threshold, so no human review was required.'}
                </p>
              </div>
            )}
          </section>

          <section className="rail-card override-card" aria-labelledby="override-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Exception path</span>
                <h2 id="override-title">Override the route</h2>
              </div>
              <ShieldAlert size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <p className="muted-note">
              An override needs a written reason. It replaces the current
              department but keeps the original decision in the audit history.
            </p>
            <div className="field">
              <label htmlFor="override-category">Override to</label>
              <select
                id="override-category"
                value={overrideCategory}
                onChange={(event) => setOverrideCategory(event.target.value)}
              >
                <option value="">Choose a category</option>
                {(categories.data?.categories ?? []).map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="override-reason">Reason</label>
              <textarea
                id="override-reason"
                value={overrideReason}
                onChange={(event) => setOverrideReason(event.target.value)}
                rows={3}
                placeholder="Explain why the classifier route is wrong"
              />
            </div>
            {overrideError ? (
              <p className="form-error" role="alert">
                <AlertTriangle size={15} aria-hidden="true" />
                {overrideError}
              </p>
            ) : null}
            <button
              type="button"
              className="button button-secondary"
              onClick={() => void submitOverride()}
              disabled={overriding || categories.loading}
            >
              <Route size={15} />
              {overriding ? 'Overriding' : 'Save override'}
            </button>
          </section>

          <section className="rail-card" aria-labelledby="record-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Record</span>
                <h2 id="record-title">Technical detail</h2>
              </div>
              <BrainCircuit size={19} className="rail-icon" aria-hidden="true" />
            </div>
            <dl className="record-list">
              <div>
                <dt>Ticket ID</dt>
                <dd className="mono">{record.ticket.ticket_id}</dd>
              </div>
              <div>
                <dt>Processed</dt>
                <dd>{formatTimestamp(record.processed_at)}</dd>
              </div>
              <div>
                <dt>Confidence</dt>
                <dd>{confidencePercent(record.classification.confidence)}</dd>
              </div>
              <div>
                <dt>Margin</dt>
                <dd>{confidencePercent(record.classification.margin)}</dd>
              </div>
              <div>
                <dt>Evidence</dt>
                <dd>{confidencePercent(record.classification.evidence)}</dd>
              </div>
              <div>
                <dt>Separation</dt>
                <dd>{confidencePercent(record.classification.separation)}</dd>
              </div>
            </dl>
            <p className="formula-note">{record.classification.formula}</p>
            <Link to="/events" className="text-link">
              Audit events <ArrowRight size={14} />
            </Link>
          </section>
        </aside>
      </div>
    </div>
  )
}
