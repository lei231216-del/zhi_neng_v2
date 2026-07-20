'use client'

import { CheckCircle2, Clock3, Loader2, ShieldAlert, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { confirmAgentAction, rejectAgentAction } from '@/lib/api'
import type { ProposedAction } from '@/lib/types'

const actionLabels: Record<ProposedAction['action_type'], string> = {
  create_todo: '待办',
  create_leave_approval: '审批',
  create_procurement_request: '采购',
}

const statusLabels: Record<ProposedAction['status'], string> = {
  proposed: '待确认',
  executed: '已执行',
  rejected: '已拒绝',
  blocked: '已阻塞',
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

export function ActionCard({
  action,
  onMutation,
}: {
  action: ProposedAction
  onMutation?: (action: ProposedAction) => void
}) {
  const [currentAction, setCurrentAction] = useState<ProposedAction>(action)
  const [isMutating, setIsMutating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const payloadEntries = Object.entries(currentAction.payload)
  const resultEntries = Object.entries(currentAction.execution_result ?? {})
  const isSettled = currentAction.status !== 'proposed'
  const blockedReason =
    currentAction.status === 'blocked' &&
    typeof currentAction.execution_result?.reason === 'string'
      ? currentAction.execution_result.reason
      : null

  useEffect(() => {
    setCurrentAction(action)
  }, [action])

  async function handleAction(operation: 'confirm' | 'reject') {
    setIsMutating(true)
    setError(null)
    let actionForRefresh = currentAction

    try {
      const updatedAction =
        operation === 'confirm'
          ? await confirmAgentAction(currentAction.action_id)
          : await rejectAgentAction(currentAction.action_id)
      setCurrentAction(updatedAction)
      actionForRefresh = updatedAction
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent action failed')
    } finally {
      setIsMutating(false)
      onMutation?.(actionForRefresh)
    }
  }

  return (
    <article className="action-card">
      <div className="action-header">
        <div>
          <span className="meta-line">
            {actionLabels[currentAction.action_type]} / {currentAction.action_id}
          </span>
          <p className="action-summary">{currentAction.summary}</p>
        </div>
        <span className={`badge ${currentAction.status}`}>
          {currentAction.status === 'proposed' && <Clock3 size={14} />}
          {currentAction.status === 'executed' && <CheckCircle2 size={14} />}
          {currentAction.status === 'rejected' && <XCircle size={14} />}
          {currentAction.status === 'blocked' && <ShieldAlert size={14} />}
          {statusLabels[currentAction.status]}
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

      {resultEntries.length > 0 && (
        <div className="execution-result">
          <span className="meta-line">执行结果</span>
          <div className="payload-grid compact">
            {resultEntries.map(([key, value]) => (
              <div key={key} className="payload-row">
                <span className="payload-key">{key}</span>
                <span className="payload-value">{formatPayloadValue(value)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {currentAction.audit_event && (
        <div className="audit-inline">
          <strong>{currentAction.audit_event.event_type}</strong>
          <span>{currentAction.audit_event.created_at}</span>
        </div>
      )}

      {blockedReason && (
        <div className="blocked-note">
          <ShieldAlert size={15} />
          <span>{blockedReason}</span>
        </div>
      )}

      {error && <div className="inline-error">{error}</div>}

      <div className="action-buttons">
        <button
          type="button"
          className="primary-button"
          onClick={() => void handleAction('confirm')}
          disabled={isSettled || isMutating}
        >
          {isMutating ? <Loader2 size={16} /> : <CheckCircle2 size={16} />}
          确认
        </button>
        <button
          type="button"
          className="secondary-button"
          onClick={() => void handleAction('reject')}
          disabled={isSettled || isMutating}
        >
          <XCircle size={16} />
          拒绝
        </button>
      </div>
    </article>
  )
}
