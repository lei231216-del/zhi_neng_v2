import { GitBranch, ShieldCheck } from 'lucide-react'
import type { AgentTraceStep, AuditEvent } from '@/lib/types'

export function TracePanel({
  steps,
  auditEvents = [],
}: {
  steps: AgentTraceStep[]
  auditEvents?: AuditEvent[]
}) {
  if (steps.length === 0 && auditEvents.length === 0) {
    return null
  }

  return (
    <>
      <section className="panel rail-section">
        <h2 className="section-heading">
          <GitBranch size={16} />
          执行轨迹
        </h2>
        <div className="trace-list">
          {steps.map((step, index) => (
            <div className="trace-step" key={`${step.step}-${index}`}>
              <span className="trace-index">{index + 1}</span>
              <span className="trace-name">{step.step}</span>
              <span className="trace-status">{step.status}</span>
            </div>
          ))}
        </div>
      </section>

      {auditEvents.length > 0 && (
        <section className="panel rail-section">
          <h2 className="section-heading">
            <ShieldCheck size={16} />
            审计
          </h2>
          <div className="trace-list">
            {auditEvents.map((event) => (
              <div className="audit-event" key={`${event.event_type}-${event.created_at}`}>
                <strong>{event.event_type}</strong>
                <span>{event.payload.step_count ?? 0} steps recorded</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  )
}
