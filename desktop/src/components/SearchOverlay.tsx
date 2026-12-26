import { useState } from "react";
import { postJson } from "../api";
import { Icon } from "./Icon";

export function SearchOverlay({ onClose }: { onClose: () => void }) {
  const [query, setQuery] = useState("");
  const go = async () => {
    const text = query.trim();
    if (!text) return;
    try { await postJson("/api/open_search", { query: text }); }
    catch (err) { console.error(err); }
    onClose();
  };

  return (
    <div className="overlay" id="searchOverlay">
      <div className="glass overlay-card">
        <div className="card-title" style={{ marginBottom: 14 }}><Icon name="globe" />Поиск в интернете</div>
        <input autoFocus placeholder="Что найти в Яндексе?" value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") void go(); if (e.key === "Escape") onClose(); }} />
        <div style={{ display: "flex", gap: 9, justifyContent: "flex-end", marginTop: 14 }}>
          <button className="action-btn" onClick={onClose}>Отмена</button>
          <button className="action-btn" onClick={() => void go()}>Открыть в браузере</button>
        </div>
        <div className="diag-rec" style={{ marginTop: 10 }}>
          Поиск открывается в системном браузере — Алекс не получает доступ к интернету.
        </div>
      </div>
    </div>
  );
}
