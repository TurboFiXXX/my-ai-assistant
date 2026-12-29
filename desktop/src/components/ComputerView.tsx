import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type ComputerInfo } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { ScreenHeader } from "./ScreenHeader";

const KV = ({ k, v }: { k: string; v: string }) => (
  <div className="kv-row"><span>{k}</span><span>{v}</span></div>
);

export function ComputerView() {
  const { lang } = useApp();
  const [info, setInfo] = useState<ComputerInfo | null>(null);
  const en = lang === "en";

  const load = useCallback(async () => {
    try { setInfo(await apiFetch<ComputerInfo>("/api/computer")); }
    catch (err) { console.error("[computer]", err); }
  }, []);

  useBridgeLoad(load);

  return (
    <div className="view" id="computerView">
      <ScreenHeader title={t(lang, "computer.title")} pill={info?.os || "—"}>
        <button className="action-btn" onClick={() => void postJson("/api/pc/taskmgr", {})}>{t(lang, "computer.taskmgr")}</button>
        <button className="action-btn" onClick={() => void load()}>{t(lang, "computer.refresh")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        {info ? (
          <>
            <div className="panel-card">
              <h3>{en ? "System" : "Система"}</h3>
              <KV k={en ? "OS" : "ОС"} v={info.os} />
              <KV k={en ? "Logical cores" : "Логических ядер"} v={String(info.cpu_count ?? "—")} />
              <KV k={en ? "CPU frequency" : "Частота CPU"} v={info.cpu_freq_mhz ? `${info.cpu_freq_mhz} MHz` : "—"} />
              <KV k={en ? "Uptime" : "Время работы"} v={info.uptime} />
              <KV k={en ? "RAM" : "ОЗУ"} v={`${info.ram.ram_used_gb} / ${info.ram.ram_total_gb} GB (${info.ram.ram}%)`} />
            </div>
            <div className="panel-card">
              <h3>{en ? "Top processes by memory" : "Топ процессов по памяти"}</h3>
              {info.top_processes.map((p) => <KV key={p.pid} k={`${p.name} (${p.pid})`} v={`${p.mem_mb} MB`} />)}
            </div>
          </>
        ) : <div className="empty-note">{en ? "Loading system information..." : "Загрузка сведений о системе..."}</div>}
      </div>
    </div>
  );
}
