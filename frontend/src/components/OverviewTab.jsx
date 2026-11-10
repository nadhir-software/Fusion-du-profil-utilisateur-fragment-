import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Icon, Notice, Spinner } from "./ui.jsx";

const LAYERS = [
  {
    n: 1,
    title: "Collecte",
    icon: "database",
    text: "Crawlers Reddit · LinkedIn · Amazon, anonymisation SHA-256, SessionBuffer en RAM.",
  },
  {
    n: 2,
    title: "Fragments LoRA",
    icon: "layers",
    text: "Un adaptateur QLoRA par plateforme sur Mistral-7B : seuls les Δθ quittent le client.",
  },
  {
    n: 3,
    title: "Agrégation",
    icon: "spark",
    text: "FedAvg / FedProx, Secure Aggregation par masquage, bruit DP optionnel → θ_global.",
  },
  {
    n: 4,
    title: "Profil & reco",
    icon: "reco",
    text: "Le LLM adapté génère le profil JSON ; Sentence-BERT recommande et segmente.",
  },
  {
    n: 5,
    title: "API & dashboard",
    icon: "chart",
    text: "FastAPI + React : profils, recommandations, ciblage de campagne, évaluation.",
  },
];

const GUARANTEES = [
  ["lock", "Aucune donnée brute écrite sur disque", "test d'invariant automatisé"],
  ["layers", "Seuls les poids LoRA sont partagés", "jamais les textes"],
  ["profile", "Identités pseudonymisées", "user_hash SHA-256"],
  ["check", "Résultats reproductibles", "seed 42, campagne avec reprise"],
];

export default function OverviewTab({ onNavigate }) {
  const [profiles, setProfiles] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const refresh = () => {
    api
      .listProfiles()
      .then((r) => setProfiles(r.count ?? (r.profiles || []).length))
      .catch(() => setProfiles(null));
  };

  useEffect(() => {
    refresh();
    api.comparison().then(setEvalData).catch(() => setEvalData(null));
  }, []);

  async function loadReal() {
    setBusy(true);
    setMsg("");
    try {
      const r = await api.seedReviews("Magazine_Subscriptions", 50, 3);
      setMsg(`${r.count} profils réels construits depuis les avis Amazon (en RAM).`);
      refresh();
    } catch (e) {
      setMsg(`Erreur : ${e.message}`);
    } finally {
      setBusy(false);
    }
  }

  const fed = evalData?.metrics?.soft_ndcg_at_10?.federated;
  const cen = evalData?.metrics?.soft_ndcg_at_10?.centralized;
  const real = evalData?.mode === "real";

  return (
    <section>
      <div className="hero">
        <div className="hero-text">
          <span className="eyebrow">Thèse · ReDCAD · FSEG Sfax</span>
          <h2 className="hero-title">
            Profilage utilisateur <span className="grad">fédéré</span> et multi-plateformes
          </h2>
          <p>
            Chaque plateforme entraîne son propre adaptateur LoRA. Seuls les poids sont agrégés
            en un modèle global, qui génère un profil unifié. Les textes des utilisateurs ne
            quittent jamais la mémoire vive.
          </p>
          <div className="hero-actions">
            <button className="btn" onClick={() => onNavigate("profil")}>
              <Icon name="profile" /> Explorer les profils
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("eval")}>
              <Icon name="chart" /> Voir les résultats
            </button>
          </div>
        </div>
        <div className="hero-stats">
          <div className="stat">
            <span className="stat-value">{profiles ?? "—"}</span>
            <span className="stat-label">profils en RAM</span>
          </div>
          <div className="stat">
            <span className="stat-value">{fed != null ? fed.toFixed(2) : "—"}</span>
            <span className="stat-label">NDCG@10 fédéré{real ? "" : " (non réel)"}</span>
          </div>
          <div className="stat">
            <span className="stat-value">{cen != null ? cen.toFixed(2) : "—"}</span>
            <span className="stat-label">NDCG@10 centralisé</span>
          </div>
          <div className="stat">
            <span className="stat-value">{evalData?.users || "—"}</span>
            <span className="stat-label">utilisateurs évalués</span>
          </div>
        </div>
      </div>

      <h3 className="block-title">Architecture en 5 couches</h3>
      <ol className="arch">
        {LAYERS.map((l) => (
          <li key={l.n} className="arch-step">
            <span className="arch-icon">
              <Icon name={l.icon} size={20} />
            </span>
            <span className="arch-n">Couche {l.n}</span>
            <strong>{l.title}</strong>
            <p>{l.text}</p>
          </li>
        ))}
      </ol>

      <div className="grid-2">
        <div className="card">
          <h3>Garanties de confidentialité</h3>
          <ul className="guarantees">
            {GUARANTEES.map(([icon, title, sub]) => (
              <li key={title}>
                <span className="g-icon">
                  <Icon name={icon} size={15} />
                </span>
                <span>
                  <strong>{title}</strong>
                  <small>{sub}</small>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <div className="card">
          <h3>Démarrage rapide</h3>
          <p className="muted">
            Construit de vrais profils à partir du jeu public Amazon Reviews 2023, sans GPU ni
            identifiants, puis ouvre-les dans l'onglet Profil.
          </p>
          <div className="row">
            <button className="btn" onClick={loadReal} disabled={busy}>
              {busy ? <Spinner /> : <Icon name="database" />} Charger 50 profils réels
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("ciblage")}>
              <Icon name="target" /> Tester une campagne
            </button>
          </div>
          {msg && <Notice kind={msg.startsWith("Erreur") ? "error" : "ok"}>{msg}</Notice>}
        </div>
      </div>
    </section>
  );
}
