import { z } from 'zod'
import type {
  AgentResponse,
  AuditEvent,
  AuditSessionEvents,
  AgentTool,
  DemoSeedResult,
  KnowledgeDocumentSummary,
  ProposedAction,
  WorkflowAnalysisResponse,
  WorkflowInstance,
} from './types'

const citationSchema = z.object({
  document_name: z.string(),
  chunk_id: z.string(),
  quote: z.string(),
})

const traceStepSchema = z
  .object({
    step: z.string(),
    status: z.enum(['success', 'failed', 'pending']),
    count: z.number().optional(),
    user_id: z.number().optional(),
  })
  .catchall(z.unknown())

const auditEventSchema = z.object({
  session_id: z.string(),
  event_type: z.string(),
  actor_id: z.number().nullable().optional(),
  payload: z.record(z.unknown()),
  created_at: z.string(),
})

const proposedActionSchema = z.object({
  action_id: z.string(),
  session_id: z.string(),
  action_type: z.enum([
    'create_todo',
    'create_leave_approval',
    'create_procurement_request',
  ]),
  summary: z.string(),
  payload: z.record(z.unknown()),
  requires_confirmation: z.boolean(),
  status: z.enum(['proposed', 'executed', 'rejected', 'blocked']),
  execution_result: z.record(z.unknown()).nullable().optional(),
  audit_event: auditEventSchema.nullable().optional(),
})

const agentResponseSchema = z.object({
  session_id: z.string(),
  reply: z.string(),
  rag_answer: z.object({
    question: z.string(),
    answer: z.string(),
    citations: z.array(citationSchema),
  }),
  proposed_actions: z.array(proposedActionSchema),
  trace: z.array(traceStepSchema),
  audit_events: z.array(auditEventSchema).optional(),
})

const knowledgeDocumentSummarySchema = z.object({
  document_id: z.string(),
  filename: z.string(),
  status: z.literal('indexed'),
  chunk_count: z.number(),
  created_at: z.string(),
})

const complianceResultSchema = z.object({
  rule_id: z.string(),
  severity: z.enum(['pass', 'warning', 'block']),
  message: z.string(),
  evidence: z.array(z.string()),
  required_fields: z.array(z.string()),
  suggested_next_step: z.string(),
})

const approvalStepSchema = z.object({
  role: z.string(),
  reason: z.string(),
  approver_id: z.number().nullable().optional(),
  approver_name: z.string().nullable().optional(),
})

const workflowBaseSchema = z.object({
  workflow_id: z.string(),
  workflow_type: z.literal('procurement_request'),
  session_id: z.string(),
  user_id: z.number(),
  draft: z.record(z.unknown()),
  rag_answer: z.object({
    question: z.string(),
    answer: z.string(),
    citations: z.array(citationSchema),
  }),
  citations: z.array(citationSchema),
  compliance_results: z.array(complianceResultSchema),
  approval_chain: z.array(approvalStepSchema),
  trace: z.array(traceStepSchema),
})

const workflowAnalysisResponseSchema = workflowBaseSchema.extend({
  proposed_actions: z.array(proposedActionSchema),
  audit_events: z.array(auditEventSchema).optional(),
})

const workflowInstanceSchema = workflowBaseSchema.extend({
  status: z.enum(['awaiting_confirmation', 'executed', 'rejected', 'blocked']),
  title: z.string(),
  summary: z.string(),
  proposed_action_ids: z.array(z.string()),
  proposed_actions: z.array(proposedActionSchema),
  created_at: z.string(),
  updated_at: z.string(),
})

const agentToolSchema = z.object({
  tool_id: z.string(),
  label: z.string(),
  description: z.string(),
  required_fields: z.array(z.string()),
  requires_confirmation: z.boolean(),
  risk_level: z.enum(['low', 'medium', 'high']),
})

const demoSeedResultSchema = z.object({
  seeded_workflows: z.number(),
  workflow_ids: z.array(z.string()),
})

const auditSessionEventsSchema = z.object({
  session_id: z.string(),
  events: z.array(auditEventSchema),
})

const DEMO_USER_ID = 1

export async function sendAgentMessage(message: string): Promise<AgentResponse> {
  const response = await fetch('/api/agent/message', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: 'demo-session', user_id: DEMO_USER_ID, message }),
  })

  if (!response.ok) {
    throw new Error(`Agent request failed: ${response.status}`)
  }

  return agentResponseSchema.parse(await response.json())
}

export async function analyzeProcurementWorkflow(
  message: string,
): Promise<WorkflowAnalysisResponse> {
  const response = await fetch('/api/workflows/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: 'procurement-demo-session', user_id: 1, message }),
  })

  if (!response.ok) {
    throw new Error(`Workflow analysis failed: ${response.status}`)
  }

  return workflowAnalysisResponseSchema.parse(await response.json())
}

export async function listWorkflows(): Promise<WorkflowInstance[]> {
  const response = await fetch('/api/workflows', {
    method: 'GET',
  })

  if (!response.ok) {
    throw new Error(`Workflow list failed: ${response.status}`)
  }

  return z.array(workflowInstanceSchema).parse(await response.json())
}

export async function listAgentTools(): Promise<AgentTool[]> {
  const response = await fetch('/api/agent/tools', {
    method: 'GET',
  })

  if (!response.ok) {
    throw new Error(`Agent tools list failed: ${response.status}`)
  }

  return z.array(agentToolSchema).parse(await response.json())
}

export async function seedDemoWorkspace(): Promise<DemoSeedResult> {
  const response = await fetch('/api/demo/seed', {
    method: 'POST',
  })

  if (!response.ok) {
    throw new Error(`Demo seed failed: ${response.status}`)
  }

  return demoSeedResultSchema.parse(await response.json())
}

export async function listSessionAuditEvents(
  sessionId: string,
): Promise<AuditEvent[]> {
  const response = await fetch(
    `/api/audit/sessions/${encodeURIComponent(sessionId)}/events`,
    {
      method: 'GET',
    },
  )

  if (!response.ok) {
    throw new Error(`Audit event list failed: ${response.status}`)
  }

  const parsed: AuditSessionEvents = auditSessionEventsSchema.parse(await response.json())
  return parsed.events
}

export async function confirmAgentAction(actionId: string): Promise<ProposedAction> {
  return mutateAgentAction(actionId, 'confirm')
}

export async function rejectAgentAction(actionId: string): Promise<ProposedAction> {
  return mutateAgentAction(actionId, 'reject')
}

async function mutateAgentAction(
  actionId: string,
  operation: 'confirm' | 'reject',
): Promise<ProposedAction> {
  const response = await fetch(
    `/api/agent/actions/${encodeURIComponent(actionId)}/${operation}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ user_id: DEMO_USER_ID }),
    },
  )

  if (!response.ok) {
    throw new Error(`Agent action ${operation} failed: ${response.status}`)
  }

  return proposedActionSchema.parse(await response.json())
}

export async function listKnowledgeDocuments(): Promise<KnowledgeDocumentSummary[]> {
  const response = await fetch('/api/knowledge/documents', {
    method: 'GET',
  })

  if (!response.ok) {
    throw new Error(`Knowledge document list failed: ${response.status}`)
  }

  return z.array(knowledgeDocumentSummarySchema).parse(await response.json())
}

export async function ingestKnowledgeDocument(input: {
  filename: string
  text: string
}): Promise<KnowledgeDocumentSummary> {
  const response = await fetch('/api/knowledge/documents', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })

  if (!response.ok) {
    throw new Error(`Knowledge document ingest failed: ${response.status}`)
  }

  return knowledgeDocumentSummarySchema.parse(await response.json())
}
