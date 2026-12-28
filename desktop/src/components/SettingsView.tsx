import { useCallback, useState, type ReactNode } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson, type SettingsData } from "../api";
import { ScreenHeader } from "./ScreenHeader";

export function SettingsView() {
  const { env, setEnvMode } = useApp();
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
      <ScreenHeader title="Настройки" />
      <div className="glass panel-scroll"><div className="empty-note">Загрузка настроек...</div></div>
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
        voice: {
          voice: v.voice, rate: Number(v.rate), volume: Number(v.volume),
          wake_word: v.wake_word, timeout: Number(v.timeout),
          sensitivity: Number(v.sensitivity), speak_confirmations: v.speak_confirmations,
        },
      });
      setData(res);
      const want: "night" | "warm" = res.theme === "dark" ? "night" : "warm";
      if (env !== want) setEnvMode(want);
      setFlash("Сохранено");
      setTimeout(() => setFlash(""), 1600);
    } catch (err) { console.error(err); setFlash("Ошибка"); }
  };

  const field = (label: string, node: ReactNode, full = false) => (
    <label className={`field ${full ? "full" : ""}`}>{label}{node}</label>
  );

  return (
    <div className="view" id="settingsView">
      <ScreenHeader title="Настройки"><button className="action-btn" onClick={() => void save()}>{flash || "Сохранить"}</button></ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Личность Алекса</h3>
          <div className="form-grid">
            {field("Имя", <input value={String(p.name ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, name: e.target.value } })} />)}
            {field(`Эмоциональность (${p.emotion_level}/100)`,
              <input type="range" min="0" max="100" value={Number(p.emotion_level)}
                onChange={(e) => setData({ ...data, personality: { ...p, emotion_level: Number(e.target.value) } })} />)}
            {field("Стиль общения", <textarea rows={2} value={String(p.style ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, style: e.target.value } })} />, true)}
            {field("Дополнительные пожелания", <textarea rows={2} value={String(p.custom ?? "")} onChange={(e) => setData({ ...data, personality: { ...p, custom: e.target.value } })} />, true)}
          </div>
        </div>
        <div className="panel-card">
          <h3>Генерация (Ollama)</h3>
          <div className="form-grid">
            {field("Temperature", <input type="number" step="0.05" min="0" max="2" value={g.temperature}
              onChange={(e) => setData({ ...data, generation: { ...g, temperature: Number(e.target.value) } })} />)}
            {field("Top P", <input type="number" step="0.05" min="0" max="1" value={g.top_p}
              onChange={(e) => setData({ ...data, generation: { ...g, top_p: Number(e.target.value) } })} />)}
            {field("Контекст (num_ctx)", <input type="number" step="256" min="512" value={g.num_ctx}
              onChange={(e) => setData({ ...data, generation: { ...g, num_ctx: Number(e.target.value) } })} />)}
            {field("Макс. токенов", <input type="number" step="128" min="64" value={g.max_tokens}
              onChange={(e) => setData({ ...data, generation: { ...g, max_tokens: Number(e.target.value) } })} />)}
          </div>
        </div>
        <div className="panel-card">
          <h3>Оформление и голос</h3>
          <div className="form-grid">
            {field("Тема", <select value={data.theme} onChange={(e) => setData({ ...data, theme: e.target.value as "light" | "dark" })}>
              <option value="dark">Ночная (тёмная)</option><option value="light">Светлая (стекло)</option>
            </select>)}
            {field("Голос (Windows TTS)", <select value={v.voice} onChange={(e) => setData({ ...data, voice: { ...v, voice: e.target.value } })}>
              <option value="">Системный по умолчанию</option>
              {voices.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>)}
            {field(`Скорость (${v.rate})`, <input type="range" min="-10" max="10" value={v.rate}
              onChange={(e) => setData({ ...data, voice: { ...v, rate: Number(e.target.value) } })} />)}
            {field(`Громкость (${v.volume})%`, <input type="range" min="0" max="100" value={v.volume}
              onChange={(e) => setData({ ...data, voice: { ...v, volume: Number(e.target.value) } })} />)}
            {field("Ключевое слово", <input value={v.wake_word || "Алекс"}
              onChange={(e) => setData({ ...data, voice: { ...v, wake_word: e.target.value } })} />)}
            {field(`Длительность записи (${v.timeout} сек)`, <input type="range" min="4" max="20" value={v.timeout}
              onChange={(e) => setData({ ...data, voice: { ...v, timeout: Number(e.target.value) } })} />)}
            {field(`Чувствительность (${v.sensitivity}/100)`, <input type="range" min="0" max="100" value={v.sensitivity}
              onChange={(e) => setData({ ...data, voice: { ...v, sensitivity: Number(e.target.value) } })} />)}
            {field("Озвучивать подтверждения", <select value={v.speak_confirmations ? "yes" : "no"}
              onChange={(e) => setData({ ...data, voice: { ...v, speak_confirmations: e.target.value === "yes" } })}>
              <option value="yes">Да</option><option value="no">Нет</option>
            </select>)}
          </div>
        </div>
      </div>
    </div>
  );
}
