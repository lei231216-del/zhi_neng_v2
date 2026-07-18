import { z } from 'zod'
import type { AgentResponse } from './types'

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

const proposedActionSchema = z.object({
  action_type: z.enum(['create_todo', 'create_leave_approval']),
  summary: z.string(),
  payload: z.record(z.unknown()),
  requires_confirmation: z.boolean(),
})

const auditEventSchema = z.object({
  session_id: z.string(),
  event_type: z.string(),
  payload: z.record(z.unknown()),
  created_at: z.string(),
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
