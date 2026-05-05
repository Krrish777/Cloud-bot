# Cloud Thrift — Web

Next.js 14 + Tailwind frontend for Cloud Thrift. **Pacific** design — premium SaaS aesthetic, light theme, savings number is the visual hero. Built for a 60-second hackathon demo.

## Run (two terminals)

```powershell
# Terminal 1 — backend (from repo root)
python server.py
# → http://127.0.0.1:8000

# Terminal 2 — frontend
cd web
npm install      # first time only
npm run dev
# → http://localhost:3000
```

Optional: copy `.env.example` to `.env.local` to point at a non-default backend URL (defaults to `http://127.0.0.1:8000`).

## What gets called

| Endpoint              | When                | Purpose                                      |
| --------------------- | ------------------- | -------------------------------------------- |
| `GET  /api/snapshot`  | on page load        | inventory + utilization (no actions executed)|
| `POST /api/run`       | on **Scan** click   | full optimization pipeline (recs + actions)  |

The frontend is a thin shell — no business logic duplicated from the Python side.

## File structure

```
web/
├── app/
│   ├── layout.tsx       # root layout, font loading (Cabinet Grotesk + General Sans)
│   ├── page.tsx         # the dashboard — single-page, all components inline
│   └── globals.css      # design tokens + custom CSS effects
├── lib/
│   ├── api.ts           # typed fetch wrappers
│   └── types.ts         # TS types mirroring the Python response shapes
├── tailwind.config.ts   # Pacific design tokens (colors, fonts, shadows)
└── package.json
```

## Design notes

- **Bento grid** layout: hero savings (col-span-8) + idle/stopped stack (col-span-4); CPU heatmap (col-span-5) + action feed (col-span-7); resources table full width.
- **Hero** uses gradient text (`background-clip: text`) on the savings number plus a subtle gradient-mesh background.
- **Count-up** animation runs on initial load and on every scan.
- **Light-only** theme — better for projector/stage lighting at hackathons.
- Fonts loaded from Fontshare (free, no API key): Cabinet Grotesk display + General Sans body.

## Switching to real AWS later

The backend already supports it — set `source="aws"` in the request body, configure AWS creds via env, set `CLOUD_THRIFT_ALLOW_MUTATIONS=true` for destructive actions. The frontend doesn't change.
