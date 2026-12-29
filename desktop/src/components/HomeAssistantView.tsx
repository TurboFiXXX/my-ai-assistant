import { useCallback, useState, type CSSProperties } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type HAStatus } from "../api";
import { t, translateBackendMessage } from "../i18n";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

interface HAEntity {
  entity_id: string;
  domain: string;
  state: string | null;
  friendly_name: string;
  unit: string | null;
  allowed: boolean;
  controllable: boolean;
}
interface HAEntities { connected: boolean; entities: HAEntity[]; allowed: string[]; error?: string }
interface Proposal {
  approve_token: string; entity_id: string; action: string;
  domain: string; service: string; summary: string; expires_in: number;
}
type Lang = "ru" | "en";
const ACTIONS: Record<string, { action: string; en: string; ru: string }[]> = {
  switch: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
    { action: "toggle", en: "Toggle", ru: "Переключить" },
  ],
  light: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
    { action: "toggle", en: "Toggle", ru: "Переключить" },
  ],
  fan: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
    { action: "toggle", en: "Toggle", ru: "Переключить" },
  ],
  cover: [
    { action: "open_cover", en: "Open", ru: "Открыть" },
    { action: "close_cover", en: "Close", ru: "Закрыть" },
    { action: "stop_cover", en: "Stop", ru: "Остановить" },
  ],
  lock: [
    { action: "lock", en: "Lock", ru: "Запереть" },
    { action: "unlock", en: "Unlock", ru: "Отпереть" },
  ],
  climate: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
  ],
  media_player: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
    { action: "toggle", en: "Toggle", ru: "Переключить" },
  ],
  input_boolean: [
    { action: "turn_on", en: "Turn on", ru: "Включить" },
    { action: "turn_off", en: "Turn off", ru: "Выключить" },
    { action: "toggle", en: "Toggle", ru: "Переключить" },
  ],
  script: [{ action: "turn_on", en: "Run", ru: "Запустить" }],
  scene: [{ action: "turn_on", en: "Activate", ru: "Активировать" }],
};

function EntityCard({ entity, lang, onPropose }: { entity: HAEntity; lang: Lang; onPropose: (e: HAEntity, action: string) => void }) {
  return (
    <div className="tool-row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
      <div style={{ flex: 1, minWidth: 180 }}>
        <div style={{ fontSize: 13.5, fontWeight: 600, display: "flex", alignItems: "center", gap: 8 }}>
          <Icon name={entity.allowed ? "check" : "dots"} style={{ width: 14, height: 14, color: entity.allowed ? "var(--green)" : "var(--text-faint)" }} />
          {entity.friendly_name}
        </div>
        <div className="diag-rec">{entity.entity_id} · {entity.state}{entity.unit ? " " + entity.unit : ""}</div>
      </div>
      {entity.allowed && entity.controllable && (
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(ACTIONS[entity.domain] || []).map((a) => (
            <button className="action-btn" key={a.action} style={{ padding: "5px 10px", fontSize: 11.5 }}
              onClick={() => onPropose(entity, a.action)}>{lang === "en" ? a.en : a.ru}</button>
          ))}
        </div>
      )}
    </div>
  );
}

