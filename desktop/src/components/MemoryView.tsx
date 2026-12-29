import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type MemoryRow } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

const ALL_CATS = ["Обо мне", "Предпочтения", "Проекты", "Техника", "Учёба", "Работа", "Общее", "Из разговора"];

export function MemoryView() {
  const { lang } = useApp();
  const [rows, setRows] = useState<MemoryRow[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ rows: MemoryRow[] }>("/api/memory");
      setRows(data.rows);
    } catch (err) { console.error("[memory]", err); }
  }, []);

  useBridgeLoad(load);

  const CATS_EN = ["About me", "Preferences", "Projects", "Technology", "Education", "Work", "General", "From conversation"];
  const cats = [...new Set([...(lang === "en" ? CATS_EN : ALL_CATS), ...rows.map((r) => r.category || "Общее")])];
  const visible = rows.map((r, i) => ({ r, i })).filter(({ r }) =>
    (!category || r.category === category) &&
    (!search.trim() || `${r.content} ${r.category}`.toLowerCase().includes(search.trim().toLowerCase())));

  const flash = (text: string) => { setMessage(text); setTimeout(() => setMessage(""), 1600); };
  const save = async () => {
    try {
      const data = await postJson<{ rows: MemoryRow[] }>("/api/memory", { rows });
      setRows(data.rows);
      flash(t(lang, "common.saved"));
    } catch (err) { console.error(err); flash(t(lang, "common.error")); }
  };

  return (
    <div className="view" id="memoryView">
      <ScreenHeader title={t(lang, "memory.title")} pill={t(lang, "memory.records", { n: rows.length })}>
        <button className="action-btn" onClick={() => setRows([{ category: "Общее", content: "", source: "manual" }, ...rows])}>{t(lang, "memory.add")}</button>
        <button className="action-btn" onClick={() => void save()}>{message || t(lang, "common.save")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll" style={{ flex: "none", flexDirection: "row", alignItems: "center", gap: 10, padding: "10px 14px" }}>
        <input placeholder={t(lang, "memory.search")} value={search} onChange={(e) => setSearch(e.target.value)}
          style={{ flex: 1, background: "var(--status-bg)", border: "1px solid var(--chip-border)", borderRadius: 10, color: "var(--text)", font: "inherit", fontSize: 13.5, padding: "8px 11px", outline: "none" }} />
        <select value={category} onChange={(e) => setCategory(e.target.value)}
          style={{ background: "var(--status-bg)", border: "1px solid var(--chip-border)", borderRadius: 10, color: "var(--text)", font: "inherit", fontSize: 13, padding: "8px 10px", outline: "none" }}>
          <option value="">{t(lang, "memory.allCategories")}</option>
          {[...new Set(rows.map((r) => r.category || "Общее"))].sort().map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>
      <div className="glass panel-scroll">
        {visible.length ? visible.map(({ r, i }) => (
          <div className="mem-row" key={r.id ?? `new-${i}`}>
            <select className="mem-cat" value={r.category} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, category: e.target.value } : x))}>
              {cats.map((c) => <option key={c}>{c}</option>)}
            </select>
            <textarea className="mem-text" rows={2} value={r.content} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, content: e.target.value } : x))} />
            <button className="history-del" title={t(lang, "memory.delete")} onClick={() => setRows(rows.filter((_, j) => j !== i))}>
              <Icon name="close" style={{ width: 16, height: 16 }} />
            </button>
          </div>
        )) : <div className="empty-note">{search || category ? t(lang, "memory.notFound") : t(lang, "memory.empty")}</div>}
      </div>
    </div>
  );
}
