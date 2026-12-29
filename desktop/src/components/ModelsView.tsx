import { useCallback, useState } from "react";
import { t, translateBackendMessage } from "../i18n";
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
  { id: "aikeysforyou", label: "AI Keys For You (proxy)", base_url: "https://api.aikeysforyou.com/v1", default_model: "gpt-6.1-terra", keys_url: "https://aikeysforyou.com" },
  { id: "custom", label: "Другой OpenAI-compatible API", base_url: "", default_model: "", keys_url: "" },
] as const;

export function ModelsView() {
  const { refreshModelSelection, lang } = useApp();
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
      notify(t(lang, "models.applied"));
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
      const keyHint = lang === "en"
        ? (preset?.keys_url
          ? `The key must be issued by ${preset.label}: ${preset.keys_url}.`
          : "Use a key issued specifically for the API endpoint above.")
        : (preset?.keys_url
          ? `Ключ должен быть выдан именно провайдером ${preset.label}: ${preset.keys_url}.`
          : "Используйте ключ, выданный именно для указанного API endpoint.");
      const storedHint = lang === "en"
        ? (!apiKey.trim() && hasKey
          ? "The key field is empty, so the previously saved key is being checked. To replace it, click Remove key or enter a new key in the field."
          : "If you pasted a key from another service or third-party aggregator, it will not work here.")
        : (!apiKey.trim() && hasKey
          ? "Поле ключа пустое, поэтому проверяется ранее сохранённый ключ. Чтобы заменить его, нажмите «Удалить ключ» или введите новый ключ в поле."
          : "Если вы вставляли ключ от другого сервиса или стороннего агрегатора, он не подойдёт.");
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
        notify(t(lang, "models.verified"));
      } else {
        const models = res.models || [];
        setCloudModels(models);
        if (models.length && (!cloudModel || CLOUD_SERVICES.some((s) => s.default_model === cloudModel))) {
          setCloudModel(models[0]);
        }
        notify(t(lang, "models.loaded", { n: models.length }));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      notify(translateBackendMessage(lang, explainCloudError(message)), "error");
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
      notify(t(lang, "models.removedKey"));
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const pill = provider === "openai_compatible"
    ? (hasKey ? t(lang, "models.cloudReady") : t(lang, "models.cloudNeedKey"))
    : (data?.ollama_ok ? t(lang, "models.ollamaWorks") : t(lang, "models.ollamaDown"));

  return (
    <div className="view" id="modelsView">
      <ScreenHeader title={t(lang, "models.title")} pill={pill}>
        <button className="action-btn" disabled={busy} onClick={() => void save()}>
          {busy ? (lang === "en" ? "Saving…" : "Сохранение…") : t(lang, "common.apply")}
        </button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        <div className="panel-card">
          <h3>{t(lang, "models.source")}</h3>
          <div className="provider-tabs">
            <button className={`provider-tab ${provider === "ollama" ? "active" : ""}`}
              onClick={() => setProvider("ollama")}>{t(lang, "models.localTab")}</button>
            <button className={`provider-tab ${provider === "openai_compatible" ? "active" : ""}`}
              onClick={() => setProvider("openai_compatible")}>{t(lang, "models.cloudTab")}</button>
          </div>
        </div>

        {provider === "ollama" ? (
          <div className="panel-card">
            <h3>{t(lang, "models.installed")}</h3>
            <div className="form-actions" style={{ marginBottom: 10 }}>
              <button className="action-btn" disabled={busy} onClick={() => void load()}>{t(lang, "models.refresh")}</button>
            </div>
            {data?.models.length ? data.models.map((m) => (
              <div className={`model-row ${selectedLocal === m ? "selected" : ""}`} key={m} onClick={() => setSelectedLocal(m)}>
                <span className="model-dot" />
                <span style={{ fontSize: 14.5, fontWeight: 580 }}>{m}</span>
                {selectedLocal === m && <span className="pill" style={{ marginLeft: "auto" }}>{t(lang, "models.selected")}</span>}
              </div>
            )) : <div className="empty-note">{data?.ollama_ok ? t(lang, "models.notInstalled") : t(lang, "models.startOllama")}</div>}
          </div>
        ) : (
          <>
            <div className="panel-card">
              <h3>{t(lang, "models.apiConnection")}</h3>
              <div className="form-grid">
                <label className="field full">{t(lang, "models.provider")}
                  <select value={service} onChange={(e) => chooseService(e.target.value)}>
                    {CLOUD_SERVICES.map((s) => <option key={s.id} value={s.id}>{
                      s.id === "custom" && lang === "en" ? "Other OpenAI-compatible API"
                        : s.id === "aikeysforyou" && lang === "en" ? "AI Keys For You (proxy)" : s.label
                    }</option>)}
                  </select>
                </label>
                <label className="field full">{t(lang, "models.endpoint")}
                  <input value={baseUrl} placeholder="https://api.openai.com/v1"
                    onChange={(e) => setBaseUrl(e.target.value)} />
                </label>
                {service === "custom" && (
                  <div className="field full">
                    <div className="form-note">
                      {t(lang, "models.proxyNote")}
                    </div>
                  </div>
                )}
                <label className="field full">{t(lang, "models.apiKey")}
                  <input type="password" autoComplete="off" value={apiKey}
                    placeholder={hasKey ? t(lang, "models.keySaved") : t(lang, "models.keyPlaceholder")}
                    onChange={(e) => setApiKey(e.target.value)} />
                </label>
                <div className="field full">
                  <div className="form-note">
                    {data?.cloud.key_error
                      ? t(lang, "models.keyError", { error: data.cloud.key_error })
                      : hasKey
                        ? (apiKey.trim()
                          ? t(lang, "models.keyReplaced")
                          : t(lang, "models.keyStored"))
                        : t(lang, "models.keyLocal")}
                  </div>
                  <div className="form-actions" style={{ marginTop: 8 }}>
                    <button className="action-btn" disabled={busy} onClick={() => void cloudRequest("verify")}>{t(lang, "models.verifyKey")}</button>
                    {hasKey && <button className="action-btn" disabled={busy} onClick={() => void removeKey()}>{t(lang, "models.deleteKey")}</button>}
                  </div>
                </div>
              </div>
            </div>

            <div className="panel-card">
              <h3>{t(lang, "models.modelList")}</h3>
              <div className="form-actions" style={{ marginBottom: 10 }}>
                <button className="action-btn" disabled={busy} onClick={() => void cloudRequest("list")}>{t(lang, "models.loadModels")}</button>
              </div>
              <label className="field full" style={{ marginBottom: 10 }}>
                {t(lang, "models.modelId")}
                <input value={cloudModel} placeholder="например, gpt-4.1-mini"
                  onChange={(e) => setCloudModel(e.target.value)} />
              </label>
              {cloudModels.length ? cloudModels.map((m) => (
                <div className={`model-row ${cloudModel === m ? "selected" : ""}`} key={m} onClick={() => setCloudModel(m)}>
                  <span className="model-dot" />
                  <span style={{ fontSize: 14.5, fontWeight: 580 }}>{m}</span>
                  {cloudModel === m && <span className="pill" style={{ marginLeft: "auto" }}>{t(lang, "models.selected")}</span>}
                </div>
              )) : <div className="empty-note">{t(lang, "models.loadHint")}</div>}
              <div className="form-note" style={{ marginTop: 10 }}>
                {t(lang, "models.privacyNote")}
              </div>
            </div>
          </>
        )}

        {status && <div className={`form-note ${statusKind}`}>{status}</div>}
      </div>
    </div>
  );
}
