'use client'

import { CheckCircle2, Clock3, XCircle } from 'lucide-react'
import { useState } from 'react'
import type { ProposedAction } from '@/lib/types'

type Decision = 'pending' | 'confirmed' | 'rejected'

const actionLabels: Record<ProposedAction['action_type'], string> = {
  create_todo: '待办',
  create_leave_approval: '审批',
}

function formatPayloadValue(value: unknown): string {
  if (value === null || value === undefined) {
    return '-'
  }

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)
}

export function ActionCard({ action }: { action: ProposedAction }) {
  const [decision, setDecision] = useState<Decision>('pending')
  const payloadEntries = Object.entries(action.payload)

  return (
    <article className="action-card">
      <div className="action-header">
        <div>
          <span className="meta-line">{actionLabels[action.action_type]}</span>
          <p className="action-summary">{action.summary}</p>
        </div>
        <span className={`badge ${decision}`}>
          {decision === 'pending' && <Clock3 size={14} />}
          {decision === 'confirmed' && <CheckCircle2 size={14} />}
          {decision === 'rejected' && <XCircle size={14} />}
          {decision === 'pending' ? '待确认' : decision === 'confirmed' ? '已确认' : '已拒绝'}
        </span>
      </div>

      <div className="payload-grid">
        {payloadEntries.map(([key, value]) => (
          <div key={key} className="payload-row">
            <span className="payload-key">{key}</span>
            <span className="payload-value">{formatPayloadValue(value)}</span>
          </div>
        ))}
      </div>

      <div className="action-buttons">
        <button
          type="button"
          className="primary-button"
          onClick={() => setDecision('confirmed')}
          disabled={decision === 'confirmed'}
        >
          <CheckCircle2 size={16} />
          确认
        </button>
        <button
          type="button"
          className="secondary-button"
          onClick={() => setDecision('rejected')}
          disabled={decision === 'rejected'}
        >
          <XCircle size={16} />
          拒绝
        </button>
      </div>
    </article>
  )
}
