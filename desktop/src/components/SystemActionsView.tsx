import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson } from "../api";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

interface WhitelistEntry { name: string; path: string }
interface AuditRow {
  at: string; event: string; kind?: string; target?: string; count?: number; error?: string;
}
interface SystemActionsData {
  allowed_programs: WhitelistEntry[];
  builtin: { id: string; label: string }[];
  audit: AuditRow[];
  note: string;
}

export function SystemActionsView() {
  const { selectNav, startNewChat } = useApp();
  const [data, setData] = useState<SystemActionsData | null>(null);
  const [programs, setPrograms] = useState<WhitelistEntry[]>([]);
  const [name, setName] = useState("");
  const [path, setPath] = useState("");
  const [flash, setFlash] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<SystemActionsData>("/api/system/actions");
      setData(res);
      setPrograms(res.allowed_programs);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useBridgeLoad(load);

  const notify = (text: string, isError = false) => {
    if (isError) setError(text); else setFlash(text);
    setTimeout(() => { setFlash(""); setError(""); }, 2500);
  };

  const addProgram = () => {
    const cleanName = name.trim();
    const cleanPath = path.trim();
    if (!cleanName || !cleanPath) return;
    setPrograms((prev) => [...prev.filter((p) => p.name.toLowerCase() !== cleanName.toLowerCase()), { name: cleanName, path: cleanPath }]);
    setName("");
    setPath("");
  };

  const save = async () => {
    try {
      await postJson("/api/system/actions/whitelist", { programs });
      await load();
      notify("Список разрешённых программ сохранён");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), true);
    }
  };

  const quickAction = async (command: string) => {
    try {
      const proposal = await postJson<{ approve_token: string; summary: string; target: string; expires_in: number }>(
        "/api/system/actions/propose", { command },
      );
      if (!window.confirm(`${proposal.summary}\nЦель: ${proposal.target}\n\nВыполнить?`)) {
        await postJson("/api/system/actions/confirm", { approve_token: proposal.approve_token, confirmed: false });
        return;
      }
      await postJson("/api/system/actions/confirm", { approve_token: proposal.approve_token, confirmed: true });
      await load();
      notify("Действие выполнено");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), true);
    }
  };

  return (
    <div className="view" id="systemActionsView">
      <ScreenHeader title="Безопасные действия" pill={`${programs.length} программ в whitelist`}>
        <button className="action-btn" onClick={() => void save()}>{flash || "Сохранить whitelist"}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Встроенные безопасные действия</h3>
          <div className="form-note" style={{ marginBottom: 10 }}>{data?.note}</div>
          <div className="form-actions">
            {(data?.builtin || []).map((b) => (
              <button className="action-btn" key={b.id} onClick={() => void quickAction(b.id)}>{b.label}</button>
            ))}
            <button className="action-btn" onClick={() => { selectNav("Новый чат"); startNewChat(); }}>Открыть ссылку из чата</button>
          </div>
        </div>

        <div className="panel-card">
          <h3>Разрешённые программы (whitelist)</h3>
          <div className="form-note" style={{ marginBottom: 10 }}>
            Запуск только этих программ возможен из чата по команде «запусти программу Название» после окна подтверждения.
            PowerShell, CMD, скрипты (.ps1/.bat/.cmd/.vbs/.js) и произвольные аргументы запрещены.
          </div>
          <div className="form-grid">
            <label className="field">Название
              <input value={name} placeholder="например, Блокнот" onChange={(e) => setName(e.target.value)} />
            </label>
            <label className="field">Полный путь к .exe
              <input value={path} placeholder="C:\Windows\System32\notepad.exe" onChange={(e) => setPath(e.target.value)} />
            </label>
          </div>
          <div className="form-actions" style={{ marginTop: 10 }}>
            <button className="action-btn" onClick={addProgram}>+ Добавить в список</button>
          </div>
          {programs.length ? programs.map((p) => (
            <div className="tool-row" key={p.name} style={{ marginTop: 8 }}>
              <span style={{ fontWeight: 580, minWidth: 140 }}>{p.name}</span>
              <span className="form-note" style={{ flex: 1, overflowWrap: "anywhere" }}>{p.path}</span>
              <button className="history-del" title="Убрать из whitelist"
                onClick={() => setPrograms(programs.filter((x) => x !== p))}>
                <Icon name="close" style={{ width: 16, height: 16 }} />
              </button>
            </div>
          )) : <div className="empty-note">Список пуст. Добавьте программы, которые Алексу можно запускать после подтверждения.</div>}
        </div>

        <div className="panel-card">
          <h3>Журнал аудита</h3>
          {data?.audit.length ? data.audit.map((row, i) => (
            <div className="kv-row" key={`${row.at}-${i}`}>
              <span>{row.at}</span>
              <span>{row.event}{row.target ? ` · ${row.target}` : ""}{row.error ? ` · ${row.error}` : ""}</span>
            </div>
          )) : <div className="empty-note">Событий пока нет</div>}
        </div>

        {error && <div className="form-note error">{error}</div>}
      </div>
    </div>
  );
}
