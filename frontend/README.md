# Agent-Ortho frontend

A minimal React (Vite) frontend that connects to the deployed Agent-Ortho voice
agent using LiveKit's own components. It starts a session, dispatches the agent
by name, and renders an agent-state view with a control bar — no custom WebRTC
code.

## How it works

- `useSession(tokenSource, { agentName: "agent-ortho" })` fetches a token, joins
  a room, and dispatches the deployed agent. The agent registers itself with
  `@server.rtc_session(agent_name="agent-ortho")`, which requires **explicit
  dispatch**, so the frontend must name it.
- `SessionProvider`, `useAgent`, `ControlBar`, `BarVisualizer`, and
  `RoomAudioRenderer` come from `@livekit/components-react`.
- Tokens come from LiveKit Cloud's **development token server**.

## Setup

```console
cd frontend
npm install
cp .env.example .env.local
```

In LiveKit Cloud: **Project → Settings → Development token server** → enable it,
then copy the **Token server ID** into `VITE_LIVEKIT_TOKEN_SERVER_ID` in
`.env.local`. `VITE_LIVEKIT_AGENT_NAME` defaults to `agent-ortho`.

## Run

```console
npm run dev      # http://localhost:5173
npm run build    # type-check + production bundle into dist/
```

Open the app, allow the microphone, and the agent joins and greets in Tanglish.

## Selecting a caller (dev only)

In production the caller is identified by their phone number. For testing there
is a picker of synthetic patients. Selecting one starts a session in a
`dev-<patient_id>` room; the agent resolves that to the same
phone → candidates → verification path a real call takes.

The list is generated from the seed CSV:

```console
uv run python scripts/export_demo_patients.py
```

## Production note

The development token server is **testing only** — any client can request a
token with any permissions. For production, replace it with a token endpoint
that authenticates users and mints tokens server-side, including the agent
dispatch:

```ts
const tokenSource = TokenSource.endpoint("/api/token");
const session = useSession(tokenSource, { agentName: "agent-ortho" });
```

See the [endpoint token generation guide](https://docs.livekit.io/frontends/build/authentication/endpoint/).
