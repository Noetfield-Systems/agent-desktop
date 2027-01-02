"""Exercise a trusted local agent-desktop binary as a synchronous Linux MCP client."""

import argparse
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import tempfile
import time


PROTOCOL = "2025-11-25"
MAX_LINE = 4 * 1024 * 1024
# Pin the public read-only surface independently of the server's policy machinery.
COMMANDS = {
    "snapshot", "find", "get", "is", "wait", "status", "version", "screenshot",
    "permissions", "clipboard-get", "list-apps", "list-displays", "list-windows",
    "list-surfaces", "list-notifications", "session list", "trace show",
    "sandbox list", "sandbox status", "skills list", "skills get", "skills path",
}


class Failure(Exception):
    """Only fixed diagnostic labels may reach the terminal."""


def require(condition, label):
    if not condition:
        raise Failure(label)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def invalid_constant(_):
    raise Failure("invalid JSON number")


def decode(text):
    try:
        return json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        raise Failure("invalid JSON") from None


def remaining(deadline):
    seconds = deadline - time.monotonic()
    require(seconds > 0, "timeout")
    return seconds


class Client:
    def __init__(self, process, deadline):
        self.process = process
        self.deadline = deadline
        os.set_blocking(process.stdin.fileno(), False)

    def read(self):
        ready, _, _ = select.select([self.process.stdout], [], [], remaining(self.deadline))
        require(ready, "timeout")
        return os.read(self.process.stdout.fileno(), 65536)

    def send(self, message):
        frame = json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n"
        written = os.write(self.process.stdin.fileno(), frame)
        require(written == len(frame), "short write")

    def request(self, label, method, params, refusal=None):
        try:
            return self.exchange(label, method, params, refusal)
        except Failure as error:
            raise Failure(f"{label}: {error}") from None

    def exchange(self, label, method, params, refusal):
        self.send({"id": label, "method": method, "params": params})
        frame = bytearray()
        while True:
            chunk = self.read()
            require(chunk, "unexpected EOF")
            frame.extend(chunk)
            require(len(frame) <= MAX_LINE, "oversized response")
            if b"\n" in chunk:
                require(chunk.endswith(b"\n") and chunk.count(b"\n") == 1, "extra output")
                break
        response = decode(frame.decode("utf-8"))
        require(isinstance(response, dict) and response.get("jsonrpc") == "2.0"
                and response.get("id") == label and "method" not in response, "RPC header")
        if refusal:
            error = response.get("error")
            require("result" not in response and isinstance(error, dict)
                    and type(error.get("code")) is int and error["code"] == -32602
                    and isinstance(error.get("message"), str)
                    and refusal in error["message"], "RPC refusal")
            return
        require("error" not in response and isinstance(response.get("result"), dict), "RPC result")
        return response["result"]

    def finish(self):
        self.process.stdin.close()
        require(not self.read(), "trailing output")
        require(self.process.wait(timeout=remaining(self.deadline)) == 0, "exit status")


def check_catalog(result, compact):
    tools = result["tools"]
    require(isinstance(tools, list), "tool list")
    names = [tool["name"] for tool in tools]
    for tool in tools:
        schema = tool["inputSchema"]
        require(schema["type"] == "object" and isinstance(schema["properties"], dict)
                and not {"headed", "session"}.intersection(schema["properties"]), "tool schema")
    if compact:
        require(names == ["desktop_observe"], "compact tools")
        properties = tools[0]["inputSchema"]["properties"]
        require(not {"headed", "session"}.intersection(properties["arguments"]["properties"]),
                "nested authority")
        names = properties["command"]["enum"]
        expected = COMMANDS
    else:
        expected = {"desktop_" + name.replace(" ", "_").replace("-", "_") for name in COMMANDS}
    require(isinstance(names, list) and len(names) == len(expected)
            and set(names) == expected, "read-only catalog")


def text_block(result):
    blocks = result["content"]
    require(isinstance(blocks, list) and len(blocks) == 1 and blocks[0]["type"] == "text"
            and isinstance(blocks[0]["text"], str), "text content")
    return blocks[0]["text"]


def check_version(result, version):
    envelope = result.get("structuredContent")
    require(result.get("isError") is False and isinstance(envelope, dict)
            and envelope.get("ok") is True and envelope.get("version") == "2.7"
            and envelope.get("command") == "version" and "error" not in envelope
            and isinstance(envelope.get("data"), dict)
            and envelope["data"].get("version") == version, "version envelope")
    # Python equality alone would accept a numeric 1 in place of JSON true.
    text = decode(text_block(result))
    require(json.dumps(text, sort_keys=True) == json.dumps(envelope, sort_keys=True), "text mismatch")


def dialogue(client, compact):
    hello = client.request("init", "initialize", {
        "protocolVersion": PROTOCOL, "capabilities": {},
        "clientInfo": {"name": "stdio-check", "version": "1"},
    })
    version = hello["serverInfo"]["version"]
    require(hello["protocolVersion"] == PROTOCOL and hello["serverInfo"]["name"] == "agent-desktop"
            and isinstance(version, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
            and isinstance(hello["capabilities"]["tools"], dict),
            "initialize")
    client.send({"method": "notifications/initialized"})
    check_catalog(client.request("list", "tools/list", {}), compact)

    def call(label, command, arguments, refusal=None):
        if compact:
            params = {"name": "desktop_observe", "arguments": {"command": command, "arguments": arguments}}
        else:
            params = {"name": "desktop_" + command.replace(" ", "_"), "arguments": arguments}
        return client.request(label, "tools/call", params, refusal)

    check_version(call("before", "version", {}), version)
    call("hidden", "session start", {}, "not served" if compact else "Unknown tool")
    denied = call("write", "screenshot", {"output_path": "forbidden.png"},
                  "read-only" if compact else None)
    if not compact:
        check_denial(denied, "read-only")
    for key, value in [("headed", True), ("session", "synthetic-other")]:
        check_denial(call(key, "version", {key: value}), f"Unknown argument '{key}'")
    check_version(call("after", "version", {}), version)
    client.finish()
    return version


def check_denial(result, reason):
    require(result.get("isError") is True and "structuredContent" not in result
            and reason in text_block(result), "tool refusal")


def run(binary, compact, timeout=10):
    args = [str(Path(binary).resolve()), "mcp", "--read-only"]
    if compact:
        args.append("--compact")
    with tempfile.TemporaryDirectory(prefix="stdio-check-") as home:
        env = dict(HOME=home, TMPDIR=home, AGENT_DESKTOP_HOME=home, XDG_RUNTIME_DIR=home)
        process = subprocess.Popen(args, cwd=home, env=env, start_new_session=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
        try:
            version = dialogue(Client(process, time.monotonic() + timeout), compact)
        finally:
            # A crashed leader can leave a worker holding stdout open.
            leftover = False
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            else:
                leftover = process.returncode is not None
            process.stdin.close()
            process.stdout.close()
            process.wait(timeout=2)
        require(not leftover, "worker survived EOF")
        require(not any(Path(home).iterdir()), "unexpected filesystem changes")
        return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    for compact in (False, True):
        mode = "compact" if compact else "ordinary"
        try:
            version = run(args.binary, compact)
            if compact:
                require(version == ordinary, "version disagreement")
            else:
                ordinary = version
        except Failure as error:
            print(f"FAIL {mode}: {error}")
            return 1
        except (OSError, subprocess.SubprocessError, ValueError, KeyError,
                TypeError, IndexError, RecursionError, OverflowError):
            print(f"FAIL {mode}: process or response format")
            return 1
        print(f"PASS {mode}: initialize, catalog, version, refusals, recovery, EOF, cleanup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
