# Noetfield build roadmap

**Status:** Initial engineering plan  
**Baseline date:** 2026-12-31  
**Repository:** `Noetfield-Systems/agent-desktop`  
**Upstream:** `vercel-labs/agent-desktop`

## Product objective

Maintain a Noetfield-owned computer-use runtime that AGENT0 workers can invoke as a controlled local capability. The runtime should expose native desktop observation and semantic actions through its existing CLI and MCP interfaces. AGENT0 remains responsible for worker orchestration, task authorization, and business-level policy.

This is an adoption and integration program, not a rewrite. The upstream project already contains the cross-platform runtime, platform adapters, CLI, MCP server, and C FFI. Rebuilding those systems inside the orchestrator would duplicate a mature codebase and create a second source of truth.

## Product boundary

Keep the upstream product boundary unless a separately reviewed product decision changes it:

- **In scope:** native accessibility observation, semantic desktop actions, CLI, MCP over stdio, platform adapters, C FFI, packaging, diagnostics, and safe integration with external agent harnesses.
- **Out of scope:** an embedded LLM, a GUI or TUI for agent orchestration, browser DOM automation, and macro recording.
- **Ownership split:** agent-desktop owns desktop mechanics and their evidence; AGENT0 owns mission assignment, worker identity, approval, task policy, and cross-tool orchestration.

Do not add an AGENT0 scheduler or model loop to the Rust runtime.

## Audited baseline

The following facts were observed on 2026-12-31:

| Area | Observed state |
|---|---|
| Fork relationship | This repository is a fork of `vercel-labs/agent-desktop`. |
| Main revision | `8b256fa03b012b605d99cb41831a88fcafebfe5f`. |
| Upstream comparison | Upstream `main` resolved to the same commit SHA during this audit. |
| Workspace version | `1.4.1` in the root Cargo workspace. |
| npm package | `agent-desktop@1.4.1`. Its repository and homepage metadata still point to `vercel-labs/agent-desktop`. |
| Runtime surfaces | Rust core and CLI, macOS/Windows/Linux adapters, MCP over stdio, and C FFI are present. |
| Default branch | `main`; only that branch was visible during the initial audit. |
| Pull requests | No pull requests were returned for this fork during the initial audit. |
| Issues | GitHub Issues are disabled on this fork (the create-issue API returned HTTP 410). Use pull requests and versioned roadmap files for repo-native tracking unless Issues are enabled. |
| CI evidence | CI, Linux E2E, release, release-dry-run, supply-chain, and Windows probe workflow files are present. The Actions run listing showed one queued CodeQL run and no completed CI run at audit time. A successful run on this fork is therefore still an acceptance gate. |

The fork currently mirrors upstream at its main revision; it should not be described as an independently implemented Noetfield product yet.

## Fork-specific ownership gaps

Several repository-facing paths still identify upstream as the maintainer:

- `README.md` uses upstream repository and package badges and links to the upstream documentation site.
- `CONTRIBUTING.md` tells contributors to clone the upstream repository and sends bug reports to upstream issue templates.
- `SECURITY.md` directs vulnerability reports to upstream private reporting.
- `npm/package.json` identifies the upstream repository and homepage, and keeps the unscoped `agent-desktop` package name.

These references are not all wrong: upstream documentation, license attribution, and technical provenance should remain visible. The fork must, however, route contribution and vulnerability reports to the Noetfield owner once the appropriate GitHub settings are enabled. Do not change the package name or release metadata until the distribution decision is approved. GitHub Issues are currently disabled on this fork, and the available connection cannot change repository security or Actions settings.

## Decisions required before distribution

Do not publish a Noetfield release until these decisions are recorded:

