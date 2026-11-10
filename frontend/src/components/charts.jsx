// Graphiques SVG légers (sans dépendance) : barres groupées avec écart-type et
// courbe avec bande ±σ. Infobulle au survol, couleurs via variables CSS
// (--series-*), libellés de valeur directs : l'identité n'est jamais portée
// par la couleur seule.
import { useState } from "react";

const fmt = (v) => (v == null ? "—" : Number(v).toFixed(3));

function Tooltip({ tip }) {
  if (!tip) return null;
  return (
    <div className="viz-tip" style={{ left: `${tip.x}%`, top: `${tip.y}%` }}>
      <strong>{tip.title}</strong>
      {tip.lines.map((l) => (
        <span key={l}>{l}</span>
      ))}
    </div>
  );
}

export function Legend({ series }) {
  if (series.length < 2) return null;
  return (
    <div className="viz-legend">
      {series.map((s) => (
        <span key={s.key}>
          <i style={{ background: `var(${s.color})` }} />
          {s.label}
        </span>
      ))}
    </div>
  );
}

/**
 * Barres groupées.
 * groups : [{ key, label }] ; series : [{ key, label, color }]
 * value(groupKey, seriesKey) -> { mean, std }
 */
export function GroupedBars({ groups, series, value, max = 1, height = 300, width = 900 }) {
  const [tip, setTip] = useState(null);
  const W = width;
  const H = height;
  const pad = { l: 40, r: 8, t: 24, b: 30 };
  const iw = W - pad.l - pad.r;
  const ih = H - pad.t - pad.b;
  const gw = iw / groups.length;
  const bw = Math.min(46, (gw * 0.72) / series.length);
  const gap = 2;
  const y = (v) => pad.t + ih - (Math.max(0, Math.min(v, max)) / max) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);

  return (
    <div className="viz">
      <Legend series={series} />
      <div className="viz-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" onMouseLeave={() => setTip(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line className="viz-grid" x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} />
              <text className="viz-axis" x={pad.l - 6} y={y(t) + 4} textAnchor="end">
                {t.toFixed(2)}
              </text>
            </g>
          ))}
          {groups.map((g, gi) => {
            const total = series.length * bw + (series.length - 1) * gap;
            const x0 = pad.l + gi * gw + (gw - total) / 2;
            return (
              <g key={g.key}>
                {series.map((s, si) => {
                  const v = value(g.key, s.key);
                  if (!v || v.mean == null) return null;
                  const x = x0 + si * (bw + gap);
                  const top = y(v.mean);
                  const h = pad.t + ih - top;
                  const r = Math.min(4, h / 2, bw / 2);
                  const path = `M${x},${pad.t + ih} V${top + r} Q${x},${top} ${x + r},${top} H${
                    x + bw - r
                  } Q${x + bw},${top} ${x + bw},${top + r} V${pad.t + ih} Z`;
                  const cx = x + bw / 2;
                  const show = () =>
                    setTip({
                      x: (cx / W) * 100,
                      y: (top / H) * 100,
                      title: `${s.label} · ${g.label}`,
                      lines: [
                        `moyenne ${fmt(v.mean)}`,
                        ...(v.std != null ? [`écart-type ±${fmt(v.std)}`] : []),
                      ],
                    });
                  return (
                    <g key={s.key} onMouseEnter={show} onFocus={show} tabIndex={0}>
                      <rect
                        x={x - gap}
                        y={pad.t}
                        width={bw + 2 * gap}
                        height={ih}
                        fill="transparent"
                      />
                      <path d={path} style={{ fill: `var(${s.color})` }} />
                      {v.std != null && v.std > 0 && (
                        <g className="viz-err">
                          <line x1={cx} x2={cx} y1={y(v.mean + v.std)} y2={y(v.mean - v.std)} />
                          <line x1={cx - 5} x2={cx + 5} y1={y(v.mean + v.std)} y2={y(v.mean + v.std)} />
                          <line x1={cx - 5} x2={cx + 5} y1={y(v.mean - v.std)} y2={y(v.mean - v.std)} />
                        </g>
                      )}
                      <text
                        className="viz-val"
                        x={cx}
                        y={Math.max(pad.t - 6, y(v.mean + (v.std || 0)) - 6)}
                        textAnchor="middle"
                      >
                        {Number(v.mean).toFixed(2)}
                      </text>
                    </g>
                  );
                })}
                <text className="viz-axis" x={pad.l + gi * gw + gw / 2} y={H - 9} textAnchor="middle">
                  {g.label}
                </text>
              </g>
            );
          })}
          <line className="viz-base" x1={pad.l} x2={W - pad.r} y1={pad.t + ih} y2={pad.t + ih} />
        </svg>
        <Tooltip tip={tip} />
      </div>
    </div>
  );
}

