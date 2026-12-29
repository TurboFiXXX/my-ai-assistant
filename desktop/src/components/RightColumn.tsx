import { useState, type CSSProperties } from "react";
import { useApp } from "../AppContext";
import { postJson, toGrayBytes } from "../api";
import { t } from "../i18n";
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
  const { dashboard, bridgeError, currentModel, currentProvider, showView, selectNav, startNewChat, lang } = useApp();
  const [shotText, setShotText] = useState("");

  const s = dashboard?.system;
  const d = dashboard?.database;
  const ollamaOk = !bridgeError && Boolean(dashboard?.ollama.ok);
  const dbOk = Boolean(d?.ok);
  const memOk = Boolean(dashboard?.memory.active);
  const en = lang === "en";

  const quick = (action: string) => {
    if (action === "diagnostics") { selectNav(t(lang, "nav.diagnostics")); showView("diagnostics"); }
    else if (action === "models") { selectNav(t(lang, "nav.models")); showView("models"); }
    else if (action === "updates") { selectNav(t(lang, "nav.tools")); showView("tools"); }
    else if (action === "more") { selectNav(t(lang, "nav.settings")); showView("settings"); }
    else if (action === "commands") { startNewChat(); }
    else if (action === "screenshot") {
      void postJson<{ name?: string }>("/api/screenshot", {}).then((res) => {
        setShotText(res.name ? (en ? "Screenshot saved" : "Снимок сохранён") : t(lang, "common.error"));
        setTimeout(() => setShotText(""), 1600);
      }).catch(() => setShotText(t(lang, "common.error")));
    }
  };

  return (
    <aside className="right">
      <section className="glass card sys-card">
        <div className="card-title"><Icon name="pulse" />{t(lang, "right.state")}</div>
        <div className="status-list">
          <StatusRow ok={ollamaOk} label="Ollama" value={ollamaOk ? t(lang, "right.works") : bridgeError ? t(lang, "right.noBridge") : t(lang, "right.notStarted")} />
          <StatusRow ok={currentProvider === "openai_compatible" || (ollamaOk && Boolean(dashboard?.ollama.model_present))}
            label={t(lang, "right.model")} value={currentProvider === "openai_compatible" ? `${currentModel} · API` : currentModel} />
          <StatusRow ok={dbOk} label={t(lang, "right.db")} value={dbOk ? t(lang, "right.chats", { n: d?.conversations ?? 0 }) : (en ? "SQLite error" : "Ошибка SQLite")} />
          <StatusRow ok={memOk} label={t(lang, "right.memory")} value={memOk ? t(lang, "right.active", { n: dashboard?.memory.count ?? 0 }) : "—"} />
        </div>
      </section>

      <section className="glass card res-card">
        <div className="card-title"><Icon name="cpu" />{t(lang, "right.resources")}</div>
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
        <div className="ram-note">{s ? `${s.ram_used_gb} / ${s.ram_total_gb} GB` : "—"}</div>
      </section>

      <section className="glass card disk-card">
        <div className="card-title"><Icon name="hdd" />{en ? "Storage" : "Хранение"}</div>
        <div className="disk-row">
          {Object.entries(s?.disks ?? {}).map(([letter, disk]) => (
            <div key={letter}>
              <div className="disk-head"><span>{en ? `Disk ${letter}` : `Диск ${letter}`}</span><span>{toGrayBytes(disk.free_gb)}</span></div>
              <div className="disk-bar"><i style={{ width: `${Math.round(disk.percent)}%` }} /></div>
            </div>
          ))}
          {!s || Object.keys(s.disks).length === 0 ? <div className="diag-desc">{en ? "No disks detected" : "Диски не обнаружены"}</div> : null}
        </div>
      </section>

      <section className="glass card actions-card">
        <div className="card-title"><Icon name="tools" />{en ? "Quick actions" : "Быстрые действия"}</div>
        <div className="action-grid">
          {[
            { key: "diagnostics", icon: "gear", label: t(lang, "nav.diagnostics") },
            { key: "updates", icon: "refresh", label: t(lang, "tools.updates") },
            { key: "models", icon: "cube", label: en ? "Models" : "Модели" },
            { key: "screenshot", icon: "shot", label: shotText || (en ? "Screenshot" : "Скриншот") },
            { key: "commands", icon: "term", label: en ? "Commands" : "Команды" },
            { key: "more", icon: "dots", label: en ? "More" : "Ещё" },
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
