import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Icon, Spinner, Notice, EmptyState, Chips } from "./ui.jsx";

// Les profils réels proviennent d'avis Amazon rédigés en anglais : une
// description anglaise donne des affinités bien plus marquées.
const EXAMPLES = [
  ["Cuisine", "Magazine subscription with easy recipes, desserts, home cooking and food ideas"],
  ["Maison & jardin", "Home decor, gardening, interior design and outdoor living ideas"],
  ["Animaux", "Monthly box of toys and healthy treats for dogs and cats"],
  ["Beauté", "Skincare and makeup samples from Korean beauty brands"],
  ["Thé", "Loose leaf tea sampler with jasmine, green and herbal blends"],
];

/** Intérêts les plus fréquents parmi les profils d'un segment. */
function dominantInterests(hashes, interestsByHash, top = 4) {
  const counts = new Map();
  for (const h of hashes) {
    for (const interest of (interestsByHash[h] || []).slice(0, 6)) {
      counts.set(interest, (counts.get(interest) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, top)
    .map(([interest]) => interest);
}

export default function TargetingTab() {
  const [description, setDescription] = useState("");
  const [threshold, setThreshold] = useState(0.5);
  const [segments, setSegments] = useState(null);
  const [analyzed, setAnalyzed] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [interestsByHash, setInterestsByHash] = useState({});

  useEffect(() => {
    api
      .listProfiles()
      .then((r) =>
        setInterestsByHash(
          Object.fromEntries((r.profiles || []).map((p) => [p.user_hash, p.interests || []]))
        )
      )
      .catch(() => setInterestsByHash({}));
  }, []);

  async function findTargets(text = description) {
    if (!text) return;
    setError("");
    setSegments(null);
    setLoading(true);
    try {
      const data = await api.findCampaignTargets(text, Number(threshold));
      const found = [...(data.segments || [])].sort((a, b) => b.avg_affinity - a.avg_affinity);
      setSegments(found);
      setAnalyzed(data.total_profiles_analyzed || 0);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function applyExample(text) {
    setDescription(text);
    findTargets(text);
  }

  const targeted = (segments || []).reduce((n, s) => n + s.size, 0);

  return (
    <section>
      <h2>Ciblage d'une campagne marketing</h2>
      <p className="section-lead">
        Axe 2 — ciblage pour le marketeur : la campagne est encodée (Sentence-BERT) puis
        comparée à tous les profils du registre RAM ; les profils affinitaires sont regroupés
        en segments.
      </p>

      <div className="card">
        <label className="field-label" htmlFor="campaign">
          Description de la campagne
        </label>
        <textarea
          id="campaign"
          className="textarea prose"
          rows={3}
          placeholder="Ex. : Magazine subscription with easy recipes, desserts and home cooking…"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
        <div className="examples">
          <span className="muted">Exemples :</span>
          {EXAMPLES.map(([name, text]) => (
            <button
              key={name}
              className="chip chip-btn"
              onClick={() => applyExample(text)}
              disabled={loading}
              title={text}
            >
              {name}
            </button>
          ))}
        </div>
        <div className="row" style={{ marginTop: 12, marginBottom: 0 }}>
          <label className="inline" style={{ flex: 1, minWidth: 220 }}>
            Seuil d'affinité&nbsp;: <strong>{Number(threshold).toFixed(2)}</strong>
            <input
              type="range"
              min={0.3}
              max={0.9}
              step={0.05}
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              style={{ flex: 1 }}
            />
          </label>
          <button
            className="btn"
            onClick={() => findTargets()}
            disabled={loading || !description}
          >
            {loading ? <Spinner /> : <Icon name="target" size={15} />}
            Identifier les segments
          </button>
        </div>
      </div>

      {error && (
        <div style={{ marginTop: 16 }}>
          <Notice kind="error">{error}</Notice>
        </div>
      )}

      {segments && (
        <div style={{ marginTop: 18 }}>
          <p className="muted">
            {analyzed} profil(s) analysé(s) · {targeted} retenu(s) au seuil{" "}
            {Number(threshold).toFixed(2)} · {segments.length} segment(s)
          </p>
          {segments.length === 0 ? (
            <EmptyState icon="target" title="Aucun segment au-dessus du seuil">
              Abaissez le seuil d'affinité ou peuplez le registre avec plus de profils.
            </EmptyState>
          ) : (
            <div className="grid-3">
              {segments.map((s, i) => {
                const interests = dominantInterests(s.profile_hashes || [], interestsByHash);
                return (
                  <div className="card segment" key={s.segment_id}>
                    <div className="segment-head">
                      <span className="segment-rank">#{i + 1}</span>
                      <span className="metric-label">{s.segment_id}</span>
                      <span className="segment-size">{s.size} profil(s)</span>
                    </div>
                    <div className="segment-affinity">
                      <span className="metric-value">{(s.avg_affinity * 100).toFixed(1)}%</span>
                      <span className="metric-sub">affinité moyenne</span>
                    </div>
                    <div className="bar">
                      <div
                        className="bar-fill"
                        style={{ width: `${Math.min(Math.max(s.avg_affinity, 0), 1) * 100}%` }}
                      />
                    </div>
                    {interests.length > 0 && (
                      <div style={{ marginTop: 12 }}>
                        <span className="metric-sub">Intérêts dominants</span>
                        <Chips items={interests} />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {!segments && !error && !loading && (
        <div style={{ marginTop: 18 }}>
          <EmptyState icon="target" title="Décrivez une campagne">
            Saisissez une description produit ou choisissez un exemple ci-dessus.
          </EmptyState>
        </div>
      )}
    </section>
  );
}
