import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  GitBranch,
  Inbox,
  ListChecks,
  Lock,
  Route,
  ScrollText,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { api, ApiError } from '../api'
import { CreateResult } from '../components/CreateResult'
import { PageHeader } from '../components/PageHeader'
import { SampleTicketsPanel } from '../components/SampleTicketsPanel'
import { ErrorState, LoadingState } from '../components/States'
import { TicketComposer, type TicketFormValues } from '../components/TicketComposer'
import { useToast } from '../components/ToastProvider'
import { useMeta } from '../hooks/useApiResources'
import type { CreateTicketsResponse, SampleTicket } from '../types'
import { pluralise } from '../utils'

const emptyForm: TicketFormValues = {
  ticketId: '',
  subject: '',
  body: '',
  requesterName: '',
  requesterRole: 'student',
  school: '',
  urgency: 'normal',
  channel: 'email',
  submittedAt: '',
}

function Stat({
  label,
  value,
  hint,
}: {
  label: string
  value: string | number
  hint: string
}) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      <em>{hint}</em>
    </div>
  )
}

export default function WorkspacePage() {
  const meta = useMeta()
  const { pushToast } = useToast()
  const [values, setValues] = useState<TicketFormValues>(emptyForm)
  const [result, setResult] = useState<CreateTicketsResponse | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activeSample, setActiveSample] = useState<string | null>(null)
  const [loadingSample, setLoadingSample] = useState<string | null>(null)
  const resultRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!meta.data) return
    const { requester_roles, urgencies, channels } = meta.data.input
    setValues((current) => ({
      ...current,
      requesterRole: requester_roles.includes(current.requesterRole)
        ? current.requesterRole
        : requester_roles[0] ?? current.requesterRole,
      urgency: urgencies.includes(current.urgency)
        ? current.urgency
        : urgencies[0] ?? current.urgency,
      channel: channels.includes(current.channel)
        ? current.channel
        : channels[0] ?? current.channel,
    }))
  }, [meta.data])

  function update(field: keyof TicketFormValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setError(null)
  }

  function loadSample(sample: SampleTicket) {
    setLoadingSample(sample.ticket_id)
    setValues({
      ticketId: sample.ticket_id,
      subject: sample.subject,
      body: sample.body,
      requesterName: sample.requester_name,
      requesterRole: sample.requester_role,
      school: sample.school,
      urgency: sample.urgency,
      channel: sample.channel,
      submittedAt: sample.submitted_at ?? '',
    })
    setActiveSample(sample.ticket_id)
    setResult(null)
    setError(null)
    setLoadingSample(null)
    pushToast('info', 'Sample loaded', `${sample.ticket_id} is ready to route.`)
  }

  function clearForm() {
    const defaults = meta.data
      ? {
          ...emptyForm,
          requesterRole: meta.data.input.requester_roles[0] ?? 'student',
          urgency: meta.data.input.urgencies[0] ?? 'normal',
          channel: meta.data.input.channels[0] ?? 'email',
        }
      : emptyForm
    setValues(defaults)
    setActiveSample(null)
    setResult(null)
    setError(null)
  }

  async function submit() {
    if (!meta.data) return
    const subject = values.subject.trim()
    const body = values.body.trim()
    if (!subject) {
      setError('Add a subject so the request can be identified.')
      return
    }
    if (subject.length > meta.data.input.max_subject_characters) {
      setError(
        `Keep the subject under ${meta.data.input.max_subject_characters} characters.`,
      )
      return
    }
    if (body.length < meta.data.input.min_body_characters) {
      setError(
        `Add at least ${meta.data.input.min_body_characters} characters of request detail.`,
      )
      return
    }
    if (body.length > meta.data.input.max_body_characters) {
      setError(
        `Keep the request under ${meta.data.input.max_body_characters.toLocaleString('en-GB')} characters.`,
      )
      return
    }
    if (
      values.ticketId.trim() &&
      !/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(values.ticketId.trim())
    ) {
      setError(
        'Ticket IDs use letters, digits, hyphens or underscores, and start with a letter or digit.',
      )
      return
    }

    setSubmitting(true)
    setError(null)
    try {
      const payload = {
        subject,
        body,
        ...(values.ticketId.trim() ? { ticket_id: values.ticketId.trim() } : {}),
        ...(values.requesterName.trim()
          ? { requester_name: values.requesterName.trim() }
          : {}),
        requester_role: values.requesterRole,
        ...(values.school.trim() ? { school: values.school.trim() } : {}),
        urgency: values.urgency,
        channel: values.channel,
        ...(values.submittedAt.trim()
          ? { submitted_at: values.submittedAt.trim() }
          : {}),
      }
      const response = await api.create(payload)
      setResult(response)
      setActiveSample(null)
      pushToast(
        'success',
        'Ticket routed',
        `${pluralise(response.count, 'ticket')} processed and saved.`,
      )
      window.requestAnimationFrame(() =>
        resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
      )
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'The ticket could not be routed. Check the service and try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="School support triage"
        title="Route every request to the right desk."
        description="Describe a student, parent or staff request. Triage Desk scores it against the school's 13 support categories, routes the clear cases and holds uncertain ones for a person."
        action={
          <Link to="/queue" className="button button-secondary">
            <Inbox size={15} />
            Review queue
          </Link>
        }
      />

      {meta.data ? (
        <section className="stats-strip" aria-label="Triage Desk overview">
          <Stat
            label="Tickets processed"
            value={meta.data.counts.tickets}
            hint="Saved routing records"
          />
          <Stat
            label="Awaiting review"
            value={meta.data.counts.pending_review}
            hint="Human decision required"
          />
          <Stat
            label="Auto-routed"
            value={meta.data.counts.auto_route}
            hint="Above the confidence line"
          />
          <Stat
            label="Audit events"
            value={meta.data.counts.events}
            hint="No request text stored"
          />
        </section>
      ) : null}

      <div className="workspace-grid">
        <div className="workspace-main">
          {meta.loading ? (
            <LoadingState label="Loading Triage Desk" rows={5} />
          ) : meta.error || !meta.data ? (
            <ErrorState
              title="The routing desk could not load"
              message={meta.error ?? 'The service returned no configuration.'}
              onRetry={meta.reload}
            />
          ) : result ? (
            <div ref={resultRef} className="result-region">
              <CreateResult result={result} onReset={() => setResult(null)} />
            </div>
          ) : (
            <TicketComposer
              values={values}
              onChange={update}
              onSubmit={() => void submit()}
              onClear={clearForm}
              submitting={submitting}
              error={error}
              limits={{
                minBody: meta.data.input.min_body_characters,
                maxBody: meta.data.input.max_body_characters,
                maxSubject: meta.data.input.max_subject_characters,
                maxRequester: meta.data.input.max_requester_characters,
                maxSchool: meta.data.input.max_school_characters,
              }}
              requesterRoles={meta.data.input.requester_roles}
              channels={meta.data.input.channels}
              urgencies={meta.data.input.urgencies}
            />
          )}
        </div>

        <aside className="workspace-rail" aria-label="Samples and routing rules">
          {meta.data ? (
            <SampleTicketsPanel
              samples={meta.data.samples}
              onSelect={loadSample}
              loadingId={loadingSample}
              activeId={activeSample}
            />
          ) : null}

          <section className="rail-card" aria-labelledby="thresholds-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Decision rules</span>
                <h2 id="thresholds-title">When a person steps in</h2>
              </div>
              <GitBranch size={18} className="rail-icon" aria-hidden="true" />
            </div>
            {meta.data ? (
              <ol className="threshold-list">
                <li>
                  <span className="threshold-number">1</span>
                  <div>
                    <strong>Score all 13 prompts</strong>
                    <p>
                      Phrases, keywords and negative phrases produce a
                      deterministic score.
                    </p>
                  </div>
                </li>
                <li>
                  <span className="threshold-number">2</span>
                  <div>
                    <strong>Auto-route at{' '}
                      {Math.round(
                        meta.data.classification.auto_route_threshold * 100,
                      )}
                      %</strong>
                    <p>Confidence and separation must both clear the line.</p>
                  </div>
                </li>
                <li>
                  <span className="threshold-number">3</span>
                  <div>
                    <strong>Review below {Math.round(meta.data.classification.review_threshold * 100)}%</strong>
                    <p>
                      Ambiguous tickets go to the{' '}
                      {meta.data.routing.review_department}.
                    </p>
                  </div>
                </li>
              </ol>
            ) : (
              <p className="rail-footnote">
                Routing thresholds load with the service configuration.
              </p>
            )}
            <Link to="/how-it-works" className="text-link">
              See the full method <ArrowRight size={14} />
            </Link>
          </section>

          <section className="rail-card" aria-labelledby="guardrails-title">
            <div className="rail-card-head">
              <div>
                <span className="eyebrow">Guardrails</span>
                <h2 id="guardrails-title">Built for accountable triage</h2>
              </div>
              <ShieldCheck size={18} className="rail-icon" aria-hidden="true" />
            </div>
            <ul className="td-check-list">
              <li>
                <Route size={14} aria-hidden="true" />
                Categories are fixed school policy, not a generative model.
              </li>
              <li>
                <ListChecks size={14} aria-hidden="true" />
                Uncertain requests stay in the review queue until resolved.
              </li>
              <li>
                <Lock size={14} aria-hidden="true" />
                Audit events store identifiers and outcomes, never request text.
              </li>
            </ul>
            <p className="rail-footnote">
              <Sparkles size={13} aria-hidden="true" /> Five synthetic samples are
              included for demonstration.
            </p>
          </section>

          <section className="rail-card rail-card-link">
            <span className="section-icon" aria-hidden="true">
              <ScrollText size={17} />
            </span>
            <div>
              <h2>Audit events</h2>
              <p className="rail-footnote">
                Inspect processing, review and override events.
              </p>
            </div>
            <Link to="/events" className="text-link">
              Open events <ArrowRight size={14} />
            </Link>
          </section>
        </aside>
      </div>
    </div>
  )
}