1. **Distribution model:** internal binary only, private registry, or public package.
2. **Package identity:** the fork currently uses the unscoped npm name `agent-desktop`, which is already the upstream package identity. Do not publish the fork under that identity. If publishing to npm, choose a Noetfield-scoped package and update the installer, release workflow, documentation, and tests together.
3. **Command identity:** decide whether the executable remains `agent-desktop` or receives a Noetfield-specific alias. Keep the runtime command stable for existing AGENT0 integrations.
4. **Release trust:** define who owns signing credentials, npm trusted publishing, GitHub environments, provenance, checksums, and release approval.
5. **Support policy:** define which OS versions and architectures are supported by Noetfield releases, separately from upstream's support claims.

Preserve Apache-2.0 licensing, required copyright notices, and clear attribution to upstream. Rebranding must not imply that Noetfield authored upstream work.

## Delivery roadmap

### Phase 0 — Establish fork governance

**Status:** In progress; this roadmap and the runtime contract are the first deliverables.

Tasks:

- Keep Noetfield changes on named branches and review them through pull requests; do not commit product changes directly to `main`.
- Record the upstream base SHA in every synchronization or porting pull request.
- Compare against upstream before starting work so active upstream changes are not duplicated.
- Verify that GitHub Actions are enabled for this fork and that the `ci.yml` workflow runs on pushes and pull requests.
- Confirm branch protection, required reviews, secret scanning, CodeQL, Dependabot, and release-environment permissions.
- Preserve upstream license notices and audit third-party assets before publishing.
- Keep issues disabled only if that is intentional; use pull requests as the change log and the roadmap file as the durable program plan in the meantime.

**Exit criteria:**

- A CI run for the fork's current head has completed successfully.
- A maintainer can reproduce the branch and release verification procedure.
- The fork synchronization and security ownership are explicit.

### Phase 1 — Commission the native desktop execution path

**Status:** Architecture documented; runtime integration is blocked pending a source-owner decision and a verified interactive-host execution route.

Tasks:

- Keep agent-desktop as the local native CLI/MCP server and source owner for desktop mechanics.
- Ask the native execution owner to verify whether an AgentOS/Runway worker can run on the same interactive OS session as the target desktop and spawn a local stdio MCP server.
- If that path is supported, implement the process/session lifecycle in the native runtime owner repository, not in AGENT0.
- If that path is not supported, commission a separately scoped host-bridge design. Do not add a network listener or expose desktop controls until authentication, consent, tool permissions, audit, tenant isolation, revocation, and independent verification have been reviewed.
- Ask MCP Foundry's owner to decide whether this capability belongs in a new local-host connector, a supported remote host bridge, or a different native tool route. The current external-MCP importer is not compatible with local stdio or external write tools.
- Keep AGENT0 limited to mission-scoped contract references, approved task boundaries, and evidence/reconciliation links.
- Require one process/session per worker, headless default, read-only separation, explicit permission escalation, and cleanup by the native execution owner.
- Prove the full path with a single real desktop worker before multi-worker rollout.

**Exit criteria:**

- The exact native host/runtime that can reach the interactive desktop is identified and verified.
- The process, session, worker identity, permission, and evidence owners are recorded in source-owner contracts.
- Two authorized workers can observe isolated sessions without sharing refs or snapshot stores.
- A worker cannot act on a ref produced by another worker's session.
- A failed or cancelled worker releases its process/session cleanly.
- Mutating actions are independently verified before the mission reports success.
- The live integration status reaches the appropriate source-owner evidence gate; documentation alone is not called a runtime connection.

### Phase 2 — Enforce safe desktop operation

Tasks:

- Encode the headless-default rule in the AGENT0 tool policy and worker instructions.
- Require explicit user authorization before headed input, permission prompts, destructive close operations, or other visible actions.
- Retry only when the structured response says `error.disposition.retry` is `safe`.
- Check every batch entry's `ok`; an outer batch success is not proof that every step succeeded.
- Use `wait` predicates instead of fixed sleeps.
- Keep secret entry out of batch JSON and ordinary MCP arguments. Use a dedicated secure stdin path; if the host cannot provide one, stop and request a secure method.
- Treat snapshots, clipboard results, screenshots, traces, and debug artifacts as private desktop data.
- Keep business approvals and task authorization in AGENT0, not in the desktop runtime.

