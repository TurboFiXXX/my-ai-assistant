import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, downloadExport, postJson, type Conversation, type HistorySearchResult, type HistorySnippet } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

const PERIODS = [
  { id: "all", label: "Всё время" },
  { id: "day", label: "Сегодня" },
  { id: "week", label: "Неделя" },
  { id: "month", label: "Месяц" },
] as const;

const TOPICS = [
  { id: "", label: "Все темы" },
  { id: "Проекты", label: "Проекты" },
  { id: "Техника", label: "Техника" },
  { id: "Умный дом", label: "Умный дом" },
  { id: "Предпочтения", label: "Предпочтения" },
  { id: "Обо мне", label: "Обо мне" },
  { id: "Работа", label: "Работа" },
  { id: "Учёба", label: "Учёба" },
  { id: "Данные", label: "Данные" },
] as const;

export function HistoryView() {
  const { openConversation, startNewChat, pullSnippetToChat } = useApp();
  const [items, setItems] = useState<Conversation[]>([]);
  const [search, setSearch] = useState("");
  const [period, setPeriod] = useState("all");
  const [topic, setTopic] = useState("");
  const [mode, setMode] = useState<"chats" | "snippets">("chats");
  const [snippets, setSnippets] = useState<HistorySnippet[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ conversations: Conversation[] }>("/api/conversations");
      setItems(data.conversations);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useBridgeLoad(load);

  useEffect(() => {
    const query = search.trim();
    if (mode !== "snippets" || !query) {
      setSnippets([]);
      setSearching(false);
      return;
    }
    let alive = true;
    setSearching(true);
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ q: query, period, topic, limit: "30" });
      apiFetch<HistorySearchResult>(`/api/history/search?${params.toString()}`)
        .then((res) => { if (alive) setSnippets(res.results); })
        .catch((err) => { if (alive) console.error("[history-search]", err); })
        .finally(() => { if (alive) setSearching(false); });
    }, 250);
    return () => { alive = false; window.clearTimeout(timer); };
  }, [search, period, topic, mode]);

  const notify = (text: string) => {
    setFlash(text);
    setTimeout(() => setFlash(""), 2000);
  };

  const importArchive = async (file: File) => {
    try {
      const raw = await file.text();
      const res = await postJson<{ id: string; title: string }>("/api/conversations/import", { raw });
      notify(`Импортирован чат: ${res.title}`);
      void load();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Ошибка импорта");
    }
  };

  const matchesPeriod = (c: Conversation) => {
    if (period === "all") return true;
    const stamp = c.updated_at || c.created_at || "";
    const day = new Date(stamp);
    if (Number.isNaN(day.getTime())) return true;
    const days = period === "day" ? 1 : period === "week" ? 7 : 30;
    return day.getTime() >= Date.now() - days * 86400000;
  };

  const visibleChats = items.filter((c) =>
    matchesPeriod(c) &&
    (!topic || topic.toLowerCase() === "все темы" || c.title.toLowerCase().includes(topic.toLowerCase())) &&
    (!search.trim() || c.title.toLowerCase().includes(search.trim().toLowerCase()))
  );

  return (
    <div className="view" id="historyView">
      <ScreenHeader title="Диалоги" pill={`${items.length} чатов`}>
        <button className="action-btn" onClick={() => fileRef.current?.click()}>{flash || "Импорт архива"}</button>
        <input ref={fileRef} type="file" accept=".json,application/json" hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void importArchive(file);
            e.target.value = "";
          }} />
        <button className="back-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>

      <div className="glass history-filters">
        <div className="provider-tabs">
          <button className={`provider-tab ${mode === "chats" ? "active" : ""}`} onClick={() => setMode("chats")}>Чаты</button>
          <button className={`provider-tab ${mode === "snippets" ? "active" : ""}`} onClick={() => setMode("snippets")}>Фрагменты по смыслу</button>
        </div>
        <div className="form-actions">
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {PERIODS.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
          </select>
          <select value={topic} onChange={(e) => setTopic(e.target.value)}>
            {TOPICS.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </div>
      </div>

      <div className="glass history-list">
        {error ? <div className="empty-note">Ошибка загрузки: {error}</div>
          : mode === "chats"
            ? (visibleChats.length ? visibleChats.map((c) => (
              <div className="history-row" key={c.id} onClick={() => void openConversation(c.id)}>
                <Icon name="chat" style={{ color: "var(--text-dim)" }} />
                <span className="history-title">{c.title}</span>
                {typeof c.message_count === "number" && <span className="history-time">{c.message_count} сообщ.</span>}
                <span className="history-time">{c.time}</span>
                <button className="history-del" title="Экспорт в Markdown" onClick={(e) => {
                  e.stopPropagation();
                  void downloadExport(c.id, "md").catch(console.error);
                }}><Icon name="doc" style={{ width: 15, height: 15 }} /></button>
                <button className="history-del" title="Удалить диалог" onClick={async (e) => {
                  e.stopPropagation();
                  await apiFetch(`/api/conversations/${encodeURIComponent(c.id)}`, { method: "DELETE" });
                  void load();
                }}><Icon name="close" style={{ width: 16, height: 16 }} /></button>
              </div>
            )) : <div className="empty-note">{search || period !== "all" || topic ? "Ничего не найдено" : "Диалогов пока нет"}</div>)
            : (searching ? <div className="empty-note">Ищу по смыслу…</div>
              : !search.trim() ? <div className="empty-note">Введите запрос, чтобы найти фрагменты по смыслу</div>
                : snippets.length ? snippets.map((s, idx) => (
                  <div className="history-snippet" key={`${s.conversation_id}-${idx}`}>
                    <div className="history-snippet-head">
                      <span className="pill">Чат «{s.title}»</span>
                      <span className="history-time">{s.role === "user" ? "Вы" : "Алекс"} · релевантность {Math.round(s.score * 100)}%</span>
                      <button className="action-btn" title="Открыть весь диалог" onClick={() => void openConversation(s.conversation_id)}>Открыть чат</button>
                      <button className="action-btn" title="Подтянуть этот фрагмент в новый чат" onClick={() => pullSnippetToChat(s)}>Подтянуть в чат</button>
                    </div>
                    <div className="history-snippet-text">{s.content}</div>
                  </div>
                )) : <div className="empty-note">По этому запросу ничего не найдено</div>)}
      </div>

      <div className="glass input-bar">
        <button className="icon-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
        <input type="text" placeholder={mode === "snippets" ? "Поиск по смыслу во всех сообщениях..." : "Поиск по диалогам..."}
          value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
    </div>
  );
}
