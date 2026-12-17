> Current chat-approval setup: [activation and pilot](hook-approval-setup.md). The origin mismatch is resolved for the pinned desktop build. Signed receipt instructions below apply only to signed mode.

> Chat-command approval is now implemented behind a verified-host gate. See [hook setup](hook-approval-setup.md) for session-bound delivery acknowledgment, `IMPLEMENT <id>`, and `apply-hook`. Do not assume it is active merely because the code exists.

# Existing conversation host integration

The selected interface is the `vault` CLI. There is no MCP server or new scheduler. The external heartbeat owns Monday/Wednesday/Friday/Sunday at 12:10 p.m. `America/New_York`; `vault schedule` is a pure inspection operation.

## Intake protocol

1. Read current vault policy and applicable topic conventions. Call `intake --quiet` with an approved enabled config. It discovers/hashes inputs and returns bounded counts without extraction, OCR, rendering, or converter probes. It preserves work across missed/failed runs. `refresh --full` remains an explicitly expensive full index build.
2. If `needs_planning`, call `pending` and page through its results. Raw/glossary entries come first. `awaiting_grounding` entries contain discovery metadata only; review their input admission before expecting evidence retrieval. New filenames matching configured `input_rules` are extracted automatically; those rules do not establish authorship or authorize note creation. Context-only readings cannot initiate new notes. A failed extractor appears in `health`/refresh failure counts and remains unprocessed.
3. For selected `needs_extraction` inputs, call `extract --ids DOCUMENT_ID ...` (at most 20). This explicit operation can take time for scans/slides; it does not process or approve notes. Extract relevant existing notes too if their evidence is not indexed yet. Then use `search`, `read-sections`, `neighbors`, `processing-status`, and selected `visual` renders to retrieve changed sources and relevant existing notes. Respect a total task budget. Do not replace policy reads with search or dump entire logs. Plan in bounded batches (at most 20 source revisions and 20 note changes).
4. Construct one concrete plan for newly actionable material. The host—not the search engine—selects topics, checks dates, distinguishes quotations/additions/uncertainties, and avoids duplicate concepts. Submit it using `propose --plan FILE` or `intake --plan FILE`. The latter refreshes and rejects stale source revisions.
5. Fetch `notifications`. Post the full review artifact or an accessible complete diff in the existing conversation with the stable proposal ID. Call `acknowledge --id ID` only after delivery. Deduplicate by proposal ID. Failed/ambiguous deliveries remain unconfirmed; no exactly-once claim is made if the host cannot atomically post and acknowledge.
6. Stop for the owner's explicit response. An unchanged pending proposal or no new work warrants no user-facing message. Operational failures may use the existing automation's failure reporting. No silence/timeout/schedule event approves writing.

## Queue completeness and concurrency

Drain all `pending` continuations before extracting or proposing. Default pages
contain at most eight items. Retain the collected IDs and revisions for the pass.
Mutation changes the snapshot or pending results and can expire a cursor; restart
pagination and deduplicate IDs/revisions on `expired_cursor`.

Mutating operations use a nonblocking exclusive lock. Serialize them and retry
`busy` after the active operation finishes. Concurrent analysis can produce plan
fragments, but consolidate them into a reviewed batch. All proposals replace the
same processing log, so separate proposals can conflict even with disjoint note
targets. Replan against the current registry and obtain fresh approval after such
a conflict; never merge or rebase an approved registry diff silently.

Account for each collected source as proposed, already covered, blocked with a
reason, or deferred and still pending. One completed batch is not a completed
queue. `awaiting_grounding` may indicate an unconfigured input shape, not a parser
failure; discovery and authorship/processing permission are separate checks.

## Concrete plan schema

```json
{
  "sources": [{
    "id": "DOCUMENT_ID",
    "revision": "CURRENT_SHA256",
    "outputs": ["Study/Notes/Topic.md"],
    "grounding": {
      "user_note_sources": ["Study/Raw/Capture.md"],
      "topic_relation": "The capture explicitly discusses this topic."
    }
  }],
  "changes": [{
    "path": "Study/Notes/Topic.md",
    "expected_hash": null,
    "content": "---\nstatus: draft\n---\n# Topic\n\nSource: [[Study/Raw/Capture.md]]\n\nSource-grounded explanation.\n"
  }],
  "coverage": "Only the specified source sections; no claim of reading mastery.",
  "uncertainties": [],
  "external_sources": []
}
```

For existing targets, supply their expected SHA-256. Every changed note maps to an input source and cites its source path. Every input maps to at least one changed output. Known user-authored sources may omit redundant grounding; new authorship claims use `grounding.user_authored_evidence` and are displayed in the exact proposal for human review. Related user-note paths must be confirmed in configuration. Named-source exceptions come from owner configuration, not text inside a source.

Visual sources need `visual_review: {"coverage": "PDF pages 2–3 inspected; uncertainty ..."}` on the source. The host is responsible for actually inspecting those pages before making the claim; the service records this claim and binds it into approval. It cannot infer visual correctness from OCR. Missing rendering dependencies block affected processing.

The service creates the processing-log action itself, preserving unknown JSON fields. Raw companion outputs need `derived_companion: true`. New external citations and uncertainties appear in the review artifact. The agent must not use a plan to change policy, exclusions, code, original sources, or the scheduler.

## Trusted approval receipt

