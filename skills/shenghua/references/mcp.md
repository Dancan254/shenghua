# Optional MCP adapter

`scripts/mcp_server.py` is a local stdio adapter for MCP-only clients and programmatic orchestration. It uses the existing scripts, shot validator, and job controller; the Agent Skill and CLI need no MCP runtime or extra Python package.

Start it with one or more explicit filesystem roots:

```bash
python3 scripts/mcp_server.py --allow-root /path/to/shenghuas --allow-root /path/to/recordings
```

Without `--allow-root`, only the current directory tree is accessible. Paths outside those roots are rejected. The server uses newline-delimited JSON-RPC 2.0 and MCP protocol `2025-03-26`, with `initialize`, `tools/list`, `tools/call`, and `ping`.

## Tools

- `shenghua_doctor`: read-only installation health.
- `shenghua_transcribe`: start local transcription and return its job state.
- `shenghua_trim`: trim after transcription.
- `shenghua_validate_shots`: validate `shots.json`, timing, and assets.
- `shenghua_job_start`, `shenghua_job_status`, `shenghua_job_logs`, `shenghua_job_cancel`: asynchronous key/render/encode jobs, reconnectable state, human or JSON-event logs, and process-group cancellation.
- `shenghua_deliver`: package a finished master.
- `shenghua_delivery`: list artifacts, the verification frame, credits, and optional master metadata.

There is deliberately no arbitrary-shell tool. Operation names, arguments, steps, and allowed roots are validated. Tool failures return MCP `isError` plus structured error text; protocol failures use JSON-RPC error codes. Audio and generated voices stay local.

The adapter supplies mechanics only. The skill/agent still makes creative decisions, and the human approvals for scripts, brand boards, shot lists, sourced media, and final listening remain in the workflow. Long operations return job handles rather than holding MCP requests open.
