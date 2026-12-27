import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson, type SettingsData } from "../api";
import { ScreenHeader } from "./ScreenHeader";

export function ModelsView() {
  const { setCurrentModel } = useApp();
  const [data, setData] = useState<SettingsData | null>(null);
  const [selected, setSelected] = useState("");
  const [flash, setFlash] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<SettingsData>("/api/settings");
      setData(res);
      setSelected(res.model.local_model);
    } catch (err) { console.error("[models]", err); }
  }, []);

  useBridgeLoad(load);

  const apply = async () => {
    try {
      const res = await postJson<SettingsData>("/api/settings", { model: { local_model: selected } });
      setData(res);
      setCurrentModel(res.model.local_model);
      setFlash("Применено");
      setTimeout(() => setFlash(""), 1600);
    } catch (err) { console.error(err); setFlash("Ошибка"); }
  };

  return (
    <div className="view" id="modelsView">
      <ScreenHeader title="Модели (Ollama)" pill={data?.ollama_ok ? "Ollama работает" : "Ollama не запущена"}>
        <button className="action-btn" onClick={() => void apply()}>{flash || "Применить"}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        {data?.models.length ? data.models.map((m) => (
          <div className={`model-row ${selected === m ? "selected" : ""}`} key={m} onClick={() => setSelected(m)}>
            <span className="model-dot" />
            <span style={{ fontSize: 14.5, fontWeight: 580 }}>{m}</span>
            {selected === m && <span className="pill" style={{ marginLeft: "auto" }}>выбрана</span>}
          </div>
        )) : <div className="empty-note">{data?.ollama_ok ? "Модели не установлены" : "Запустите Ollama"}</div>}
      </div>
    </div>
  );
}
