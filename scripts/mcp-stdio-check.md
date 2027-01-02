# Check a local read-only MCP server

Run these commands from the repository root on Linux with Python 3.10 or later and the repository Rust toolchain.

```sh
cargo build --locked -p agent-desktop --bin agent-desktop
python3 -IB scripts/test_mcp_stdio.py -v
python3 -I scripts/check_mcp_stdio.py target/debug/agent-desktop
```

The unit tests play synthetic transcripts and process faults. The last command starts the supplied executable twice. Use a trusted build in a disposable workspace. Exit zero requires a PASS for both ordinary and compact mode.

The client waits for each reply before sending the next request. It checks the 2025-11-25 handshake, string request IDs, the read-only catalog and the version envelope before and after refusals. The text JSON must match structuredContent, and the CLI version must match serverInfo in both modes. Review the pinned catalog and envelope revision against the MCP guide and [JSON contract](../docs/json-output.md) when upgrading.

Both modes must reject session creation. A screenshot output path must produce a read-only tool error in ordinary mode and JSON-RPC error -32602 in compact mode. The check also requires version calls with headed or session arguments to fail. It never requests a successful desktop observation.

Each server gets a fresh home and working directory, an allowlisted environment, a ten-second deadline and a 4 MiB reply limit. The client closes stdin, checks EOF and exit status, kills any remaining process group and allows two seconds to reap the leader. It rejects leftover files in the temporary directory and reports fixed failure labels without copying child output. These checks cover the tested calls and process group. They do not sandbox an untrusted executable or certify native accessibility.
