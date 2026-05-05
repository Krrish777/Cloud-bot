# Cloud Thrift

Cloud Thrift is a demo-ready implementation of **Cloud Thrift: An Autonomous Cost Optimization Bot**. It follows the report modules: resource monitoring, policy engine, action executor, report generation, audit logging, and notification.

The project works without AWS credentials by using bundled sample AWS inventory data. The default mode is safe dry-run.

## Run

```powershell
.\run_dashboard.bat
```

Open:

```text
http://127.0.0.1:8000
```

## Run The Lambda-Style Pipeline

```powershell
.\run_dashboard.ps1
```

For a direct pipeline run:

```powershell
C:\Users\KHUSHI\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe lambda_function.py
```

## Run Tests

```powershell
.\run_tests.ps1
```

If PowerShell blocks scripts, use:

```powershell
PowerShell -ExecutionPolicy Bypass -File .\run_dashboard.ps1
PowerShell -ExecutionPolicy Bypass -File .\run_tests.ps1
```

## Main Files

- `monitor.py`: discovers EC2, EBS, RDS, Lambda, and cost data.
- `policy_engine.py`: evaluates thresholds and ranks savings recommendations.
- `action_executor.py`: processes optimization actions with safe dry-run/live-demo behavior.
- `report_generator.py`: writes JSON and CSV reports under `reports/`.
- `audit_logger.py`: stores audit records in `data/audit_log.jsonl` for demo mode.
- `notifier.py`: writes notification emails to `reports/outbox/` for demo mode.
- `lambda_function.py`: orchestrates the complete pipeline.
- `server.py`: runs the local web dashboard.

## Next.js Frontend (`web/`)

A polished Next.js 14 + Tailwind dashboard lives at `web/`. It's the recommended way to demo Cloud Thrift — bento-grid layout, animated count-up on the savings hero, live action feed.

```powershell
# Terminal 1 — backend (this directory)
python server.py

# Terminal 2 — frontend
cd web
npm install
npm run dev
# Open http://localhost:3000
```

The frontend calls two endpoints on `server.py`:
- `GET /api/snapshot` — initial inventory (added in this PR; runs no actions)
- `POST /api/run` — existing endpoint, runs the full optimization pipeline

`server.py` was patched to add CORS headers and the new `/api/snapshot` endpoint so the Next.js dev server (port 3000) can call the Python backend (port 8000).

See `web/README.md` for design notes and file structure.

## AWS Mode

The code includes optional read-only AWS discovery paths through Boto3 by passing `source="aws"`. Destructive AWS actions are blocked unless both are true:

```powershell
$env:CLOUD_THRIFT_ALLOW_MUTATIONS="true"
```

and `allow_aws_mutations` is set to `true` in `config.json`.
