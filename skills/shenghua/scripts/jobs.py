#!/usr/bin/env python3
"""Run Shenghua's long steps as local, inspectable and cancellable jobs."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

SCRIPTS = Path(__file__).resolve().parent
ACTIVE = {"starting", "running", "cancelling"}
PROGRESS = re.compile(r"(?:progress\s+)?(\d+)\s*/\s*(\d+)(?:\s+(frames|lines|shots))?", re.I)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=path.name + ".", delete=False, encoding="utf-8") as handle:
        temporary = Path(handle.name)
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temporary, path)


def read_state(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise RuntimeError(f"cannot read job state {path}: {error}; Next: remove the corrupt state after checking its log") from error


def alive(state):
    if not state or state.get("status") not in ACTIVE or not state.get("pgid"):
        return False
    try:
        os.killpg(int(state["pgid"]), 0)
        return True
    except (ProcessLookupError, PermissionError, OSError):
        return False


def refresh(path):
    state = read_state(path)
    if state and state["status"] in ACTIVE and state.get("pgid") and not alive(state):
        state.update(status="interrupted", ended_at=now(), error="process ended without recording a result; re-run the step to resume")
        atomic_json(path, state)
        Path(state["lock"]).unlink(missing_ok=True)
    return state


def file_digest(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def build_command(work, step, arguments):
    if step == "transcribe":
        if not arguments or arguments[0].startswith("--"):
            raise RuntimeError("transcribe needs an input recording; Next: jobs.py start WORK transcribe INPUT [--model small]")
        source = str(Path(arguments[0]).expanduser().resolve())
        if not Path(source).is_file():
            raise RuntimeError(f"recording not found: {source}; Next: pass an existing audio or video file")
        if "--outdir" in arguments:
            raise RuntimeError("the controller owns --outdir; Next: omit it and pass the work directory to start")
        command = [sys.executable, str(SCRIPTS / "transcribe.py"), source, "--outdir", str(work), *arguments[1:]]
        inputs = [source]
        artifacts = ["words.json", "transcript.txt"]
    elif step == "key":
        command = [sys.executable, str(SCRIPTS / "key_greenscreen.py"), str(work), *arguments]
        inputs = [str(work / "take.json")]
        artifacts = ["presenter"]
    elif step in {"render", "encode"}:
        if len(arguments) < 3:
            raise RuntimeError(f"{step} needs DURATION VOICE OUT; Next: jobs.py start WORK {step} DURATION VOICE OUT [options]")
        duration, voice, out = arguments[:3]
        voice = str(Path(voice).expanduser().resolve())
        if not Path(voice).is_file():
            raise RuntimeError(f"voice audio not found: {voice}; Next: pass the trimmed voice.wav")
        if step == "render":
            index = work / "index.html"
            if not index.is_file():
                raise RuntimeError(f"composition not found: {index}; Next: run fill_template.py first")
            command = ["bash", str(SCRIPTS / "render-chunks.sh"), *arguments[3:], str(index), str(work), duration, voice, str(Path(out).expanduser().resolve())]
            inputs = [str(index), voice]
            artifacts = [str(Path(out).expanduser().resolve())]
        else:
            command = ["bash", str(SCRIPTS / "mix-encode.sh"), *arguments[3:], str(work), voice, duration, str(Path(out).expanduser().resolve())]
            inputs = [voice]
            artifacts = [str(Path(out).expanduser().resolve())]
    else:
        raise RuntimeError(f"unknown step {step}; Next: use transcribe, key, render or encode")
    fingerprint = hashlib.sha256(json.dumps(command, separators=(",", ":")).encode())
    existing_inputs = []
    for item in inputs:
        path = Path(item)
        if path.is_file():
            digest = file_digest(path)
            fingerprint.update(digest.encode())
            existing_inputs.append({"path": str(path), "sha256": digest})
    return command, existing_inputs, fingerprint.hexdigest(), artifacts


def paths_for(work, step):
    directory = work / ".jobs"
    return directory / f"{step}.json", directory / f"{step}.log", directory / f"{step}.events.jsonl", directory / f"{step}.lock"


def start_job(work, step, arguments, json_events=False):
    work = work.expanduser().resolve()
    work.mkdir(parents=True, exist_ok=True)
    state_path, log, events, lock = paths_for(work, step)
    previous = refresh(state_path)
    if alive(previous):
        raise RuntimeError(f"{step} is already {previous['status']} as {previous['id']}; Next: jobs.py status {work} {step}")
    command, inputs, fingerprint, artifacts = build_command(work, step, arguments)
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as error:
        current = refresh(state_path)
        if alive(current):
            raise RuntimeError(f"{step} already has a live writer; Next: jobs.py status {work} {step}") from error
        lock.unlink(missing_ok=True)
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    job_id = f"{step}-{int(time.time())}-{os.getpid()}"
    state = {
        "version": 1, "id": job_id, "step": step, "work": str(work), "command": command,
        "inputs": inputs, "fingerprint": fingerprint, "artifacts": artifacts,
        "status": "starting", "created_at": now(), "pid": None, "pgid": None,
        "log": str(log), "events": str(events) if json_events else None,
        "lock": str(lock), "state": str(state_path), "json_events": json_events,
    }
    atomic_json(state_path, state)
    log.touch()
    if json_events:
        events.touch()
    process = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "_supervise", str(state_path)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    state.update(pid=process.pid, pgid=process.pid)
    atomic_json(state_path, state)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        current = read_state(state_path)
        if current.get("pid") is not None or current.get("status") in {"failed", "succeeded"}:
            return current
        if process.poll() is not None:
            break
        time.sleep(.02)
    raise RuntimeError(f"job {job_id} did not start; Next: inspect {log} and {state_path}")


def append_event(path, event):
    if not path:
        return
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")
        handle.flush()


def supervise(state_path):
    state_path = Path(state_path)
    state = read_state(state_path)
    lock = Path(state["lock"])
    process = None
    try:
        process = subprocess.Popen(
            state["command"], cwd=state["work"], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        )
        state.update(pid=process.pid, pgid=os.getpgid(process.pid), status="running", started_at=now())
        atomic_json(state_path, state)
        with Path(state["log"]).open("a", encoding="utf-8") as log:
            for line in process.stdout:
                log.write(line)
                log.flush()
                event = {"time": now(), "job": state["id"], "type": "output", "message": line.rstrip()}
                match = PROGRESS.search(line)
                if match:
                    completed, total = int(match.group(1)), int(match.group(2))
                    state["progress"] = {"completed": completed, "total": total, "fraction": completed / total if total else 0}
                    event.update(type="progress", progress=state["progress"])
                    atomic_json(state_path, state)
                if state.get("json_events"):
                    append_event(state["events"], event)
        code = process.wait()
        state["returncode"] = code
        state["artifacts"] = [
            {"path": item, "exists": (Path(item) if Path(item).is_absolute() else Path(state["work"]) / item).exists()}
            for item in state["artifacts"]
        ]
        if code == 0:
            state.update(status="succeeded", ended_at=now(), result={"artifacts": state["artifacts"]})
        else:
            state.update(status="failed", ended_at=now(), error=f"command exited with status {code}; inspect the log for the named input and Next guidance")
        atomic_json(state_path, state)
        if state.get("json_events"):
            append_event(state["events"], {"time": now(), "job": state["id"], "type": state["status"], "returncode": code})
        return code
    except Exception as error:
        if process is not None and process.poll() is None:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                except OSError:
                    pass
        state.update(status="failed", ended_at=now(), error=str(error))
        atomic_json(state_path, state)
        with Path(state["log"]).open("a", encoding="utf-8") as log:
            log.write(f"job supervisor failed: {error}\nNext: fix the named error and restart the job\n")
        return 1
    finally:
        lock.unlink(missing_ok=True)


def cancel_job(work, step, timeout=5):
    state_path, _, _, _ = paths_for(work.expanduser().resolve(), step)
    state = read_state(state_path)
    if not state:
        raise RuntimeError(f"no {step} job in {work}; Next: jobs.py list {work}")
    if not alive(state):
        return refresh(state_path)
    state.update(status="cancelling", cancel_requested_at=now())
    atomic_json(state_path, state)
    pgid = int(state["pgid"])
    os.killpg(pgid, signal.SIGTERM)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not alive(state):
            break
        time.sleep(.05)
    if alive(state):
        os.killpg(pgid, signal.SIGKILL)
    state.update(status="cancelled", ended_at=now(), error="cancelled by request; re-run the step to resume from completed work")
    atomic_json(state_path, state)
    Path(state["lock"]).unlink(missing_ok=True)
    return state


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    sub = result.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="start transcribe, key, render or encode")
    start.add_argument("work", type=Path)
    start.add_argument("step", choices=("transcribe", "key", "render", "encode"))
    start.add_argument("arguments", nargs=argparse.REMAINDER)
    start.add_argument("--json-events", action="store_true")
    for name in ("status", "logs", "cancel"):
        command = sub.add_parser(name)
        command.add_argument("work", type=Path)
        command.add_argument("step", choices=("transcribe", "key", "render", "encode"))
        if name == "status":
            command.add_argument("--json", action="store_true")
        if name == "logs":
            command.add_argument("--events", action="store_true")
            command.add_argument("--follow", action="store_true")
    listing = sub.add_parser("list")
    listing.add_argument("work", type=Path)
    listing.add_argument("--json", action="store_true")
    sub.add_parser("_supervise", help=argparse.SUPPRESS).add_argument("state", type=Path)
    return result


def main():
    args = parser().parse_args()
    try:
        if args.command == "_supervise":
            return supervise(args.state)
        if args.command == "start":
            state = start_job(args.work, args.step, args.arguments, args.json_events)
        elif args.command == "cancel":
            state = cancel_job(args.work, args.step)
            print(f"{state['id']} · {state['status']}")
            print(f"Next: restart with the same command to resume, or inspect {state['log']}")
            return 0
        elif args.command == "logs":
            work = args.work.expanduser().resolve()
            state_path, log, events, _ = paths_for(work, args.step)
            state = read_state(state_path)
            path = events if args.events else log
            if not path.is_file():
                raise RuntimeError(f"no log at {path}; Next: start the step first")
            with path.open(encoding="utf-8") as handle:
                while True:
                    line = handle.readline()
                    if line:
                        print(line, end="")
                    elif args.follow and alive(read_state(state_path)):
                        time.sleep(.2)
                    else:
                        break
            return 0
        elif args.command == "list":
            states = []
            for path in sorted((args.work.expanduser().resolve() / ".jobs").glob("*.json")):
                state = refresh(path)
                if state:
                    states.append(state)
            if args.json:
                print(json.dumps(states, indent=2, sort_keys=True))
            else:
                for state in states:
                    print(f"{state['step']} · {state['status']} · {state['id']}")
                print("Next: jobs.py status WORK STEP --json")
            return 0
        else:
            state = refresh(paths_for(args.work.expanduser().resolve(), args.step)[0])
            if not state:
                raise RuntimeError(f"no {args.step} job; Next: start it with jobs.py start")
            if args.json:
                print(json.dumps(state, indent=2, sort_keys=True))
                return 0
        print(f"{state['id']} · {state['status']} · {state.get('step')}")
        if state.get("progress"):
            print(f"progress {state['progress']['completed']}/{state['progress']['total']}")
        if state.get("error"):
            print(state["error"])
        print(f"Next: jobs.py logs {state['work']} {state['step']}" + (" --follow" if state["status"] in ACTIVE else ""))
        return 0 if state["status"] not in {"failed", "interrupted"} else 1
    except (RuntimeError, OSError) as error:
        print(error, file=sys.stderr)
        if "Next:" not in str(error):
            print("Next: check the work directory and step arguments", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
