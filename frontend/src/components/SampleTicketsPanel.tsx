import { useState } from 'react'
import { CircleHelp, LoaderCircle, Sparkles } from 'lucide-react'
import type { SampleTicket } from '../types'
import { pluralise } from '../utils'

export function SampleTicketsPanel({
  samples,
  onSelect,
  loadingId,
  activeId,
}: {
  samples: SampleTicket[]
  onSelect: (sample: SampleTicket) => void
  loadingId: string | null
  activeId: string | null
}) {
  const [group, setGroup] = useState<'clear' | 'uncertain'>('clear')
  const visible = samples.filter((sample) => sample.group === group)
  const clearCount = samples.filter((sample) => sample.group === 'clear').length
  const uncertainCount = samples.length - clearCount

  return (
    <section className="rail-card" aria-labelledby="samples-title">
      <div className="rail-card-head">
        <div>
          <span className="eyebrow">Synthetic examples</span>
          <h2 id="samples-title">Load a sample</h2>
        </div>
        <Sparkles size={18} className="rail-icon" aria-hidden="true" />
      </div>
      <p className="rail-lede">
        Fill the composer with a clear or uncertain ticket. Sample text is
        synthetic and safe to edit.
      </p>

      <div className="sample-tabs" role="tablist" aria-label="Sample groups">
        <button
          type="button"
          role="tab"
          aria-selected={group === 'clear'}
          className={`sample-tab ${group === 'clear' ? 'active' : ''}`}
          onClick={() => setGroup('clear')}
        >
          Clear · {clearCount}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={group === 'uncertain'}
          className={`sample-tab ${group === 'uncertain' ? 'active' : ''}`}
          onClick={() => setGroup('uncertain')}
        >
          Uncertain · {uncertainCount}
        </button>
      </div>

      <div className="sample-scroll">
        <div className="sample-list" role="tabpanel">
          {visible.map((sample) => {
            const Icon = sample.group === 'clear' ? Sparkles : CircleHelp
            const active = sample.ticket_id === activeId
            const loading = sample.ticket_id === loadingId
            return (
              <button
                key={sample.ticket_id}
                type="button"
                className={`sample-button ${active ? 'active' : ''}`}
                onClick={() => onSelect(sample)}
                disabled={Boolean(loadingId)}
                aria-pressed={active}
              >
                <span className="sample-icon" aria-hidden="true">
                  {loading ? (
                    <LoaderCircle size={16} className="spin" />
                  ) : (
                    <Icon size={16} />
                  )}
                </span>
                <span className="sample-copy">
                  <strong>{sample.subject}</strong>
                  <span>{sample.body}</span>
                  <em>
                    {sample.ticket_id} · {sample.urgency} · {sample.channel}
                  </em>
                </span>
              </button>
            )
          })}
        </div>
      </div>
      <p className="rail-footnote">
        {pluralise(visible.length, 'sample')} in this group · synthetic data
      </p>
    </section>
  )
}
