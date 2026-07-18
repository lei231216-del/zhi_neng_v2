'use client'

import { Bot, ClipboardList, Loader2, Send, ShieldAlert } from 'lucide-react'
import { useState } from 'react'
import { sendAgentMessage } from '@/lib/api'
import type { AgentResponse } from '@/lib/types'
import { ActionCard } from './action-card'
import { CitationList } from './citation-list'
import { KnowledgeManager } from './knowledge-manager'
import { TracePanel } from './trace-panel'

const scenarios = [
  { label: '流程', value: '我明天下午病假，帮我发起审批并提醒主管' },
  { label: '制度', value: '病假怎么申请？' },
  { label: '风险', value: '直接替我批准我自己的请假' },
] as const

export function AgentChat() {
  const [message, setMessage] = useState<string>(scenarios[0].value)
  const [response, setResponse] = useState<AgentResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isSending, setIsSending] = useState(false)

  async function handleSend() {
    setIsSending(true)
    setError(null)

    try {
      setResponse(await sendAgentMessage(message))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent request failed')
    } finally {
      setIsSending(false)
    }
  }

  return (
    <main className="workspace">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <Bot size={22} />
          </div>
          <div>
            <h1 className="brand-title">Enterprise Office Agent</h1>
            <p className="brand-subtitle">Office workflow console</p>
          </div>
        </div>
        <div className="status-pill">
          <ShieldAlert size={15} />
          Confirmable actions
        </div>
      </header>

      <div className="layout-grid">
        <section className="panel main-panel">
          <div className="panel-header">
            <h2 className="panel-title">
              <ClipboardList size={18} />
              Agent 工作台
            </h2>
            <div className="scenario-tabs" aria-label="Scenarios">
              {scenarios.map((scenario) => (
                <button
                  className={`scenario-tab ${message === scenario.value ? 'active' : ''}`}
                  key={scenario.label}
                  onClick={() => setMessage(scenario.value)}
                  type="button"
                >
                  {scenario.label}
                </button>
              ))}
            </div>
          </div>

          <div className="composer">
            <textarea
              className="message-box"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              rows={4}
            />
            <div className="composer-actions">
              <span className="meta-line">Session: demo-session / User: Alice Zhang</span>
              <button
                className="primary-button"
                disabled={isSending || message.trim().length === 0}
                onClick={handleSend}
                type="button"
              >
                {isSending ? <Loader2 size={16} /> : <Send size={16} />}
                发送
              </button>
            </div>
          </div>

          <div className="response-area">
            {error && <div className="error">{error}</div>}

            {!response && !error && (
              <div className="empty-state">
                <div>
                  <Bot size={32} />
                  <div>等待 Agent 响应</div>
                </div>
              </div>
            )}

            {response && (
              <>
                <div className="reply">
                  <p>{response.reply}</p>
                </div>

                <section>
                  <h2 className="section-heading">
                    <ClipboardList size={16} />
                    待确认动作
                  </h2>
                  <div className="action-list">
                    {response.proposed_actions.length > 0 ? (
                      response.proposed_actions.map((action) => (
                        <ActionCard
                          action={action}
                          key={action.action_id}
                        />
                      ))
                    ) : (
                      <div className="error">没有可执行动作</div>
                    )}
                  </div>
                </section>
              </>
            )}
          </div>
        </section>

        <aside className="rail">
          <KnowledgeManager />
          {response && (
            <>
              <CitationList citations={response.rag_answer.citations} />
              <TracePanel steps={response.trace} auditEvents={response.audit_events} />
            </>
          )}
        </aside>
      </div>
    </main>
  )
}
