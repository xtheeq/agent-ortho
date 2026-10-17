# Agent-Ortho frontend

A Vite + React app that connects to the deployed Agent-Ortho voice agent using
LiveKit's own components. It is a **static build** — no Worker script, no
backend.

## How it works

- `TokenSource.developmentTokenServer(...)` fetches a token from LiveKit Cloud,
  so `useSession` connects and dispatches the agent.
- A dev caller picker starts a session in a `dev-<patient_id>` room. The agent
  resolves that to the same phone → candidates → verification path as a real
  call.
- The picker list is generated from the agent's seed:
  `uv run python scripts/export_demo_patients.py`.

## Local development

```console
cd frontend
npm install
cp .env.example .env.local   # paste the token server ID
npm run dev
```

## Deploy to Cloudflare

Cloudflare now directs new static sites to **Workers Static Assets** (Pages is
the legacy path). This app needs no Worker code — just a minimal
`wrangler.jsonc`, which declares the Worker name, a compatibility date, and
`assets.directory: ./dist` with SPA fallback.

Enable the token server first: **LiveKit Cloud → Project → Settings →
Development token server**, turn it on, copy the **Token server ID**.

Then in Cloudflare: **Workers & Pages → Create → Workers → Connect to Git**, pick
this repo, and set:

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` (the default) |
| Environment variable | `VITE_LIVEKIT_TOKEN_SERVER_ID=<token server id>` — add it for **both Production and Preview** |

The committed `wrangler.jsonc` names the Worker **`agent-ortho`**. That name
must match the Worker your custom domain points at — `wrangler deploy` will
otherwise create or target a different Worker. Committing this file also stops
`wrangler deploy` from running its interactive Vite auto-setup on every build.
The token server ID is baked into the bundle at build time, so changing it needs
a new deploy.

> The repo root is the Python agent, so the **root directory must be
> `frontend`**.

<details>
<summary>Cloudflare Pages (legacy)</summary>

Pages still works, but Cloudflare no longer recommends it for new projects.
If you use it: root directory `frontend`, build command `npm run build`, build
output directory `dist`, and the same environment variable.

</details>

## Security

The development token server is for **testing only** — any client can mint a
token with any permissions. Fine for a demo. Before this is public or
patient-facing, replace it with a real token endpoint that authenticates users
and has a rate limit (LiveKit's [endpoint token
generation](https://docs.livekit.io/frontends/build/authentication/endpoint/)).
