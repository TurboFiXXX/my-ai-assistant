import { useState, type CSSProperties } from "react";
import { useApp } from "../AppContext";
import { postJson, toGrayBytes } from "../api";
import { Icon } from "./Icon";

function StatusRow({ ok, label, value }: { ok: boolean; label: string; value: string }) {
  return (
    <div className="status-row">
      <span className={ok ? "ok" : "bad"}><Icon name="check" /></span>
      {label}<span className="val">{value}</span>
    </div>
  );
}

export function RightColumn() {
  const { dashboard, bridgeError, currentModel, currentProvider, showView, selectNav, startNewChat } = useApp();
  const [shotText, setShotText] = useState("");

  const s = dashboard?.system;
  const d = dashboard?.database;
  const ollamaOk = !bridgeError && Boolean(dashboard?.ollama.ok);
  const dbOk = Boolean(d?.ok);
  const memOk = Boolean(dashboard?.memory.active);

  const quick = (action: string) => {
    if (action === "diagnostics") { selectNav("Диагностика"); showView("diagnostics"); }
    else if (action === "models") { selectNav("Модели (Ollama)"); showView("models"); }
    else if (action === "updates") { selectNav("Инструменты"); showView("tools"); }
    else if (action === "more") { selectNav("Настройки"); showView("settings"); }
    else if (action === "commands") { startNewChat(); }
    else if (action === "screenshot") {
      void postJson<{ name?: string }>("/api/screenshot", {}).then((res) => {
        setShotText(res.name ? "Снимок сохранён" : "Ошибка");
        setTimeout(() => setShotText(""), 1600);
      }).catch(() => setShotText("Ошибка"));
    }
  };

  return (
    <aside className="right">
      <section className="glass card sys-card">
        <div className="card-title"><Icon name="pulse" />Состояние системы</div>
        <div className="status-list">
          <StatusRow ok={ollamaOk} label="Ollama" value={ollamaOk ? "Работает" : bridgeError ? "Нет связи" : "Не запущена"} />
          <StatusRow ok={currentProvider === "openai_compatible" || (ollamaOk && Boolean(dashboard?.ollama.model_present))}
            label="Модель" value={currentProvider === "openai_compatible" ? `${currentModel} · API` : currentModel} />
          <StatusRow ok={dbOk} label="База данных" value={dbOk ? `SQLite (${d?.conversations ?? 0} чатов)` : "Ошибка SQLite"} />
          <StatusRow ok={memOk} label="Память" value={memOk ? `Активна · ${dashboard?.memory.count ?? 0}` : "—"} />
        </div>
      </section>

      <section className="glass card res-card">
        <div className="card-title"><Icon name="cpu" />Ресурсы ПК</div>
        <div className="gauges">
          <div className="gauge" style={{ "--p": s?.cpu ?? 0 } as CSSProperties}>
            <div className="gauge-label"><b>{s ? `${s.cpu}%` : "—"}</b><small>CPU</small></div>
          </div>
          <div className="gauge" style={{ "--p": s?.ram ?? 0, "--arc": "#a9bdd4" } as CSSProperties}>
            <div className="gauge-label"><b>{s ? `${s.ram}%` : "—"}</b><small>RAM</small></div>
          </div>
          <div className="gauge" style={{ "--p": s?.gpu ?? 0 } as CSSProperties}>
            <div className="gauge-label"><b>{s?.gpu == null ? "—" : `${s.gpu}%`}</b><small>GPU</small></div>
          </div>
        </div>
        <div className="ram-note">{s ? `${s.ram_used_gb} / ${s.ram_total_gb} ГБ` : "—"}</div>
      </section>

      <section className="glass card disk-card">
        <div className="card-title"><Icon name="hdd" />Хранение</div>
        <div className="disk-row">
          {Object.entries(s?.disks ?? {}).map(([letter, disk]) => (
            <div key={letter}>
              <div className="disk-head"><span>Диск {letter}</span><span>{toGrayBytes(disk.free_gb)}</span></div>
              <div className="disk-bar"><i style={{ width: `${Math.round(disk.percent)}%` }} /></div>
            </div>
          ))}
          {!s || Object.keys(s.disks).length === 0 ? <div className="diag-desc">Диски не обнаружены</div> : null}
        </div>
      </section>

      <section className="glass card actions-card">
        <div className="card-title"><Icon name="tools" />Быстрые действия</div>
        <div className="action-grid">
          {[
            { key: "diagnostics", icon: "gear", label: "Диагностика" },
            { key: "updates", icon: "refresh", label: "Обновления" },
            { key: "models", icon: "cube", label: "Модели" },
            { key: "screenshot", icon: "shot", label: shotText || "Скриншот" },
            { key: "commands", icon: "term", label: "Команды" },
            { key: "more", icon: "dots", label: "Ещё" },
          ].map((item) => (
            <div className="action-tile" key={item.key} onClick={() => quick(item.key)}>
              <Icon name={item.icon} />{item.label}
            </div>
          ))}
        </div>
      </section>
    </aside>
  );
}
