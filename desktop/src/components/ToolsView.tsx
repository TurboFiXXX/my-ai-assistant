import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type BackupSettings, type ToolsInfo, type UpdateInfo } from "../api";
import { t, translateBackendMessage } from "../i18n";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

interface BackupEntry { name: string; size_kb: number; modified: string }
interface BackupsData {
  settings: BackupSettings;
  backups: BackupEntry[];
  auto_status: { created: boolean; reason: string; name?: string };
}

export function ToolsView() {
  const { refreshDashboard, lang } = useApp();
  const [info, setInfo] = useState<ToolsInfo | null>(null);
  const [updates, setUpdates] = useState<UpdateInfo | null>(null);
  const [backups, setBackups] = useState<BackupsData | null>(null);
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null);
  const [flash, setFlash] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const notify = (text: string, isError = false) => {
    if (isError) setError(text); else setFlash(text);
    setTimeout(() => { setFlash(""); setError(""); }, 3000);
  };

  const loadUpdates = useCallback(async () => {
    try { setUpdates(await apiFetch<UpdateInfo>("/api/updates")); }
    catch (err) { console.error("[updates]", err); }
  }, []);

  const loadBackups = useCallback(async () => {
    try { setBackups(await apiFetch<BackupsData>("/api/backups")); }
    catch (err) { console.error("[backups]", err); }
  }, []);

  const load = useCallback(async () => {
    try {
      setInfo(await apiFetch<ToolsInfo>("/api/tools"));
      void loadUpdates();
      void loadBackups();
    } catch (err) { console.error("[tools]", err); }
  }, [loadUpdates, loadBackups]);

  useBridgeLoad(load);

  const createBackup = async () => {
    setBusy(true);
    try {
      const res = await postJson<{ name?: string }>("/api/backup", {});
      notify(res.name ? t(lang, "tools.created", { name: res.name }) : t(lang, "common.error"), !res.name);
      await loadBackups();
      void load();
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
    finally { setBusy(false); }
  };

  const saveSettings = async (settings: BackupSettings) => {
    setBusy(true);
    try {
      await postJson("/api/backups/settings", settings);
      await loadBackups();
      notify(t(lang, "common.saved"));
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
    finally { setBusy(false); }
  };

  const removeBackup = async (name: string) => {
    try {
      const res = await postJson<{ backups: BackupEntry[] }>("/api/backups/delete", { name });
      setBackups((prev) => prev ? { ...prev, backups: res.backups } : prev);
      notify(lang === "en" ? "Archive deleted" : "Архив удалён");
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
  };

  const confirmRestore = async () => {
    if (!restoreTarget) return;
    setBusy(true);
    try {
      const res = await postJson<{ safety_backup: string }>("/api/backups/restore", {
        name: restoreTarget, confirmed: true,
      });
      setRestoreTarget(null);
      await loadBackups();
      void refreshDashboard();
      notify(t(lang, "tools.restored", { name: res.safety_backup }));
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
    finally { setBusy(false); }
  };

  const s = backups?.settings;

  return (
    <div className="view" id="toolsView">
      <ScreenHeader title={t(lang, "tools.title")} pill={info?.version || "—"}>
        <button className="action-btn" disabled={busy} onClick={() => void createBackup()}>
          {busy ? t(lang, "tools.working") : t(lang, "tools.createBackup")}
        </button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>{t(lang, "tools.auto")}</h3>
          {s && (
            <>
              <div className="form-note" style={{ marginBottom: 10 }}>{t(lang, "tools.autoNote")}</div>
              <div className="form-grid">
                <label className="field">{t(lang, "tools.autoEnabled")}
                  <select value={s.auto_enabled ? "yes" : "no"}
                    onChange={(e) => void saveSettings({ ...s, auto_enabled: e.target.value === "yes" })}>
                    <option value="yes">{t(lang, "tools.on")}</option><option value="no">{t(lang, "tools.off")}</option>
                  </select>
                </label>
                <label className="field">{t(lang, "tools.interval")}
                  <input type="number" min="1" max="720" value={s.interval_hours}
                    onChange={(e) => void saveSettings({ ...s, interval_hours: Number(e.target.value) })} />
                </label>
                <label className="field">{t(lang, "tools.keep")}
                  <input type="number" min="1" max="50" value={s.keep_count}
                    onChange={(e) => void saveSettings({ ...s, keep_count: Number(e.target.value) })} />
                </label>
              </div>
              {backups?.auto_status?.created && (
                <div className="form-note success" style={{ marginTop: 8 }}>
                  {t(lang, "tools.autoCreated", { name: backups.auto_status.name || "" })}
                </div>
              )}
            </>
          )}
        </div>

        <div className="panel-card">
          <h3>{t(lang, "tools.backups", { n: backups?.backups.length ?? 0 })}</h3>
          {backups?.backups.length ? backups.backups.map((b) => (
            <div className="tool-row" key={b.name} style={{ marginTop: 8 }}>
              <Icon name="db" style={{ color: "var(--text-dim)" }} />
              <span style={{ flex: 1, fontSize: 13.5 }}>{b.name}</span>
              <span className="pill">{b.size_kb} KB</span>
              <button className="action-btn" disabled={busy} onClick={() => setRestoreTarget(b.name)}>{t(lang, "tools.restore")}</button>
              <button className="history-del" title={t(lang, "tools.deleteBackup")} onClick={() => void removeBackup(b.name)}>
                <Icon name="close" style={{ width: 16, height: 16 }} />
              </button>
            </div>
          )) : <div className="empty-note" style={{ padding: 6 }}>{t(lang, "tools.noBackups")}</div>}
        </div>

        <div className="panel-card">
          <h3>{t(lang, "tools.updates")}</h3>
          {updates?.release ? (
            <>
              <div className="kv-row"><span>{t(lang, "tools.currentVersion")}</span><span>{updates.current}</span></div>
              <div className="kv-row"><span>{t(lang, "tools.latestRelease")}</span><span>{updates.release.tag}</span></div>
              <div className="diag-desc" style={{ marginTop: 8 }}>{updates.release.name}</div>
            </>
          ) : <div className="diag-desc">{updates?.error || t(lang, "tools.checkingRelease")}</div>}
        </div>
        <div className="panel-card">
          <h3>{t(lang, "tools.capabilities")}</h3>
          <div className="cap-box">{info?.capabilities || ""}</div>
        </div>

        {flash && <div className="form-note success">{flash}</div>}
        {error && <div className="form-note error">{error}</div>}
      </div>

      {restoreTarget && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 520 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="db" />{t(lang, "tools.restoreTitle")}
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              {t(lang, "tools.restoreText", { name: restoreTarget })}
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>{t(lang, "tools.restoreNote")}</div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => setRestoreTarget(null)}>{t(lang, "common.cancel")}</button>
              <button className="action-btn" disabled={busy} onClick={() => void confirmRestore()}>{t(lang, "tools.restore")}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
