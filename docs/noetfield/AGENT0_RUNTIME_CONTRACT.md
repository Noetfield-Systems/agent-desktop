# AGENT0 runtime contract

This document defines how AGENT0 workers should invoke the existing agent-desktop runtime. It does not change the CLI or MCP protocol. The source code, command help, platform skills, and [JSON output contract](../json-output.md) remain authoritative when behavior changes.

## Runtime boundary

- **agent-desktop** observes and operates native desktop applications through operating-system accessibility APIs.
- **AGENT0** assigns missions, identifies workers, grants task authority, selects tool access, manages retries, and decides whether the mission is complete.
- The worker must not treat an agent-desktop success envelope as proof that the requested business outcome occurred. It must independently observe the result.

Do not embed an LLM, browser DOM automation, or mission scheduler in agent-desktop.

## Integration ownership and current compatibility

This section describes the intended Noetfield use of this runtime. It does not transfer ownership of a worker, MCP server, scheduler, lease, or dispatch path to AGENT0.

- **agent-desktop** owns native desktop mechanics, its local CLI/MCP server, platform adapters, and the command/result contract.
- **MCP Foundry** owns Noetfield's connector catalog, external MCP configuration, scoped tool selection, and provider connection evidence.
- **Company OS / Governor-NAC / native AgentOS / Runway** own permitted work admission, native identity and assignment, job execution, worker lifecycle, and receipts.
- **AGENT0** owns mission prompt coordination, approved scope references, report/evidence links, and reconciliation. It does not host an MCP server, launch workers, create leases, or become the desktop execution runtime.
- **Founder and native source owners** retain task authority, permission decisions, source-code, CI, and release ownership.

The current MCP Foundry external-MCP engine does not directly accept this server: it supports remote HTTPS Streamable HTTP only, does not launch local `stdio` processes, and only imports provider-declared read-only external tools. agent-desktop currently exposes MCP over local `stdio` and includes state-changing desktop actions. A direct Foundry import is therefore **not implemented or compatible at this audit**.

Do not expose a desktop-control HTTP endpoint, tunnel, public listener, or unrestricted remote debugging port as a workaround. A future remote-host design needs a separately reviewed, authenticated, user-consented host bridge and an owner-approved write-capability model. Until then, use the stdio server only from an already-authorized MCP host that runs on the same interactive OS session as the target desktop, where that host/runtime explicitly supports local stdio servers.

The basic local MCP-host configuration is:

```json
{
  "mcpServers": {
    "agent-desktop": {
      "command": "agent-desktop",
      "args": ["mcp"]
    }
  }
}
```

This is a **local MCP-client configuration example**, not an AGENT0 or MCP Foundry configuration. Keep the server headless. Do not add `--headed` globally. A server started with global headed permission expands the input paths available to every tool call in that server process.

Use `--read-only` for an observation-only worker. A worker that mutates state must receive a separately authorized, write-capable local runtime configuration. MCP tool discovery is not permission.

## Worker and session isolation

The **native execution owner** must give every independently scheduled worker a separate MCP process and desktop session. AGENT0 records the contract and evidence references; it does not start or supervise these processes.

1. The authorized native runtime provisions the worker on a host that can reach the intended interactive desktop session.
2. That runtime starts a dedicated `agent-desktop mcp` process and scopes it to one worker's lifetime.
3. The worker calls `desktop_session_start` and retains the resulting session identity for the task.
4. Observations, actions, waits, and verification reads stay in that process and session. Refs must never cross worker boundaries.
5. The worker calls `desktop_session_end` during normal cleanup, then the native runtime exits the MCP process.
6. On cancellation or process failure, the native runtime records the abandoned execution and provisions a fresh process/session before any resumption. It never reuses refs from the abandoned process.
7. If several workers share one interactive desktop, their multi-step mutations must still be serialized. Separate sessions do not make simultaneous physical input safe or a multi-command workflow atomic.

Refs are qualified by snapshot and belong to the session that created them. Never pass refs between workers. Give each worker an independent snapshot store so one worker cannot evict another worker's snapshots.

The optional `--agent-id` identifies a cursor in multi-agent cursor mode. It is not a session id and does not isolate snapshots. Use a stable worker identity for cursor presentation only when the multi-agent cursor is intentionally enabled.

## Preflight

Before a worker begins desktop work:

1. Run `agent-desktop version` and record the binary version.
2. Run `agent-desktop status` and verify the platform, supported surfaces, permission state, and state-root privacy result.
3. Read the platform skill returned by `agent-desktop skills get platform` when setup or a platform-specific behavior matters.
4. Stop when a required permission is missing or the state root is not private. Report the prescribed fix; do not change permissions, erase state, or open a permission prompt without user authorization.
5. Keep the binary version and skill version aligned. Do not let a worker use stale command instructions after an upgrade.

Platform prerequisites differ:

| Platform | Required environment |
|---|---|
| macOS | Accessibility permission for the launching app; Screen Recording permission for capture. |
| Windows | An interactive desktop session and an integrity level that can access the target. |
| Linux | The target desktop session and a reachable AT-SPI accessibility bus. Some operations also depend on the compositor and portal setup. |

A successful preflight does not prove that every application surface is accessible.

## Default action policy

