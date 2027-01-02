import { useEffect, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch } from "../api";
import { t } from "../i18n";
import { Icon } from "./Icon";

export function VoiceOverlay({ onClose }: { onClose: () => void }) {
  const { lang, wakeListening, toggleWakeListening } = useApp();
  const [phase, setPhase] = useState<"listening" | "done">("listening");
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [cancelled, setCancelled] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setCancelled(true); onClose(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    let alive = true;
    void apiFetch<{ text: string; error: string }>("/api/voice/transcribe")
      .then((res) => {
        if (!alive) return;
        if (cancelled) return;
        if (res.text) setText(res.text);
        else setError(res.error || (lang === "en" ? "Nothing recognized" : "Ничего не распознано"));
        setPhase("done");
      })
      .catch((err) => {
        if (!alive || cancelled) return;
        setError(err instanceof Error ? err.message : String(err));
        setPhase("done");
      });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const confirm = () => {
    if (text.trim()) {
      window.dispatchEvent(new CustomEvent("voice-overlay-text", { detail: text.trim() }));
    }
    onClose();
  };

  return (
    <div className="voice-backdrop" onClick={() => { setCancelled(true); onClose(); }}>
      <div className="voice-overlay" role="dialog" aria-label={t(lang, "voice.overlayTitle")} onClick={(e) => e.stopPropagation()}>
        <div className="voice-overlay-top">
          <span className="voice-dot" />
          <span>{t(lang, "voice.overlayTitle")}</span>
          <button className="icon-btn" title={t(lang, "voice.close")} onClick={() => { setCancelled(true); onClose(); }}>
            <Icon name="close" style={{ width: 16, height: 16 }} />
          </button>
        </div>
        <div className={`voice-wave ${phase === "listening" ? "active" : ""}`}>
          {[0, 1, 2, 3, 4, 5, 6].map((i) => <span key={i} style={{ animationDelay: `${i * 90}ms` }} />)}
        </div>
        {phase === "listening" ? (
          <div className="voice-phase">{t(lang, "voice.listening")}</div>
        ) : (
          <div className="voice-result">
            {text ? <div className="voice-text">{text}</div> : <div className="voice-error">{error}</div>}
          </div>
        )}
        <div className="voice-overlay-actions">
          {phase === "done" && text && (
            <button className="onboarding-primary" onClick={confirm}>{lang === "en" ? "Use text" : "Вставить"}</button>
          )}
          <button className="onboarding-secondary" onClick={() => { setCancelled(true); onClose(); }}>{t(lang, "voice.close")}</button>
          {!wakeListening && (
            <button className="onboarding-secondary" onClick={() => void toggleWakeListening()}>
              🎙 {lang === "en" ? "Wake word" : "Ключевое слово"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
