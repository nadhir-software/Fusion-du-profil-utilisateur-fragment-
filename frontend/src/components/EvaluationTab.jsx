import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Icon, Spinner, Notice, EmptyState } from "./ui.jsx";
import { GroupedBars, LineChart } from "./charts.jsx";

const CONFIGS = [
  { key: "federated", label: "Fédéré", color: "--series-1" },
  { key: "centralized", label: "Centralisé", color: "--series-2" },
  { key: "mono_source", label: "Mono-source", color: "--series-3" },
];

const METRIC_LABELS = {
  soft_ndcg_at_10: "NDCG@10 (souple)",
  soft_precision_at_5: "Précision@5 (souple)",
  holdout_recall_at_10: "Rappel holdout@10",
  precision_at_1: "Précision@1 (exacte)",
  precision_at_5: "Précision@5 (exacte)",
  ndcg_at_10: "NDCG@10 (exact)",
  generation_ok: "JSON valide",
  utility_ndcg_at_10: "Utilité (NDCG@10)",
  utility_retention: "Utilité conservée",
};
const label = (m) => METRIC_LABELS[m] || m;
const KEY_METRICS = ["soft_ndcg_at_10", "soft_precision_at_5", "holdout_recall_at_10", "precision_at_1"];

const HYPOTHESES = [
  { id: "H1", title: "Fédéré ≈ centralisé", a: "Fédéré", b: "Centralisé" },
  { id: "H2", title: "3 sources > 1 source", a: "3 sources", b: "1 source" },
  { id: "H3", title: "Fédéré > mono-source", a: "Fédéré", b: "Mono-source" },
];

const pct = (v) => `${(v * 100).toFixed(1)} %`;

function stat(exp, metric, config) {
  const mean = exp?.metrics?.[metric]?.[config];
  return mean == null ? null : { mean, std: exp?.std?.[metric]?.[config] };
}

function ordinal(exp, metric, fmtLabel = (k) => k) {
  if (!exp) return [];
  return [...(exp.configs || [])]
    .sort((a, b) => parseFloat(a) - parseFloat(b))
    .map((k) => ({ label: fmtLabel(k), ...stat(exp, metric, k) }))
    .filter((p) => p.mean != null);
}

function HypothesisCard({ meta, h, alpha }) {
  if (!h) return null;
  const ok = h.supported;
  return (
    <div className={`hyp ${ok ? "hyp-ok" : "hyp-no"}`}>
      <div className="hyp-head">
        <span className="hyp-id">{meta.id}</span>
        <span className={`hyp-verdict ${ok ? "ok" : "no"}`}>
          <Icon name={ok ? "check" : "alert"} size={13} />
          {ok ? "Validée" : `Non validée au seuil ${alpha}`}
        </span>
      </div>
      <strong className="hyp-title">{meta.title}</strong>
      <div className="hyp-nums">
        <span>
          {meta.a} <b>{h.mean_a.toFixed(3)}</b>
        </span>
        <span>
          {meta.b} <b>{h.mean_b.toFixed(3)}</b>
        </span>
      </div>
      <div className="hyp-foot">
        Wilcoxon apparié · p = <b>{h.p_value.toFixed(3)}</b> · n = {h.n}
        {h.margin != null && ` · marge ${h.margin}`}
      </div>
    </div>
  );
}

function Kpi({ cfg, data }) {
  const v = stat(data, "soft_ndcg_at_10", cfg.key);
  return (
    <div className="kpi">
      <span className="kpi-label">
        <i style={{ background: `var(${cfg.color})` }} />
        {cfg.label}
      </span>
      <span className="kpi-value">{v ? v.mean.toFixed(3) : "—"}</span>
      <span className="kpi-sub">
        NDCG@10 souple{v?.std != null ? ` · ±${v.std.toFixed(3)}` : ""}
      </span>
    </div>
  );
}

