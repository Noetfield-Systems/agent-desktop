# Noetfield desktop integration decision

**Audit date:** 2026-12-31  
**Status:** `BLOCKED` — no verified Noetfield runtime edge  
**Runtime:** `agent-desktop` local CLI and MCP stdio server  
**Candidate connector owner:** [Noetfield-Systems/MCP](https://github.com/Noetfield-Systems/MCP)  
**Mission coordination owner:** [Noetfield-Systems/AGENT0](https://github.com/Noetfield-Systems/AGENT0)  
**Native execution owners:** Company OS, native AgentOS, and [Noetfield Runway](https://github.com/Noetfield-Systems/NOETFIELD-RUNTIME)

This document records compatibility facts and the implementation decision needed before Noetfield can use agent-desktop as a production desktop capability. It does not claim that the capability is connected, configured, authorized, or deployed.

## Decision in one page

The existing agent-desktop server is a local MCP server over stdio. MCP Foundry's current external-MCP importer accepts only remote HTTPS Streamable HTTP servers and imports only provider-annotated read-only tools. Desktop automation includes state-changing actions, so the existing Foundry importer cannot connect to agent-desktop as-is.

AGENT0's source contract explicitly says it does not own an MCP server, worker runtime, scheduler, lease, or dispatch path. AGENT0 may store this contract as a mission reference and reconcile evidence; it may not launch the desktop process or become its runtime.

**Preferred first route:** run the existing stdio MCP server from an already-authorized native worker/MCP host that runs on the same interactive OS session as the desktop, provided the native execution owner proves that this capability is actually supported. Do not assume a cloud worker can see or control a user's local desktop.

**Fallback route:** only after a separate owner decision, design a local host bridge with user consent, strong authentication, narrowly scoped tools, revocation, and audited lifecycle. This would be new security-sensitive product work, not a configuration toggle.

**Rejected route:** expose the desktop server or a debugging port on a public/LAN interface without a reviewed authenticated host bridge. Do not add a quick unauthenticated HTTP listener or tunnel.

## Verified facts

| Fact | Evidence | Consequence |
|---|---|---|
| agent-desktop serves MCP over local stdio | This repository's command and MCP documentation; local configuration uses `agent-desktop mcp`. | A compatible MCP client must launch and supervise a local process on the target desktop host. |
| MCP Foundry external MCP is remote HTTPS Streamable HTTP only | [MCP Foundry compatibility contract](https://github.com/Noetfield-Systems/MCP/blob/main/docs/OFFICIAL-MCP-CONNECTIVITY.md), [Foundry README](https://github.com/Noetfield-Systems/MCP#external-mcp-connections). | Foundry's existing importer cannot launch this local stdio server. |
| MCP Foundry does not execute imported external MCP writes | Same compatibility contract; its import filter requires `annotations.readOnlyHint === true`, excludes destructive tools, and the current importer does not enable external MCP writes. | Full desktop control cannot be enabled through the current external-MCP import path. |
| Foundry separately supports local agent-side stdio packs | [Chrome DevTools MCP guide](https://github.com/Noetfield-Systems/MCP/blob/main/docs/CHROME-DEVTOOLS-MCP.md). It explicitly distinguishes local stdio from the hosted remote-only importer. | A local MCP client can be a valid pattern, but it is not evidence that Foundry itself owns or executes the agent-desktop process. |
| AGENT0 is a coordination/control-plane repository, not a worker runtime | [AGENT0 repository contract](https://github.com/Noetfield-Systems/AGENT0/blob/main/AGENTS.md), [operations architecture](https://github.com/Noetfield-Systems/AGENT0/blob/main/docs/AGENT-OPERATIONS-ARCHITECTURE.md). | AGENT0 cannot own MCP process launch, execution, leases, scheduler, or workforce identity. |
| Runway is the native execution runtime; Company OS and AgentOS retain admission and identity boundaries | [Runway README](https://github.com/Noetfield-Systems/NOETFIELD-RUNTIME#noetfield-runway) and AGENT0 architecture. | The native owners must verify whether an execution worker can reach an interactive desktop session. |
| No live runtime edge was verified during this audit | AGENT0 `config/integrations.v1.json` lists integrations as `SOURCE_DOCUMENTED` and says this is navigation evidence only. No authorized host process, scoped MCP connection, live receipt, or desktop E2E was presented to this audit. | Status remains `BLOCKED`; documentation and repository access are not proof of a working integration. |

The Runway repository contains a stdio MCP probe in a site integration, but this is a configuration/catalog probe, not proof that the production Runway worker can control a user's interactive desktop. That capability remains unverified.

## Architecture options

| Option | Description | Current state | Recommendation |
|---|---|---|---|
| A. Native host stdio | A worker or MCP host already running on the target interactive OS session starts `agent-desktop mcp` as a child process. | Technically matches agent-desktop's existing transport, but native Runway/AgentOS host support is not yet verified. | **Preferred first proof.** No new network protocol is required. |
| B. Authenticated host bridge | A narrowly scoped local host agent mediates a remote worker through an authenticated, user-consented transport. | Not implemented. Requires a security and ownership design across MCP Foundry and native execution owners. | Consider only if Option A is infeasible and a real requirement justifies the additional attack surface. |
| C. Public or unauthenticated desktop endpoint | Make a local desktop controllable through an open HTTP endpoint, arbitrary tunnel, public debug port, or shared credential. | Rejected. | Do not implement. |

Option A is not a claim that AGENT0 should launch local processes. The native worker/MCP host that owns the execution must start and supervise the process. AGENT0 stores the approved contract and evidence pointers only.

## Host-boundary requirement

Desktop accessibility APIs are APIs of the OS session that runs the process. The process must therefore execute in a host/session that can actually access the intended interactive desktop. A hosted model, cloud control plane, repository runner, or sandbox without that desktop session does not gain access merely because it can read the repository or call a remote MCP endpoint.

Before choosing a runtime placement, the native owner must establish:

- which machine and OS session own the interactive desktop;
- whether the session is logged in and available when the worker runs;
- which user owns the process and how OS accessibility permissions are granted;
- whether the worker has a stable, scoped identity and an isolated workspace;
- whether the native runtime can start, monitor, cancel, and reap a local stdio child process;
- how the process is tied to one worker attempt and how abandoned sessions are cleaned up;
- what evidence is retained without exporting sensitive desktop content.

## Security requirements for any future remote host bridge

A host bridge is a new remote-control boundary. Before implementation, require all of the following:

1. **Explicit user enrollment and consent.** The user authorizes a named desktop host and its OS session; the bridge is disabled until enrollment is complete.
2. **Strong scoped identity.** Bind each invocation to a native AgentOS identity, project/tenant, work packet, approved capability set, and execution attempt. Do not accept a generic organization token as sufficient authority.
3. **No ambient network listener.** Prefer a host-initiated outbound connection. Any listener must bind locally by default and use a separately reviewed ingress/authentication design.
4. **Short-lived credentials and revocation.** Credentials are scoped, rotated, expiring, and revocable. Do not log or store their plaintext.
5. **Capability allowlist.** Read, prepare, write, destructive actions, permission prompts, physical/visible input, and external effects are distinct capability classes. Deny by default.
6. **Headless default.** The bridge never enables global headed behavior. A visible/physical action requires an explicit, per-action authorization and an observable consent path.
7. **Tenant and session isolation.** Separate process, MCP session, snapshot store, refs, workspace, and audit trail per worker attempt. Prevent cross-worker ref reuse.
8. **Replay and idempotency controls.** Every state-changing request has a unique attempt/correlation identifier, bounded deadline, replay policy, and explicit delivery state.
9. **Safe cancellation.** Revocation, cancellation, host disconnect, or worker crash stops new work, attempts safe cleanup, and records an unknown outcome when delivery cannot be proven.
10. **Sensitive-data minimization.** Do not upload raw screenshots, accessibility trees, clipboard contents, typed secrets, traces, or authenticated app content by default.
11. **Independent outcome verification.** A successful MCP response is not proof that the real application committed the requested business outcome.
12. **Kill switch and audit.** The user and native owner can disable the host immediately; every authorized action is linked to a revision-bound receipt without recording secret payloads.

These are requirements for a future bridge, not claims about an existing implementation.

## Implementation sequence

### Gate 0 — Native capability ownership

**Owner:** native AgentOS / Runway execution owner, with MCP Foundry consulted.

- Confirm whether a production worker can execute on a host with an interactive macOS, Windows, or Linux desktop.
- Confirm whether the existing worker/MCP host can launch and supervise a local stdio server.
- Identify the native identity, project/tenant, work packet, permission source, job/attempt id, and receipt contract.
- If the answer is no, choose whether a local host bridge is worth commissioning. Do not write a speculative bridge before this decision.

**Pass evidence:** source-owner architecture decision and a documented host/session owner. No code-only or catalog-only evidence is sufficient.

### Gate 1 — Local read-only proof

**Owner:** native worker/MCP host plus agent-desktop.

- Pin an agent-desktop version and binary checksum.
- Start `agent-desktop mcp --read-only` on a permitted test host.
- Run `agent-desktop status` under the same OS identity and verify the supported surface, permissions, and private state root.
- Verify that the MCP client can observe a non-sensitive test application without taking focus or sending input.
- Record the binary version, OS, host identity, session, worker attempt, and redacted test evidence.

**Pass evidence:** a real local MCP connection and successful read-only test on the named host. MCP tool discovery alone is not enough.

### Gate 2 — Bounded write proof

**Owner:** native worker/MCP host and the source-owner verifier.

- Use a disposable test application and synthetic data.
- Obtain explicit authorization for the exact write operation.
- Keep all interaction headless unless the user specifically approved a visible action.
- Perform one bounded state change and independently read the resulting application state.
- Test lost response, timeout, cancellation, duplicate request, stale ref, and process restart. Never blindly retry a possibly delivered action.

**Pass evidence:** an action receipt plus a separate outcome-verification receipt, with no secret payloads.

### Gate 3 — Cross-platform host proof

**Owner:** corresponding native OS owners.

- Repeat the read-only and bounded write proof on every OS claimed as supported by Noetfield.
- Use matching native hosts; do not infer Windows or Linux runtime behavior from a macOS build.
- Cover the supported permission and session configurations and document unsupported surfaces.
- Keep platform-specific evidence and regression tests.

**Pass evidence:** matching-host tests and real-application dogfood evidence per supported OS.

### Gate 4 — Controlled rollout

**Owner:** product source owner, MCP Foundry, and native execution owner.

- Bind the approved connector/host to a real native identity and tenant/project scope.
- Register and verify the exact allowed tool set.
- Enable telemetry that records metadata and delivery outcomes but does not capture desktop contents.
- Define revocation, incident response, version pinning, and upgrade rollback.
- Obtain the required independent security and outcome reviews before broader use.

**Pass evidence:** a live invocation receipt, scope readback, revocation test, and independent outcome verification. Only then may the integration status advance to `RUNTIME_VERIFIED` and later `INDEPENDENTLY_VERIFIED`.

## Status vocabulary

Use the lifecycle from AGENT0's integration contract:

`SOURCE_DOCUMENTED → CONFIGURED → CONNECTIVITY_VERIFIED → SCOPE_VERIFIED → REQUEST_ACCEPTED → RUNTIME_VERIFIED → INDEPENDENTLY_VERIFIED`.

Current status for this capability:

| State | Status |
|---|---|
| Source documented | <span>PASS</span> — repositories and contracts have been inspected. |
| Configured | <span>BLOCKED</span> — no source-owner approved host/connector configuration was evidenced. |
| Connectivity verified | <span>BLOCKED</span> — no local stdio or supported remote host connection was run. |
| Scope verified | <span>BLOCKED</span> — no native identity, tenant/project grant, or desktop tool allowlist was read back. |
| Request accepted | <span>NOT_APPLICABLE</span> — no live request was sent through a commissioned edge. |
| Runtime verified | <span>BLOCKED</span> — no execution receipt exists. |
| Independently verified | <span>BLOCKED</span> — no separate outcome verifier receipt exists. |

Do not promote a state because this document, a local config sample, or a PR exists.

## Ownership and next actions

| Owner | Next action |
|---|---|
| agent-desktop | Maintain the native CLI/MCP stdio server, OS adapters, command contract, security fixes, tests, and release artifacts. |
| MCP Foundry | Decide whether to add a user-enrolled local-host connector or another approved way to consume an interactive desktop capability. Current read-only remote importer is not sufficient. |
| Native AgentOS / Runway | Verify interactive-host placement, stdio process lifecycle, worker identity, cancellation, and execution receipts. |
| Company OS / Governor-NAC | Keep task admission and per-action authority in the existing native controls. |
| AGENT0 | Store the approved mission-specific contract, source/PR references, and evidence links; reconcile status only from native readbacks. |
| Verification Layer / independent source verifier | Verify the real test-app outcome separately from the MCP tool response. |

Until Gate 0 has a source-owner decision and Gate 1 has real evidence, the correct integration status remains `BLOCKED`, not “connected,” “built,” or “ready.”
