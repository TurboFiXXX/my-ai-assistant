import { useCallback, useEffect, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type DiagnosticResult } from "../api";
import { t } from "../i18n";
import { Icon } from "./Icon";

interface OnboardingData {
  state: "not_started" | "completed" | "skipped";
  checks: {
    bridge: boolean; ollama: boolean; model: boolean; models: string[];
    cloud_configured: boolean; has_api_key: boolean; database: boolean; voice: boolean;
  };
}

const STEP_ICONS = ["check", "cube", "pulse", "mic", "spark"];
const TOTAL_STEPS = 5;

export function OnboardingView({ onClose }: { onClose: () => void }) {
  const { lang, setLang } = useApp();
  const [step, setStep] = useState(0);
  const [data, setData] = useState<OnboardingData | null>(null);
  const [diag, setDiag] = useState<DiagnosticResult[]>([]);
  const [checking, setChecking] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [source, setSource] = useState<"ollama" | "cloud">("ollama");
  const [leaving, setLeaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<OnboardingData>("/api/onboarding");
      setData(res);
      if (res.checks.cloud_configured && !res.checks.ollama) setSource("cloud");
    } catch (err) { console.error("[onboarding]", err); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const runDiagnostics = async () => {
    setChecking(true);
    try {
      const res = await apiFetch<{ results: DiagnosticResult[] }>("/api/diagnostics");
      setDiag(res.results);
    } catch (err) { console.error("[onboarding diagnostics]", err); }
    finally { setChecking(false); }
  };

  useEffect(() => { if (step === 2) void runDiagnostics(); }, [step]);

  const finish = async (state: "completed" | "skipped") => {
    setLeaving(true);
    try { await postJson("/api/onboarding", { state }); } catch (err) { console.error(err); }
    setTimeout(onClose, 260);
  };

  const testSpeech = async () => {
    setSpeaking(true);
    try {
      await postJson("/api/voice/speak", { text: lang === "en" ? "Alex is ready to help you." : "Алекс готов помочь вам." });
    } catch (err) { console.error(err); }
    setTimeout(() => setSpeaking(false), 2200);
  };

  const chooseLocal = async () => {
    setSource("ollama");
    try { await postJson("/api/settings", { model: { provider: "ollama", local_model: "qwen3:8b" } }); }
    catch (err) { console.error(err); }
  };

  const chooseCloud = async () => {
    setSource("cloud");
    try { await postJson("/api/settings", { model: { provider: "openai_compatible" } }); }
    catch (err) { console.error(err); }
  };

  const en = lang === "en";
  const ok = data?.checks;
  const allOk = Boolean(ok?.bridge && ok?.database && (ok?.ollama || ok?.cloud_configured));

  return (
    <div className={`onboarding ${leaving ? "onboarding--leaving" : ""}`} id="onboardingView">
      <div className="onboarding-ambient" />

      {/* Верхняя панель: переключатель языка и «Пропустить» */}
      <div className="onboarding-top">
        <div className="lang-switch" title={t(lang, "top.language")}>
          <button className={`lang-btn ${lang === "ru" ? "active" : ""}`} onClick={() => void setLang("ru")}>RU</button>
          <button className={`lang-btn ${lang === "en" ? "active" : ""}`} onClick={() => void setLang("en")}>EN</button>
        </div>
        <button className="onboarding-skip" onClick={() => void finish("skipped")}>{t(lang, "onb.skip")}</button>
      </div>

      {/* Горизонтальный прогресс по шагам (как в референсе) */}
      <div className="onboarding-steps">
        {Array.from({ length: TOTAL_STEPS }, (_, i) => (
          <div className="onboarding-step-wrap" key={i}>
            <button
              className={`onboarding-step ${i < step ? "done" : i === step ? "active" : ""}`}
              onClick={() => i <= step && setStep(i)}
              title={t(lang, `onb.steps.${i}`)}
            >
              {i < step ? <Icon name="check" style={{ width: 16, height: 16 }} /> : <Icon name={STEP_ICONS[i]} style={{ width: 16, height: 16 }} />}
            </button>
            {i < TOTAL_STEPS - 1 && <div className={`onboarding-line ${i < step ? "filled" : ""}`} />}
          </div>
        ))}
      </div>

      {/* Центральная область с анимацией переключения */}
      <div className="onboarding-body" key={step}>
        <div className="onboarding-emblem"><Icon name="spark" style={{ width: 30, height: 30 }} /></div>
        <h1 className="onboarding-title">{t(lang, "onb.title")}</h1>
        <p className="onboarding-subtitle">{t(lang, "onb.subtitle")}</p>

        <div className="onboarding-card">
          {step === 0 && (
            <>
              <h2>{t(lang, "onb.introTitle")}</h2>
              <p className="onboarding-desc">{t(lang, "onb.introDesc")}</p>
              <div className="onboarding-checklist">
                {[0, 1, 2, 3].map((i) => (
                  <div className="onboarding-list-item" key={i} style={{ animationDelay: `${i * 90}ms` }}>
                    <span className="onboarding-num">{i + 1}</span>
                    <div>
                      <div className="onboarding-item-title">{t(lang, `onb.welcomeItems.${i}`)}</div>
                      {i === 0 && <div className="onboarding-item-sub">{ok?.bridge ? "✓" : "…"}</div>}
                      {i === 1 && <div className="onboarding-item-sub">{ok?.ollama ? "✓ Ollama" : ok?.cloud_configured ? "✓ Cloud" : "Ollama / Cloud"}</div>}
                      {i === 2 && <div className="onboarding-item-sub">{ok?.database ? "✓ SQLite" : "SQLite"}</div>}
                      {i === 3 && <div className="onboarding-item-sub">{ok?.voice ? "✓ Vosk" : "Vosk"}</div>}
                    </div>
                    <Icon name="chevron" style={{ width: 16, height: 16, marginLeft: "auto", opacity: 0.5 }} />
                  </div>
                ))}
              </div>
            </>
          )}

          {step === 1 && (
            <>
              <h2>{t(lang, "onb.modelTitle")}</h2>
              <p className="onboarding-desc">{t(lang, "onb.modelDesc")}</p>
              <div className="onboarding-choices">
                <button className={`onboarding-choice ${source === "ollama" ? "selected" : ""}`} onClick={() => void chooseLocal()}>
                  <Icon name="cube" style={{ width: 22, height: 22 }} />
                  <div>
                    <div className="onboarding-item-title">{t(lang, "onb.local")}</div>
                    <div className="onboarding-item-sub">{ok?.ollama ? t(lang, "onb.ollamaOk") : t(lang, "onb.ollamaNo")}</div>
                  </div>
                </button>
                <button className={`onboarding-choice ${source === "cloud" ? "selected" : ""}`} onClick={() => void chooseCloud()}>
                  <Icon name="globe" style={{ width: 22, height: 22 }} />
                  <div>
                    <div className="onboarding-item-title">{t(lang, "onb.cloud")}</div>
                    <div className="onboarding-item-sub">{t(lang, "onb.cloudHint")}</div>
                  </div>
                </button>
              </div>
              {ok?.models.length ? (
                <div className="onboarding-models">
                  {ok.models.slice(0, 6).map((m) => <span className="pill" key={m}>{m}</span>)}
                </div>
              ) : null}
            </>
          )}

          {step === 2 && (
            <>
              <h2>{t(lang, "onb.checkTitle")}</h2>
              <p className="onboarding-desc">{t(lang, "onb.checkDesc")}</p>
              <div className="onboarding-diag">
                {checking ? <div className="empty-note" style={{ padding: 18 }}>{en ? "Checking…" : "Проверка…"}</div>
                  : diag.map((r, i) => (
                    <div className="onboarding-diag-row" key={r.name} style={{ animationDelay: `${i * 60}ms` }}>
                      <span className={`diag-mark ${r.status === "OK" ? "ok" : r.status === "WARNING" ? "warn" : "err"}`}>
                        {r.status === "OK" ? "✓" : "!"}
                      </span>
                      <div>
                        <div className="diag-name" style={{ fontSize: 13 }}>{r.name}</div>
                        <div className="diag-desc">{r.description}</div>
                      </div>
                    </div>
                  ))}
              </div>
              <button className="action-btn" onClick={() => void runDiagnostics()}>{t(lang, "onb.checkAgain")}</button>
            </>
          )}

          {step === 3 && (
            <>
              <h2>{t(lang, "onb.voiceTitle")}</h2>
              <p className="onboarding-desc">{t(lang, "onb.voiceDesc")}</p>
              <div className="onboarding-choices">
                <div className={`onboarding-choice ${ok?.voice ? "selected" : ""}`}>
                  <Icon name="mic" style={{ width: 22, height: 22 }} />
                  <div>
                    <div className="onboarding-item-title">{t(lang, "onb.voiceTitle")}</div>
                    <div className="onboarding-item-sub">{ok?.voice ? t(lang, "onb.voiceOk") : t(lang, "onb.voiceNo")}</div>
                  </div>
                </div>
              </div>
              <button className={`action-btn ${speaking ? "speaking" : ""}`} onClick={() => void testSpeech()}>
                <Icon name="bell" style={{ width: 15, height: 15 }} />{t(lang, "onb.testVoice")}
              </button>
            </>
          )}

          {step === 4 && (
            <>
              <div className="onboarding-ready-icon"><Icon name="check" style={{ width: 34, height: 34 }} /></div>
              <h2>{t(lang, "onb.doneTitle")}</h2>
              <p className="onboarding-desc">{t(lang, "onb.doneDesc")}</p>
              <div className="onboarding-tip">{t(lang, "onb.doneTip")}</div>
              <div className="onboarding-summary">
                <span className={`pill ${ok?.ollama || ok?.cloud_configured ? "ok" : ""}`}>{source === "ollama" ? t(lang, "onb.local") : t(lang, "onb.cloud")}</span>
                <span className={`pill ${ok?.database ? "ok" : ""}`}>SQLite</span>
                <span className={`pill ${ok?.voice ? "ok" : ""}`}>Vosk</span>
                <span className={`pill ${allOk ? "ok" : ""}`}>{allOk ? "✓" : "!"}</span>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Нижняя панель: Назад / Продолжить / Начать работу */}
      <div className="onboarding-bottom">
        {step > 0 && <button className="onboarding-secondary" onClick={() => setStep((s) => s - 1)}>{t(lang, "onb.back")}</button>}
        <button className="onboarding-primary" onClick={() => {
          if (step < TOTAL_STEPS - 1) setStep((s) => s + 1);
          else void finish("completed");
        }}>
          {step === TOTAL_STEPS - 1 ? t(lang, "onb.start") : step === 0 ? t(lang, "onb.start") : t(lang, "onb.next")}
          <Icon name="chevron" style={{ width: 16, height: 16 }} />
        </button>
      </div>
    </div>
  );
}
