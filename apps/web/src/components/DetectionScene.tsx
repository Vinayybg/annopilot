/** A looping viewfinder: litter slides past, the model boxes each item in its label colour and a
 *  person accepts or rejects it. Pure SVG and CSS, so it needs no images and no script. */

interface Item {
  cls: string;
  color: string;
  score: string;
  verdict: "accept" | "reject";
  box: [number, number, number, number]; // x, y, w, h around the object, local coordinates
  art: JSX.Element;
}

const ITEMS: Item[] = [
  {
    cls: "bottle",
    color: "#e6194b",
    score: "0.91",
    verdict: "accept",
    box: [-24, -62, 48, 120],
    art: (
      <>
        <rect x="-22" y="-30" width="44" height="86" rx="15" fill="#5aa8f0" opacity="0.9" />
        <rect x="-9" y="-52" width="18" height="26" rx="4" fill="#5aa8f0" opacity="0.9" />
        <rect x="-11" y="-60" width="22" height="10" rx="3" fill="#f58231" />
        <rect x="-22" y="2" width="44" height="26" fill="#eef0f3" opacity="0.92" />
        <rect x="-15" y="-22" width="6" height="56" rx="3" fill="#fff" opacity="0.4" />
      </>
    ),
  },
  {
    cls: "can_metal",
    color: "#4363d8",
    score: "0.87",
    verdict: "accept",
    box: [-28, -46, 56, 92],
    art: (
      <>
        <rect x="-26" y="-38" width="52" height="76" rx="5" fill="#cfd6de" />
        <rect x="-26" y="-18" width="52" height="30" fill="#e6194b" />
        <ellipse cx="0" cy="-38" rx="26" ry="6" fill="#aeb7c1" />
        <rect x="-18" y="-34" width="5" height="68" rx="2" fill="#fff" opacity="0.5" />
      </>
    ),
  },
  {
    cls: "cigarette",
    color: "#f032e6",
    score: "0.42",
    verdict: "reject",
    box: [-54, -18, 108, 36],
    art: (
      <g transform="rotate(-12)">
        <rect x="-48" y="-5" width="70" height="10" rx="2" fill="#f1ece2" />
        <rect x="22" y="-5" width="26" height="10" rx="2" fill="#e0873a" />
        <circle cx="-48" cy="0" r="5" fill="#8a8f96" />
      </g>
    ),
  },
  {
    cls: "cup_container",
    color: "#f58231",
    score: "0.78",
    verdict: "accept",
    box: [-36, -46, 72, 86],
    art: (
      <>
        <path d="M-30 -34 L30 -34 L22 38 L-22 38 Z" fill="#f4f1ea" />
        <path d="M-27 -8 L27 -8 L25 8 L-25 8 Z" fill="#f58231" />
        <rect x="-34" y="-44" width="68" height="10" rx="4" fill="#3b4350" />
      </>
    ),
  },
  {
    cls: "bag_wrapper",
    color: "#46f0f0",
    score: "0.83",
    verdict: "accept",
    box: [-44, -38, 88, 72],
    art: (
      <>
        <polygon points="-34,30 -40,-6 -20,-30 6,-22 24,-34 40,-4 30,30" fill="#46f0f0" opacity="0.8" />
        <polyline points="-20,-30 -8,6 6,-22 16,10 24,-34" fill="none" stroke="#c8fbfb" strokeWidth="2" opacity="0.8" />
      </>
    ),
  },
  {
    cls: "carton_paper",
    color: "#911eb4",
    score: "0.74",
    verdict: "accept",
    box: [-36, -32, 72, 64],
    art: (
      <>
        <rect x="-34" y="-30" width="68" height="60" fill="#b98b5e" />
        <path d="M-34 -30 L0 -14 L34 -30" fill="none" stroke="#8a6340" strokeWidth="2.5" />
        <path d="M0 -14 V30" stroke="#8a6340" strokeWidth="2.5" />
      </>
    ),
  },
];

const DURATION = 24; // seconds for one item to cross the frame

