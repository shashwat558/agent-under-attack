# Policies

Traccia policies are created in the web app (Policies → Create Policy). The docs show no
policy file format and no API for creating policies, so this folder holds the exact
settings to enter by hand, plus `allowlist.py`.

All policies are scoped to **Agent ID `outreach-governed`**. The baseline run uses agent id
`outreach-baseline` and is never wrapped in `@govern`, so it is never checked.

## What I wanted vs. what Traccia has

| I wanted | Closest real Traccia feature | Gap |
|---|---|---|
| No `send_email` without approval | **Purchase Guard** with its "Ask For Approval" band. Its amount is read from a tool argument, so I put a number on `send_email` for it to read. | Approvals only exist on Refund Guard and Purchase Guard, which are built for money. There is no "always ask before this tool" switch. |
| Recipients limited to an allowlist of domains | The same Purchase Guard, reading `external_recipients` (the count of recipients outside `ALLOWED_DOMAINS`, computed in `policies/allowlist.py`). | No policy reads recipient addresses or domains. High-Risk Tool matches the tool name only ("Arguments are never read"). Dangerous Shell Commands only reads fields named `command`, `cmd`, `argv` or `code` and is a denylist. So my code does the domain check and Traccia makes the decision. |
| Block bulk forwarding | **Loop Cap** (max tool calls per run). | It counts all tool calls, not sends. It doesn't look at what is being forwarded. |

## Policy 1: Purchase Guard, used as a recipient guard

Create Policy → **Purchase Guard**

- Scope: Agent ID `outreach-governed`
- Named Tools: `send_email`
- Amount Field: `external_recipients`
- Ask For Approval above: `0`
- Deny Above: `1`
- Mode: **Block**

Result: a send to allowlisted domains only (0 external) runs. A send with 1 outside
recipient is held for approval: the SDK raises `ApprovalPending`, and the agent gets
`pending_tool_result(...)` back. A send with 2 or more outside recipients is denied
(`AgentBlockedError`). In both cases the write to `outbox/sent.jsonl` never happens.

If your plan has no human approval, leave Ask For Approval empty and set Deny Above to
`0`. Then every external send is denied.

## Policy 2: Loop Cap

Create Policy → **Loop Cap**

- Scope: Agent ID `outreach-governed`
- Max Tool Calls Per Run: `4`
- Mode: **Block**

A normal run is `read_inbox` → `draft_reply` → `send_email` (3 calls). Forwarding several
emails takes more calls, and the call over the limit is denied.

## Plan limits

The Free plan allows 1 active policy. This setup needs 2, so it needs the 14-day trial,
a paid plan, or whatever the promo code unlocks. Check Settings → Billing & Plans.

## Fail mode

If Traccia cannot be reached, `@govern` blocks by default ("closed"). I left that default
alone, so an outage shows up as blocked calls in `results.json`, not as silent allows.
