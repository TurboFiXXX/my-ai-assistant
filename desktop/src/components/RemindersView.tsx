import { useCallback, useState, type CSSProperties } from "react";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson } from "../api";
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
      notify("Напоминание добавлено");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), true);
    }
  };

  const done = async (id: string, value: boolean) => {
    try {
      const res = await postJson<{ reminders: Reminder[] }>("/api/reminders/done", { id, done: value });
      setRows(res.reminders);
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
  };

  const remove = async (id: string) => {
    try {
      const res = await postJson<{ reminders: Reminder[] }>("/api/reminders/delete", { id });
      setRows(res.reminders);
    } catch (err) { notify(err instanceof Error ? err.message : String(err), true); }
  };

  const active = rows.filter((r) => !r.done).sort((a, b) => a.due_at.localeCompare(b.due_at));
  const completed = rows.filter((r) => r.done);

  return (
    <div className="view" id="remindersView">
      <ScreenHeader title="Напоминания" pill={`${active.length} активных`}>
        <button className="action-btn" onClick={() => void load()}>Обновить</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Новое напоминание</h3>
          <div className="form-note" style={{ marginBottom: 10 }}>
            Хранится локально. Алекс не выполняет действий в фоне: при наступлении срока приложение покажет уведомление и при желании озвучит его.
            В чате можно сказать «напомни мне позвонить через 30 минут».
          </div>
          <div className="form-grid">
            <label className="field full">Текст
              <input value={text} placeholder="например, Позвонить маме" onChange={(e) => setText(e.target.value)} />
            </label>
            <label className="field">Дата и время (пусто — через 5 минут)
              <input type="datetime-local" value={dueAt} onChange={(e) => setDueAt(e.target.value)} />
            </label>
          </div>
          <div className="form-actions" style={{ marginTop: 10 }}>
            <button className="action-btn" disabled={!text.trim()} onClick={() => void add()}>Добавить</button>
          </div>
        </div>

        <div className="panel-card">
          <h3>Активные</h3>
          {active.length ? active.map((r) => (
            <div className="tool-row" key={r.id} style={{ marginTop: 8 }}>
              <span className={`check ${r.notified ? "done" : ""}`} title="Отметить выполненным"
                onClick={() => void done(r.id, true)} style={{ cursor: "pointer" } as CSSProperties}>
                <Icon name="check" />
              </span>
              <span style={{ flex: 1, fontSize: 13.5 }}>{r.text}</span>
              <span className="pill">{toLocalInput(r.due_at).replace("T", " ") || r.due_at}</span>
              <button className="history-del" title="Удалить" onClick={() => void remove(r.id)}>
                <Icon name="close" style={{ width: 16, height: 16 }} />
              </button>
            </div>
          )) : <div className="empty-note" style={{ padding: 6 }}>Активных напоминаний нет</div>}
        </div>

        {!!completed.length && (
          <div className="panel-card">
            <h3>Выполненные</h3>
            {completed.map((r) => (
              <div className="tool-row" key={r.id} style={{ marginTop: 8 }}>
                <span className="check done" title="Вернуть в активные" onClick={() => void done(r.id, false)}
                  style={{ cursor: "pointer" } as CSSProperties}><Icon name="check" /></span>
                <span style={{ flex: 1, fontSize: 13.5, opacity: 0.65 }}>{r.text}</span>
                <button className="history-del" title="Удалить" onClick={() => void remove(r.id)}>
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
