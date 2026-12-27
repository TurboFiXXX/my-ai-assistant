import { useCallback, useState } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { useApp } from "../AppContext";
import alexIcon from "../alex-icon.png";
import { apiFetch, type DiagnosticResult, type ToolsInfo, type UpdateInfo } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";

interface Notice { kind: "ok" | "warn" | "err"; title: string; detail: string }

export function TopBar() {
  const { toggleEnv, showView, selectNav } = useApp();
  const win = getCurrentWindow();
  const [open, setOpen] = useState(false);
  const [notices, setNotices] = useState<Notice[]>([]);

  const load = useCallback(async () => {
    try {
      const [diag, tools, updates] = await Promise.all([
        apiFetch<{ results: DiagnosticResult[] }>("/api/diagnostics"),
        apiFetch<ToolsInfo>("/api/tools"),
        apiFetch<UpdateInfo>("/api/updates"),
      ]);
      const list: Notice[] = diag.results
        .filter((r) => r.status !== "OK")
        .map((r) => ({ kind: r.status === "ERROR" ? "err" : "warn", title: r.name, detail: r.description }));
      list.push({
        kind: "ok", title: "Система проверена",
        detail: `${diag.results.filter((r) => r.status === "OK").length} из ${diag.results.length} проверок пройдено`,
      });
      if (tools.backups.length) {
        list.push({ kind: "ok", title: "Последний бэкап", detail: `${tools.backups[0].name} (${tools.backups[0].size_kb} КБ)` });
      }
      if (updates.release) {
        list.push({ kind: "ok", title: "Доступен релиз", detail: `${updates.release.tag} — ${updates.release.name}` });
      }
      setNotices(list);
    } catch (err) { console.error("[notifications]", err); }
  }, []);
  useBridgeLoad(load);

  const hasAlerts = notices.some((n) => n.kind !== "ok");

  return (
    <header className="topbar" data-tauri-drag-region>
      <div className="brand" data-tauri-drag-region>
        <img className="brand-logo" src={alexIcon} alt="Алекс" />
        <div className="brand-name">My AI Assistant 6.0</div>
      </div>
      <div className="top-actions">
        <button className="icon-btn" title="Сменить окружение (Alt+T)" onClick={toggleEnv}><Icon name="env" /></button>
        <button className="icon-btn" title="Уведомления" onClick={() => setOpen((v) => !v)}>
          <Icon name="bell" />{hasAlerts && <span className="badge" />}
        </button>
        {open && (
          <div className="notif-popover" data-tauri-drag-region="false">
            <div className="card-title" style={{ marginBottom: 10 }}>
              Уведомления
              <button className="card-icon-btn" style={{ marginLeft: "auto" }} onClick={() => setOpen(false)} title="Закрыть">
                <Icon name="close" style={{ width: 15, height: 15 }} />
              </button>
            </div>
            {notices.length ? notices.map((n, i) => (
              <div className="diag-row" key={i} style={{ marginBottom: 7, padding: "9px 10px" }}>
                <span className={`diag-mark ${n.kind}`}>{n.kind === "ok" ? "✓" : "!"}</span>
                <div>
                  <div className="diag-name" style={{ fontSize: 13 }}>{n.title}</div>
                  <div className="diag-desc">{n.detail}</div>
                </div>
              </div>
            )) : <div className="empty-note" style={{ padding: 14 }}>Загрузка уведомлений...</div>}
            <button className="dropdown-item" onClick={() => {
              setOpen(false); selectNav("Диагностика"); showView("diagnostics");
            }}><Icon name="pulse" />Открыть диагностику</button>
          </div>
        )}
        <button className="icon-btn" title="Свернуть" onClick={() => void win.minimize()}><Icon name="min" /></button>
        <button className="icon-btn" title="Развернуть" onClick={() => void win.toggleMaximize()}><Icon name="max" /></button>
        <button className="icon-btn" title="Закрыть" onClick={() => void win.close()}><Icon name="close" /></button>
      </div>
    </header>
  );
}
