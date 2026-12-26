import { useCallback, useState } from "react";
import { apiFetch, postJson, type HAStatus } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { ScreenHeader } from "./ScreenHeader";

export function HomeAssistantView() {
  const [status, setStatus] = useState<HAStatus | null>(null);
  const [url, setUrl] = useState("");
  const [token, setToken] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<HAStatus>("/api/homeassistant");
      setStatus(res);
      setUrl(res.url);
    } catch (err) { console.error("[ha]", err); }
  }, []);

  useBridgeLoad(load);

  const mark = status?.connected ? "ok" : status?.configured ? "err" : "warn";
  const title = status?.connected ? "Подключено" : status?.configured ? "Нет связи" : "Не настроено";

  return (
    <div className="view" id="homeassistantView">
      <ScreenHeader title="Home Assistant" pill={status?.connected ? "Подключено" : "Не подключено"} />
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Подключение</h3>
          <div className="diag-row" style={{ marginBottom: 14 }}>
            <span className={`diag-mark ${mark}`}>{status?.connected ? "✓" : "!"}</span>
            <div>
              <div className="diag-name">{title}</div>
              <div className="diag-desc">{status?.error || status?.note || ""}</div>
              {status?.entity_count != null && <div className="diag-rec">Сущностей: {status.entity_count}</div>}
            </div>
          </div>
          <div className="form-grid">
            <label className="field full">Адрес Home Assistant
              <input placeholder="http://homeassistant.local:8123" value={url} onChange={(e) => setUrl(e.target.value)} />
            </label>
            <label className="field full">Длинный токен доступа
              <input type="password" placeholder={status?.has_token ? "•••••••• (уже сохранён)" : "Вставьте Long-Lived Access Token"}
                value={token} onChange={(e) => setToken(e.target.value)} />
            </label>
          </div>
          <div style={{ marginTop: 14, display: "flex", gap: 9, justifyContent: "flex-end" }}>
            <button className="action-btn" onClick={() => void postJson<HAStatus>("/api/homeassistant", { url, token }).then(setStatus).catch(console.error)}>
              Сохранить и проверить
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
