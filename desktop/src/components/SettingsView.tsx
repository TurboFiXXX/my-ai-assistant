import { useCallback, useState, type ReactNode } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson, type SettingsData } from "../api";
import { t } from "../i18n";
import { ScreenHeader } from "./ScreenHeader";

export function SettingsView() {
  const { env, setEnvMode, lang } = useApp();
  const [data, setData] = useState<SettingsData | null>(null);
  const [voices, setVoices] = useState<string[]>([]);
  const [flash, setFlash] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await apiFetch<SettingsData>("/api/settings"));
    } catch (err) { console.error("[settings]", err); }
  }, []);

  const loadAll = useCallback(() => {
    void load();
    void apiFetch<{ voices: { name: string }[] }>("/api/voices")
      .then((r) => setVoices(r.voices.map((v) => v.name)))
      .catch(console.error);
  }, [load]);
  useBridgeLoad(loadAll);

  if (!data) return (
    <div className="view" id="settingsView">
      <ScreenHeader title={t(lang, "settings.title")} />
      <div className="glass panel-scroll"><div className="empty-note">{t(lang, "settings.loading")}</div></div>
    </div>
  );

  const p = data.personality;
  const g = data.generation;
  const v = data.voice;

  const save = async () => {
    try {
      const res = await postJson<SettingsData>("/api/settings", {
        personality: {
          name: p.name, style: p.style, custom: p.custom, emotion_level: Number(p.emotion_level),
        },
        generation: {
          temperature: Number(g.temperature), top_p: Number(g.top_p),
          num_ctx: Number(g.num_ctx), max_tokens: Number(g.max_tokens),
        },
        theme: data.theme,
        language: lang,
        voice: {
          voice: v.voice, rate: Number(v.rate), volume: Number(v.volume),
          wake_word: v.wake_word, timeout: Number(v.timeout),
          sensitivity: Number(v.sensitivity), speak_confirmations: v.speak_confirmations,
        },
      });
      setData(res);
      const want: "night" | "warm" = res.theme === "dark" ? "night" : "warm";
      if (env !== want) setEnvMode(want);
      setFlash(t(lang, "common.saved"));
      setTimeout(() => setFlash(""), 1600);
    } catch (err) { console.error(err); setFlash(t(lang, "common.error")); }
  };

  const field = (label: string, node: ReactNode, full = false) => (
    <label className={`field ${full ? "full" : ""}`}>{label}{node}</label>
  );

  return (
    <div className="view" id="settingsView">
      <ScreenHeader title={t(lang, "settings.title")}>
        <button className="action-btn" onClick={() => void save()}>{flash || t(lang, "common.save")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>{t(lang, "settings.personality")}</h3>
          <div className="form-grid">
            {field(t(lang, "settings.name"), <input value={String(p.name ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, name: e.target.value } })} />)}
            {field(t(lang, "settings.emotion", { n: p.emotion_level }),
              <input type="range" min="0" max="100" value={Number(p.emotion_level)}
                onChange={(e) => setData({ ...data, personality: { ...p, emotion_level: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.style"), <textarea rows={2} value={String(p.style ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, style: e.target.value } })} />, true)}
            {field(t(lang, "settings.custom"), <textarea rows={2} value={String(p.custom ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, custom: e.target.value } })} />, true)}
          </div>
        </div>
        <div className="panel-card">
          <h3>{t(lang, "settings.generation")}</h3>
          <div className="form-grid">
            {field(t(lang, "settings.temperature"), <input type="number" step="0.05" min="0" max="2" value={g.temperature}
              onChange={(e) => setData({ ...data, generation: { ...g, temperature: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.topP"), <input type="number" step="0.05" min="0" max="1" value={g.top_p}
              onChange={(e) => setData({ ...data, generation: { ...g, top_p: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.context"), <input type="number" step="256" min="512" value={g.num_ctx}
              onChange={(e) => setData({ ...data, generation: { ...g, num_ctx: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.maxTokens"), <input type="number" step="128" min="64" value={g.max_tokens}
              onChange={(e) => setData({ ...data, generation: { ...g, max_tokens: Number(e.target.value) } })} />)}
          </div>
        </div>
        <div className="panel-card">
          <h3>{t(lang, "settings.appearanceVoice")}</h3>
          <div className="form-grid">
            {field(t(lang, "settings.theme"), <select value={data.theme} onChange={(e) => setData({ ...data, theme: e.target.value as "light" | "dark" })}>
              <option value="dark">{t(lang, "settings.dark")}</option><option value="light">{t(lang, "settings.light")}</option>
            </select>)}
            {field(t(lang, "settings.windowsVoice"), <select value={v.voice} onChange={(e) => setData({ ...data, voice: { ...v, voice: e.target.value } })}>
              <option value="">{t(lang, "settings.systemVoice")}</option>
              {voices.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>)}
            {field(t(lang, "settings.speed", { n: v.rate }), <input type="range" min="-10" max="10" value={v.rate}
              onChange={(e) => setData({ ...data, voice: { ...v, rate: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.volume", { n: v.volume }), <input type="range" min="0" max="100" value={v.volume}
              onChange={(e) => setData({ ...data, voice: { ...v, volume: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.wakeWord"), <input value={v.wake_word || "Алекс"}
              onChange={(e) => setData({ ...data, voice: { ...v, wake_word: e.target.value } })} />)}
            {field(t(lang, "settings.recording", { n: v.timeout }), <input type="range" min="4" max="20" value={v.timeout}
              onChange={(e) => setData({ ...data, voice: { ...v, timeout: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.sensitivity", { n: v.sensitivity }), <input type="range" min="0" max="100" value={v.sensitivity}
              onChange={(e) => setData({ ...data, voice: { ...v, sensitivity: Number(e.target.value) } })} />)}
            {field(t(lang, "settings.speakConfirmations"), <select value={v.speak_confirmations ? "yes" : "no"}
              onChange={(e) => setData({ ...data, voice: { ...v, speak_confirmations: e.target.value === "yes" } })}>
              <option value="yes">{t(lang, "common.yes")}</option><option value="no">{t(lang, "common.none")}</option>
            </select>)}
          </div>
        </div>
      </div>
    </div>
  );
}