**Exit criteria:**

- Policy tests prove that unapproved headed and destructive actions are blocked.
- Secret-bearing inputs do not appear in process arguments, batch payloads, or public logs.
- Recovery tests distinguish safe retry from unknown or possibly delivered actions.

### Phase 3 — Prove cross-platform behavior

Tasks:

- Run the repository's host-scoped Rust, CLI, and FFI verification gates on matching native hosts.
- Verify macOS, Windows, and Linux separately; a build on one OS does not verify another OS adapter.
- Run the existing Linux E2E workflow on a real AT-SPI desktop session.
- Run the Windows capability probes on the intended Windows environment.
- Dogfood the release binary against real applications that the repository does not own.
- Record capability limits, permission requirements, and unexercised surfaces honestly.
- Measure substantive latency changes against the merge base.

**Exit criteria:**

- Each supported OS has matching-host build/test and real-app dogfood evidence.
- No platform support claim rests only on compile-time wiring.
- Every dogfood finding is fixed with a regression check, assigned to an external owner, or accepted with a written reason.

### Phase 4 — Harden packaging and supply chain

Tasks:

- Decide the distribution and package identity before changing npm metadata.
- Update repository URLs, package metadata, badges, documentation links, and release automation as one reviewed change.
- Ensure release artifacts include checksums and provenance.
- Define platform signing and notarization requirements and their owners.
- Verify the package contains the matching native binary and required helper files for each target.
- Run the release dry-run and wait for successful CI on the exact source commit before publication.

**Exit criteria:**

- A clean machine can install the release using the documented route.
- The binary version, npm version, source tag, checksums, and provenance agree.
- No release uses the upstream npm package identity or claims upstream ownership.

### Phase 5 — Operate and maintain the fork

Tasks:

- Review upstream commits, issues, and pull requests on a scheduled cadence; use the [upstream watchlist](UPSTREAM_WATCHLIST.md) as the dated starting triage, not as a permanent status report.
- Sync security fixes promptly and batch routine synchronization into reviewable pull requests.
- Do not copy an upstream pull request that is still in progress without first checking its status and patch.
- Keep the Noetfield delta small and isolated from shared platform contracts.
- Maintain a regression matrix for the applications and operating-system versions used by AGENT0.
- Re-run the full release gates after Rust toolchain, native dependency, or packaging changes.

**Exit criteria:**

- A named maintainer owns upstream synchronization and release operations.
- The fork can be updated without losing Noetfield integration behavior.
- Every supported release has reproducible source, test, and provenance evidence.

## Immediate execution order

1. Verify and activate fork Actions; obtain a completed CI run for the current head.
2. Confirm repository protection and security settings.
3. Confirm the Noetfield distribution and package identity.
4. Implement the per-worker MCP lifecycle in AGENT0, using the runtime contract.
5. Run one end-to-end worker task on one native host, including a safe mutation and independent verification.
6. Expand the same test to the other supported hosts.
7. Complete signing, packaging, and release dry-run before the first Noetfield release.

## Definition of done

The project is ready for a Noetfield production rollout only when all of the following hold:

- The fork/upstream relationship, license attribution, and distribution identity are clear.
- A completed CI run exists for the exact release candidate.
- Each worker uses an isolated session and snapshot store.
- Headed actions and destructive actions require explicit approval.
- Secret handling and diagnostic evidence stay within the defined privacy boundary.
- State-changing operations are independently verified, and retries follow structured delivery semantics.
- Each advertised platform has matching-host tests and real-application dogfood evidence.
- Installation, upgrade, rollback, signing, provenance, and release ownership are documented.

A roadmap item is not complete because its code exists. It is complete when its acceptance evidence is recorded in the change that delivers it.
