import { useCallback, useState } from "react";
import { apiFetch, postJson, type UserFile } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

export function FilesView() {
  const [files, setFiles] = useState<UserFile[]>([]);
  const [flash, setFlash] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ files: UserFile[] }>("/api/files");
      setFiles(data.files);
    } catch (err) { console.error("[files]", err); }
  }, []);

  useBridgeLoad(load);

  return (
    <div className="view" id="filesView">
      <ScreenHeader title="Файлы" pill={`${files.length} файлов`}>
        <button className="action-btn" onClick={() => {
          void postJson("/api/files/open", {}).catch(console.error);
          setFlash("Папка открыта");
          setTimeout(() => setFlash(""), 1600);
        }}>{flash || "Открыть папку"}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        {files.length ? files.map((f) => (
          <div className="history-row" key={f.name}>
            <Icon name="doc" style={{ color: "var(--text-dim)" }} />
            <span className="history-title">{f.name}</span>
            <span className="history-time">{f.size_kb} КБ</span>
          </div>
        )) : <div className="empty-note">Папка пользовательских файлов пока пуста</div>}
      </div>
    </div>
  );
}
