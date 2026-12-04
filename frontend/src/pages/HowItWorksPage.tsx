import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  GitBranch,
  Inbox,
  Lock,
  Route,
  Scale,
  ShieldCheck,
  UserCheck,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { useCategories, useMeta } from '../hooks/useApiResources'
import { confidencePercent } from '../utils'

const stages = [
  {
    number: '01',
    title: 'Parse the request',
    detail:
      'Subject and body are trimmed, length-checked and combined. The optional requester, school, urgency and channel are stored as context, but classification uses the request text.',
  },
  {
    number: '02',
    title: 'Score every category',
    detail:
      'Each of the 13 fixed category prompts has phrases, keywords and negative phrases. Phrase matches weigh more than keywords; negative matches subtract. No model is called.',
  },
  {
    number: '03',
    title: 'Measure confidence',
    detail:
      'The winning category must be strong in absolute evidence and clearly separated from the runner-up. Both signals feed the confidence score.',
  },
  {
    number: '04',
    title: 'Apply the routing gate',
    detail:
      'Clear, separated requests route automatically. Ambiguous requests go to the review queue. High urgency changes priority, not the confidence maths.',
  },
  {
    number: '05',
    title: 'Keep a person in control',
    detail:
      'A reviewer chooses the final category for uncertain tickets. Any route can be overridden with a written reason. Both actions append to the audit history.',
  },
]

