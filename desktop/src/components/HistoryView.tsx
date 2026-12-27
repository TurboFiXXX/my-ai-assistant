import { useCallback, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, downloadExport, postJson, type Conversation } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

export function HistoryView() {
  const { openConversation, startNewChat } = useApp();
  const [items, setItems] = useState<Conversation[]>([]);
  const [search, setSearch] = useState("");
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

  const visible = items.filter((c) => !search.trim() || c.title.toLowerCase().includes(search.trim().toLowerCase()));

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
      <div className="glass history-list">
        {error ? <div className="empty-note">Ошибка загрузки: {error}</div>
          : visible.length ? visible.map((c) => (
            <div className="history-row" key={c.id} onClick={() => void openConversation(c.id)}>
              <Icon name="chat" style={{ color: "var(--text-dim)" }} />
              <span className="history-title">{c.title}</span>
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
          )) : <div className="empty-note">{search ? "Ничего не найдено" : "Диалогов пока нет"}</div>}
      </div>
      <div className="glass input-bar">
        <button className="icon-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
        <input type="text" placeholder="Поиск по диалогам..." value={search}
          onChange={(e) => setSearch(e.target.value)} />
      </div>
    </div>
  );
}
