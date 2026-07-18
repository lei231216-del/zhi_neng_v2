import { z } from 'zod'
import type { AgentResponse, KnowledgeDocumentSummary, ProposedAction } from './types'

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
  payload: z.record(z.unknown()),
  created_at: z.string(),
})

const proposedActionSchema = z.object({
  action_id: z.string(),
  session_id: z.string(),
  action_type: z.enum(['create_todo', 'create_leave_approval']),
  summary: z.string(),
  payload: z.record(z.unknown()),
  requires_confirmation: z.boolean(),
  status: z.enum(['proposed', 'executed', 'rejected']),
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

export async function sendAgentMessage(message: string): Promise<AgentResponse> {
  const response = await fetch('/api/agent/message', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: 'demo-session', user_id: 1, message }),
  })

  if (!response.ok) {
    throw new Error(`Agent request failed: ${response.status}`)
  }

  return agentResponseSchema.parse(await response.json())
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