/**
 * Courbe sur un axe ordinal (rangs LoRA, niveaux de bruit…), bande ±σ.
 * points : [{ label, mean, std }]
 */
export function LineChart({
  points,
  max = 1,
  height = 260,
  width = 900,
  color = "--series-1",
  xTitle,
}) {
  const [tip, setTip] = useState(null);
  const W = width;
  const H = height;
  const pad = { l: 40, r: 28, t: 26, b: xTitle ? 46 : 30 };
  const iw = W - pad.l - pad.r;
  const ih = H - pad.t - pad.b;
  const x = (i) => pad.l + (points.length === 1 ? iw / 2 : (i / (points.length - 1)) * iw);
  const y = (v) => pad.t + ih - (Math.max(0, Math.min(v, max)) / max) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.mean)}`).join(" ");
  const band =
    points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.mean + (p.std || 0))}`).join(" ") +
    " " +
    [...points]
      .map((p, i) => ({ p, i }))
      .reverse()
      .map(({ p, i }) => `L${x(i)},${y(p.mean - (p.std || 0))}`)
      .join(" ") +
    " Z";

  return (
    <div className="viz">
      <div className="viz-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" onMouseLeave={() => setTip(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line className="viz-grid" x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} />
              <text className="viz-axis" x={pad.l - 6} y={y(t) + 4} textAnchor="end">
                {t.toFixed(2)}
              </text>
            </g>
          ))}
          <path d={band} style={{ fill: `var(${color})`, opacity: 0.14 }} />
          <path d={line} fill="none" strokeWidth="2" style={{ stroke: `var(${color})` }} />
          {points.map((p, i) => {
            const show = () =>
              setTip({
                x: (x(i) / W) * 100,
                y: (y(p.mean) / H) * 100,
                title: p.label,
                lines: [
                  `moyenne ${fmt(p.mean)}`,
                  ...(p.std != null ? [`écart-type ±${fmt(p.std)}`] : []),
                ],
              });
            return (
              <g key={p.label} onMouseEnter={show} onFocus={show} tabIndex={0}>
                <rect x={x(i) - 22} y={pad.t} width={44} height={ih} fill="transparent" />
                <circle
                  className="viz-dot"
                  cx={x(i)}
                  cy={y(p.mean)}
                  r="5"
                  style={{ fill: `var(${color})` }}
                />
                <text
                  className="viz-val"
                  x={x(i) + (i === 0 ? 8 : i === points.length - 1 ? -8 : 0)}
                  y={y(p.mean) - 11}
                  textAnchor={i === 0 ? "start" : i === points.length - 1 ? "end" : "middle"}
                >
                  {Number(p.mean).toFixed(2)}
                </text>
                <text className="viz-axis" x={x(i)} y={pad.t + ih + 18} textAnchor="middle">
                  {p.label}
                </text>
              </g>
            );
          })}
          <line className="viz-base" x1={pad.l} x2={W - pad.r} y1={pad.t + ih} y2={pad.t + ih} />
          {xTitle && (
            <text className="viz-axis" x={pad.l + iw / 2} y={H - 6} textAnchor="middle">
              {xTitle}
            </text>
          )}
        </svg>
        <Tooltip tip={tip} />
      </div>
    </div>
  );
}
