import { useEffect, useState } from "react";
import { api } from "./api.js";
import { Icon } from "./components/ui.jsx";
import ProfileTab from "./components/ProfileTab.jsx";
import RecommendationTab from "./components/RecommendationTab.jsx";
import TargetingTab from "./components/TargetingTab.jsx";
import EvaluationTab from "./components/EvaluationTab.jsx";
import OverviewTab from "./components/OverviewTab.jsx";

const TABS = [
  { id: "accueil", label: "Vue d'ensemble", icon: "layers", Component: OverviewTab },
  { id: "profil", label: "Profil", icon: "profile", Component: ProfileTab },
  { id: "reco", label: "Recommandation", icon: "reco", Component: RecommendationTab },
  { id: "ciblage", label: "Ciblage Marketing", icon: "target", Component: TargetingTab },
  { id: "eval", label: "Évaluation", icon: "chart", Component: EvaluationTab },
];

function ApiStatus() {
  const [state, setState] = useState("checking"); // checking | up | down

  useEffect(() => {
    let alive = true;
    const ping = () =>
      api
        .health()
        .then(() => alive && setState("up"))
        .catch(() => alive && setState("down"));
    ping();
    const t = setInterval(ping, 15000);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, []);

  const label =
    state === "up" ? "API connectée" : state === "down" ? "API hors ligne" : "Connexion…";
  const dotClass = state === "up" ? "ok" : state === "down" ? "bad" : "pulse";

  return (
    <span className="status" title="État de l'API FastAPI (:8000)">
      <span className={`dot ${dotClass}`} />
      {label}
    </span>
  );
}

// Thème : clair / sombre forcé, sinon préférence du système.
function readTheme() {
  try {
    return localStorage.getItem("theme") || "";
  } catch {
    return "";
  }
}

function ThemeToggle() {
  const [theme, setTheme] = useState(readTheme);

  useEffect(() => {
    if (theme) document.documentElement.dataset.theme = theme;
    else delete document.documentElement.dataset.theme;
    try {
      localStorage.setItem("theme", theme);
    } catch {
      /* stockage indisponible : le thème vaut pour la session */
    }
  }, [theme]);

  const systemDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  const dark = theme ? theme === "dark" : systemDark;
  return (
    <button
      className="theme-toggle"
      onClick={() => setTheme(dark ? "light" : "dark")}
      title={dark ? "Passer en thème clair" : "Passer en thème sombre"}
      aria-label="Changer de thème"
    >
      <Icon name={dark ? "sun" : "moon"} size={16} />
    </button>
  );
}

export default function App() {
  // onglet actif reflété dans l'URL (#eval…) : lien direct partageable
  const fromHash = () => {
    const id = window.location.hash.slice(1);
    return TABS.some((t) => t.id === id) ? id : "accueil";
  };
  const [active, setActiveState] = useState(fromHash);
  const setActive = (id) => {
    setActiveState(id);
    window.history.replaceState(null, "", `#${id}`);
  };
  // ancre modifiée à la main / lien collé dans la page ouverte
  useEffect(() => {
    const onHash = () => setActiveState(fromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  // profil sélectionné, partagé entre onglets (Profil → Recommandation)
  const [selectedHash, setSelectedHash] = useState("");
  const ActiveComponent = TABS.find((t) => t.id === active).Component;

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <span className="brand-logo">
            <Icon name="layers" size={24} />
          </span>
          <div className="brand-text">
            <h1>Federated User Profiling</h1>
            <p className="subtitle">
              Fusion fédérée de profils · Recommandation marketing
            </p>
          </div>
        </div>
        <div className="header-side">
          <span className="badge">
            <Icon name="lock" size={13} /> RAM only — aucune persistance
          </span>
          <ApiStatus />
          <ThemeToggle />
        </div>
      </header>

      <nav className="tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`tab ${active === t.id ? "active" : ""}`}
            onClick={() => setActive(t.id)}
          >
            <Icon name={t.icon} size={16} />
            {t.label}
          </button>
        ))}
      </nav>

      <main className="content">
        <ActiveComponent
          onNavigate={setActive}
          selectedHash={selectedHash}
          onSelectHash={setSelectedHash}
        />
      </main>

      <footer className="app-footer">
        <span>ReDCAD · FSEG Sfax — Architecture fédérée 5 couches</span>
        <span>Δθ (LoRA) + profil anonymisé uniquement · SHA-256</span>
      </footer>
    </div>
  );
}
