import { getCurrentWindow } from "@tauri-apps/api/window";
import { useApp } from "../AppContext";
import { Icon } from "./Icon";

export function TopBar() {
  const { toggleEnv } = useApp();
  const win = getCurrentWindow();
  return (
    <header className="topbar" data-tauri-drag-region>
      <div className="brand" data-tauri-drag-region>
        <div className="brand-logo">M</div>
        <div className="brand-name">My AI Assistant 6.0</div>
      </div>
      <div className="top-actions">
        <button className="icon-btn" title="Сменить окружение (Alt+T)" onClick={toggleEnv}><Icon name="env" /></button>
        <button className="icon-btn" title="Уведомления"><Icon name="bell" /><span className="badge" /></button>
        <button className="icon-btn" title="Свернуть" onClick={() => void win.minimize()}><Icon name="min" /></button>
        <button className="icon-btn" title="Развернуть" onClick={() => void win.toggleMaximize()}><Icon name="max" /></button>
        <button className="icon-btn" title="Закрыть" onClick={() => void win.close()}><Icon name="close" /></button>
      </div>
    </header>
  );
}
