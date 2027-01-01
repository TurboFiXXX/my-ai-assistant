import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import type { Lang } from "./i18n";
import {
  apiFetch, connectBridge, enableAcrylic, pickerOwnerHwnd, postJson, resetBridgeConnection, setBridgeLanguage, streamChat,
  type ChatMessage, type Dashboard, type HistorySnippet, type SSEEvent,
  type SettingsData, type ViewName,
} from "./api";

export type EnvMode = "warm" | "cool" | "night";

interface AppContextValue {
  view: ViewName;
  navLabel: string;
  env: EnvMode;
  setEnvMode: (mode: EnvMode) => void;
  lang: Lang;
  setLang: (lang: Lang) => Promise<void>;
  showOnboarding: boolean;
  setShowOnboarding: (v: boolean) => void;
  bridgeReady: boolean;
  bridgeError: boolean;
  bridgeErrorDetail: string;
  bridgeRetrying: boolean;
  retryBridge: () => Promise<void>;
  dashboard: Dashboard | null;
  currentModel: string;
  currentProvider: string;
  generating: boolean;
  activeConversationId: string | null;
  chatTitle: string;
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  setGenerating: (value: boolean) => void;
  setStreamingText: (value: string) => void;
  setActiveConversationId: (id: string | null) => void;
  setChatTitle: (title: string) => void;
  attachments: string[];
  setAttachments: (files: string[]) => void;
  attachFiles: () => Promise<string[]>;
  pinnedSnippets: HistorySnippet[];
  setPinnedSnippets: (snippets: HistorySnippet[]) => void;
  pullSnippetToChat: (snippet: HistorySnippet) => void;
  wakeListening: boolean;
  toggleWakeListening: () => Promise<void>;
  streamingText: string;
  notice: string;
  showView: (view: ViewName, navLabel?: string) => void;
  selectNav: (label: string) => void;
  toggleEnv: () => void;
  refreshDashboard: () => Promise<void>;
  refreshModelSelection: () => Promise<void>;
  setCurrentModel: (model: string, provider?: string) => void;
  startNewChat: () => void;
  openConversation: (id: string) => Promise<void>;
  sendMessage: (text: string) => Promise<void>;
  stopGeneration: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [view, setView] = useState<ViewName>("home");
  const [navLabel, setNavLabel] = useState("Главная");
  const [env, setEnv] = useState<EnvMode>("warm");
  const [lang, setLangState] = useState<Lang>("ru");
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [bridgeReady, setBridgeReady] = useState(false);
  const [bridgeError, setBridgeError] = useState(false);
  const [bridgeErrorDetail, setBridgeErrorDetail] = useState("");
  const [bridgeRetrying, setBridgeRetrying] = useState(false);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [currentModel, setCurrentModelState] = useState("qwen3:8b");
  const [currentProvider, setCurrentProvider] = useState("ollama");
  const [generating, setGenerating] = useState(false);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [chatTitle, setChatTitle] = useState("Новый чат");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [attachments, setAttachments] = useState<string[]>([]);
  const [pinnedSnippets, setPinnedSnippets] = useState<HistorySnippet[]>([]);
  const [wakeListening, setWakeListening] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [notice, setNotice] = useState("");

  const generatingRef = useRef(false);
  const convIdRef = useRef<string | null>(null);
  const settingsRef = useRef<{ speak_confirmations?: boolean } | null>(null);
  const langRef = useRef<Lang>("ru");

  useEffect(() => {
    document.documentElement.dataset.env = env;
  }, [env]);

  useEffect(() => {
    document.documentElement.dataset.lang = lang;
    langRef.current = lang;
    setBridgeLanguage(lang);
  }, [lang]);

  const setEnvMode = useCallback((mode: EnvMode) => {
    setEnv(mode);
    void invoke("set_night_mode", { enabled: mode === "night" }).catch(console.error);
  }, []);

  const toggleEnv = useCallback(() => {
    setEnv((e) => {
      const next: EnvMode = e === "warm" ? "night" : "warm";
      void invoke("set_night_mode", { enabled: next === "night" }).catch(console.error);
      return next;
    });
  }, []);

  const refreshDashboard = useCallback(async () => {
    try {
      const data = await apiFetch<Dashboard>("/api/dashboard");
      setDashboard(data);
    } catch (err) {
      console.error("[dashboard]", err);
    }
  }, []);

  const refreshModelSelection = useCallback(async () => {
    try {
      const data = await apiFetch<SettingsData>("/api/settings");
      settingsRef.current = data.voice;
      if (data.language === "en" || data.language === "ru") setLangState(data.language);
      const provider = data.model.provider || "ollama";
      setCurrentProvider(provider);
      setCurrentModelState(
        provider === "openai_compatible" ? data.cloud.model : data.model.local_model,
      );
    } catch (err) {
      console.error("[model-selection]", err);
    }
  }, []);

  const setLang = useCallback(async (next: Lang) => {
    setLangState(next);
    document.documentElement.dataset.lang = next;
    try { await postJson("/api/settings", { language: next }); }
    catch (err) { console.error("[language]", err); }
  }, []);

