"""Synthetic transcripts only. Run check_mcp_stdio.py separately for binary evidence."""

import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mcp_stdio as check


def text_result(text):
    return {"isError": True, "content": [{"type": "text", "text": text}]}


def transcript(compact=False):
    envelope = {"version": "2.7", "command": "version", "ok": True, "data": {"version": "1.4.1"}}
    version = text_result(json.dumps(envelope))
    version.update(isError=False, structuredContent=envelope)
    schema = {"type": "object", "properties": {}}
    if compact:
        schema["properties"]["arguments"] = {"properties": {}}
        schema["properties"]["command"] = {"enum": sorted(check.COMMANDS)}
        tools = [{"name": "desktop_observe", "inputSchema": schema}]
    else:
        tools = [{"name": "desktop_" + name.replace(" ", "_").replace("-", "_"), "inputSchema": schema}
                 for name in sorted(check.COMMANDS)]
    results = {
        "init": {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                 "serverInfo": {"name": "agent-desktop", "version": "1.4.1"}},
        "list": {"tools": tools},
        "before": version,
        "hidden": None,
        "write": text_result("read-only"),
        "headed": text_result("Unknown argument 'headed'"),
        "session": text_result("Unknown argument 'session'"),
        "after": copy.deepcopy(version),
    }
    frames = {key: {"jsonrpc": "2.0", "id": key, "result": value} for key, value in results.items()}
    frames["hidden"] = refusal("hidden", "not served" if compact else "Unknown tool")
    if compact:
        frames["write"] = refusal("write", "read-only")
    return frames


def refusal(label, message):
    return {"jsonrpc": "2.0", "id": label, "error": {"code": -32602, "message": message}}


class FixtureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.binary = Path(folder.name) / "fixture"
        self.record = Path(folder.name) / "record"

    def fixture(self, body):
        self.binary.write_text(f"""#!{sys.executable} -I
import json, os, sys, time
from pathlib import Path
record = Path({str(self.record)!r})
record.write_text(json.dumps([os.getpid(), os.getcwd(), sys.argv[1:], sorted(os.environ)]))
{body}
""")
        self.binary.chmod(0o700)

    def playback(self, frames, end=""):
        self.fixture(f"""
for frame in {list(frames.values())!r}:
    sys.stdin.readline()
    if frame["id"] == "list":
        sys.stdin.readline()
    print(json.dumps(frame), flush=True)
sys.stdin.read()
{end}
""")

    def assert_clean(self, compact=False):
        pid, home, args, keys = json.loads(self.record.read_text())
        self.assertEqual(args, ["mcp", "--read-only"] + (["--compact"] if compact else []))
        self.assertFalse(set(keys) - {"HOME", "TMPDIR", "AGENT_DESKTOP_HOME",
                                      "XDG_RUNTIME_DIR", "LC_CTYPE"})
        self.assertFalse(Path(home).exists())
        with self.assertRaises(ProcessLookupError):
            os.killpg(pid, 0)

    def test_synthetic_transcripts_and_isolation(self):
        with patch.dict(os.environ, {"DISPLAY": ":99", "AGENT_DESKTOP_SESSION": "ambient"}):
            for compact in (False, True):
                self.playback(transcript(compact))
                self.assertEqual(check.run(self.binary, compact), "1.4.1")
                self.assert_clean(compact)

    def test_partial_line_timeout(self):
        self.fixture("print('partial', end='', flush=True)\ntime.sleep(60)")
        start = time.monotonic()
        with self.assertRaisesRegex(check.Failure, "timeout"):
            check.run(self.binary, False, timeout=0.5)
        self.assertLess(time.monotonic() - start, 4)
        self.assert_clean()

    def test_worker_surviving_clean_exit(self):
        self.playback(transcript(), """
if os.fork() == 0:
    os.close(1)
    time.sleep(60)
    os._exit(0)
""")
        with self.assertRaisesRegex(check.Failure, "worker survived EOF"):
            check.run(self.binary, False)
        # The orphan's new parent reaps it asynchronously.
        pid = json.loads(self.record.read_text())[0]
        for _ in range(100):
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.01)
        self.assert_clean()

    def test_crash_and_invalid_frames(self):
        for label, body, reason in [
            ("crash", "os._exit(17)", "EOF"),
            ("malformed", "print('{')", "invalid JSON"),
            ("duplicate", """print('{"id":1,"id":2}')""", "duplicate"),
            ("oversized", "print('x' * 4200000)", "oversized"),
        ]:
            with self.subTest(label=label):
                self.fixture(body)
                with self.assertRaisesRegex(check.Failure, reason):
                    check.run(self.binary, False)
                self.assert_clean()

    def test_shutdown_and_filesystem(self):
        for body, reason in [
            ("sys.exit(2)", "exit status"),
            ("print('extra')", "trailing output"),
            ("Path('forbidden.png').touch()", "filesystem"),
            ("time.sleep(60)", "timeout"),
        ]:
            with self.subTest(reason=reason):
                self.playback(transcript(), body)
                with self.assertRaisesRegex(check.Failure, reason):
                    check.run(self.binary, False, timeout=1)
                self.assert_clean()

    def test_reject_invalid_transcripts(self):
        for label, mutate, reason in [
            ("id", lambda f: f["init"].update(id="wrong"), "header"),
            ("protocol", lambda f: f["init"]["result"].update(protocolVersion="0"), "initialize"),
            ("authority", lambda f: f["list"]["result"]["tools"][0].update(name="desktop_act"), "compact"),
            ("accepted mutation", lambda f: f.update(write=f["before"] | {"id": "write"}), "RPC refusal"),
            ("wrong code", lambda f: f["hidden"]["error"].update(code=-32601), "RPC refusal"),
            ("mixed", lambda f: f["hidden"].update(result={}), "RPC refusal"),
            ("headed", lambda f: f["headed"]["result"].update(isError=False), "tool refusal"),
            ("session", lambda f: f["session"]["result"].update(structuredContent={}), "tool refusal"),
            ("missing", lambda f: f["after"]["result"].pop("structuredContent"), "envelope"),
            ("boolean", lambda f: f["before"]["result"]["structuredContent"].update(ok=1), "envelope"),
            ("schema", lambda f: f["before"]["result"]["structuredContent"].update(version="1.4.1"), "envelope"),
            ("text", lambda f: f["after"]["result"]["content"][0].update(text="{}"), "text mismatch"),
        ]:
            with self.subTest(label=label):
                frames = transcript(True)
                mutate(frames)
                self.playback(frames)
                with self.assertRaisesRegex(check.Failure, reason):
                    check.run(self.binary, True)
                self.assert_clean(True)

    def test_no_child_payload_in_diagnostics(self):
        self.fixture("print('PRIVATE', file=sys.stderr)\nprint('PRIVATE')")
        output = io.StringIO()
        with patch.object(sys, "argv", ["check", str(self.binary)]), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(check.main(), 1)
        self.assertNotIn("PRIVATE", output.getvalue())
        self.assert_clean()


if __name__ == "__main__":
    unittest.main()
