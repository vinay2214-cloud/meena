// Architecture diagram for /about (UI spec §4.6), drawn from docs/02-ARCHITECTURE.md §1.
// Vertical so it stays legible on a 390 px phone. Colours come from the theme tokens.

type BoxProps = {
  y: number;
  h?: number;
  title: string;
  lines?: string[];
  tone?: "plain" | "twilio" | "llm" | "code";
};

const TONES = {
  plain: { fill: "var(--surface)", stroke: "var(--control-border)" },
  twilio: { fill: "var(--surface-2)", stroke: "var(--cool)" },
  llm: { fill: "var(--surface)", stroke: "var(--accent)" },
  code: { fill: "var(--surface)", stroke: "var(--primary)" },
} as const;

function Box({ y, h = 56, title, lines = [], tone = "plain", x = 20, w = 320 }: BoxProps & { x?: number; w?: number }) {
  const t = TONES[tone];
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={12} fill={t.fill} stroke={t.stroke} strokeWidth={1.5} />
      <text x={x + 16} y={y + 24} fontSize={15} fontWeight={600} fill="var(--text)">
        {title}
      </text>
      {lines.map((line, i) => (
        <text key={line} x={x + 16} y={y + 44 + i * 18} fontSize={13} fill="var(--muted)">
          {line}
        </text>
      ))}
    </g>
  );
}

function Arrow({ y1, y2, label }: { y1: number; y2: number; label: string }) {
  return (
    <g>
      <line x1={180} y1={y1} x2={180} y2={y2 - 6} stroke="var(--muted)" strokeWidth={1.5} markerEnd="url(#arrow)" />
      <text x={192} y={(y1 + y2) / 2 + 4} fontSize={12} fill="var(--muted)" fontFamily="var(--font-mono)">
        {label}
      </text>
    </g>
  );
}

export function ArchitectureDiagram() {
  return (
    <svg
      viewBox="0 0 360 700"
      role="img"
      aria-labelledby="arch-title arch-desc"
      className="h-auto w-full max-w-md"
    >
      <title id="arch-title">How a Meena call flows</title>
      <desc id="arch-desc">
        A phone or browser call reaches Twilio Voice. Twilio ConversationRelay turns speech into
        text and text into speech, and handles interruptions. Text goes over a WebSocket to the
        Meena server. There, a language model tags what the trainee did, plain code updates trust
        and checks facts and safety, and a second language model speaks as Meena. Memory is kept
        in SQLite. Live events stream to this web console.
      </desc>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX={5} refY={5} markerWidth={7} markerHeight={7} orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="var(--muted)" />
        </marker>
      </defs>

      <Box y={10} title="You" lines={["Phone call or browser call"]} />
      <Arrow y1={66} y2={96} label="voice" />
      <Box y={96} h={74} tone="twilio" title="Twilio Voice + ConversationRelay" lines={["Speech to text, text to speech,", "turn-taking and barge-in"]} />
      <Arrow y1={170} y2={200} label="text over WebSocket" />

      <rect x={10} y={200} width={340} height={360} rx={16} fill="none" stroke="var(--control-border)" strokeDasharray="4 4" />
      <text x={26} y={224} fontSize={13} fontWeight={600} fill="var(--muted)">
        Meena server (FastAPI)
      </text>
      <Box y={236} tone="llm" title="Tagger · language model" lines={["Labels what you did, e.g. OPEN_Q"]} />
      <Arrow y1={292} y2={318} label="proposes" />
      <Box y={318} h={74} tone="code" title="State engine · plain code" lines={["Decides trust and stance;", "checks facts and safety"]} />
      <Arrow y1={392} y2={418} label="directs" />
      <Box y={418} tone="llm" title="Persona · language model" lines={["Speaks as Meena, 2 short sentences"]} />
      <Box y={490} h={56} x={30} w={300} title="Memory · SQLite" lines={["Promises and traits across calls"]} />

      <Arrow y1={560} y2={590} label="live events (SSE)" />
      <Box y={590} title="This web console" lines={["Transcript, trust, events, report"]} />

      <g fontSize={12} fill="var(--muted)">
        <rect x={20} y={668} width={12} height={12} rx={3} fill="none" stroke="var(--accent)" strokeWidth={1.5} />
        <text x={38} y={679}>language model</text>
        <rect x={150} y={668} width={12} height={12} rx={3} fill="none" stroke="var(--primary)" strokeWidth={1.5} />
        <text x={168} y={679}>code decides</text>
        <rect x={262} y={668} width={12} height={12} rx={3} fill="none" stroke="var(--cool)" strokeWidth={1.5} />
        <text x={280} y={679}>Twilio</text>
      </g>
    </svg>
  );
}
