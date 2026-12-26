import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, type Conversation } from "../api";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

export function HistoryView() {
  const { openConversation, startNewChat } = useApp();
  const [items, setItems] = useState<Conversation[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");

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

  const visible = items.filter((c) => !search.trim() || c.title.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <div className="view" id="historyView">
      <ScreenHeader title="Диалоги" pill={`${items.length} чатов`}>
        <button className="back-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>
      <div className="glass history-list">
        {error ? <div className="empty-note">Ошибка загрузки: {error}</div>
          : visible.length ? visible.map((c) => (
            <div className="history-row" key={c.id} onClick={() => void openConversation(c.id)}>
              <Icon name="chat" style={{ color: "var(--text-dim)" }} />
              <span className="history-title">{c.title}</span>
              <span className="history-time">{c.time}</span>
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
