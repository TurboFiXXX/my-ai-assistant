import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type BackupSettings, type ToolsInfo, type UpdateInfo } from "../api";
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
  const { refreshDashboard } = useApp();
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
      notify(res.name ? `Бэкап создан: ${res.name}` : "Ошибка создания бэкапа", !res.name);
      await loadBackups();
      void load();
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
    finally { setBusy(false); }
  };

  const saveSettings = async (settings: BackupSettings) => {
    setBusy(true);
    try {
      await postJson("/api/backups/settings", settings);
      await loadBackups();
      notify("Настройки бэкапов сохранены");
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
    finally { setBusy(false); }
  };

  const removeBackup = async (name: string) => {
    try {
      const res = await postJson<{ backups: BackupEntry[] }>("/api/backups/delete", { name });
      setBackups((prev) => prev ? { ...prev, backups: res.backups } : prev);
      notify("Архив удалён");
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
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
      notify(`Восстановлено. Страховочный архив: ${res.safety_backup}`);
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
    finally { setBusy(false); }
  };

  const s = backups?.settings;

  return (
    <div className="view" id="toolsView">
      <ScreenHeader title="Инструменты" pill={info?.version || "—"}>
        <button className="action-btn" disabled={busy} onClick={() => void createBackup()}>
          {busy ? "Работаю…" : "Создать бэкап"}
        </button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Автоматическое резервное копирование</h3>
          {s && (
            <>
              <div className="form-note" style={{ marginBottom: 10 }}>
                Архив создаётся при запуске приложения, если с последнего бэкапа прошло больше заданного интервала.
                Перед восстановлением всегда сохраняется страховочный архив текущего состояния.
              </div>
              <div className="form-grid">
                <label className="field">Автобэкап
                  <select value={s.auto_enabled ? "yes" : "no"}
                    onChange={(e) => void saveSettings({ ...s, auto_enabled: e.target.value === "yes" })}>
                    <option value="yes">Включён</option><option value="no">Выключен</option>
                  </select>
                </label>
                <label className="field">Интервал (часов)
                  <input type="number" min="1" max="720" value={s.interval_hours}
                    onChange={(e) => void saveSettings({ ...s, interval_hours: Number(e.target.value) })} />
                </label>
                <label className="field">Хранить архивов
                  <input type="number" min="1" max="50" value={s.keep_count}
                    onChange={(e) => void saveSettings({ ...s, keep_count: Number(e.target.value) })} />
                </label>
              </div>
              {backups?.auto_status?.created && (
                <div className="form-note success" style={{ marginTop: 8 }}>
                  При запуске создан архив {backups.auto_status.name}
                </div>
              )}
            </>
          )}
        </div>

        <div className="panel-card">
          <h3>Резервные копии ({backups?.backups.length ?? 0})</h3>
          {backups?.backups.length ? backups.backups.map((b) => (
            <div className="tool-row" key={b.name} style={{ marginTop: 8 }}>
              <Icon name="db" style={{ color: "var(--text-dim)" }} />
              <span style={{ flex: 1, fontSize: 13.5 }}>{b.name}</span>
              <span className="pill">{b.size_kb} КБ</span>
              <button className="action-btn" disabled={busy} onClick={() => setRestoreTarget(b.name)}>Восстановить</button>
              <button className="history-del" title="Удалить архив" onClick={() => void removeBackup(b.name)}>
                <Icon name="close" style={{ width: 16, height: 16 }} />
              </button>
            </div>
          )) : <div className="empty-note" style={{ padding: 6 }}>Копий пока нет</div>}
        </div>

        <div className="panel-card">
          <h3>Обновления</h3>
          {updates?.release ? (
            <>
              <div className="kv-row"><span>Текущая версия</span><span>{updates.current}</span></div>
              <div className="kv-row"><span>Последний релиз GitHub</span><span>{updates.release.tag}</span></div>
              <div className="diag-desc" style={{ marginTop: 8 }}>{updates.release.name}</div>
            </>
          ) : <div className="diag-desc">{updates?.error || "Проверка GitHub Release..."}</div>}
        </div>
        <div className="panel-card">
          <h3>Карта возможностей</h3>
          <div className="cap-box">{info?.capabilities || ""}</div>
        </div>

        {flash && <div className="form-note success">{flash}</div>}
        {error && <div className="form-note error">{error}</div>}
      </div>

      {restoreTarget && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 520 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="db" />Подтверждение восстановления
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              Текущие память, настройки и файлы будут заменены данными из архива <b>{restoreTarget}</b>.
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>
              Перед заменой автоматически создаётся страховочный архив. После восстановления перезапустите приложение.
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => setRestoreTarget(null)}>Отмена</button>
              <button className="action-btn" disabled={busy} onClick={() => void confirmRestore()}>Восстановить</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
