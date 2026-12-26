import type { ReactNode } from "react";
import { useApp } from "../AppContext";
import { Icon } from "./Icon";

export function ScreenHeader({ title, pill, children }: {
  title: string; pill?: ReactNode; children?: ReactNode;
}) {
  const { showView, selectNav } = useApp();
  return (
    <div className="glass screen-header">
      <button className="back-btn" title="На главную" onClick={() => { selectNav("Главная"); showView("home"); }}>
        <Icon name="home" />
      </button>
      <div className="screen-title">{title}</div>
      {pill !== undefined && <span className="pill">{pill}</span>}
      {children}
    </div>
  );
}