export default function HowItWorksPage() {
  const meta = useMeta()
  const categories = useCategories()
  const classification = meta.data?.classification

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="How it works"
        title="Deterministic triage, with a human gate."
        description="Triage Desk is a transparent rules engine. It does not generate advice or invent a department; every route is the result of configured phrase and keyword evidence."
        action={
          <Link to="/" className="button button-primary">
            <Route size={15} /> Route a ticket
          </Link>
        }
      />

      <section className="guide-lede" aria-labelledby="principles-title">
        <div className="guide-lede-copy">
          <span className="eyebrow">Design principles</span>
          <h2 id="principles-title">Built to be inspected and corrected</h2>
          <ul className="principle-list">
            <li>
              <CheckCircle2 size={15} aria-hidden="true" />
              Fixed categories, prompts and weights live in configuration.
            </li>
            <li>
              <CheckCircle2 size={15} aria-hidden="true" />
              Every score exposes the exact matched signals.
            </li>
            <li>
              <CheckCircle2 size={15} aria-hidden="true" />
              Low-confidence requests always reach a person.
            </li>
            <li>
              <CheckCircle2 size={15} aria-hidden="true" />
              Overrides require a written reason and remain auditable.
            </li>
          </ul>
        </div>
        <aside className="guide-lede-side" aria-label="At a glance">
          <Pill tone="success">No external AI</Pill>
          <Pill tone="info">13 categories</Pill>
          <Pill tone="accent">Human review gate</Pill>
          <Pill tone="neutral">Privacy-safe events</Pill>
        </aside>
      </section>

      <section className="guide-section" aria-labelledby="pipeline-title">
        <div className="guide-section-head">
          <span className="eyebrow">Pipeline</span>
          <h2 id="pipeline-title">From request text to a routed record</h2>
        </div>
        <ol className="stage-list">
          {stages.map((stage) => (
            <li key={stage.number} className="stage-card">
              <div className="stage-head">
                <span className="stage-number" aria-hidden="true">
                  {stage.number}
                </span>
                <h3>{stage.title}</h3>
              </div>
              <p className="stage-detail">{stage.detail}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="guide-section" aria-labelledby="thresholds-title">
        <div className="guide-section-head">
          <span className="eyebrow">Thresholds</span>
          <h2 id="thresholds-title">What the numbers mean</h2>
        </div>
        <div className="guide-columns">
          <div className="guide-panel">
            <span className="section-icon" aria-hidden="true">
              <Scale size={17} />
            </span>
            <span className="eyebrow">Confidence</span>
            <dl className="guide-facts">
              <div>
                <dt>Auto-route line</dt>
                <dd>
                  {classification
                    ? confidencePercent(classification.auto_route_threshold)
                    : 'Configured'}
                </dd>
              </div>
              <div>
                <dt>Review line</dt>
                <dd>
                  {classification
                    ? confidencePercent(classification.review_threshold)
                    : 'Configured'}
                </dd>
              </div>
              <div>
                <dt>Minimum category margin</dt>
                <dd>
                  {classification
                    ? confidencePercent(classification.minimum_margin)
                    : 'Configured'}
                </dd>
              </div>
              <div>
                <dt>Formula</dt>
                <dd className="mono">
                  {classification?.formula ??
                    'separation_weight × separation + evidence_weight × evidence'}
                </dd>
              </div>
            </dl>
            <p className="guide-note">
              The winner needs both a strong score and a clear lead. A narrow lead
              is treated as uncertainty even when one phrase matched well.
            </p>
          </div>

          <div className="guide-panel">
            <span className="section-icon" aria-hidden="true">
              <ShieldCheck size={17} />
            </span>
            <span className="eyebrow">Three outcomes</span>
            <ul className="guide-list">
              <li>
                <strong>Auto-route</strong>
                <span>Confidence and margin clear the auto-route line.</span>
              </li>
              <li>
                <strong>Needs review</strong>
                <span>Ambiguous evidence waits for a person.</span>
              </li>
              <li>
                <strong>Needs follow-up</strong>
                <span>
                  A plausible category exists, but the request lacks detail. The
                  follow-up prompts guide the reviewer.
                </span>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <section className="guide-section" aria-labelledby="categories-title">
        <div className="guide-section-head">
          <span className="eyebrow">Category catalog</span>
          <h2 id="categories-title">Thirteen fixed support destinations</h2>
          <p>
            Categories are school policy, not predictions. Each one has an owning
            department, a routing prompt and its own weighted signals.
          </p>
        </div>
        {categories.data ? (
          <div className="category-cloud">
            {categories.data.categories.map((category) => (
              <div key={category.id} className="category-chip">
                <strong>{category.name}</strong>
                <span>{category.department}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted-note">
            The category catalog loads from the configured policy file.
          </p>
        )}
      </section>

      <section className="guide-section" aria-labelledby="human-title">
        <div className="guide-section-head">
          <span className="eyebrow">Human control</span>
          <h2 id="human-title">Review and override are separate actions</h2>
        </div>
        <div className="guide-columns">
          <div className="guide-panel">
            <span className="section-icon" aria-hidden="true">
              <UserCheck size={17} />
            </span>
            <span className="eyebrow">Resolve a review</span>
            <p>
              The reviewer selects the final category and records their name. The
              queue item closes and the route status becomes “reviewed”.
            </p>
            <Link to="/queue" className="text-link">
              Open the review queue <ArrowRight size={14} />
            </Link>
          </div>
          <div className="guide-panel">
            <span className="section-icon" aria-hidden="true">
              <GitBranch size={17} />
            </span>
            <span className="eyebrow">Override a route</span>
            <p>
              An override can move any ticket to another category, but it requires
              a written reason. The previous department, new department, reviewer
              and timestamp stay in the ticket history.
            </p>
            <Link to="/events" className="text-link">
              Inspect audit events <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </section>

      <section className="privacy-banner" aria-labelledby="privacy-title">
        <span className="section-icon" aria-hidden="true">
          <Lock size={18} />
        </span>
        <div>
          <span className="eyebrow">Privacy</span>
          <h2 id="privacy-title">The audit log is not a copy of the inbox</h2>
          <p>
            Events contain ticket IDs, decisions, departments, confidence,
            priority, reviewer names and whether a reason was provided. They do
            not contain request bodies, subjects, requester names or free-text
            notes. Ticket records themselves are stored on the service to support
            review and history.
          </p>
        </div>
        <Link to="/events" className="text-link">
          Open events <ArrowRight size={14} />
        </Link>
      </section>

      <section className="guide-section" aria-labelledby="honesty-title">
        <div className="guide-section-head">
          <span className="eyebrow">Honest scope</span>
          <h2 id="honesty-title">What this system does not do</h2>
        </div>
        <ul className="guide-list guide-list-wide">
          <li>
            <strong>It does not write replies.</strong>
            <span>
              Triage Desk routes a request; it does not compose an answer to the
              requester.
            </span>
          </li>
          <li>
            <strong>It does not learn from overrides.</strong>
            <span>
              Weights are fixed in configuration. Overrides are audit decisions,
              not training data.
            </span>
          </li>
          <li>
            <strong>It does not claim certainty.</strong>
            <span>
              Confidence is a rules-based score, not a probability that the route is
              correct.
            </span>
          </li>
          <li>
            <strong>It does not hide uncertainty.</strong>
            <span>
              Below-threshold tickets are kept in the queue with their scores and
              follow-up prompts visible.
            </span>
          </li>
        </ul>
      </section>

      <section className="guide-section cta-section">
        <div>
          <span className="eyebrow">Try it</span>
          <h2>Start with a clear or uncertain sample</h2>
          <p>
            Synthetic tickets are included so the routing gate can be demonstrated
            without real student data.
          </p>
        </div>
        <Link to="/" className="button button-primary">
          <Inbox size={15} /> Open the workspace
        </Link>
        <Link to="/queue" className="button button-secondary">
          <ClipboardCheck size={15} /> Review queue
        </Link>
      </section>
    </div>
  )
}
