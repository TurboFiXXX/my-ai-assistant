import { useCallback, useState } from "react";
import { apiFetch, postJson, type ComputerInfo } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { ScreenHeader } from "./ScreenHeader";

const KV = ({ k, v }: { k: string; v: string }) => (
  <div className="kv-row"><span>{k}</span><span>{v}</span></div>
);

export function ComputerView() {
  const [info, setInfo] = useState<ComputerInfo | null>(null);

  const load = useCallback(async () => {
    try { setInfo(await apiFetch<ComputerInfo>("/api/computer")); }
    catch (err) { console.error("[computer]", err); }
  }, []);

  useBridgeLoad(load);

  return (
    <div className="view" id="computerView">
      <ScreenHeader title="Компьютер" pill={info?.os || "—"}>
        <button className="action-btn" onClick={() => void postJson("/api/pc/taskmgr", {})}>Диспетчер задач</button>
        <button className="action-btn" onClick={() => void load()}>Обновить</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        {info ? (
          <>
            <div className="panel-card">
              <h3>Система</h3>
              <KV k="ОС" v={info.os} />
              <KV k="Логических ядер" v={String(info.cpu_count ?? "—")} />
              <KV k="Частота CPU" v={info.cpu_freq_mhz ? `${info.cpu_freq_mhz} МГц` : "—"} />
              <KV k="Время работы" v={info.uptime} />
              <KV k="ОЗУ" v={`${info.ram.ram_used_gb} / ${info.ram.ram_total_gb} ГБ (${info.ram.ram}%)`} />
            </div>
            <div className="panel-card">
              <h3>Топ процессов по памяти</h3>
              {info.top_processes.map((p) => <KV key={p.pid} k={`${p.name} (${p.pid})`} v={`${p.mem_mb} МБ`} />)}
            </div>
          </>
        ) : <div className="empty-note">Загрузка сведений о системе...</div>}
      </div>
    </div>
  );
}
