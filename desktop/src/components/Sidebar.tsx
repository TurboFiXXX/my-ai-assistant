import { useApp } from "../AppContext";
import alexIcon from "../alex-icon.png";
import { t } from "../i18n";
import type { ViewName } from "../api";
import { Icon } from "./Icon";

const NAV: { key: string; icon: string }[] = [
  { key: "nav.home", icon: "home" },
  { key: "nav.newChat", icon: "plus-chat" },
  { key: "nav.history", icon: "chat" },
  { key: "nav.memory", icon: "brain" },
  { key: "nav.files", icon: "folder" },
  { key: "nav.tools", icon: "tools" },
  { key: "nav.computer", icon: "monitor" },
  { key: "nav.homeassistant", icon: "hass" },
  { key: "nav.systemActions", icon: "monitor" },
  { key: "nav.reminders", icon: "pulse" },
  { key: "nav.diagnostics", icon: "pulse" },
];
const NAV_BOTTOM: { key: string; icon: string }[] = [
  { key: "nav.models", icon: "cube" },
  { key: "nav.settings", icon: "gear" },
];
const LABEL_VIEW: Record<string, ViewName> = {
  "nav.home": "home", "nav.history": "history", "nav.memory": "memory",
  "nav.files": "files", "nav.diagnostics": "diagnostics",
  "nav.models": "models", "nav.settings": "settings",
  "nav.tools": "tools", "nav.computer": "computer",
  "nav.homeassistant": "homeassistant", "nav.systemActions": "systemActions",
  "nav.reminders": "reminders",
};

export function Sidebar() {
  const { navLabel, selectNav, showView, startNewChat, dashboard, currentModel, bridgeError, lang } = useApp();
  const ollamaOk = !bridgeError && Boolean(dashboard?.ollama.ok);

  const handle = (key: string, label: string) => {
    selectNav(label);
    if (key === "nav.newChat") startNewChat();
    else if (LABEL_VIEW[key]) showView(LABEL_VIEW[key]);
  };

  return (
    <aside className="glass sidebar">
      <div className="profile">
        <div className="orb orb--sm"><img src={alexIcon} alt="" /></div>
        <div>
          <div className="profile-name">{lang === "en" ? "Alex" : "Алекс"} <span className="dot-online" /></div>
          <div className="profile-sub">{t(lang, "brand.sub")}</div>
        </div>
      </div>

      <nav className="nav">
        {NAV.map((item) => {
          const label = t(lang, item.key);
          return (
            <button key={item.key} className={`nav-item ${navLabel === label ? "active" : ""}`}
              onClick={() => handle(item.key, label)}>
              <Icon name={item.icon} />{label}
            </button>
          );
        })}
      </nav>

      <div className="nav-divider" />
      <nav className="nav">
        {NAV_BOTTOM.map((item) => {
          const label = t(lang, item.key);
          return (
            <button key={item.key} className={`nav-item ${navLabel === label ? "active" : ""}`}
              onClick={() => handle(item.key, label)}>
              <Icon name={item.icon} />{label}
            </button>
          );
        })}
      </nav>

      <div className="spacer" />
      <div className="model-card" title={t(lang, "nav.models")} onClick={() => handle("nav.models", t(lang, "nav.models"))}>
        <div className="model-status">
          <span className="dot-online" style={ollamaOk ? undefined : { background: "#e06b6b", boxShadow: "0 0 8px #e06b6b" }} />
          {bridgeError ? t(lang, "bridge.downTitle")
            : ollamaOk ? (lang === "en" ? "Ollama: connected" : "Ollama: подключено")
              : (lang === "en" ? "Ollama: not running" : "Ollama: не запущена")}
        </div>
        <div className="model-name">
          <span><Icon name="db" style={{ width: 15, height: 15, verticalAlign: -2, marginRight: 6 }} />{currentModel}</span>
          <span style={{ color: "var(--text-faint)" }}>›</span>
        </div>
      </div>
    </aside>
  );
}