export default function EvaluationTab() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .comparison()
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  const hasMetrics = data && data.metrics && Object.keys(data.metrics).length > 0;
  const exps = data?.experiments || {};
  const hyp = data?.hypotheses || {};
  const configs = CONFIGS.filter((c) => (data?.configs || []).includes(c.key));

  return (
    <section>
      <h2>Évaluation scientifique</h2>
      <p className="section-lead">
        Résultats de la dernière campagne : Mistral-7B, QLoRA 4-bit, personas synthétiques,
        tests de Wilcoxon appariés. Les chiffres viennent directement de{" "}
        <code>reports/experiments/</code> et ne sont jamais retouchés.
      </p>

      {error && <Notice kind="error">{error}</Notice>}
      {!data && !error && (
        <p className="muted">
          <Spinner /> Chargement…
        </p>
      )}

      {data && data.status === "not_computed" && (
        <EmptyState icon="chart" title="Résultats non encore calculés">
          Lancez <code>python scripts/run_all_experiments.py --mode real</code> sur GPU.
        </EmptyState>
      )}

      {hasMetrics && data.mode === "smoke" && (
        <Notice kind="error">
          Mode <strong>SMOKE</strong> : câblage uniquement, chiffres non scientifiques.
        </Notice>
      )}
      {hasMetrics && data.mode === "real" && (
        <Notice kind="ok">
          Campagne réelle · {data.users || "?"} utilisateurs
          {data.generated_at ? ` · ${data.generated_at.slice(0, 16).replace("T", " ")} UTC` : ""}
        </Notice>
      )}

      {hasMetrics && (
        <>
          <div className="kpi-row">
            {configs.map((c) => (
              <Kpi key={c.key} cfg={c} data={data} />
            ))}
          </div>

          {hyp.H1 && (
            <>
              <h3 className="block-title">Hypothèses de recherche</h3>
              <div className="hyp-grid">
                {HYPOTHESES.map((m) => (
                  <HypothesisCard key={m.id} meta={m} h={hyp[m.id]} alpha={hyp.alpha ?? 0.05} />
                ))}
              </div>
            </>
          )}

          <div className="card">
            <h3>EXP-01 · Fédéré vs centralisé vs mono-source</h3>
            <GroupedBars
              groups={KEY_METRICS.filter((m) => data.metrics[m]).map((m) => ({
                key: m,
                label: label(m),
              }))}
              series={configs}
              value={(m, c) => stat(data, m, c)}
            />
            <p className="viz-note">
              Barres = moyenne sur les utilisateurs, traits = ± écart-type. Les métriques
              « souples » acceptent les variantes lexicales (pluriel, sous-chaîne) ; les
              métriques exactes demandent le mot identique.
            </p>
          </div>

          <div className="grid-2">
            {exps.exp_02 && (
              <div className="card">
                <h3>EXP-02 · Nombre de sources</h3>
                <LineChart
                  points={ordinal(exps.exp_02, "soft_ndcg_at_10", (k) => `${k} source${k > 1 ? "s" : ""}`)}
                  xTitle="fragments fédérés"
                  width={480}
                  height={250}
                />
              </div>
            )}
            {exps.exp_04 && (
              <div className="card">
                <h3>EXP-04 · Rang LoRA</h3>
                <LineChart
                  points={ordinal(exps.exp_04, "soft_ndcg_at_10", (k) => `r = ${k}`)}
                  color="--series-1"
                  xTitle="rang r de l'adaptateur"
                  width={480}
                  height={250}
                />
              </div>
            )}
          </div>

          {exps.exp_05 && (
            <div className="card">
              <h3>EXP-05 · Compromis confidentialité / utilité (bruit DP)</h3>
              <LineChart
                points={ordinal(exps.exp_05, "utility_ndcg_at_10")}
                xTitle="écart-type σ du bruit gaussien ajouté à θ_global"
              />
              <p className="viz-note">
                Plus σ est élevé, plus les poids partagés sont protégés et moins le profil est
                fidèle. La zone utile est celle où l'utilité reste proche de σ = 0. Axe
                ordinal : les niveaux de σ ne sont pas équidistants.
              </p>
            </div>
          )}

          {exps.exp_03 && (
            <div className="card">
              <h3>EXP-03 · Qualité de recommandation</h3>
              <GroupedBars
                groups={["precision_at_5", "ndcg_at_10", "precision_at_10"]
                  .filter((m) => exps.exp_03.metrics?.[m])
                  .map((m) => ({ key: m, label: m.replace("_at_", "@").replace("precision", "P").replace("ndcg", "NDCG") }))}
                series={CONFIGS.filter((c) => exps.exp_03.configs?.includes(c.key))}
                value={(m, c) => stat(exps.exp_03, m, c)}
              />
            </div>
          )}

          <details className="details-toggle">
            <summary>Tableau complet EXP-01 (toutes les métriques)</summary>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Métrique</th>
                    {configs.map((c) => (
                      <th key={c.key}>{c.label}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.keys(data.metrics).map((m) => (
                    <tr key={m}>
                      <td>{label(m)}</td>
                      {configs.map((c) => {
                        const v = stat(data, m, c.key);
                        return (
                          <td key={c.key}>
                            {v ? v.mean.toFixed(3) : "—"}
                            {v?.std != null && <span className="muted"> ±{v.std.toFixed(3)}</span>}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>

          {data.metrics.generation_ok && (
            <p className="viz-note">
              Profils JSON valides générés par le LLM :{" "}
              {pct(data.metrics.generation_ok.federated ?? 0)} (fédéré).
            </p>
          )}
        </>
      )}
    </section>
  );
}
