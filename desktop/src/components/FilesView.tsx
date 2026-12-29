import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, pickerOwnerHwnd, postJson, type UserFile } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { Icon } from "./Icon";
import { ScreenHeader } from "./ScreenHeader";

export function FilesView() {
  const { lang } = useApp();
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
      <ScreenHeader title={t(lang, "files.title")} pill={`${files.length} ${lang === "en" ? "files" : "файлов"}`}>
        <button className="action-btn" onClick={async () => {
          const owner_hwnd = await pickerOwnerHwnd().catch(() => 0);
          void postJson("/api/files/open", { owner_hwnd }).catch(console.error);
          setFlash(lang === "en" ? "Folder opened" : "Папка открыта");
          setTimeout(() => setFlash(""), 1600);
        }}>{flash || t(lang, "files.open")}</button>
      </ScreenHeader>
      <div className="glass panel-scroll">
        {files.length ? files.map((f) => (
          <div className="history-row" key={f.name}>
            <Icon name="doc" style={{ color: "var(--text-dim)" }} />
            <span className="history-title">{f.name}</span>
            <span className="history-time">{f.size_kb} KB</span>
          </div>
        )) : <div className="empty-note">{lang === "en" ? "The user files folder is empty" : "Папка пользовательских файлов пока пуста"}</div>}
      </div>
    </div>
  );
}