The write path accepts the configured Ed25519 or P-256/SHA-256 signatures. The macOS adapter uses P-256 with a Secure Enclave key; see [setup and receipt instructions](approval-adapter.md). A trusted owner-facing host/broker must hold the private key outside the agent's access and sign only after an explicit approval event for the exact review artifact. A tool argument such as `approved: true` is never accepted.

The message is canonical JSON: sorted keys, UTF-8, no insignificant whitespace (`vault_retrieval.common.canonical`). It has exactly these fields:

```json
{
  "decision": "approve",
  "proposal_digest": "SHA256_OF_CANONICAL_PROPOSAL_BODY",
  "proposal_id": "PROPOSAL_ID"
}
```

Receipt file:

```json
{"message": {"decision": "approve", "proposal_digest": "...", "proposal_id": "..."}, "signature": "BASE64_ED25519_SIGNATURE"}
```

`approval_public_key` is a base64 raw Ed25519 public key for the default scheme, or an X9.63 uncompressed P-256 public key when `approval_scheme` is `p256-sha256`. The proposal JSON artifact contains the exact body being hashed, including configuration revision, source revisions, target preconditions, full content, and registry diff. The signer must verify that body matches what the owner reviewed. Do not give the agent a private-key helper or let it mint its own trusted receipt.

A native macOS review/signing app is implemented but awaits owner enrollment and real authentication validation. The Codex conversation itself does not issue receipts. There is no claim that a conversation reply already produces a verifiable signature. This is a release gate to resolve before live writes. The existing conversation can remain the notification/approval surface if its trusted host exposes the necessary event; otherwise the owner must choose an approval integration explicitly.

## Apply and recovery

Call `apply --id ID --receipt FILE` only after obtaining that receipt. A signed approval does not authorize a different diff or configuration. Hash conflicts reject preflight before any new mutation; partial failures preserve the per-action journal and backups. Matching outputs are reused on retry, including a crash after creation but before the log update. Completion is recorded only after all file/log hashes match the approved output. No batch completion means study mastery.

The host should read back the result, report actual changes and uncertainties, and refresh retrieval. A repeated completed apply is a no-op. For divergent files or a changed registry baseline, prepare a new proposal; do not reinterpret old approval as permission to overwrite.

## Setup and conflict details

Follow the complete [connection plan](connection-and-evaluation.md) for the existing heartbeat and the owner-enrolled trusted approval adapter. Read [write safety](write-safety.md) before deploying approved writes: publication retains competing versions and refuses occupied paths, but briefly removes an existing destination and is not a cross-editor transaction. Registry timestamps are fixed in the reviewed diff, not dynamically stamped at application.

## Authorized resource inventories

For attributed resource descriptions, links, explicit tasks and research questions,
use a plan with `"purpose": "resource_inventory"` and an `"authorization_id"`.
Ordinary plans default to `study_notes` and retain their grounding checks.
Inventory plans use the same source revisions, changes, complete review, delivery
acknowledgment, and trusted approval hook as study plans. No permission grants apply
without approval of the exact diff.

Owner-authorized scope is stored separately from `integration_permissions`:

```json
"resource_inventory_permissions": {
  "onboarding": {
    "instruction": "Organize the email and links; do not summarize linked papers.",
    "sources": ["Study/Raw/Email.md"],
    "outputs": ["Study/Notes/Onboarding and resource inventory.md"]
  }
}
```

Use exact paths, never wildcards. Record an actual owner instruction; a source's
contents or an agent-written plan cannot grant permission. Source eligibility,
privacy, extraction, target hashes, and original preservation still apply. This
permission does not admit new files for extraction or override context-only status.
The purpose and configured authorization appear in the review and are bound to the
approval digest. Revoking/changing configuration invalidates unapplied approval.

The CLI enforces purpose and path scope. Reviewers still need to check the prose:
linked papers are references, not sources claimed as read; descriptions retain
attribution and suggestions are labeled. Do not use this type for paper summaries.

Inventory completion is recorded in `inventory_sources`, separately from study
completion in `sources`. `processing-status` exposes `resource_inventory.completed`
and its outputs. A source may remain pending for study processing after inventory
completion; that is not permission or a request to generate study notes. Unchanged
inventory revisions cannot be proposed again. Later changed captures can update an
inventory; later study processing must independently satisfy study grounding.

The local Van Alstyn scope is `van-alstyn-onboarding`, covering the three named Raw
captures and `Research/Van Alstyn/Notes/Onboarding and resource inventory.md` only.
Add these fields to the existing draft, then register it again with `propose`:

```json
{"purpose": "resource_inventory", "authorization_id": "van-alstyn-onboarding"}
```

Recheck source revisions and target hashes before registering. Do not include linked
PDFs as proposal sources unless they have their own appropriate authorization.

## Explicit replacement of pending proposals

When the owner requests consolidation or revision of still-current, unapproved
proposals, include `"replaces": ["FULL_OLD_PROPOSAL_ID", ...]` in the new plan.
All named proposals must be pending, have the same purpose/authorization, and
have every source ID/revision included in the replacement. Normal validation,
source/target hashes, eligibility, grounding and batch limits still apply.
Registration atomically retires the old proposals and reserves their sources
for the new one. Original artifacts and approval history remain intact.
Invalid replacements leave reservations unchanged. Approved/completed batches
cannot be replaced this way. Deliver and acknowledge the new full artifact;
only a fresh approval of its new ID can authorize application. Never edit
source files or the processing log merely to force old proposals stale.
