import { useCallback, useState } from "react";
import { apiFetch, postJson, type ToolsInfo, type UpdateInfo } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

export function ToolsView() {
  const [info, setInfo] = useState<ToolsInfo | null>(null);
  const [updates, setUpdates] = useState<UpdateInfo | null>(null);
  const [flash, setFlash] = useState("");

  const loadUpdates = useCallback(async () => {
    try { setUpdates(await apiFetch<UpdateInfo>("/api/updates")); }
    catch (err) { console.error("[updates]", err); }
  }, []);

  const load = useCallback(async () => {
    try {
      setInfo(await apiFetch<ToolsInfo>("/api/tools"));
      void loadUpdates();
    } catch (err) { console.error("[tools]", err); }
  }, [loadUpdates]);

  useBridgeLoad(load);

  return (
    <div className="view" id="toolsView">
      <ScreenHeader title="Инструменты" pill={info?.version || "—"}>
        <button className="action-btn" onClick={async () => {
          try {
            const res = await postJson<{ name?: string }>("/api/backup", {});
            setFlash(res.name ? "Бэкап создан" : "Ошибка");
            if (res.name) void load();
            setTimeout(() => setFlash(""), 1600);
          } catch (err) { console.error(err); }
        }}>{flash || "Создать бэкап"}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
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
          <h3>Резервные копии</h3>
          {info?.backups.length ? info.backups.map((b) => (
            <div className="tool-row" key={b.name}>
              <Icon name="db" style={{ color: "var(--text-dim)" }} />
              <span style={{ flex: 1, fontSize: 13.5 }}>{b.name}</span>
              <span className="pill">{b.size_kb} КБ</span>
            </div>
          )) : <div className="empty-note" style={{ padding: 6 }}>Копий пока нет</div>}
        </div>
        <div className="panel-card">
          <h3>Карта возможностей</h3>
          <div className="cap-box">{info?.capabilities || ""}</div>
        </div>
      </div>
    </div>
  );
}
