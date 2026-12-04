import {
  AlertTriangle,
  Eraser,
  Route,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import type { FormEvent } from 'react'

export interface TicketFormValues {
  ticketId: string
  subject: string
  body: string
  requesterName: string
  requesterRole: string
  school: string
  urgency: string
  channel: string
  submittedAt: string
}

interface TicketComposerProps {
  values: TicketFormValues
  onChange: (field: keyof TicketFormValues, value: string) => void
  onSubmit: () => void
  onClear: () => void
  submitting: boolean
  error: string | null
  limits: {
    minBody: number
    maxBody: number
    maxSubject: number
    maxRequester: number
    maxSchool: number
  }
  requesterRoles: string[]
  channels: string[]
  urgencies: string[]
}

export function TicketComposer({
  values,
  onChange,
  onSubmit,
  onClear,
  submitting,
  error,
  limits,
  requesterRoles,
  channels,
  urgencies,
}: TicketComposerProps) {
  const bodyLength = values.body.length
  const bodyTone =
    bodyLength > limits.maxBody
      ? 'char-danger'
      : bodyLength >= limits.minBody
        ? 'char-neutral'
        : 'char-warning'

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    onSubmit()
  }

  return (
    <form className="card composer" onSubmit={submit} noValidate>
      <div className="composer-head">
        <div>
          <span className="eyebrow">New ticket</span>
          <h2 id="composer-title">Describe the request</h2>
          <p className="muted-note">
            Required fields are the subject and the request body. The engine
            scores the text against all 13 category prompts.
          </p>
        </div>
        <span className="composer-badge">
          <ShieldCheck size={13} aria-hidden="true" />
          Deterministic
        </span>
      </div>

      <div className="form-grid">
        <div className="field form-span-2">
          <label htmlFor="ticket-subject">Subject</label>
          <input
            id="ticket-subject"
            type="text"
            value={values.subject}
            maxLength={limits.maxSubject + 40}
            onChange={(event) => onChange('subject', event.target.value)}
            placeholder="School Chromebook will not connect to Wi-Fi"
            autoComplete="off"
          />
          <div className="field-hint-row">
            <span className="field-hint">
              A short, specific summary of the issue.
            </span>
            <span className="char-count">
              {values.subject.length} / {limits.maxSubject}
            </span>
          </div>
        </div>

        <div className="field form-span-2">
          <label htmlFor="ticket-body">Request body</label>
          <textarea
            id="ticket-body"
            className="notice-textarea"
            value={values.body}
            onChange={(event) => onChange('body', event.target.value)}
            placeholder="Explain what is happening, who is affected, and what outcome is needed."
          />
          <div className="field-hint-row">
            <span className="field-hint">
              Minimum {limits.minBody} characters; the classifier uses the
              subject and body together.
            </span>
            <span className={`char-count ${bodyTone}`}>
              {bodyLength.toLocaleString('en-GB')} /{' '}
              {limits.maxBody.toLocaleString('en-GB')}
            </span>
          </div>
        </div>

        <div className="field">
          <label htmlFor="ticket-id">Ticket ID (optional)</label>
          <input
            id="ticket-id"
            type="text"
            value={values.ticketId}
            onChange={(event) => onChange('ticketId', event.target.value)}
            placeholder="Auto-generated when blank"
            autoComplete="off"
            spellCheck={false}
          />
          <span className="field-hint">
            Letters, digits, hyphens or underscores.
          </span>
        </div>

        <div className="field">
          <label htmlFor="ticket-requester">Requester name</label>
          <input
            id="ticket-requester"
            type="text"
            value={values.requesterName}
            maxLength={limits.maxRequester}
            onChange={(event) => onChange('requesterName', event.target.value)}
            placeholder="Amina Yusuf"
            autoComplete="name"
          />
        </div>

        <div className="field">
          <label htmlFor="ticket-role">Requester role</label>
          <select
            id="ticket-role"
            value={values.requesterRole}
            onChange={(event) => onChange('requesterRole', event.target.value)}
          >
            {requesterRoles.map((role) => (
              <option key={role} value={role}>
                {role.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="ticket-school">School</label>
          <input
            id="ticket-school"
            type="text"
            value={values.school}
            maxLength={limits.maxSchool}
            onChange={(event) => onChange('school', event.target.value)}
            placeholder="Cedar Grove Elementary"
          />
        </div>

        <div className="field">
          <label htmlFor="ticket-urgency">Urgency</label>
          <select
            id="ticket-urgency"
            value={values.urgency}
            onChange={(event) => onChange('urgency', event.target.value)}
          >
            {urgencies.map((urgency) => (
              <option key={urgency} value={urgency}>
                {urgency}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="ticket-channel">Channel</label>
          <select
            id="ticket-channel"
            value={values.channel}
            onChange={(event) => onChange('channel', event.target.value)}
          >
            {channels.map((channel) => (
              <option key={channel} value={channel}>
                {channel.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </div>

        <div className="field form-span-2">
          <label htmlFor="ticket-submitted">Submitted at (optional)</label>
          <input
            id="ticket-submitted"
            type="text"
            value={values.submittedAt}
            onChange={(event) => onChange('submittedAt', event.target.value)}
            placeholder="2026-11-20T08:15:00Z"
            spellCheck={false}
          />
          <span className="field-hint">
            An ISO timestamp is recommended. Leave blank to record no source
            time.
          </span>
        </div>
      </div>

      {error ? (
        <p className="form-error" role="alert">
          <AlertTriangle size={15} aria-hidden="true" />
          {error}
        </p>
      ) : null}

      <div className="composer-actions">
        <button
          type="button"
          className="button button-secondary"
          onClick={onClear}
          disabled={submitting}
        >
          <Eraser size={15} />
          Clear
        </button>
        <button
          type="submit"
          className="button button-primary"
          disabled={submitting}
        >
          {submitting ? (
            <>
              <Sparkles size={15} />
              Routing…
            </>
          ) : (
            <>
              <Route size={15} />
              Route this ticket
            </>
          )}
        </button>
      </div>
    </form>
  )
}
