import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { useBridgeLoad } from "../useBridgeLoad";
import { apiFetch, postJson, type SettingsData } from "../api";
import { ScreenHeader } from "./ScreenHeader";

const CLOUD_SERVICES = [
  { id: "openai", label: "OpenAI", base_url: "https://api.openai.com/v1", default_model: "gpt-4.1-mini", keys_url: "https://platform.openai.com/api-keys" },
  { id: "openrouter", label: "OpenRouter", base_url: "https://openrouter.ai/api/v1", default_model: "openai/gpt-4.1-mini", keys_url: "https://openrouter.ai/keys" },
  { id: "groq", label: "Groq", base_url: "https://api.groq.com/openai/v1", default_model: "llama-3.3-70b-versatile", keys_url: "https://console.groq.com/keys" },
  { id: "deepseek", label: "DeepSeek", base_url: "https://api.deepseek.com/v1", default_model: "deepseek-chat", keys_url: "https://platform.deepseek.com/api_keys" },
  { id: "together", label: "Together AI", base_url: "https://api.together.xyz/v1", default_model: "meta-llama/Llama-3.3-70B-Instruct-Turbo", keys_url: "https://api.together.xyz/settings/api-keys" },
  { id: "aikeysforyou", label: "AI Keys For You (прокси)", base_url: "https://api.aikeysforyou.com/v1", default_model: "gpt-6.1-terra", keys_url: "https://aikeysforyou.com" },
  { id: "custom", label: "Другой OpenAI-compatible API", base_url: "", default_model: "", keys_url: "" },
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
    if (preset) {
      if (preset.base_url) setBaseUrl(preset.base_url);
      // Не оставляем модель предыдущего провайдера (например gpt-4.1-mini у DeepSeek).
      if (preset.default_model && (!cloudModel || CLOUD_SERVICES.some((s) => s.default_model === cloudModel))) {
        setCloudModel(preset.default_model);
      }
    }
    setCloudModels([]);
    setStatus("");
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
      notify(explainCloudError(err instanceof Error ? err.message : String(err)), "error");
    } finally {
      setBusy(false);
    }
  };

  const explainCloudError = (message: string) => {
    const lower = message.toLowerCase();
    const preset = CLOUD_SERVICES.find((s) => s.id === service);
    const authProblem = [
      "authentication", "invalid api key", "401", "unauthorized", "incorrect api key",
    ].some((needle) => lower.includes(needle));
    if (authProblem) {
      const keyHint = preset?.keys_url
        ? `Ключ должен быть выдан именно провайдером ${preset.label}: ${preset.keys_url}.`
        : "Используйте ключ, выданный именно для указанного API endpoint.";
      const storedHint = !apiKey.trim() && hasKey
        ? "Поле ключа пустое, поэтому проверяется ранее сохранённый ключ. Чтобы заменить его, нажмите «Удалить ключ» или введите новый ключ в поле."
        : "Если вы вставляли ключ от другого сервиса или стороннего агрегатора, он не подойдёт.";
      return `${message}\n\n${keyHint} ${storedHint}`;
    }
    return message;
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
        if (models.length && (!cloudModel || CLOUD_SERVICES.some((s) => s.default_model === cloudModel))) {
          setCloudModel(models[0]);
        }
        notify(`Загружено моделей: ${models.length}`);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      notify(explainCloudError(message), "error");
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
                {service === "custom" && (
                  <div className="field full">
                    <div className="form-note">
                      Если ключ выдан сторонним прокси/агрегатором (а не официальным сайтом модели), укажите здесь именно его OpenAI-compatible endpoint и нажмите «Загрузить модели» — ключ от официального DeepSeek/OpenAI к такому прокси не подойдёт, и наоборот.
                    </div>
                  </div>
                )}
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
                        ? (apiKey.trim()
                          ? "Введённый ключ заменит сохранённый при нажатии «Применить» и будет использован для проверки."
                          : "Сохранённый ключ используется при проверке автоматически (поле можно оставить пустым). Чтобы заменить его, введите новый ключ или нажмите «Удалить ключ». Ключ хранится в DPAPI и не отображается.")
                        : "Ключ хранится локально в защищённом хранилище Windows (DPAPI). Ключ должен быть выдан именно для указанного выше API endpoint."}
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
