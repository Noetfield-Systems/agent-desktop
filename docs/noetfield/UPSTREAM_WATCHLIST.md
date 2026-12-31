# Upstream watchlist

**Snapshot date:** 2026-12-31  
**Upstream:** [vercel-labs/agent-desktop](https://github.com/vercel-labs/agent-desktop)  
**Noetfield base revision:** `8b256fa03b012b605d99cb41831a88fcafebfe5f`

This is a triage list, not an instruction to copy every upstream change. At the snapshot date, the upstream API returned 90 open pull requests and at least 100 open issues. Re-check current status, patch content, dependencies, and tests before adopting any item. Upstream pull requests can be stacked or superseded.

## Priority 0 — Correctness and memory safety

| Upstream item | State at snapshot | Why it matters to Noetfield | Required action |
|---|---|---|---|
| [PR #978 — validate FFI image-buffer allocations before freeing](https://github.com/vercel-labs/agent-desktop/pull/978) | Open | The FFI free path must validate that a pointer and length belong to a live library allocation before reconstructing or freeing memory. | Keep AGENT0 on the CLI/MCP boundary; do not expose the C FFI to untrusted callers until this change or an equivalent reviewed fix is merged and tested. |
| [Issue #1091 — Windows Electron text input can stop at 32 characters but return success](https://github.com/vercel-labs/agent-desktop/issues/1091) | Open | A success envelope that masks truncated input can corrupt a task while the orchestrator reports success. | Require an independent read-back and application-level verification for text-entry tasks; track an upstream fix and regression test. |
| [Issue #953 — macOS browser headless type can report success without inserting text](https://github.com/vercel-labs/agent-desktop/issues/953) | Open | The command result alone is not adequate proof that text reached the intended field. | Require fresh observation and read-back; do not treat a successful command envelope as completed form entry. |
| [Issue #954 — Safari set-value does not fire the DOM input event](https://github.com/vercel-labs/agent-desktop/issues/954) | Open | Updating a field's value may not trigger application logic that listens for input events. | Verify the application's resulting state, not only the displayed field value. Track upstream behavior and tests. |

## Priority 1 — Platform capability and target identity

| Upstream item | State at snapshot | Why it matters to Noetfield | Required action |
|---|---|---|---|
| [PR #1078 — add PID and process-instance selectors](https://github.com/vercel-labs/agent-desktop/pull/1078) | Open | Deterministic process selection reduces ambiguous targeting when multiple app instances share a name. | Review after upstream merge; use process identity rather than selecting the first matching window. |
| [PR #1090 — expose focus fallback as `--allow-focus`](https://github.com/vercel-labs/agent-desktop/pull/1090) | Open | Some semantic operations may need focus without pointer movement. | Keep the default policy headless. Adopt this only with an explicit AGENT0 permission decision and tests proving pointer input remains unavailable. |
| [PR #400 — headless typing in background Windows Chromium/Electron windows](https://github.com/vercel-labs/agent-desktop/pull/400) | Open | Background text entry is useful when an operator must keep working in another window. | Validate on the Windows versions and apps Noetfield supports before enabling it in worker policies. |
| [PR #946 — obtain native Wayland window positions through GNOME Shell](https://github.com/vercel-labs/agent-desktop/pull/946) | Open | AT-SPI alone does not provide reliable global placement for every native Wayland window. | Adopt only after the GNOME extension's trust and support boundaries are reviewed. |
| [Issue #757 — headed pointer support on Linux/Wayland](https://github.com/vercel-labs/agent-desktop/issues/757) | Open | Some Wayland tasks still lack a physical pointer path. | Treat as a documented capability limit; do not substitute unsafe input or silently switch policy. |
| [Issue #906 — Windows Java Access Bridge support](https://github.com/vercel-labs/agent-desktop/issues/906) | Open | Java Swing/AWT applications may expose only their frame through UI Automation. | Add to the supported-app matrix only if Noetfield has a real Java-app requirement and the bridge can be safely packaged. |

## Priority 1 — Distribution and maintenance

| Upstream item | State at snapshot | Why it matters to Noetfield | Required action |
|---|---|---|---|
| [Issue #691 — unsigned Windows release blocked by Smart App Control](https://github.com/vercel-labs/agent-desktop/issues/691) | Open | A technically correct binary may still be blocked on end-user Windows machines. | Treat Authenticode signing and verified publisher identity as a release gate for public Windows distribution. |
| [PR #1094 — Rust dependency updates](https://github.com/vercel-labs/agent-desktop/pull/1094) | Open | A fork needs timely security and compatibility updates without unreviewed dependency drift. | Prefer upstream's reviewed dependency set; run the complete dependency, build, and policy gates after adoption. |

## Priority 2 — Useful extensions

| Upstream item | State at snapshot | Why it matters to Noetfield | Required action |
|---|---|---|---|
| [PR #965 — resolve a screen point to an accessibility ref](https://github.com/vercel-labs/agent-desktop/pull/965) and [PR #967 — expose `element-at` through CLI, batch, and MCP](https://github.com/vercel-labs/agent-desktop/pull/967) | Open | A visual locator can be mapped back to a semantic ref without making coordinate input the default. | Consider only as an explicit fallback for tasks that start from a screenshot; retain semantic refs as the action boundary. |
| [PR #994 — attach web combobox option lists to their control](https://github.com/vercel-labs/agent-desktop/pull/994) | Open | Custom web dropdowns can hide options from the accessibility tree. | Validate against the apps Noetfield actually uses before adopting. |

## Porting policy

1. Re-check the upstream PR or issue immediately before starting work. The state captured here is historical.
2. Prefer syncing a merged upstream commit over copying an open PR.
3. If Noetfield must fix an urgent issue before upstream merges, open a separate fork PR with the upstream item linked, a narrow diff, and matching-host regression evidence.
4. Never port a stacked PR without its required base changes.
5. Run the repository's architecture, policy, prose, and host-scoped Rust gates for the changed files.
6. Keep a Noetfield record of the upstream SHA, adopted PR or issue, tests run, and any intentionally unported changes.

## Noetfield integration rule

The initial AGENT0 integration should use the CLI and MCP server, not the C FFI. It must independently verify every state-changing action, particularly text entry and form submission. Do not enable a platform capability in AGENT0 merely because an upstream pull request exists; wait until it is merged, synchronized, and verified on a matching native host.
