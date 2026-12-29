import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, type DiagnosticResult } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { ScreenHeader } from "./ScreenHeader";

export function DiagnosticsView() {
  const { lang } = useApp();
  const [results, setResults] = useState<DiagnosticResult[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ results: DiagnosticResult[] }>("/api/diagnostics");
      setResults(data.results);
      setError("");
    } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
  }, []);

  useBridgeLoad(load);
  const okCount = results.filter((r) => r.status === "OK").length;

  return (
    <div className="view" id="diagnosticsView">
      <ScreenHeader title={t(lang, "diagnostics.title")} pill={results.length ? `${okCount} / ${results.length} OK` : "—"}>
        <button className="action-btn" onClick={() => void load()}>{lang === "en" ? "Retry" : "Повторить"}</button>
      </ScreenHeader>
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
