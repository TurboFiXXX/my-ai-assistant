import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, downloadExport, postJson, type Conversation, type HistorySearchResult, type HistorySnippet } from "../api";
import { t } from "../i18n";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

const PERIODS = ["all", "day", "week", "month"] as const;
const TOPICS = ["", "Проекты", "Техника", "Умный дом", "Предпочтения", "Обо мне", "Работа", "Учёба", "Данные"] as const;

export function HistoryView() {
  const { openConversation, startNewChat, pullSnippetToChat, lang } = useApp();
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
      notify(t(lang, "history.imported", { title: res.title }));
      void load();
    } catch (err) {
      notify(t(lang, "history.importError"));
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

  const topicLabel = (id: string) =>
    id === "" ? t(lang, "history.allTopics") : id;

  return (
    <div className="view" id="historyView">
      <ScreenHeader title={t(lang, "history.title")} pill={t(lang, "right.chatsCount", { n: items.length })}>
        <button className="action-btn" onClick={() => fileRef.current?.click()}>{flash || t(lang, "history.import")}</button>
        <input ref={fileRef} type="file" accept=".json,application/json" hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void importArchive(file);
            e.target.value = "";
          }} />
        <button className="back-btn" title={t(lang, "chat.newChat")} onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>

      <div className="glass history-filters">
        <div className="provider-tabs">
          <button className={`provider-tab ${mode === "chats" ? "active" : ""}`} onClick={() => setMode("chats")}>{t(lang, "history.chatsTab")}</button>
          <button className={`provider-tab ${mode === "snippets" ? "active" : ""}`} onClick={() => setMode("snippets")}>{t(lang, "history.snippetsTab")}</button>
        </div>
        <div className="form-actions">
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {PERIODS.map((p) => <option key={p} value={p}>{t(lang, `history.${p}`)}</option>)}
          </select>
          <select value={topic} onChange={(e) => setTopic(e.target.value)}>
            {TOPICS.map((top) => <option key={top} value={top}>{topicLabel(top)}</option>)}
          </select>
        </div>
      </div>

      <div className="glass history-list">
        {error ? <div className="empty-note">{t(lang, "history.loadError", { error })}</div>
          : mode === "chats"
            ? (visibleChats.length ? visibleChats.map((c) => (
              <div className="history-row" key={c.id} onClick={() => void openConversation(c.id)}>
                <Icon name="chat" style={{ color: "var(--text-dim)" }} />
                <span className="history-title">{c.title}</span>
                {typeof c.message_count === "number" && <span className="history-time">{t(lang, "history.messages", { n: c.message_count })}</span>}
                <span className="history-time">{c.time}</span>
                <button className="history-del" title={t(lang, "history.exportMd")} onClick={(e) => {
                  e.stopPropagation();
                  void downloadExport(c.id, "md").catch(console.error);
                }}><Icon name="doc" style={{ width: 15, height: 15 }} /></button>
                <button className="history-del" title={t(lang, "history.delete")} onClick={async (e) => {
                  e.stopPropagation();
                  await apiFetch(`/api/conversations/${encodeURIComponent(c.id)}`, { method: "DELETE" });
                  void load();
                }}><Icon name="close" style={{ width: 16, height: 16 }} /></button>
              </div>
            )) : <div className="empty-note">{search || period !== "all" || topic ? t(lang, "history.notFound") : t(lang, "history.empty")}</div>)
            : (searching ? <div className="empty-note">{t(lang, "history.searching")}</div>
              : !search.trim() ? <div className="empty-note">{t(lang, "history.enterQuery")}</div>
                : snippets.length ? snippets.map((s, idx) => (
                  <div className="history-snippet" key={`${s.conversation_id}-${idx}`}>
                    <div className="history-snippet-head">
                      <span className="pill">{t(lang, "history.chatNamed", { title: s.title })}</span>
                      <span className="history-time">{s.role === "user" ? t(lang, "history.you") : t(lang, "history.alex")} · {t(lang, "history.relevance", { n: Math.round(s.score * 100) })}</span>
                      <button className="action-btn" title={t(lang, "history.openChat")} onClick={() => void openConversation(s.conversation_id)}>{t(lang, "history.openChat")}</button>
                      <button className="action-btn" title={t(lang, "history.pinToChat")} onClick={() => pullSnippetToChat(s)}>{t(lang, "history.pinToChat")}</button>
                    </div>
                    <div className="history-snippet-text">{s.content}</div>
                  </div>
                )) : <div className="empty-note">{t(lang, "history.nothingSemantic")}</div>)}
      </div>

      <div className="glass input-bar">
        <button className="icon-btn" title={t(lang, "chat.newChat")} onClick={startNewChat}><Icon name="plus-chat" /></button>
        <input type="text" placeholder={mode === "snippets" ? t(lang, "history.searchSemantic") : t(lang, "history.searchChats")}
          value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
    </div>
  );
}