  const setCurrentModel = useCallback((model: string, provider?: string) => {
    setCurrentModelState(model);
    if (provider) setCurrentProvider(provider);
  }, []);

  useEffect(() => {
    let alive = true;
    let timer: number | null = null;
    let metricsTimer: number | null = null;
    (async () => {
      try {
        const status = await enableAcrylic();
        if (alive) document.documentElement.dataset.acrylic = status;
      } catch (err) { console.error("[acrylic]", err); }
      try {
        await connectBridge();
        if (!alive) return;
        setBridgeReady(true);
        setBridgeError(false);
        setBridgeErrorDetail("");
        try {
          const onboarding = await apiFetch<{ state: string }>("/api/onboarding");
          if (onboarding.state === "not_started") setShowOnboarding(true);
        } catch (err) { console.error("[onboarding]", err); }
        await Promise.all([refreshDashboard(), refreshModelSelection()]);
        if (!alive) return;
        const checkDue = async () => {
          if (generatingRef.current) return;
          try {
            const due = await apiFetch<{ due: { id: string; text: string }[] }>("/api/reminders/due?mark=1");
            if (!alive) return;
            for (const item of due.due) {
              const label = langRef.current === "en" ? "Reminder" : "Напоминание";
              setNotice(`⏰ ${label}: ${item.text}`);
              if (settingsRef.current?.speak_confirmations !== false) {
                void postJson("/api/voice/speak", { text: `${label}: ${item.text}` }).catch(() => {});
              }
            }
          } catch (err) { console.error("[reminders]", err); }
        };
        void checkDue();
        const refreshMetrics = async () => {
          try {
            const data = await apiFetch<{ system: Dashboard["system"] }>("/api/metrics");
            if (alive) setDashboard((prev) => prev ? { ...prev, system: data.system } : prev);
          } catch (err) { console.error("[metrics]", err); }
        };
        void refreshMetrics();
        metricsTimer = window.setInterval(() => {
          if (alive) void refreshMetrics();
        }, 1000);
        timer = window.setInterval(() => {
          if (!alive || generatingRef.current) return;
          void refreshDashboard();
          void checkDue();
        }, 8000);
      } catch (err) {
        console.error("[myai-bridge]", err);
        if (alive) {
          setBridgeError(true);
          setBridgeErrorDetail(err instanceof Error ? err.message : String(err));
        }
      }
    })();
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey && e.key.toLowerCase() === "t") toggleEnv();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      alive = false;
      if (timer !== null) window.clearInterval(timer);
      if (metricsTimer !== null) window.clearInterval(metricsTimer);
      window.removeEventListener("keydown", onKey);
    };
  }, [refreshDashboard, refreshModelSelection, toggleEnv]);

  const retryBridge = useCallback(async () => {
    if (bridgeRetrying) return;
    setBridgeRetrying(true);
    resetBridgeConnection();
    try {
      await connectBridge();
      setBridgeError(false);
      setBridgeErrorDetail("");
      setBridgeReady(true);
      await Promise.all([refreshDashboard(), refreshModelSelection()]);
      setNotice(langRef.current === "en" ? "Bridge connected" : "Мост подключён");
    } catch (err) {
      setBridgeError(true);
      setBridgeErrorDetail(err instanceof Error ? err.message : String(err));
    } finally {
      setBridgeRetrying(false);
    }
  }, [bridgeRetrying, refreshDashboard, refreshModelSelection]);

  useEffect(() => {
    if (!bridgeError || bridgeRetrying) return;
    const timer = window.setInterval(() => { void retryBridge(); }, 8000);
    return () => window.clearInterval(timer);
  }, [bridgeError, bridgeRetrying, retryBridge]);

  const selectNav = useCallback((label: string) => setNavLabel(label), []);
  const showView = useCallback((next: ViewName, label?: string) => {
    setView(next);
    if (label) setNavLabel(label);
  }, []);

  const startNewChat = useCallback(() => {
    convIdRef.current = null;
    setActiveConversationId(null);
    setChatTitle("Новый чат");
    setMessages([]);
    setStreamingText("");
    setNotice("");
    setAttachments([]);
    setPinnedSnippets([]);
    setNavLabel("Новый чат");
    setView("chat");
  }, []);

  const pullSnippetToChat = useCallback((snippet: HistorySnippet) => {
    convIdRef.current = null;
    setActiveConversationId(null);
    setChatTitle("Новый чат");
    setMessages([]);
    setStreamingText("");
    setNotice("");
    setAttachments([]);
    setPinnedSnippets((prev) => [
      ...prev.filter((item) => item.conversation_id !== snippet.conversation_id || item.content !== snippet.content),
      snippet,
    ].slice(-3));
    setNavLabel("Новый чат");
    setView("chat");
  }, []);

  const openConversation = useCallback(async (id: string) => {
    try {
      const data = await apiFetch<{ id: string; title: string; messages: ChatMessage[] }>(
        `/api/conversations/${encodeURIComponent(id)}`,
      );
      convIdRef.current = data.id;
      setActiveConversationId(data.id);
      setChatTitle(data.title);
      setMessages(data.messages);
      setStreamingText("");
      setNotice("");
      setNavLabel("Диалоги");
      setView("chat");
    } catch (err) { console.error("[openConversation]", err); }
  }, []);

  const toggleWakeListening = useCallback(async () => {
    try {
      if (wakeListening) {
        await postJson("/api/voice/wake/stop", {});
        setWakeListening(false);
        setNotice("");
      } else {
        const res = await postJson<{ active: boolean; error: string; wake_word: string }>(
          "/api/voice/wake/start", {},
        );
        if (res.error) setNotice(`⚠️ ${res.error}`);
        else {
          setWakeListening(true);
          setNotice(langRef.current === "en"
            ? `🎙 Listening for wake word "${res.wake_word}"…`
            : `🎙 Слушаю ключевое слово «${res.wake_word}»…`);
        }
      }
    } catch (err) {
      setNotice(`⚠️ ${err instanceof Error ? err.message : String(err)}`);
    }
  }, [wakeListening]);

  useEffect(() => {
    if (!wakeListening) return;
    const timer = window.setInterval(() => {
      void apiFetch<{ active: boolean; text: string; error: string }>("/api/voice/wake/poll")
        .then((res) => {
          if (!res.active) setWakeListening(false);
          if (res.error) setNotice(`⚠️ ${res.error}`);
          if (res.text) {
            setNotice(langRef.current === "en" ? `🎙 Recognized: ${res.text}` : `🎙 Распознано: ${res.text}`);
            void postJson("/api/voice/speak", {
              text: langRef.current === "en" ? "I'm listening." : "Слушаю вас.",
            }).catch(() => {});
            setView("chat");
            setNavLabel("Новый чат");
            setMessages((prev) => [...prev, { role: "user", content: res.text }]);
          }
        })
        .catch(console.error);
    }, 700);
    return () => window.clearInterval(timer);
  }, [wakeListening]);

  const stopGeneration = useCallback(() => {
    void postJson("/api/chat/stop", { conversation_id: convIdRef.current }).catch(console.error);
  }, []);

  const attachFiles = useCallback(async () => {
    const owner_hwnd = await pickerOwnerHwnd().catch(() => 0);
    const res = await postJson<{ files: string[] }>("/api/files/attach", { owner_hwnd });
    const names = res.files || [];
    if (names.length) setAttachments((prev) => [...new Set([...prev, ...names])]);
    return names;
  }, []);

  const sendMessage = useCallback(async (raw: string) => {
    const prompt = raw.trim();
    if (!prompt || generatingRef.current) return;
    const pendingAttachments = [...attachments];
    setView("chat");
    setNavLabel("Новый чат");
    setMessages((prev) => [...prev, { role: "user", content: prompt }]);
    setStreamingText("");
    setNotice("");
    generatingRef.current = true;
    setGenerating(true);

    let answer = "";
    let errText = "";
    let stopped = false;
    try {
      await streamChat(
        {
          message: prompt, conversation_id: convIdRef.current,
          model: currentModel, provider: currentProvider,
          attachments: pendingAttachments,
          context_snippets: pinnedSnippets.map((s) => ({ title: s.title, content: s.content })),
        },
        (evt: SSEEvent) => {
          if (evt.delta) { answer += evt.delta; setStreamingText(answer); }
          if (evt.done && evt.conversation_id) {
            convIdRef.current = evt.conversation_id;
            setActiveConversationId(evt.conversation_id);
            if (evt.title) setChatTitle(evt.title);
          }
          if (evt.stopped) stopped = true;
          if (evt.error) errText = evt.error;
        },
      );
      if (!answer && !errText && !stopped) errText = "Ответ не получен. Проверьте, запущена ли Ollama.";
    } catch (err) {
      errText = err instanceof Error ? err.message : String(err);
    } finally {
      generatingRef.current = false;
      setGenerating(false);
      setAttachments([]);
      setPinnedSnippets([]);
      setStreamingText("");
      setNotice(errText ? `⚠️ ${errText}` : stopped ? "[Генерация остановлена]" : "");
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: answer || (errText ? `⚠️ ${errText}` : "[Генерация остановлена]") },
      ]);
      void refreshDashboard();
    }
  }, [attachments, pinnedSnippets, currentModel, currentProvider, refreshDashboard]);

  return (
    <AppContext.Provider value={{
      view, navLabel, env, setEnvMode, lang, setLang, showOnboarding, bridgeReady, bridgeError, bridgeErrorDetail, bridgeRetrying, retryBridge, dashboard, currentModel, currentProvider, generating,
      activeConversationId, chatTitle, messages, setMessages, setGenerating,
      setStreamingText, setActiveConversationId, setChatTitle,
      attachments, setAttachments, attachFiles,
      pinnedSnippets, setPinnedSnippets, pullSnippetToChat,
      wakeListening, toggleWakeListening,
      streamingText, notice,
      showView, selectNav, toggleEnv, refreshDashboard, refreshModelSelection, setCurrentModel, setShowOnboarding,
      startNewChat, openConversation, sendMessage, stopGeneration,
    }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
