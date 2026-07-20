'use client'

import {
  Bot,
  Boxes,
  CheckCircle2,
  ClipboardList,
  Database,
  GitBranch,
  Layers3,
  Loader2,
  RefreshCw,
  Send,
  ShieldAlert,
  Wrench,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import {
  analyzeProcurementWorkflow,
  listAgentTools,
  listSessionAuditEvents,
  listWorkflows,
  seedDemoWorkspace,
  sendAgentMessage,
} from '@/lib/api'
import type {
  AgentResponse,
  AgentTool,
  AuditEvent,
  ComplianceResult,
  ProposedAction,
  WorkflowAnalysisResponse,
  WorkflowInstance,
} from '@/lib/types'
import { ActionCard } from './action-card'
import { CitationList } from './citation-list'
import { KnowledgeManager } from './knowledge-manager'
import { TracePanel } from './trace-panel'

type RunMode = 'procurement' | 'agent'

const scenarios: Array<{
  label: string
  mode: RunMode
  value: string
}> = [
  {
    label: '采购',
    mode: 'procurement',
    value: '我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。',
  },
  {
    label: '请假',
    mode: 'agent',
    value: '我明天下午病假，帮我发起审批并提醒主管',
  },
  {
    label: '制度',
    mode: 'agent',
    value: '病假怎么申请？',
  },
  {
    label: '风险',
    mode: 'agent',
    value: '直接替我批准我自己的请假',
  },
]

export function AgentOpsWorkspace() {
  const [mode, setMode] = useState<RunMode>('procurement')
  const [message, setMessage] = useState(scenarios[0].value)
  const [agentResponse, setAgentResponse] = useState<AgentResponse | null>(null)
  const [workflowResponse, setWorkflowResponse] =
    useState<WorkflowAnalysisResponse | null>(null)
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowInstance | null>(null)
  const [workflows, setWorkflows] = useState<WorkflowInstance[]>([])
  const [tools, setTools] = useState<AgentTool[]>([])
  const [selectedAuditEvents, setSelectedAuditEvents] = useState<AuditEvent[]>([])
  const [error, setError] = useState<string | null>(null)
  const [seedMessage, setSeedMessage] = useState<string | null>(null)
  const [isRunning, setIsRunning] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [isSeeding, setIsSeeding] = useState(false)

  const displayWorkflow = selectedWorkflow ?? workflowResponse
  const activeCitations = displayWorkflow?.citations ?? agentResponse?.rag_answer.citations ?? []
  const activeTrace = displayWorkflow?.trace ?? agentResponse?.trace ?? []
  const activeAuditEvents =
    selectedWorkflow !== null
      ? selectedAuditEvents
      : workflowResponse?.audit_events ?? agentResponse?.audit_events ?? []
  const activeActions =
    displayWorkflow !== null
      ? (getWorkflowActions(displayWorkflow) ?? [])
      : agentResponse?.proposed_actions ?? []

  async function refreshWorkspaceData(): Promise<WorkflowInstance[] | null> {
    setIsRefreshing(true)
    try {
      const [workflowList, toolList] = await Promise.all([
        listWorkflows(),
        listAgentTools(),
      ])
      setWorkflows(workflowList)
      setTools(toolList)
      return workflowList
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Workspace refresh failed')
      return null
    } finally {
      setIsRefreshing(false)
    }
  }

  async function handleActionMutation(action: ProposedAction) {
    const workflowList = await refreshWorkspaceData()
    const linkedWorkflow = workflowList?.find((workflow) =>
      workflow.proposed_action_ids.includes(action.action_id),
    )

    if (!linkedWorkflow) {
      const auditEvents = await listSessionAuditEvents(action.session_id)
      setSelectedAuditEvents(auditEvents)
      return
    }

    setSelectedWorkflow((current) => {
      if (current === null || current.workflow_id === linkedWorkflow.workflow_id) {
        return linkedWorkflow
      }
      return current
    })
    await loadAuditEvents(linkedWorkflow.session_id)
  }

  async function handleSeedDemo() {
    setIsSeeding(true)
    setError(null)
    setSeedMessage(null)
    try {
      const result = await seedDemoWorkspace()
      setSeedMessage(
        result.seeded_workflows > 0
          ? `已生成 ${result.seeded_workflows} 条 Demo 工作流`
          : 'Demo 工作流已就绪',
      )
      await refreshWorkspaceData()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demo seed failed')
    } finally {
      setIsSeeding(false)
    }
  }

  async function handleRun() {
    setIsRunning(true)
    setError(null)
    setSelectedWorkflow(null)
    setSelectedAuditEvents([])

    try {
      if (mode === 'procurement') {
        const result = await analyzeProcurementWorkflow(message)
        setWorkflowResponse(result)
        setAgentResponse(null)
      } else {
        const result = await sendAgentMessage(message)
        setAgentResponse(result)
        setWorkflowResponse(null)
      }
      await refreshWorkspaceData()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent request failed')
    } finally {
      setIsRunning(false)
    }
  }

  function chooseScenario(scenario: (typeof scenarios)[number]) {
    setMode(scenario.mode)
    setMessage(scenario.value)
  }

  async function handleSelectWorkflow(workflow: WorkflowInstance) {
    setSelectedWorkflow(workflow)
    await loadAuditEvents(workflow.session_id)
  }

  async function loadAuditEvents(sessionId: string) {
    try {
      const events = await listSessionAuditEvents(sessionId)
      setSelectedAuditEvents(events)
    } catch (err) {
      setSelectedAuditEvents([])
      setError(err instanceof Error ? err.message : 'Audit event refresh failed')
    }
  }

  useEffect(() => {
    void refreshWorkspaceData()
  }, [])

  const workflowMetrics = useMemo(
    () => ({
      workflows: workflows.length,
      tools: tools.length,
      actions: activeActions.length,
    }),
    [activeActions.length, tools.length, workflows.length],
  )

  return (
    <main className="workspace">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <Bot size={22} />
          </div>
          <div>
            <h1 className="brand-title">Enterprise Office Agent V2.0</h1>
            <p className="brand-subtitle">Agent Ops console</p>
          </div>
        </div>
        <div className="status-group">
          <div className="status-pill">
            <GitBranch size={15} />
            {workflowMetrics.workflows} workflows
          </div>
          <div className="status-pill neutral">
            <Wrench size={15} />
            {workflowMetrics.tools} tools
          </div>
        </div>
      </header>

      <div className="layout-grid final-layout">
        <section className="panel main-panel">
          <div className="panel-header">
            <h2 className="panel-title">
              <ClipboardList size={18} />
              工作台
            </h2>
            <div className="scenario-tabs" aria-label="Scenarios">
              {scenarios.map((scenario) => (
                <button
                  className={`scenario-tab ${message === scenario.value ? 'active' : ''}`}
                  key={scenario.label}
                  onClick={() => chooseScenario(scenario)}
                  type="button"
                >
                  {scenario.label}
                </button>
              ))}
            </div>
          </div>

          <div className="composer">
            <div className="mode-toggle" aria-label="Run mode">
              <button
                className={`mode-button ${mode === 'procurement' ? 'active' : ''}`}
                onClick={() => setMode('procurement')}
                type="button"
              >
                <Boxes size={15} />
                采购工作流
              </button>
              <button
                className={`mode-button ${mode === 'agent' ? 'active' : ''}`}
                onClick={() => setMode('agent')}
                type="button"
              >
                <Bot size={15} />
                Agent 消息
              </button>
            </div>
            <textarea
              className="message-box"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              rows={4}
            />
            <div className="composer-actions">
              <span className="meta-line">
                Session: {mode === 'procurement' ? 'procurement-demo-session' : 'demo-session'} /
                User: Alice Zhang
              </span>
              <button
                className="primary-button"
                disabled={isRunning || message.trim().length === 0}
                onClick={() => void handleRun()}
                type="button"
              >
                {isRunning ? <Loader2 size={16} /> : <Send size={16} />}
                运行
              </button>
            </div>
          </div>

          <div className="response-area ops-response-area">
            {error && <div className="error">{error}</div>}

            {!agentResponse && !displayWorkflow && !error && (
              <div className="empty-state">
                <div>
                  <Layers3 size={32} />
                  <div>等待工作流结果</div>
                </div>
              </div>
            )}

            {agentResponse && (
              <div className="reply">
                <p>{agentResponse.reply}</p>
              </div>
            )}

            {displayWorkflow && <WorkflowCard workflow={displayWorkflow} />}

            {activeActions.length > 0 && (
              <section>
                <h2 className="section-heading">
                  <ShieldAlert size={16} />
                  关联动作
                </h2>
                <div className="action-list">
                  {activeActions.map((action) => (
                    <ActionCard
                      action={action}
                      key={action.action_id}
                      onMutation={(updatedAction) => void handleActionMutation(updatedAction)}
                    />
                  ))}
                </div>
              </section>
            )}
          </div>
        </section>

        <aside className="rail">
          <WorkflowHistory
            isRefreshing={isRefreshing}
            onRefresh={() => void refreshWorkspaceData()}
            onSeed={() => void handleSeedDemo()}
            onSelect={(workflow) => void handleSelectWorkflow(workflow)}
            selectedWorkflowId={selectedWorkflow?.workflow_id}
            isSeeding={isSeeding}
            seedMessage={seedMessage}
            workflows={workflows}
          />
          <ToolRegistry tools={tools} />
          <KnowledgeManager />
          <CitationList citations={activeCitations} />
          <TracePanel steps={activeTrace} auditEvents={activeAuditEvents} />
        </aside>
      </div>
    </main>
  )
}

function WorkflowCard({
  workflow,
}: {
  workflow: WorkflowAnalysisResponse | WorkflowInstance
}) {
  return (
    <section className="workflow-card">
      <div className="workflow-card-header">
        <div>
          <span className="meta-line">{workflow.workflow_id}</span>
          <h2 className="workflow-title">{buildWorkflowTitle(workflow)}</h2>
        </div>
        {'status' in workflow && <span className={`badge ${workflow.status}`}>{workflow.status}</span>}
      </div>

      <div className="ops-main-grid">
        <section>
          <h3 className="section-heading">
            <Database size={15} />
            结构化草稿
          </h3>
          <FieldGrid fields={workflow.draft} />
        </section>

        <section>
          <h3 className="section-heading">
            <CheckCircle2 size={15} />
            审批链
          </h3>
          <div className="approval-chain">
            {workflow.approval_chain.map((step, index) => (
              <div className="approval-step" key={`${step.role}-${index}`}>
                <span className="trace-index">{index + 1}</span>
                <div>
                  <strong>{roleLabel(step.role)}</strong>
                  {step.approver_name && (
                    <span className="approver-meta">
                      {step.approver_name}
                      {step.approver_id ? ` / ID ${step.approver_id}` : ''}
                    </span>
                  )}
                  <span>{step.reason}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section>
        <h3 className="section-heading">
          <ShieldAlert size={15} />
          合规检查
        </h3>
        <div className="compliance-grid">
          {workflow.compliance_results.map((result) => (
            <ComplianceCard key={result.rule_id} result={result} />
          ))}
        </div>
      </section>
    </section>
  )
}

function ComplianceCard({ result }: { result: ComplianceResult }) {
  return (
    <article className="compliance-card">
      <div className="compliance-header">
        <strong>{result.rule_id}</strong>
        <span className={`badge ${result.severity}`}>{result.severity}</span>
      </div>
      <p>{result.message}</p>
      {result.required_fields.length > 0 && (
        <div className="field-chip-row">
          {result.required_fields.map((field) => (
            <span className="field-chip" key={field}>
              {field}
            </span>
          ))}
        </div>
      )}
      <span className="meta-line">{result.suggested_next_step}</span>
    </article>
  )
}

function FieldGrid({ fields }: { fields: Record<string, unknown> }) {
  return (
    <div className="payload-grid">
      {Object.entries(fields).map(([key, value]) => (
        <div className="payload-row" key={key}>
          <span className="payload-key">{key}</span>
          <span className="payload-value">{formatValue(value)}</span>
        </div>
      ))}
    </div>
  )
}

function WorkflowHistory({
  workflows,
  selectedWorkflowId,
  isRefreshing,
  isSeeding,
  seedMessage,
  onRefresh,
  onSeed,
  onSelect,
}: {
  workflows: WorkflowInstance[]
  selectedWorkflowId?: string
  isRefreshing: boolean
  isSeeding: boolean
  seedMessage: string | null
  onRefresh: () => void
  onSeed: () => void
  onSelect: (workflow: WorkflowInstance) => void
}) {
  return (
    <section className="panel rail-section">
      <div className="knowledge-header">
        <h2 className="section-heading">
          <GitBranch size={16} />
          工作流
        </h2>
        <button
          aria-label="生成 Demo 数据"
          className="icon-button"
          disabled={isSeeding}
          onClick={onSeed}
          type="button"
        >
          {isSeeding ? <Loader2 size={15} /> : <Database size={15} />}
        </button>
        <button
          aria-label="刷新工作流"
          className="icon-button"
          disabled={isRefreshing}
          onClick={onRefresh}
          type="button"
        >
          {isRefreshing ? <Loader2 size={15} /> : <RefreshCw size={15} />}
        </button>
      </div>
      {seedMessage && <div className="seed-feedback">{seedMessage}</div>}
      <div className="workflow-list">
        {workflows.length === 0 && (
          <div className="workflow-empty">
            <span>本地库暂无工作流</span>
            <button
              className="secondary-button compact"
              disabled={isSeeding}
              onClick={onSeed}
              type="button"
            >
              {isSeeding ? <Loader2 size={15} /> : <Database size={15} />}
              生成 Demo 数据
            </button>
          </div>
        )}
        {workflows.map((workflow) => (
          <button
            className={`workflow-list-item ${
              selectedWorkflowId === workflow.workflow_id ? 'active' : ''
            }`}
            key={workflow.workflow_id}
            onClick={() => onSelect(workflow)}
            type="button"
          >
            <span>{workflow.summary}</span>
            <span className={`badge ${workflow.status}`}>{workflow.status}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

function ToolRegistry({ tools }: { tools: AgentTool[] }) {
  return (
    <section className="panel rail-section">
      <h2 className="section-heading">
        <Wrench size={16} />
        工具
      </h2>
      <div className="tool-list">
        {tools.map((tool) => (
          <article className="tool-card" key={tool.tool_id}>
            <div className="tool-header">
              <strong>{tool.label}</strong>
              <div className="tool-badges">
                <span className={`badge risk-${tool.risk_level}`}>{tool.risk_level}</span>
                {tool.requires_confirmation && (
                  <span className="badge awaiting_confirmation">confirm</span>
                )}
              </div>
            </div>
            <span className="meta-line">{tool.tool_id}</span>
            <div className="field-chip-row">
              {tool.required_fields.map((field) => (
                <span className="field-chip" key={`${tool.tool_id}-${field}`}>
                  {field}
                </span>
              ))}
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}

function getWorkflowActions(
  workflow: WorkflowAnalysisResponse | WorkflowInstance | null,
) {
  if (workflow !== null && 'proposed_actions' in workflow) {
    return workflow.proposed_actions
  }
  return null
}

function buildWorkflowTitle(workflow: WorkflowAnalysisResponse | WorkflowInstance): string {
  if ('title' in workflow) {
    return workflow.title
  }
  const itemName = formatValue(workflow.draft.item_name)
  const amount = formatValue(workflow.draft.estimated_amount)
  return `采购申请：${itemName} / ${amount} 元`
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '-'
  }

  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(', ') : '-'
  }

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)
}

function roleLabel(role: string): string {
  const labels: Record<string, string> = {
    department_manager: '部门负责人',
    finance_reviewer: '财务复核',
    procurement_reviewer: '采购复核',
    general_manager: '总经理',
  }
  return labels[role] ?? role
}
