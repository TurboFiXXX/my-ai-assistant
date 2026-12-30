import { useCallback, useEffect, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, apiText, type DiagnosticResult } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { ScreenHeader } from "./ScreenHeader";

export function DiagnosticsView() {
  const { lang } = useApp();
  const [results, setResults] = useState<DiagnosticResult[]>([]);
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ results: DiagnosticResult[] }>("/api/diagnostics");
      setResults(data.results);
      setError("");
    } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
  }, []);

  useBridgeLoad(load);
  useEffect(() => {
    if (!flash) return;
    const timer = setTimeout(() => setFlash(""), 2000);
    return () => clearTimeout(timer);
  }, [flash]);

  const fetchReport = () => apiText("/api/diagnostics/report");

  const copyReport = async () => {
    try {
      await navigator.clipboard.writeText(await fetchReport());
      setFlash(t(lang, "diagnostics.copied"));
    } catch (err) {
      console.error("[diagnostics copy]", err);
      setFlash(t(lang, "diagnostics.reportError"));
    }
  };

  const downloadReport = async () => {
    try {
      const text = await fetchReport();
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "my-ai-assistant-diagnostics.txt";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("[diagnostics download]", err);
      setFlash(t(lang, "diagnostics.reportError"));
    }
  };

  const okCount = results.filter((r) => r.status === "OK").length;

  return (
    <div className="view" id="diagnosticsView">
      <ScreenHeader title={t(lang, "diagnostics.title")} pill={results.length ? `${okCount} / ${results.length} OK` : "—"}>
        <button className="action-btn" onClick={() => void copyReport()}>{t(lang, "diagnostics.copy")}</button>
        <button className="action-btn" onClick={() => void downloadReport()}>{t(lang, "diagnostics.download")}</button>
        <button className="action-btn" onClick={() => void load()}>{lang === "en" ? "Retry" : "Повторить"}</button>
      </ScreenHeader>
      {flash && <div className="toast-flash">{flash}</div>}
      <div className="glass panel-scroll">
        {error ? <div className="empty-note">{lang === "en" ? "Error" : "Ошибка"}: {error}</div> : results.map((r) => {
          const mark = r.status === "OK" ? "ok" : r.status === "WARNING" ? "warn" : "err";
          return (
            <div className="diag-row" key={r.name}>
              <span className={`diag-mark ${mark}`}>{r.status === "OK" ? "✓" : "!"}</span>
              <div>
                <div className="diag-name">{r.name}</div>
                <div className="diag-desc">{r.description}</div>
                {r.recommendation && <div className="diag-rec">{r.recommendation}</div>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