export function HomeAssistantView() {
  const { refreshDashboard, lang } = useApp();
  const [status, setStatus] = useState<HAStatus | null>(null);
  const [url, setUrl] = useState("");
  const [token, setToken] = useState("");
  const [entities, setEntities] = useState<HAEntities | null>(null);
  const [search, setSearch] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const en = lang === "en";

  const load = useCallback(async () => {
    try {
      const s = await apiFetch<HAStatus>("/api/homeassistant");
      setStatus(s);
      setUrl(s.url);
      if (s.connected) setEntities(await apiFetch<HAEntities>("/api/homeassistant/entities"));
      else setEntities(null);
    } catch (err) { console.error("[ha]", err); }
  }, []);
  useBridgeLoad(load);

  const flash = (text: string) => { setMessage(text); setTimeout(() => setMessage(""), 2600); };

  const save = async () => {
    setBusy(true);
    try {
      await postJson<HAStatus>("/api/homeassistant", { url, token });
      await load();
      flash(en ? "Saved and verified" : "Сохранено и проверено");
    } catch (err) { console.error(err); flash(en ? "Save error" : "Ошибка сохранения"); }
    finally { setBusy(false); }
  };

  const toggleAllowed = async (entityId: string) => {
    if (!status) return;
    const current = status.allowed_entities || [];
    const next = current.includes(entityId) ? current.filter((x) => x !== entityId) : [...current, entityId];
    await postJson("/api/homeassistant", { url, allowed_entities: next });
    await load();
  };

  const propose = async (entity: HAEntity, action: string) => {
    try {
      const p = await postJson<Proposal>("/api/homeassistant/propose", { entity_id: entity.entity_id, action });
      setProposal(p);
    } catch (err) {
      flash(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)));
    }
  };

  const confirm = async () => {
    if (!proposal) return;
    setBusy(true);
    try {
      const res = await postJson<{ ok: boolean }>("/api/homeassistant/execute", {
        approve_token: proposal.approve_token, confirmed: true,
      });
      flash(res.ok ? (en ? "Command executed ✓" : "Команда выполнена ✓") : t(lang, "common.error"));
      setProposal(null);
      await load();
      void refreshDashboard();
    } catch (err) {
      flash(translateBackendMessage(lang, err instanceof Error ? err.message : String(err)));
      setProposal(null);
    } finally { setBusy(false); }
  };

  const mark = status?.connected ? "ok" : status?.configured ? "err" : "warn";
  const title = status?.connected ? t(lang, "ha.connected") : status?.configured ? t(lang, "ha.noLink") : t(lang, "ha.notConfigured");
  const visible = (entities?.entities || []).filter((e) =>
    !search.trim() || `${e.entity_id} ${e.friendly_name}`.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <div className="view" id="homeassistantView">
      <ScreenHeader title={t(lang, "ha.title")} pill={title}>
        <button className="action-btn" onClick={() => void load()}>{t(lang, "ha.refresh")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>{t(lang, "ha.connection")}</h3>
          <div className="diag-row" style={{ marginBottom: 14 }}>
            <span className={`diag-mark ${mark}`}>{status?.connected ? "✓" : "!"}</span>
            <div>
              <div className="diag-name">{title}</div>
              <div className="diag-desc">{status?.error || status?.note || ""}</div>
              {entities?.connected && <div className="diag-rec">{t(lang, "ha.entitiesCount", { n: entities.entities.length, allowed: entities.allowed.length })}</div>}
            </div>
          </div>
          <div className="form-grid">
            <label className="field full">{t(lang, "ha.address")}
              <input placeholder="http://homeassistant.local:8123" value={url} onChange={(e) => setUrl(e.target.value)} />
            </label>
            <label className="field full">{t(lang, "ha.token")}
              <input type="password" placeholder={status?.has_token ? t(lang, "ha.tokenSaved") : t(lang, "ha.tokenPlaceholder")}
                value={token} onChange={(e) => setToken(e.target.value)} />
            </label>
          </div>
          <div style={{ marginTop: 14, display: "flex", gap: 9, justifyContent: "flex-end" }}>
            <button className="action-btn" disabled={busy} onClick={() => void save()}>{message || t(lang, "ha.saveCheck")}</button>
          </div>
        </div>

        {entities?.connected && (
          <div className="panel-card">
            <h3>{t(lang, "ha.entities")}</h3>
            <div className="diag-rec" style={{ marginBottom: 10 }}>{t(lang, "ha.entitiesNote")}</div>
            <input placeholder={t(lang, "ha.search")} value={search} onChange={(e) => setSearch(e.target.value)}
              style={{ width: "100%", background: "var(--status-bg)", border: "1px solid var(--chip-border)", borderRadius: 10, color: "var(--text)", font: "inherit", fontSize: 13.5, padding: "8px 10px", outline: "none", marginBottom: 10 }} />
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              {visible.map((e) => (
                <div key={e.entity_id} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  {e.controllable && (
                    <span className={`check ${e.allowed ? "done" : ""}`} title={e.allowed ? t(lang, "ha.toggleAllow") : t(lang, "ha.toggleDeny")}
                      onClick={() => void toggleAllowed(e.entity_id)} style={{ cursor: "pointer" } as CSSProperties}>
                      <Icon name="check" />
                    </span>
                  )}
                  <div style={{ flex: 1 }}><EntityCard entity={e} lang={lang} onPropose={(ent, act) => void propose(ent, act)} /></div>
                </div>
              ))}
              {!visible.length && <div className="empty-note">{t(lang, "ha.notFound")}</div>}
            </div>
          </div>
        )}
      </div>

      {proposal && (
        <div className="overlay">
          <div className="glass overlay-card">
            <div className="card-title" style={{ marginBottom: 12 }}><Icon name="pulse" />{t(lang, "ha.confirmTitle")}</div>
            <div className="diag-row" style={{ marginBottom: 14 }}>
              <span className="diag-mark warn">!</span>
              <div>
                <div className="diag-name">{proposal.service}</div>
                <div className="diag-desc">{proposal.entity_id}</div>
                <div className="diag-rec">{t(lang, "ha.confirmNote")}</div>
              </div>
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => setProposal(null)}>{t(lang, "common.cancel")}</button>
              <button className="action-btn" disabled={busy} onClick={() => void confirm()}>{t(lang, "ha.confirmRun")}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
