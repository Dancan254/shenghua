#!/usr/bin/env python3
"""Optional MCP stdio adapter over Shenghua's validated pipeline and job APIs."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import jobs
import shots

PROTOCOL = "2025-03-26"


def jobs_active_steps():
    return ("transcribe", "key", "render", "encode")


def schema(properties=None, required=None):
    return {"type": "object", "properties": properties or {}, "required": required or [], "additionalProperties": False}


PATH = {"type": "string", "description": "absolute path, or a path relative to the allowed root"}
WORK = {"work": PATH}
TOOLS = [
    {"name": "shenghua_doctor", "description": "Check the local Shenghua installation without changing it", "inputSchema": schema({"kit": PATH})},
    {"name": "shenghua_transcribe", "description": "Start local word-level transcription; returns a job handle", "inputSchema": schema({**WORK, "audio": PATH, "arguments": {"type": "array", "items": {"type": "string"}}}, ["work", "audio"])},
    {"name": "shenghua_trim", "description": "Trim a recording after transcription", "inputSchema": schema({**WORK, "audio": PATH, "arguments": {"type": "array", "items": {"type": "string"}}}, ["work", "audio"])},
    {"name": "shenghua_validate_shots", "description": "Validate a versioned shot plan and all referenced assets", "inputSchema": schema({**WORK, "plan": PATH, "duration": {"type": "number", "exclusiveMinimum": 0}}, ["work", "plan", "duration"])},
    {"name": "shenghua_job_start", "description": "Start a validated key, render or encode job", "inputSchema": schema({**WORK, "step": {"enum": ["key", "render", "encode"]}, "arguments": {"type": "array", "items": {"type": "string"}}, "json_events": {"type": "boolean"}}, ["work", "step"])},
    {"name": "shenghua_job_status", "description": "Reconnect to a job and read its atomic state", "inputSchema": schema({**WORK, "step": {"enum": list(jobs_active_steps())}}, ["work", "step"])},
    {"name": "shenghua_job_logs", "description": "Read human logs or structured events", "inputSchema": schema({**WORK, "step": {"enum": list(jobs_active_steps())}, "events": {"type": "boolean"}}, ["work", "step"])},
    {"name": "shenghua_job_cancel", "description": "Cancel a job's entire process group", "inputSchema": schema({**WORK, "step": {"enum": list(jobs_active_steps())}}, ["work", "step"])},
    {"name": "shenghua_deliver", "description": "Package a completed master and its captions, cover and credits", "inputSchema": schema({**WORK, "out": PATH, "source": PATH, "skip_quality": {"type": "boolean"}}, ["work", "out"])},
    {"name": "shenghua_delivery", "description": "Look up delivery artifacts, verification and credits without changing them", "inputSchema": schema({**WORK, "out": PATH}, ["work"])},
]


class Adapter:
    def __init__(self, roots):
        self.roots = [root.expanduser().resolve() for root in roots]
        self.scripts = Path(__file__).resolve().parent

    def path(self, value, base=None):
        if not isinstance(value, str) or not value:
            raise ValueError("path must be a non-empty string")
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = (base or self.roots[0]) / path
        path = path.resolve()
        if not any(path == root or path.is_relative_to(root) for root in self.roots):
            raise ValueError(f"path is outside the allowed roots: {path}")
        return path

    def run(self, command, work=None):
        result = subprocess.run(command, cwd=work, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        return {"ok": result.returncode == 0, "returncode": result.returncode, "output": result.stdout}

    def call(self, name, arguments):
        if not isinstance(arguments, dict):
            raise ValueError("tool arguments must be an object")
        tool = next((item for item in TOOLS if item["name"] == name), None)
        if tool is None:
            raise ValueError(f"unknown tool: {name}")
        rules = tool["inputSchema"]
        unknown = set(arguments) - set(rules["properties"])
        missing = set(rules["required"]) - set(arguments)
        if unknown or missing:
            raise ValueError(f"invalid arguments: unknown={sorted(unknown)}, missing={sorted(missing)}")
        if name == "shenghua_doctor":
            command = ["bash", str(self.scripts / "doctor.sh")]
            if arguments.get("kit"):
                command.append(str(self.path(arguments["kit"])))
            return self.run(command)
        work = self.path(arguments.get("work"))
        if name == "shenghua_transcribe":
            audio = self.path(arguments.get("audio"))
            extra = list(arguments.get("arguments", []))
            self.validate_absolute(extra)
            return jobs.start_job(work, "transcribe", [str(audio), *extra])
        if name == "shenghua_trim":
            audio = self.path(arguments.get("audio"))
            extra = list(arguments.get("arguments", []))
            self.validate_absolute(extra)
            return self.run([sys.executable, str(self.scripts / "trim_take.py"), str(audio), str(work), *extra], work)
        if name == "shenghua_validate_shots":
            plan = self.path(arguments.get("plan"))
            duration = arguments.get("duration")
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration <= 0:
                raise ValueError("duration must be a positive number")
            plan_value = shots.validate(shots.load(plan), work, duration)
            return {"valid": True, "shots": len(plan_value["shots"]), "plan": str(plan)}
        if name == "shenghua_job_start":
            step = arguments.get("step")
            if step not in {"key", "render", "encode"}:
                raise ValueError("step must be key, render or encode")
            extra = list(arguments.get("arguments", []))
            if not all(isinstance(item, str) for item in extra):
                raise ValueError("arguments must contain only strings")
            if step in {"render", "encode"}:
                if len(extra) < 3:
                    raise ValueError("render/encode arguments are DURATION VOICE OUT [options]")
                extra[1] = str(self.path(extra[1], work))
                extra[2] = str(self.path(extra[2], work))
            self.validate_absolute(extra)
            return jobs.start_job(work, step, extra, bool(arguments.get("json_events")))
        if name == "shenghua_job_status":
            state = jobs.refresh(jobs.paths_for(work, self.step(arguments))[0])
            if not state:
                raise ValueError("job not found; start it before requesting status")
            return state
        if name == "shenghua_job_logs":
            state_path, log, events, _ = jobs.paths_for(work, self.step(arguments))
            path = events if arguments.get("events") else log
            if not path.is_file():
                raise ValueError(f"log not found: {path}")
            return {"log": str(path), "text": path.read_text(encoding="utf-8")}
        if name == "shenghua_job_cancel":
            return jobs.cancel_job(work, self.step(arguments))
        if name == "shenghua_deliver":
            out = self.path(arguments.get("out"))
            command = ["bash", str(self.scripts / "deliver.sh")]
            if arguments.get("source"):
                command.extend(["--source", str(self.path(arguments["source"]))])
            if arguments.get("skip_quality"):
                command.append("--skip-quality")
            command.extend([str(work), str(out)])
            return self.run(command, work)
        if name == "shenghua_delivery":
            delivery = work / "delivery"
            files = [str(path.relative_to(work)) for path in sorted(delivery.rglob("*")) if path.is_file()] if delivery.is_dir() else []
            result = {"work": str(work), "delivery": files, "verify_frame": (work / "verify.jpg").is_file(),
                      "credits": (delivery / "credits.txt").read_text(encoding="utf-8") if (delivery / "credits.txt").is_file() else ""}
            if arguments.get("out"):
                out = self.path(arguments["out"], work)
                if out.is_file():
                    result["master"] = self.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(out)])
            return result
        raise ValueError(f"unknown tool: {name}")

    def step(self, arguments):
        step = arguments.get("step")
        if step not in jobs_active_steps():
            raise ValueError("invalid pipeline step")
        return step

    def validate_absolute(self, arguments):
        for item in arguments:
            if not isinstance(item, str):
                raise ValueError("arguments must contain only strings")
            if ".." in Path(item).parts:
                raise ValueError("path traversal outside the work directory is not allowed")
            if Path(item).expanduser().is_absolute():
                self.path(item)


def response(identifier, result=None, error=None):
    value = {"jsonrpc": "2.0", "id": identifier}
    if error:
        value["error"] = error
    else:
        value["result"] = result
    return value


def handle(adapter, message):
    identifier = message.get("id")
    try:
        if message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            return response(identifier, error={"code": -32600, "message": "invalid JSON-RPC request"})
        method = message["method"]
        if method.startswith("notifications/"):
            return None
        if method == "initialize":
            return response(identifier, {"protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
                                         "serverInfo": {"name": "shenghua", "version": "1"}})
        if method == "ping":
            return response(identifier, {})
        if method == "tools/list":
            return response(identifier, {"tools": TOOLS})
        if method == "tools/call":
            params = message.get("params", {})
            if not isinstance(params, dict) or not isinstance(params.get("name"), str):
                return response(identifier, error={"code": -32602, "message": "tools/call needs a tool name"})
            try:
                result = adapter.call(params["name"], params.get("arguments", {}))
                return response(identifier, {"content": [{"type": "text", "text": json.dumps(result, sort_keys=True)}],
                                             "structuredContent": result, "isError": False})
            except (ValueError, RuntimeError, OSError, shots.ShotError, subprocess.SubprocessError) as error:
                result = {"error": str(error)}
                return response(identifier, {"content": [{"type": "text", "text": str(error)}],
                                             "structuredContent": result, "isError": True})
        return response(identifier, error={"code": -32601, "message": f"method not found: {method}"})
    except Exception as error:
        return response(identifier, error={"code": -32603, "message": str(error)})


def serve(adapter, reader=None, writer=None):
    reader = reader or sys.stdin
    writer = writer or sys.stdout
    for line in reader:
        try:
            message = json.loads(line)
            reply = handle(adapter, message)
        except json.JSONDecodeError as error:
            reply = response(None, error={"code": -32700, "message": str(error)})
        if reply is not None:
            writer.write(json.dumps(reply, separators=(",", ":")) + "\n")
            writer.flush()
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-root", type=Path, action="append", default=[],
                        help="filesystem root tools may access; repeat for multiple roots (default: current directory)")
    args = parser.parse_args()
    roots = args.allow_root or [Path.cwd()]
    print("Shenghua MCP stdio server ready; requests and responses use newline-delimited JSON-RPC", file=sys.stderr)
    return serve(Adapter(roots))


if __name__ == "__main__":
    raise SystemExit(main())
