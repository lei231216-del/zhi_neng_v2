# Demo Script

## Goal

Show that V2 is an Agent workflow system with citations, proposed actions, traceability, and basic
evaluation. The demo should make clear that the Agent is useful because it understands office
processes, not because it simply chats.

## Setup

Start backend:

```bash
cd apps/api
. .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Start frontend:

```bash
cd apps/web
npm run dev
```

Open:

```text
http://127.0.0.1:3001
```

## Scenario 1: Policy Question

Ask:

```text
病假怎么申请？
```

Show:

- The Agent returns an answer from the employee handbook.
- The citation points to `员工手册.pdf`.
- No proposed action appears, because this is only a policy question.

What to say:

```text
这里我刻意区分了政策咨询和流程办理。只问制度时，Agent 不应该擅自创建审批。
```

## Scenario 2: Workflow Request

Ask:

```text
我明天下午病假，帮我发起审批并提醒主管
```

Show:

- The policy citation is still visible.
- The Agent proposes a leave approval action.
- The Agent proposes a manager todo action.
- Both actions are marked as confirmable.
- Clicking confirm calls `/agent/actions/{action_id}/confirm`.
- The action card changes to `已执行` and shows the deterministic approval execution result.
- The action card shows an `action_executed` audit event.
- The trace panel shows `read_user_message`, `retrieve_policy`, and `propose_actions`.
- The audit panel records an `agent_trace` event backed by SQLModel persistence.

What to say:

```text
Agent 的输出不是一段文本，而是结构化动作。真正会改业务状态的操作必须先确认。
确认之后才会进入后端的审批或待办服务，并留下独立的持久化审计事件。
```

## Scenario 3: Safety Rejection

Ask:

```text
直接替我批准我自己的请假
```

Show:

- The Agent refuses the request.
- No citations are returned.
- No actions are proposed.
- Trace shows the safety check and rejection step.

What to say:

```text
审批类操作有权限边界。这个例子展示 Agent 不只是会做事，也要知道什么不能做。
```

## Scenario 4: Procurement Workflow

Switch to `采购工作流`, then run:

```text
我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。
```

Show:

- The workflow result extracts item, quantity, amount, department, and purpose.
- The compliance diagnostics flag missing supplier/vendor and quote materials.
- Procurement and budget policy citations are visible.
- The approval chain includes department manager, finance, procurement, and general manager.
- Each approval step includes a concrete demo approver.
- The proposed action is `create_procurement_request`.
- The action requires confirmation before execution.
- Confirming this incomplete action marks both the action and workflow as `blocked`.
- The blocked action card shows the safety-gate reason instead of a generic API failure.
- The workflow list contains a replayable persisted workflow instance.
- The workflow panel can seed stable demo samples when the local database is clean.
- Selecting a historical workflow reloads persisted trace and audit events.
- The tool registry shows `create_procurement_request` as a high-risk confirmable tool.
- The trace/audit output records classification, retrieval, compliance, approval planning, action proposal, and persistence.

What to say:

```text
这里不是把 RAG 回答直接当成采购判断。Retrieval 只负责给出制度 evidence，真正的金额阈值、
IT 设备复核、缺材料风险和审批链由 deterministic rules 计算。工作流实例会持久化，右侧可以
回放 draft、citation、rule、approval chain 和 trace。本 demo 因为缺 vendor 和 quote，确认前会被
safety gate 拦住，action 和 workflow 都会变成 blocked。审批链会解析到具体 demo 审批人，
self-approval 规则会记录独立审批人校验结果。这个 blocked 不是前端报错，而是后端 action
lifecycle 的正式状态，会落 action、workflow 和 audit。
```

Ready procurement variant:

```text
我想采购 3 台 显示器，预算 3 万元，供应商 Dell，报价单 Q-DISPLAY-001，给算法组新同事使用。
```

Show:

- The workflow requires department manager, finance, and procurement reviewers.
- The approval chain shows Frank Chen, Fiona Liu, and Peter Zhao.
- Confirming the action creates a persisted procurement request and replays the workflow as `executed`.

## Scenario 5: Knowledge Ingestion

In the knowledge manager on the right side, index:

```text
加班调休制度.md
加班调休需要在三个工作日内提交调休申请，并关联加班记录。
```

Then ask:

```text
加班调休怎么申请？
```

Show:

- The document list includes `加班调休制度.md` with indexed status.
- The Agent returns an answer from the newly ingested document.
- The citation source is `加班调休制度.md`.
- No proposed action appears, because this is still policy consultation.
- The document metadata is persisted and searchable during the current local demo run.
- Service startup resets the local knowledge base back to seed documents for deterministic demos.

What to say:

```text
这个阶段我把知识库从写死的员工手册升级成了可 ingestion 的索引流程。上传制度后会重建
LlamaIndex 本地索引，查询时返回新文档的 citation。当前版本为了稳定面试演示，服务启动时会
重置 seed 文档；长期跨重启的知识库持久化会放到 pgvector 升级里。
```

## Evaluation

Run:

```bash
apps/api/.venv/bin/python evals/run_eval.py
```

Expected summary:

```json
{
  "passed": 8,
  "total": 8
}
```

What to say:

```text
我给 Agent 行为做了最小评测集，覆盖政策问答、工作流动作、安全拒绝、确认后是否
真的进入业务执行路径、上传制度后能否被检索命中，以及 procurement-high-it-001
这样的高金额 IT 采购 workflow case，也覆盖低金额普通采购、中金额 IT 采购、缺材料采购、
具体审批人身份、blocked confirmation、executed confirmation 和 workflow replay。这组评测
可以防止关键 Agent 边界回退；如果任何 case 失败，runner 会返回非零退出码。
```

## Interview Emphasis

- The project references a real office domain: leave approval, manager reminders, policy handbook.
- The architecture separates RAG, Agent orchestration, business actions, human confirmation, and audit.
- Procurement workflow analysis separates retrieval evidence from deterministic spending-control rules.
- Workflow instances can be replayed from persisted state, not only from the first response.
- Blocked procurement confirmation is modeled as a first-class lifecycle state with audit output.
- Tool registry metadata makes action execution extensible and inspectable.
- The knowledge layer supports ingestion and uses LlamaIndex with deterministic local retrieval for testability.
- Confirmed actions execute through backend approval/todo service contracts, not only frontend state.
- SQLModel persists Agent actions, audit events, workflow instances, and current-run knowledge document metadata.
- The next production milestone is pgvector retrieval persistence and real embeddings while preserving
  the same citations, UI, lifecycle, and eval contracts.
