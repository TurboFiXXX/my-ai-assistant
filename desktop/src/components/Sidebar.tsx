import { useApp } from "../AppContext";
import type { ViewName } from "../api";
import { Icon } from "./Icon";

const NAV: { label: string; icon: string }[] = [
  { label: "Главная", icon: "home" },
  { label: "Новый чат", icon: "plus-chat" },
  { label: "Диалоги", icon: "chat" },
  { label: "Память", icon: "brain" },
  { label: "Файлы", icon: "folder" },
  { label: "Инструменты", icon: "tools" },
  { label: "Компьютер", icon: "monitor" },
  { label: "Home Assistant", icon: "hass" },
  { label: "Безопасные действия", icon: "monitor" },
  { label: "Напоминания", icon: "pulse" },
  { label: "Диагностика", icon: "pulse" },
];
const NAV_BOTTOM: { label: string; icon: string }[] = [
  { label: "Модели (Ollama)", icon: "cube" },
  { label: "Настройки", icon: "gear" },
];
export const NAV_VIEWS: Record<string, ViewName> = {
  "Главная": "home", "Диалоги": "history", "Память": "memory",
  "Файлы": "files", "Диагностика": "diagnostics",
  "Модели (Ollama)": "models", "Настройки": "settings",
  "Инструменты": "tools", "Компьютер": "computer", "Home Assistant": "homeassistant",
  "Безопасные действия": "systemActions", "Напоминания": "reminders",
};

export function Sidebar() {
  const { navLabel, selectNav, showView, startNewChat, dashboard, currentModel, bridgeError } = useApp();
  const ollamaOk = !bridgeError && Boolean(dashboard?.ollama.ok);

  const handle = (label: string) => {
    selectNav(label);
    if (label === "Новый чат") startNewChat();
    else if (NAV_VIEWS[label]) showView(NAV_VIEWS[label]);
  };

  return (
    <aside className="glass sidebar">
      <div className="profile">
        <div className="orb orb--sm" />
        <div>
          <div className="profile-name">Алекс <span className="dot-online" /></div>
          <div className="profile-sub">Ваш ИИ-помощник</div>
        </div>
      </div>

      <nav className="nav">
        {NAV.map((item) => (
          <button key={item.label} className={`nav-item ${navLabel === item.label ? "active" : ""}`}
            onClick={() => handle(item.label)}>
            <Icon name={item.icon} />{item.label}
          </button>
        ))}
      </nav>

      <div className="nav-divider" />
      <nav className="nav">
        {NAV_BOTTOM.map((item) => (
          <button key={item.label} className={`nav-item ${navLabel === item.label ? "active" : ""}`}
            onClick={() => handle(item.label)}>
            <Icon name={item.icon} />{item.label}
          </button>
        ))}
      </nav>

      <div className="spacer" />
      <div className="model-card" title="Выбрать модель Ollama" onClick={() => handle("Модели (Ollama)")}>
        <div className="model-status">
          <span className="dot-online" style={ollamaOk ? undefined : { background: "#e06b6b", boxShadow: "0 0 8px #e06b6b" }} />
          {bridgeError ? "Мост не запущен" : ollamaOk ? "Ollama: подключено" : "Ollama: не запущена"}
        </div>
        <div className="model-name">
          <span><Icon name="db" style={{ width: 15, height: 15, verticalAlign: -2, marginRight: 6 }} />{currentModel}</span>
          <span style={{ color: "var(--text-faint)" }}>›</span>
        </div>
      </div>
    </aside>
  );
}
