import { useEffect, useMemo, useState } from "react";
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
import demoPatients from "./demo-patients.json";

// LiveKit Cloud -> Project -> Settings -> Development token server -> Token server ID.
// The development token server is for testing only; see the README for production.
const TOKEN_SERVER_ID = import.meta.env.VITE_LIVEKIT_TOKEN_SERVER_ID as
  | string
  | undefined;

// The agent's dispatch name: @server.rtc_session(agent_name="agent-ortho").
const AGENT_NAME = import.meta.env.VITE_LIVEKIT_AGENT_NAME ?? "agent-ortho";

type DemoPatient = {
  id: string;
  name: string;
  name_latin: string;
  procedure: string;
  side: string;
  surgery_date: string;
};

const patients = demoPatients as DemoPatient[];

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

  return <PersonPicker />;
}

function PersonPicker() {
  const [selected, setSelected] = useState<DemoPatient | null>(null);

  if (selected) {
    return (
      <Call key={selected.id} patient={selected} onEnd={() => setSelected(null)} />
    );
  }

  return (
    <div data-lk-theme="default" className="app">
      <div className="card">
        <h1>Agent-Ortho</h1>
        <p className="state">Choose a caller to start the conversation</p>
        <ul className="patients">
          {patients.map((patient) => (
            <li key={patient.id}>
              <button type="button" onClick={() => setSelected(patient)}>
                <span className="patient-name">{patient.name}</span>
                <span className="patient-meta">
                  {patient.procedure}
                  {patient.side ? ` · ${patient.side}` : ""} · {patient.id}
                  {patient.name_latin ? ` · say "${patient.name_latin}"` : ""}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="hint">
          Dev picker. In production the caller is identified by phone number.
        </p>
      </div>
    </div>
  );
}

function Call({
  patient,
  onEnd,
}: {
  patient: DemoPatient;
  onEnd: () => void;
}) {
  const tokenSource = useMemo(
    () => TokenSource.developmentTokenServer(TOKEN_SERVER_ID!),
    [],
  );
  // The selected person travels in the room name; the agent resolves it to the
  // same phone-to-candidates path as a real call.
  const session = useSession(tokenSource, {
    roomName: `dev-${patient.id}`,
    agentName: AGENT_NAME,
  });

  useEffect(() => {
    session.start();
    return () => {
      session.end();
    };
  }, []);

  return (
    <SessionProvider session={session}>
      <div data-lk-theme="default" className="app">
        <CallerView patient={patient} />
        <ControlBar
          controls={{ microphone: true, camera: false, screenShare: false }}
        />
        <RoomAudioRenderer />
        <button type="button" className="secondary" onClick={onEnd}>
          Change caller
        </button>
      </div>
    </SessionProvider>
  );
}

function CallerView({ patient }: { patient: DemoPatient }) {
  const agent = useAgent();

  return (
    <div className="card">
      <h1>{patient.name}</h1>
      <p className="state">
        {patient.procedure}
        {patient.side ? ` · ${patient.side}` : ""} · {patient.id}
      </p>
      <p className="state">Agent: {agent.state}</p>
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
