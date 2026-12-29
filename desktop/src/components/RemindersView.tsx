import { useCallback, useState, type CSSProperties } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson } from "../api";
import { t, translateBackendMessage } from "../i18n";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

interface Reminder {
  id: string; text: string; due_at: string; done: boolean; notified: boolean; created_at: string;
}

function toLocalInput(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function RemindersView() {
  const { lang } = useApp();
  const [rows, setRows] = useState<Reminder[]>([]);
  const [text, setText] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [flash, setFlash] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ reminders: Reminder[] }>("/api/reminders");
      setRows(res.reminders);
    } catch (err) { console.error("[reminders]", err); }
  }, []);

  useBridgeLoad(load);

  const notify = (message: string, isError = false) => {
    if (isError) setError(message); else setFlash(message);
    setTimeout(() => { setFlash(""); setError(""); }, 2500);
  };

  const add = async () => {
    try {
      const res = await postJson<{ reminders: Reminder[] }>("/api/reminders", {
        text: text.trim(), due_at: dueAt || null,
      });
      setRows(res.reminders);
      setText(""); setDueAt("");
      notify(t(lang, "rem.added"));
    } catch (err) {
      notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true);
    }
  };

  const done = async (id: string, value: boolean) => {
    try {
      const res = await postJson<{ reminders: Reminder[] }>("/api/reminders/done", { id, done: value });
      setRows(res.reminders);
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
  };

  const remove = async (id: string) => {
    try {
      const res = await postJson<{ reminders: Reminder[] }>("/api/reminders/delete", { id });
      setRows(res.reminders);
    } catch (err) { notify(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)), true); }
  };

  const active = rows.filter((r) => !r.done).sort((a, b) => a.due_at.localeCompare(b.due_at));
  const completed = rows.filter((r) => r.done);

  return (
    <div className="view" id="remindersView">
      <ScreenHeader title={t(lang, "rem.title")} pill={t(lang, "rem.active", { n: active.length })}>
        <button className="action-btn" onClick={() => void load()}>{t(lang, "common.refresh")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>{t(lang, "rem.new")}</h3>
          <div className="form-note" style={{ marginBottom: 10 }}>{t(lang, "rem.note")}</div>
          <div className="form-grid">
            <label className="field full">{t(lang, "rem.text")}
              <input value={text} placeholder={t(lang, "rem.textPlaceholder")} onChange={(e) => setText(e.target.value)} />
            </label>
            <label className="field">{t(lang, "rem.due")}
              <input type="datetime-local" value={dueAt} onChange={(e) => setDueAt(e.target.value)} />
            </label>
          </div>
          <div className="form-actions" style={{ marginTop: 10 }}>
            <button className="action-btn" disabled={!text.trim()} onClick={() => void add()}>{t(lang, "rem.add")}</button>
          </div>
        </div>

        <div className="panel-card">
          <h3>{t(lang, "rem.activeList")}</h3>
          {active.length ? active.map((r) => (
            <div className="tool-row" key={r.id} style={{ marginTop: 8 }}>
              <span className={`check ${r.notified ? "done" : ""}`} title={t(lang, "rem.done")}
                onClick={() => void done(r.id, true)} style={{ cursor: "pointer" } as CSSProperties}>
                <Icon name="check" />
              </span>
              <span style={{ flex: 1, fontSize: 13.5 }}>{r.text}</span>
              <span className="pill">{toLocalInput(r.due_at).replace("T", " ") || r.due_at}</span>
              <button className="history-del" title={t(lang, "rem.delete")} onClick={() => void remove(r.id)}>
                <Icon name="close" style={{ width: 16, height: 16 }} />
              </button>
            </div>
          )) : <div className="empty-note" style={{ padding: 6 }}>{t(lang, "rem.empty")}</div>}
        </div>

        {!!completed.length && (
          <div className="panel-card">
            <h3>{t(lang, "rem.completed")}</h3>
            {completed.map((r) => (
              <div className="tool-row" key={r.id} style={{ marginTop: 8 }}>
                <span className="check done" title={t(lang, "rem.undo")} onClick={() => void done(r.id, false)}
                  style={{ cursor: "pointer" } as CSSProperties}><Icon name="check" /></span>
                <span style={{ flex: 1, fontSize: 13.5, opacity: 0.65 }}>{r.text}</span>
                <button className="history-del" title={t(lang, "rem.delete")} onClick={() => void remove(r.id)}>
                  <Icon name="close" style={{ width: 16, height: 16 }} />
                </button>
              </div>
            ))}
          </div>
        )}

        {flash && <div className="form-note success">{flash}</div>}
        {error && <div className="form-note error">{error}</div>}
      </div>
    </div>
  );
}
