export type Citation = {
  document_name: string
  chunk_id: string
  quote: string
}

export type KnowledgeDocumentSummary = {
  document_id: string
  filename: string
  status: 'indexed'
  chunk_count: number
  created_at: string
}

export type ProposedAction = {
  action_id: string
  session_id: string
  action_type: 'create_todo' | 'create_leave_approval' | 'create_procurement_request'
  summary: string
  payload: Record<string, unknown>
  requires_confirmation: boolean
  status: 'proposed' | 'executed' | 'rejected' | 'blocked'
  execution_result?: Record<string, unknown> | null
  audit_event?: AuditEvent | null
}

export type AgentTraceStep = {
  step: string
  status: 'success' | 'failed' | 'pending'
  count?: number
  user_id?: number
  workflow_type?: string
  missing_fields?: string[]
  citation_count?: number
  rule_count?: number
  approval_count?: number
}

export type AuditEvent = {
  session_id: string
  event_type: string
  actor_id?: number | null
  payload: {
    step_count?: number
    steps?: AgentTraceStep[]
    [key: string]: unknown
  }
  created_at: string
}

export type AgentResponse = {
  session_id: string
  reply: string
  rag_answer: {
    question: string
    answer: string
    citations: Citation[]
  }
  proposed_actions: ProposedAction[]
  trace: AgentTraceStep[]
  audit_events?: AuditEvent[]
}

export type ComplianceResult = {
  rule_id: string
  severity: 'pass' | 'warning' | 'block'
  message: string
  evidence: string[]
  required_fields: string[]
  suggested_next_step: string
}

export type ApprovalStep = {
  role: string
  reason: string
  approver_id?: number | null
  approver_name?: string | null
}

export type WorkflowInstance = {
  workflow_id: string
  session_id: string
  user_id: number
  workflow_type: 'procurement_request'
  status: 'awaiting_confirmation' | 'executed' | 'rejected' | 'blocked'
  title: string
  summary: string
  draft: Record<string, unknown>
  rag_answer: {
    question: string
    answer: string
    citations: Citation[]
  }
  citations: Citation[]
  compliance_results: ComplianceResult[]
  approval_chain: ApprovalStep[]
  proposed_action_ids: string[]
  proposed_actions: ProposedAction[]
  trace: AgentTraceStep[]
  created_at: string
  updated_at: string
}

export type WorkflowAnalysisResponse = {
  workflow_id: string
  workflow_type: 'procurement_request'
  session_id: string
  user_id: number
  draft: Record<string, unknown>
  rag_answer: {
    question: string
    answer: string
    citations: Citation[]
  }
  citations: Citation[]
  compliance_results: ComplianceResult[]
  approval_chain: ApprovalStep[]
  proposed_actions: ProposedAction[]
  trace: AgentTraceStep[]
  audit_events?: AuditEvent[]
}

export type AgentTool = {
  tool_id: string
  label: string
  description: string
  required_fields: string[]
  requires_confirmation: boolean
  risk_level: 'low' | 'medium' | 'high'
}

export type DemoSeedResult = {
  seeded_workflows: number
  workflow_ids: string[]
}

export type AuditSessionEvents = {
  session_id: string
  events: AuditEvent[]
}
