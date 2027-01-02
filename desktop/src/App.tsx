import { useEffect, useState } from "react";
import { AppProvider, useApp } from "./AppContext";
import { ChatView } from "./components/ChatView";
import { ComputerView } from "./components/ComputerView";
import { DiagnosticsView } from "./components/DiagnosticsView";
import { FilesView } from "./components/FilesView";
import { HistoryView } from "./components/HistoryView";
import { HomeAssistantView } from "./components/HomeAssistantView";
import { HomeView } from "./components/HomeView";
import { MemoryView } from "./components/MemoryView";
import { ModelsView } from "./components/ModelsView";
import { OnboardingView } from "./components/OnboardingView";
import { RemindersView } from "./components/RemindersView";
import { RightColumn } from "./components/RightColumn";
import { SearchOverlay } from "./components/SearchOverlay";
import { SettingsView } from "./components/SettingsView";
import { SystemActionsView } from "./components/SystemActionsView";
import { Sidebar } from "./components/Sidebar";
import { ToolsView } from "./components/ToolsView";
import { TopBar } from "./components/TopBar";
import { VoiceOverlay } from "./components/VoiceOverlay";

function Shell() {
  const { view, showOnboarding, setShowOnboarding } = useApp();
  const [searchOpen, setSearchOpen] = useState(false);
  const [voiceOpen, setVoiceOpen] = useState(false);

  useEffect(() => {
    const onOpen = () => setVoiceOpen(true);
    window.addEventListener("voice-overlay-open", onOpen);
    return () => window.removeEventListener("voice-overlay-open", onOpen);
  }, []);

  return (
    <>
      <div className="app" id="app">
        <TopBar />
        <div className="layout">
          <Sidebar />
          <main className="center">
            {view === "home" && <HomeView onOpenSearch={() => setSearchOpen(true)} />}
            {view === "history" && <HistoryView />}
            {view === "chat" && <ChatView />}
            {view === "memory" && <MemoryView />}
            {view === "models" && <ModelsView />}
            {view === "settings" && <SettingsView />}
            {view === "diagnostics" && <DiagnosticsView />}
            {view === "files" && <FilesView />}
            {view === "computer" && <ComputerView />}
            {view === "tools" && <ToolsView />}
            {view === "homeassistant" && <HomeAssistantView />}
            {view === "systemActions" && <SystemActionsView />}
            {view === "reminders" && <RemindersView />}
          </main>
          <RightColumn />
        </div>
      </div>
      {searchOpen && <SearchOverlay onClose={() => setSearchOpen(false)} />}
      {voiceOpen && <VoiceOverlay onClose={() => setVoiceOpen(false)} />}
      {showOnboarding && <OnboardingView onClose={() => setShowOnboarding(false)} />}
    </>
  );
}

export default function App() {
  return <AppProvider><Shell /></AppProvider>;
}
