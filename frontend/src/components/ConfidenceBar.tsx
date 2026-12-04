import type { ConfidenceLabel } from '../types'
import { confidencePercent, confidenceTone } from '../utils'

export function ConfidenceBar({
  value,
  label,
  threshold,
}: {
  value: number
  label: ConfidenceLabel
  threshold?: number
}) {
  const percent = Math.max(0, Math.min(100, Math.round(value * 100)))
  return (
    <div className="confidence">
      <div className="confidence-head">
        <span>Confidence</span>
        <strong>{confidencePercent(value)}</strong>
      </div>
      <div
        className={`confidence-track confidence-${confidenceTone(label)}`}
        role="img"
        aria-label={`Confidence ${confidencePercent(value)}, ${label}`}
      >
        <span style={{ width: `${percent}%` }} />
        {typeof threshold === 'number' ? (
          <i
            className="confidence-threshold"
            style={{ left: `${Math.round(threshold * 100)}%` }}
            aria-hidden="true"
          />
        ) : null}
      </div>
      <div className="confidence-foot">
        <span>{label} confidence</span>
        {typeof threshold === 'number' ? (
          <span>Auto-route line {confidencePercent(threshold)}</span>
        ) : null}
      </div>
    </div>
  )
}