- Use strict headless behavior by default.
- Never add `--headed` automatically after a refusal, timeout, or recovery suggestion.
- If an operation requires visible focus, cursor movement, physical input, or a user consent dialog, stop and escalate for explicit authorization.
- Use semantic refs rather than coordinates when an accessible target exists.
- Prefer `check` and `uncheck` over `toggle` or `click` when the desired state is known.
- Use `set-value` for whole-value replacement and `type` only when insertion at the caret is required and the platform policy permits it.
- Use `close-app --force` only after the user explicitly accepts losing unsaved work.
- Do not request `launch --cdp` by default. It opens an unauthenticated local DevTools port that can let other local processes control the app's web contents.

The AGENT0 policy layer must distinguish read-only workers from workers allowed to mutate application state. agent-desktop's `--read-only` mode is the server-level option for observation-only access; task authorization and approval still belong to AGENT0.

## Observe, act, and verify

Every state-changing task follows this loop:

1. **Observe.** Take a fresh snapshot or use `find` to locate the intended control. Read `data.complete`; an incomplete observation is not evidence that an element is absent.
2. **Resolve.** Use only a ref from this worker's current session and the observation that produced it.
3. **Act.** Perform one semantic action, or a short batch whose steps are already known and safe.
4. **Verify.** Take a fresh snapshot or use a condition-based `wait` to confirm the requested state. A field value alone may not prove that the application committed or saved the change.
5. **Record.** Store a concise result with the command outcome, verification observation, binary version, and worker/session identity. Do not store private desktop content in public logs.

Use `wait` predicates instead of fixed sleeps. When a popup, menu, sheet, or alert appears, observe that surface before operating on the window behind it.

### Batch rules

- Batch only steps whose targets and arguments are already known.
- Inspect every step's `ok` value. An outer batch `ok: true` does not mean all entries succeeded.
- For lifecycle events, put the triggering action and event wait in the same batch so the wait captures its baseline before the action.
- Do not put passwords, tokens, or other secrets into batch JSON.

## Error and retry policy

Read the structured error, disposition, and recovery fields. Retry only when `error.disposition.retry` is exactly `safe`.

- `STALE_REF`: take a new observation in the same worker session and resolve a new ref.
- `SNAPSHOT_NOT_FOUND`: check session scope before taking a replacement observation.
- `AMBIGUOUS_TARGET`: gather enough evidence to select one target; never pick the first candidate arbitrarily.
- `TIMEOUT` or `ACTION_FAILED` with unknown or possibly delivered input: inspect current state before deciding what to do. Do not repeat the action blindly.
- `POLICY_DENIED` or `PERM_DENIED`: stop and follow the explicit authorization or setup path. Do not switch to headed mode to recover.
- A timed-out event wait whose baseline was already captured is not automatically safe to repeat; check current state instead.

The orchestrator must distinguish `not_delivered`, `delivered_unverified`, and `delivery_uncertain`. A possibly delivered action is not a safe retry.

## Secret and private-data handling

Snapshots, clipboard results, screenshots, traces, command output, and debug artifacts can contain private desktop content.

- Do not upload raw desktop evidence to public repositories, issues, PRs, chat logs, or third-party telemetry.
- Keep traces and diagnostic artifacts in a private directory with restrictive permissions and a defined retention period.
- Do not log raw text field values, clipboard contents, screenshot payloads, or process arguments containing secrets.
- Use a dedicated stdin path for secret-bearing CLI operations. The documented `--stdin` behavior keeps text out of process arguments; it does not automatically redact later observations or screenshots.
- MCP tool arguments and batch JSON are not a secure secret transport. If the orchestrator cannot deliver a secret through a private stdin channel, stop and request an approved secure path rather than placing the secret in a tool argument.
- A password-role field is withheld by the runtime, but a visually masked field may not be marked secure by the application. Treat all observations as sensitive.

## Concurrency

- Independent read-only observations may run in parallel.
- Desktop input is serialized by the runtime's interaction lease, but the lease does not make a multi-command workflow atomic.
- Serialize multi-step mutations that touch the same window or application state.
- Do not infer that two independent worker sessions make concurrent physical input safe for a shared desktop. The runtime arbitrates input; AGENT0 owns task-level ordering.

## Cleanup and evidence

On normal completion, cancellation, or unrecoverable error:

1. Stop issuing new desktop actions.
2. Re-observe when needed to determine whether an in-flight action may have landed.
3. End the worker session and stop its MCP process.
4. Keep only the minimum private trace needed for audit or debugging.
5. Record the final state as one of: verified success, verified failure, incomplete/unknown, or blocked on user authorization.

Never mark a task complete solely because the process exited with code zero or the MCP call returned an outer success envelope.

## Initial acceptance tests

The first AGENT0 integration must demonstrate:

- Two workers receive distinct MCP processes, sessions, and snapshot stores.
- A ref produced by worker A is rejected or unavailable to worker B.
- A read-only worker cannot mutate desktop state.
- A mutating worker starts headless and cannot self-enable headed mode.
- A state-changing command is followed by an independent verification read.
- A possibly delivered action is not retried automatically.
- A secret is not present in MCP arguments, batch payloads, logs, or process arguments.
- A cancelled worker is cleaned up and cannot leak its session into a later task.
- The run record identifies the binary version, platform, worker, session, command result, and verification result without exposing desktop content.