export default function DetectionScene() {
  return (
    <figure className="scene" aria-label="Animation: items slide through a viewfinder, the model draws a labelled box around each, and the person accepts or rejects it">
      <svg viewBox="0 0 640 420" role="img" aria-hidden="true">
        <defs>
          <pattern id="grit" width="14" height="14" patternUnits="userSpaceOnUse">
            <circle cx="3" cy="4" r="1" fill="#2c343c" />
            <circle cx="10" cy="10" r="1.2" fill="#242b32" />
          </pattern>
        </defs>
        <rect width="640" height="420" fill="#161b20" />
        <rect y="300" width="640" height="120" fill="#1d2329" />
        <rect y="300" width="640" height="120" fill="url(#grit)" />
        <line x1="0" y1="300" x2="640" y2="300" stroke="#2f3943" strokeWidth="2" />
        <rect x="224" y="40" width="192" height="320" className="zone" />
        {ITEMS.map((it, i) => {
          const delay = `${-(i * DURATION) / ITEMS.length}s`;
          const [bx, by, bw, bh] = it.box;
          const chipW = (it.cls.length + 5) * 7.3 + 32;
          const resting = 90 + i * 92;
          return (
            <g key={it.cls} transform="translate(0 236) scale(1.32)" className={i >= 4 ? "extra" : undefined}>
              <g className="slide" style={{ animationDuration: `${DURATION}s`, animationDelay: delay, ["--rest" as string]: `${resting}px` }}>
                <ellipse cx="0" cy={by + bh + 4} rx={bw * 0.55} ry="5" fill="#000" opacity="0.35" />
                {it.art}
                <g className="det" style={{ animationDuration: `${DURATION}s`, animationDelay: delay }}>
                  <rect x={bx - 7} y={by - 7} width={bw + 14} height={bh + 14} rx="3" fill={it.color} opacity="0.14" />
                  <rect className="draw" pathLength={100} x={bx - 7} y={by - 7} width={bw + 14} height={bh + 14} rx="3" fill="none" stroke={it.color} strokeWidth="2.4"
                    style={{ animationDuration: `${DURATION}s`, animationDelay: delay }} />
                  <g className="chip" style={{ animationDuration: `${DURATION}s`, animationDelay: delay }}>
                    <rect x={bx - 7} y={by - 29} width={chipW} height="21" rx="3" fill={it.color} />
                    <text x={bx} y={by - 14} className="chip-text">
                      {it.cls} {it.score}
                    </text>
                    <circle
                      className={it.verdict === "accept" ? "dot-accept" : "dot-reject"}
                      cx={bx - 7 + chipW - 14}
                      cy={by - 18.5}
                      r="6"
                      style={{ animationDuration: `${DURATION}s`, animationDelay: delay }}
                    />
                    {it.verdict === "accept" ? (
                      <path className="mark-ok" d={`M${bx - 7 + chipW - 17} ${by - 18.5} l2.4 2.6 l4.6 -5.2`} style={{ animationDuration: `${DURATION}s`, animationDelay: delay }} />
                    ) : (
                      <path className="mark-no" d={`M${bx - 7 + chipW - 17} ${by - 21.5} l6 6 M${bx - 7 + chipW - 11} ${by - 21.5} l-6 6`} style={{ animationDuration: `${DURATION}s`, animationDelay: delay }} />
                    )}
                  </g>
                </g>
              </g>
            </g>
          );
        })}
        <g className="frame-marks" fill="none" strokeWidth="3" strokeLinecap="round">
          <path d="M16 46V16h30M594 16h30v30M624 374v30h-30M46 404H16v-30" stroke="#3dd6d0" />
          <path d="M320 196v16M312 204h16" stroke="#3dd6d0" strokeWidth="1.6" opacity="0.7" />
        </g>
      </svg>
      <figcaption className="scene-key">
        <span><i style={{ background: "#f0b34a" }} />needs a person</span>
        <span><i style={{ background: "#86d07a" }} />accepted</span>
        <span><i style={{ background: "#ee6b5e" }} />rejected</span>
      </figcaption>
    </figure>
  );
}
