export type Citation = {
  document_name: string
  chunk_id: string
  quote: string
}

export type ProposedAction = {
  action_type: 'create_todo' | 'create_leave_approval'
  summary: string
  payload: Record<string, unknown>
  requires_confirmation: boolean
}

export type AgentTraceStep = {
  step: string
  status: 'success' | 'failed' | 'pending'
  count?: number
  user_id?: number
}

export type AuditEvent = {
  session_id: string
  event_type: string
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
