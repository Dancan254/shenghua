# Local job control

`scripts/jobs.py` runs transcription, presenter keying, chunked rendering, and encoding without holding an agent command open. It uses only Python's standard library and works on macOS and Linux.

```bash
python3 scripts/jobs.py start work transcribe recording.m4a --model small
python3 scripts/jobs.py start work key --quality master
python3 scripts/jobs.py start work render 95 work/voice.wav out.mp4 --blur 4
python3 scripts/jobs.py start work encode 95 work/voice.wav out.mp4
```

The controller supplies paths that belong to the work directory, such as transcription's `--outdir` and rendering's `index.html`. Other arguments go to the named pipeline script, which retains its normal validation and `Next:` guidance.

```bash
python3 scripts/jobs.py status work render
python3 scripts/jobs.py status work render --json
python3 scripts/jobs.py logs work render --follow
python3 scripts/jobs.py cancel work render
python3 scripts/jobs.py list work
```

State lives in `<work>/.jobs/<step>.json` and is replaced atomically. It records the command, input hashes and combined fingerprint, process and process group, status, progress, result or error, log path, and output artifacts. Human output is appended to `<step>.log`. Add `--json-events` immediately after `start` to also write timestamped output, progress, and completion events to `<step>.events.jsonl`:

```bash
python3 scripts/jobs.py start --json-events work render 95 work/voice.wav out.mp4
python3 scripts/jobs.py logs work render --events
```

One step per work directory can have a live writer. A duplicate start returns the existing job's status command. Cancellation terminates the entire process group, so a keyed or rendered frame cannot continue arriving from an old worker. Restart the same command to use the pipeline's existing resume behavior. A process that disappears without writing a result is marked `interrupted`, not successful.
