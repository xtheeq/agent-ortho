import { useEffect, useMemo } from "react";
import {
  BarVisualizer,
  ControlBar,
  RoomAudioRenderer,
  SessionProvider,
  useAgent,
  useSession,
} from "@livekit/components-react";
import { TokenSource } from "livekit-client";
import "@livekit/components-styles";

// LiveKit Cloud -> Project -> Settings -> Development token server -> Token server ID.
// The development token server is for testing only; see the README for production.
const TOKEN_SERVER_ID = import.meta.env.VITE_LIVEKIT_TOKEN_SERVER_ID as
  | string
  | undefined;

// The agent's dispatch name: @server.rtc_session(agent_name="agent-ortho").
const AGENT_NAME = import.meta.env.VITE_LIVEKIT_AGENT_NAME ?? "agent-ortho";

export default function App() {
  if (!TOKEN_SERVER_ID) {
    return (
      <div data-lk-theme="default" className="app">
        <div className="card">
          <h1>Agent-Ortho</h1>
          <p>
            Set <code>VITE_LIVEKIT_TOKEN_SERVER_ID</code> in{" "}
            <code>frontend/.env.local</code> (copy <code>.env.example</code>).
          </p>
          <p>
            Find it in LiveKit Cloud under Project &rarr; Settings &rarr;
            Development token server.
          </p>
        </div>
      </div>
    );
  }

  return <AgentSession />;
}

function AgentSession() {
  const tokenSource = useMemo(
    () => TokenSource.developmentTokenServer(TOKEN_SERVER_ID!),
    [],
  );
  const session = useSession(tokenSource, { agentName: AGENT_NAME });

  useEffect(() => {
    session.start();
    return () => {
      session.end();
    };
  }, []);

  return (
    <SessionProvider session={session}>
      <div data-lk-theme="default" className="app">
        <AgentView />
        <ControlBar
          controls={{ microphone: true, camera: false, screenShare: false }}
        />
        <RoomAudioRenderer />
      </div>
    </SessionProvider>
  );
}

function AgentView() {
  const agent = useAgent();

  return (
    <div className="card">
      <h1>Agent-Ortho</h1>
      <p className="state">Agent state: {agent.state}</p>
      {agent.canListen && (
        <BarVisualizer
          track={agent.microphoneTrack}
          state={agent.state}
          barCount={5}
        />
      )}
    </div>
  );
}
