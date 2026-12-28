import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson, type SettingsData } from "../api";
import { ScreenHeader } from "./ScreenHeader";

const CLOUD_SERVICES = [
  { id: "openai", label: "OpenAI", base_url: "https://api.openai.com/v1" },
  { id: "openrouter", label: "OpenRouter", base_url: "https://openrouter.ai/api/v1" },
  { id: "groq", label: "Groq", base_url: "https://api.groq.com/openai/v1" },
  { id: "deepseek", label: "DeepSeek", base_url: "https://api.deepseek.com/v1" },
  { id: "together", label: "Together AI", base_url: "https://api.together.xyz/v1" },
  { id: "custom", label: "Другой OpenAI-compatible API", base_url: "" },
] as const;

export function ModelsView() {
  const { refreshModelSelection } = useApp();
  const [data, setData] = useState<SettingsData | null>(null);
  const [provider, setProvider] = useState("ollama");
  const [selectedLocal, setSelectedLocal] = useState("");
  const [service, setService] = useState("openai");
  const [baseUrl, setBaseUrl] = useState("https://api.openai.com/v1");
  const [cloudModel, setCloudModel] = useState("");
  const [cloudModels, setCloudModels] = useState<string[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [hasKey, setHasKey] = useState(false);
  const [status, setStatus] = useState("");
  const [statusKind, setStatusKind] = useState<"" | "error" | "success">("");
  const [busy, setBusy] = useState(false);

  const applyData = useCallback((res: SettingsData) => {
    setData(res);
    setProvider(res.model.provider || "ollama");
    setSelectedLocal(res.model.local_model);
    setService(res.cloud.service || "openai");
    setBaseUrl(res.cloud.base_url || "https://api.openai.com/v1");
    setCloudModel(res.cloud.model || "");
    setHasKey(Boolean(res.cloud.has_key));
    setApiKey("");
  }, []);

  const load = useCallback(async () => {
    try {
      applyData(await apiFetch<SettingsData>("/api/settings"));
    } catch (err) { console.error("[models]", err); }
  }, [applyData]);

  useBridgeLoad(load);

  const notify = (text: string, kind: "" | "error" | "success" = "success") => {
    setStatus(text);
    setStatusKind(kind);
  };

  const chooseService = (id: string) => {
    setService(id);
    const preset = CLOUD_SERVICES.find((s) => s.id === id);
    if (preset && preset.base_url) setBaseUrl(preset.base_url);
    setCloudModels([]);
  };

  const save = async () => {
    setBusy(true);
    try {
      const payload: Record<string, unknown> = {
        model: {
          provider,
          local_model: selectedLocal,
          ...(provider === "openai_compatible" ? { model: cloudModel } : {}),
        },
      };
      if (provider === "openai_compatible") {
        payload.cloud = {
          service,
          base_url: baseUrl,
          model: cloudModel,
          ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
        };
      }
      const res = await postJson<SettingsData>("/api/settings", payload);
      applyData(res);
      await refreshModelSelection();
      notify("Настройки моделей сохранены");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const cloudRequest = async (action: "list" | "verify") => {
    setBusy(true);
    try {
      const res = await postJson<{ models?: string[]; ok?: boolean }>("/api/models/cloud", {
        action,
        cloud: {
          service,
          base_url: baseUrl,
          model: cloudModel,
          ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
        },
      });
      if (action === "verify") {
        notify("Соединение проверено, API отвечает");
      } else {
        const models = res.models || [];
        setCloudModels(models);
        if (models.length && !cloudModel) setCloudModel(models[0]);
        notify(`Загружено моделей: ${models.length}`);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const removeKey = async () => {
    setBusy(true);
    try {
      const res = await postJson<SettingsData>("/api/settings", {
        cloud: { clear_key: true },
      });
      applyData(res);
      notify("API-ключ удалён из защищённого хранилища");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const pill = provider === "openai_compatible"
    ? (hasKey ? "Облачная модель · ключ сохранён" : "Облачная модель · нужен API-ключ")
    : (data?.ollama_ok ? "Ollama работает" : "Ollama не запущена");

  return (
    <div className="view" id="modelsView">
      <ScreenHeader title="Модели" pill={pill}>
        <button className="action-btn" disabled={busy} onClick={() => void save()}>
          {busy ? "Сохранение…" : "Применить"}
        </button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>Источник модели</h3>
          <div className="provider-tabs">
            <button className={`provider-tab ${provider === "ollama" ? "active" : ""}`}
              onClick={() => setProvider("ollama")}>Локальная · Ollama</button>
            <button className={`provider-tab ${provider === "openai_compatible" ? "active" : ""}`}
              onClick={() => setProvider("openai_compatible")}>Облачная · API-ключ</button>
          </div>
        </div>

        {provider === "ollama" ? (
          <div className="panel-card">
            <h3>Установленные модели Ollama</h3>
            <div className="form-actions" style={{ marginBottom: 10 }}>
              <button className="action-btn" disabled={busy} onClick={() => void load()}>Обновить список</button>
            </div>
            {data?.models.length ? data.models.map((m) => (
              <div className={`model-row ${selectedLocal === m ? "selected" : ""}`} key={m} onClick={() => setSelectedLocal(m)}>
                <span className="model-dot" />
                <span style={{ fontSize: 14.5, fontWeight: 580 }}>{m}</span>
                {selectedLocal === m && <span className="pill" style={{ marginLeft: "auto" }}>выбрана</span>}
              </div>
            )) : <div className="empty-note">{data?.ollama_ok ? "Модели не установлены" : "Запустите Ollama"}</div>}
          </div>
        ) : (
          <>
            <div className="panel-card">
              <h3>Подключение к API</h3>
              <div className="form-grid">
                <label className="field full">Провайдер
                  <select value={service} onChange={(e) => chooseService(e.target.value)}>
                    {CLOUD_SERVICES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                  </select>
                </label>
                <label className="field full">API endpoint (OpenAI-compatible)
                  <input value={baseUrl} placeholder="https://api.openai.com/v1"
                    onChange={(e) => setBaseUrl(e.target.value)} />
                </label>
                <label className="field full">API-ключ
                  <input type="password" autoComplete="off" value={apiKey}
                    placeholder={hasKey ? "Ключ сохранён; введите новый для замены" : "Вставьте API-ключ"}
                    onChange={(e) => setApiKey(e.target.value)} />
                </label>
                <div className="field full">
                  <div className="form-note">
                    {data?.cloud.key_error
                      ? `Защищённое хранилище недоступно: ${data.cloud.key_error}`
                      : hasKey
                        ? "Ключ сохранён в защищённом хранилище Windows (DPAPI) и никогда не отображается."
                        : "Ключ хранится локально в защищённом хранилище Windows (DPAPI)."}
                  </div>
                  <div className="form-actions" style={{ marginTop: 8 }}>
                    <button className="action-btn" disabled={busy} onClick={() => void cloudRequest("verify")}>Проверить ключ</button>
                    {hasKey && <button className="action-btn" disabled={busy} onClick={() => void removeKey()}>Удалить ключ</button>}
                  </div>
                </div>
              </div>
            </div>

            <div className="panel-card">
              <h3>Список моделей провайдера</h3>
              <div className="form-actions" style={{ marginBottom: 10 }}>
                <button className="action-btn" disabled={busy} onClick={() => void cloudRequest("list")}>Загрузить модели</button>
              </div>
              <label className="field full" style={{ marginBottom: 10 }}>
                ID выбранной модели (можно ввести вручную)
                <input value={cloudModel} placeholder="например, gpt-4.1-mini"
                  onChange={(e) => setCloudModel(e.target.value)} />
              </label>
              {cloudModels.length ? cloudModels.map((m) => (
                <div className={`model-row ${cloudModel === m ? "selected" : ""}`} key={m} onClick={() => setCloudModel(m)}>
                  <span className="model-dot" />
                  <span style={{ fontSize: 14.5, fontWeight: 580 }}>{m}</span>
                  {cloudModel === m && <span className="pill" style={{ marginLeft: "auto" }}>выбрана</span>}
                </div>
              )) : <div className="empty-note">Нажмите «Загрузить модели», чтобы увидеть доступные модели API</div>}
              <div className="form-note" style={{ marginTop: 10 }}>
                При использовании облачной модели сообщения чата отправляются выбранному провайдеру API. Локальная память и история остаются на вашем компьютере.
              </div>
            </div>
          </>
        )}

        {status && <div className={`form-note ${statusKind}`}>{status}</div>}
      </div>
    </div>
  );
}
