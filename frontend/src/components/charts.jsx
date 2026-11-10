// Graphiques SVG légers (sans dépendance) : barres groupées avec écart-type et
// courbe avec bande ±σ. Infobulle au survol, couleurs via variables CSS
// (--series-*), libellés de valeur directs : l'identité n'est jamais portée
// par la couleur seule. Le SVG est dessiné à la largeur réelle de son
// conteneur (1 unité = 1 px) : le texte garde sa taille sur mobile.
import { useEffect, useRef, useState } from "react";

const fmt = (v) => (v == null ? "—" : Number(v).toFixed(3));
const MIN_WIDTH = 160;

/** Largeur courante d'un élément (ResizeObserver), ``fallback`` avant mesure.
 *  Les mesures transitoires très étroites (mise en page en cours) sont ignorées. */
function useWidth(fallback) {
  const ref = useRef(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(([entry]) => {
      const next = Math.round(entry.contentRect.width);
      if (next >= MIN_WIDTH) setWidth(next);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

/** Coupe un libellé en lignes tenant dans ``maxWidth`` px (≈ 6,3 px / car.). */
function wrapLabel(label, maxWidth) {
  const maxChars = Math.max(4, Math.floor(maxWidth / 6.3));
  const lines = [];
  for (const word of label.split(" ")) {
    const last = lines[lines.length - 1];
    if (last && `${last} ${word}`.length <= maxChars) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}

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

function YAxis({ ticks, y, left, right }) {
  return ticks.map((t) => (
    <g key={t}>
      <line className="viz-grid" x1={left} x2={right} y1={y(t)} y2={y(t)} />
      <text className="viz-axis" x={left - 6} y={y(t) + 4} textAnchor="end">
        {t.toFixed(2)}
      </text>
    </g>
  ));
}

/**
 * Barres groupées.
 * groups : [{ key, label }] ; series : [{ key, label, color }]
 * value(groupKey, seriesKey) -> { mean, std }
 */
export function GroupedBars({ groups, series, value, max = 1, height = 300, width = 900 }) {
  const [tip, setTip] = useState(null);
  const [ref, W] = useWidth(width);
  const H = height;
  const gw = (W - 48) / groups.length;
  const wrapped = groups.map((g) => wrapLabel(g.label, gw - 6));
  const maxLines = Math.max(1, ...wrapped.map((lines) => lines.length));
  const pad = { l: 40, r: 8, t: 24, b: 28 + 14 * maxLines };
  const iw = W - pad.l - pad.r;
  const ih = H - pad.t - pad.b;
  const gap = 2;
  const bw = Math.min(46, (gw * 0.72) / series.length);
  const showValues = bw >= 24; // sinon : infobulle + tableau
  const y = (v) => pad.t + ih - (Math.max(0, Math.min(v, max)) / max) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);

  return (
    <div className="viz">
      <Legend series={series} />
      <div className="viz-box" ref={ref}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          height={H}
          role="img"
          onMouseLeave={() => setTip(null)}
        >
          <YAxis ticks={ticks} y={y} left={pad.l} right={W - pad.r} />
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
                      {showValues && (
                        <text
                          className="viz-val"
                          x={cx}
                          y={Math.max(pad.t - 6, y(v.mean + (v.std || 0)) - 6)}
                          textAnchor="middle"
                        >
                          {Number(v.mean).toFixed(2)}
                        </text>
                      )}
                    </g>
                  );
                })}
                <text className="viz-axis" x={pad.l + gi * gw + gw / 2} y={pad.t + ih + 18} textAnchor="middle">
                  {wrapped[gi].map((line, li) => (
                    <tspan key={line} x={pad.l + gi * gw + gw / 2} dy={li ? 14 : 0}>
                      {line}
                    </tspan>
                  ))}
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
  const [ref, W] = useWidth(width);
  const H = height;
  const pad = { l: 40, r: 28, t: 26, b: xTitle ? 46 : 30 };
  const iw = Math.max(1, W - pad.l - pad.r);
  const ih = H - pad.t - pad.b;
  const step = points.length > 1 ? iw / (points.length - 1) : iw;
  const x = (i) => pad.l + (points.length === 1 ? iw / 2 : i * step);
  const y = (v) => pad.t + ih - (Math.max(0, Math.min(v, max)) / max) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);
  const everyOther = step < 40; // axe trop serré : un libellé sur deux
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
      <div className="viz-box" ref={ref}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          height={H}
          role="img"
          onMouseLeave={() => setTip(null)}
        >
          <YAxis ticks={ticks} y={y} left={pad.l} right={W - pad.r} />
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
                <rect x={x(i) - step / 2} y={pad.t} width={step} height={ih} fill="transparent" />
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
                {(!everyOther || i % 2 === 0) && (
                  <text className="viz-axis" x={x(i)} y={pad.t + ih + 18} textAnchor="middle">
                    {p.label}
                  </text>
                )}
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
