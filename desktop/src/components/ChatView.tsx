import { useEffect, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, streamChat } from "../api";
import { downloadExport, postJson, type FilePlan, type FileProposal } from "../api";
import { t, translateBackendMessage } from "../i18n";
import { Icon } from "./Icon";
import { Markdown } from "./Markdown";
import { ScreenHeader } from "./ScreenHeader";
import alexIcon from "../alex-icon.png";

interface SystemActionProposal {
  approve_token: string; kind: string; summary: string; target: string; expires_in: number;
}
interface HAProposal {
  approve_token: string; entity_id: string; action: string; service: string; summary: string; expires_in: number;
}

const SUGGESTIONS = [
  "Привет! Расскажи коротко, что ты умеешь.",
  "Помоги составить план на сегодня",
  "Что у меня сохранено в долговременной памяти?",
];
const SUGGESTIONS_EN = [
  "Hi! Tell me briefly what you can do.",
  "Help me plan today",
  "What is saved in your long-term memory?",
];

export function ChatView() {
  const {
    messages, streamingText, notice, generating, currentModel, currentProvider, chatTitle,
    activeConversationId, attachments, setAttachments, attachFiles,
    pinnedSnippets, setPinnedSnippets, wakeListening, toggleWakeListening,
    sendMessage, stopGeneration, startNewChat, showView, selectNav,
    setMessages, setGenerating, setStreamingText, setActiveConversationId, setChatTitle, lang,
  } = useApp();
  const [input, setInput] = useState("");
  const [exportOpen, setExportOpen] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const [fileProposal, setFileProposal] = useState<FileProposal | null>(null);
  const [draftContent, setDraftContent] = useState("");
  const [fileNotice, setFileNotice] = useState("");
  const [actionProposal, setActionProposal] = useState<SystemActionProposal | null>(null);
  const [actionNotice, setActionNotice] = useState("");
  const [haProposal, setHaProposal] = useState<HAProposal | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const promptBusyRef = useRef(false);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, streamingText, notice, attachments]);

  const submit = () => {
    const text = input.trim();
    if (!text || generating || promptBusyRef.current) return;
    setInput("");
    void handlePrompt(text);
  };

  const handlePrompt = async (text: string) => {
    if (promptBusyRef.current) return;
    promptBusyRef.current = true;
    try {
    try {
      const plan = await postJson<FilePlan>("/api/files/plan", { message: text });
      if (plan.command === "read") {
        setMessages((prev) => [
          ...prev,
          { role: "user", content: text },
          { role: "assistant", content: lang === "en" ? `Contents of **${plan.name}**:\n\n\`\`\`\n${plan.content}\n\`\`\`` : `Содержимое **${plan.name}**:\n\n\`\`\`\n${plan.content}\n\`\`\`` },
        ]);
        return;
      }
      if (plan.command === "create" || plan.command === "edit") {
        setMessages((prev) => [...prev, { role: "user", content: text }]);
        setGenerating(true);
        let proposed = "";
        try {
          await streamChat(
            { message: text, conversation_id: activeConversationId, model: currentModel, provider: currentProvider },
            (evt) => {
              if (evt.delta) { proposed += evt.delta; setStreamingText(proposed); }
              if (evt.done && evt.conversation_id) {
                setActiveConversationId(evt.conversation_id);
                if (evt.title) setChatTitle(evt.title);
              }
            },
          );
        } catch (err) {
          const errText = translateBackendMessage(lang, err instanceof Error ? err.message : String(err));
          setMessages((prev) => [...prev, { role: "assistant", content: `⚠️ ${errText}` }]);
        }
        setGenerating(false);
        setStreamingText("");
        const clean = proposed.replace(/^```[a-z]*\n?/i, "").replace(/\n?```$/, "").trim();
        if (!clean) {
          setMessages((prev) => [...prev, { role: "assistant", content: t(lang, "chat.fileNoContent") }]);
          return;
        }
        try {
          const proposal = await postJson<FileProposal>("/api/files/prepare", {
            kind: plan.command, name: plan.path, content: clean,
          });
          setDraftContent(clean);
          setFileProposal(proposal);
        } catch (err) {
          setMessages((prev) => [...prev, { role: "assistant", content: `⚠️ ${err instanceof Error ? err.message : String(err)}` }]);
        }
        return;
      }
    } catch (err) { console.error("[files/plan]", err); }
    if (/^(?:напомни(?:\s+мне)?|поставь\s+напоминание|remind(?:\s+me)?|set\s+(?:a\s+)?reminder)\s*[: ]/i.test(text)) {
      try {
        const result = await apiFetch<{ reminder_created?: boolean; message?: string; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.reminder_created) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: translateBackendMessage(lang, result.message || "Напоминание сохранено.") }]);
          return;
        }
        if (result.error) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${translateBackendMessage(lang, result.error)}` }]);
          return;
        }
      } catch (err) {
        const errText = translateBackendMessage(lang, err instanceof Error ? err.message : String(err));
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:(?:найди|поищи|найти|поиск)\s+(?:в\s+интернете|в\s+сети|в\s+браузере)|search\s+(?:the\s+)?(?:web|internet)|google|look\s+up)\s*[: ]/i.test(text)) {
      try {
        const result = await apiFetch<{ search_opened?: boolean; message?: string; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.search_opened) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: translateBackendMessage(lang, result.message || "Открыл поиск в браузере.") }]);
          return;
        }
        if (result.error) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${translateBackendMessage(lang, result.error)}` }]);
          return;
        }
      } catch (err) {
        const errText = translateBackendMessage(lang, err instanceof Error ? err.message : String(err));
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:включи|выключи|переключи|зажги|погаси|открой|закрой|подними|опусти|заблокируй|разблокируй|останови|turn\s+on|turn\s+off|switch\s+on|switch\s+off|toggle|open|close|lock|unlock|stop)\b/i.test(text)) {
      try {
        const result = await apiFetch<{ ha_proposal?: HAProposal; ha_error?: string; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.ha_proposal) {
          setHaProposal(result.ha_proposal);
          return;
        }
        if (result.ha_error || result.error) {
          setMessages((prev) => [
            ...prev, { role: "user", content: text },
            { role: "assistant", content: `⚠️ ${translateBackendMessage(lang, result.ha_error || result.error)}` },
          ]);
          return;
        }
      } catch (err) {
        const errText = translateBackendMessage(lang, err instanceof Error ? err.message : String(err));
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:открой\s+(?:сайт|ссылку|папку|диспетчер\s+задач|программу|приложение)|запусти\s+(?:программу|приложение)|open\s+(?:site|link|url|folder|task\s+manager|program|app)|launch\s+(?:program|app))\b/i.test(text)) {
      try {
        const result = await apiFetch<{ action_proposal?: SystemActionProposal; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.action_proposal) {
          setActionProposal(result.action_proposal);
          return;
        }
        if (result.error) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${translateBackendMessage(lang, result.error)}` }]);
          return;
        }
      } catch (err) {
        const errText = translateBackendMessage(lang, err instanceof Error ? err.message : String(err));
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    await sendMessage(text);
    } finally {
      promptBusyRef.current = false;
    }
  };

  const confirmSystemAction = async (confirmed: boolean) => {
    if (!actionProposal) return;
    try {
      const res = await postJson<{ ok: boolean; summary?: string }>("/api/system/actions/confirm", {
        approve_token: actionProposal.approve_token, confirmed,
      });
      setActionNotice(confirmed ? `✓ ${res.summary || t(lang, "sys.executed")}` : (lang === "en" ? "Action cancelled" : "Действие отменено"));
    } catch (err) {
      setActionNotice(`⚠️ ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setActionProposal(null);
      setTimeout(() => setActionNotice(""), 3000);
    }
  };

  const confirmHaAction = async (confirmed: boolean) => {
    if (!haProposal) return;
    try {
      const res = await postJson<{ ok: boolean; service?: string }>("/api/homeassistant/execute", {
        approve_token: haProposal.approve_token, confirmed,
      });
      setActionNotice(confirmed ? `✓ Done: ${res.service || haProposal.service}` : (lang === "en" ? "Command cancelled" : "Команда отменена"));
    } catch (err) {
      setActionNotice(`⚠️ ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setHaProposal(null);
      setTimeout(() => setActionNotice(""), 3000);
    }
  };

  const flash = (text: string) => {
    setFileNotice(text);
    setTimeout(() => setFileNotice(""), 2600);
  };

  const speak = async (text: string, idx: number) => {
    if (speakingIdx === idx) {
      await postJson("/api/voice/stop", {}).catch(console.error);
      setSpeakingIdx(null);
      return;
    }
    try {
      await postJson("/api/voice/speak", { text });
      setSpeakingIdx(idx);
      setTimeout(() => setSpeakingIdx((cur) => (cur === idx ? null : cur)), 15000);
    } catch (err) { console.error("[speak]", err); }
  };

  return (
    <div className="view" id="chatView">
      <ScreenHeader title={chatTitle} pill={currentProvider === "openai_compatible" ? `${currentModel} · API` : currentModel}>
        <button className="back-btn" title={t(lang, "chat.allDialogs")}
          onClick={() => { selectNav(t(lang, "nav.history")); showView("history"); }}><Icon name="chat" /></button>
        {activeConversationId && (
          <div className="card-menu-holder">
            <button className="back-btn" title={t(lang, "chat.export")} onClick={() => setExportOpen((v) => !v)}>
              <Icon name="doc" />
            </button>
            {exportOpen && (
              <div className="dropdown" style={{ top: 40, right: 0 }}>
                <button className="dropdown-item" onClick={() => {
                  setExportOpen(false);
                  void downloadExport(activeConversationId, "md").catch(console.error);
                }}><Icon name="doc" />{t(lang, "chat.exportMd")}</button>
                <button className="dropdown-item" onClick={() => {
                  setExportOpen(false);
                  void downloadExport(activeConversationId, "json").catch(console.error);
                }}><Icon name="db" />{t(lang, "chat.exportJson")}</button>
              </div>
            )}
          </div>
        )}
        <button className="stop-btn" hidden={!generating} onClick={stopGeneration}>{t(lang, "chat.stop")}</button>
        <button className="back-btn" title={t(lang, "chat.newChat")} onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>

      <div className="glass chat-messages" id="chatMessages">
        {!messages.length && !generating ? (
          <div className="welcome">
            <div className="orb" style={{ width: 104, height: 104 }}><img src={alexIcon} alt="" /></div>
            <h2>{t(lang, "chat.welcome")}</h2>
            <p>{t(lang, currentProvider === "openai_compatible" ? "chat.welcomeCloud" : "chat.welcomeLocal", { model: currentModel })}</p>
            <div className="suggestions">
              {(lang === "en" ? SUGGESTIONS_EN : SUGGESTIONS).map((s, i) => (
                <button className="suggestion" key={s} onClick={() => void handlePrompt(s)}>
                  {t(lang, `chat.suggestions.${i}`)}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((m, i) => (
              <div className={`msg-row ${m.role}`} key={i}>
                <div className={`avatar ${m.role === "user" ? "me" : "alex"}`}>{m.role === "user" ? (lang === "en" ? "Y" : "М") : (lang === "en" ? "A" : "А")}</div>
                <div className="bubble"><Markdown text={m.content} /></div>
                {m.role === "assistant" && m.content && (
                  <button className="card-icon-btn" title={t(lang, "chat.speak")} onClick={() => void speak(m.content, i)}>
                    <Icon name={speakingIdx === i ? "close" : "mic"} style={{ width: 15, height: 15 }} />
                  </button>
                )}
              </div>
            ))}
            {(generating || streamingText || notice) && (
              <div className="msg-row assistant">
                <div className="avatar alex">{lang === "en" ? "A" : "А"}</div>
                <div className="bubble">
                  <Markdown text={streamingText || notice} />
                  {generating && <span className="cursor" />}
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </>
        )}
      </div>

      {attachments.length > 0 && (
        <div className="glass" style={{ padding: "8px 12px", borderRadius: 14, display: "flex", gap: 8, flexWrap: "wrap" }}>
          {attachments.map((name) => (
            <span className="pill" key={name} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <Icon name="doc" style={{ width: 14, height: 14 }} />{name}
              <button className="card-icon-btn" onClick={() => setAttachments(attachments.filter((x) => x !== name))} title={t(lang, "chat.remove")}>
                <Icon name="close" style={{ width: 12, height: 12 }} />
              </button>
            </span>
          ))}
        </div>
      )}

      {pinnedSnippets.length > 0 && (
        <div className="glass" style={{ padding: "8px 12px", borderRadius: 14, display: "flex", gap: 8, flexWrap: "wrap" }}>
          {pinnedSnippets.map((s) => (
            <span className="pill" key={`${s.conversation_id}-${s.content.slice(0, 40)}`}
              style={{ display: "inline-flex", alignItems: "center", gap: 6, maxWidth: "100%" }}>
              <Icon name="chat" style={{ width: 14, height: 14 }} />
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 360 }}>
                {t(lang, "chat.contextFrom", { title: s.title, text: s.content.slice(0, 90) })}
              </span>
              <button className="card-icon-btn" title={t(lang, "chat.removeFragment")}
                onClick={() => setPinnedSnippets(pinnedSnippets.filter((x) => x !== s))}>
                <Icon name="close" style={{ width: 12, height: 12 }} />
              </button>
            </span>
          ))}
        </div>
      )}

      {haProposal && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 520 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="pulse" />{t(lang, "chat.haConfirmTitle")}
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              <b>{haProposal.service}</b> · {haProposal.entity_id}
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>
              {t(lang, "chat.haNote", { sec: haProposal.expires_in })}
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => void confirmHaAction(false)}>{t(lang, "common.cancel")}</button>
              <button className="action-btn" onClick={() => void confirmHaAction(true)}>{t(lang, "chat.systemConfirmRun")}</button>
            </div>
          </div>
        </div>
      )}

      {actionProposal && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 520 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="doc" />{t(lang, "chat.systemConfirmTitle")}
            </div>
            <div className="diag-rec" style={{ marginBottom: 8 }}>
              {actionProposal.summary}
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              {t(lang, "chat.systemTarget", { target: actionProposal.target })}
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>
              {t(lang, "chat.systemNote", { sec: actionProposal.expires_in })}
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => void confirmSystemAction(false)}>{t(lang, "common.cancel")}</button>
              <button className="action-btn" onClick={() => void confirmSystemAction(true)}>{t(lang, "chat.systemConfirmRun")}</button>
            </div>
          </div>
        </div>
      )}

      {actionNotice && <div className="glass" style={{ padding: "8px 12px", borderRadius: 12, fontSize: 13 }}>{actionNotice}</div>}

      {fileProposal && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 620 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="doc" />{fileProposal.summary}
            </div>
            <div className="diag-rec" style={{ marginBottom: 8 }}>
              {lang === "en" ? "File" : "Файл"}: {fileProposal.name}{fileProposal.kind === "edit" ? ` · ${t(lang, "chat.fileEditNote")}` : ` · ${t(lang, "chat.fileCreateNote")}`}
            </div>
            <textarea value={draftContent} onChange={(e) => setDraftContent(e.target.value)}
              style={{ width: "100%", minHeight: 220, background: "rgba(10,14,22,.72)", border: "1px solid var(--chip-border)", borderRadius: 12, color: "var(--text)", font: "13px Consolas, monospace", padding: 12, outline: "none", resize: "vertical" }} />
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end", marginTop: 12 }}>
              <button className="action-btn" onClick={() => {
                setMessages((prev) => [...prev, { role: "assistant", content: lang === "en" ? "_Prepared file was not saved._" : "_Подготовленный файл не сохранён._" }]);
                setFileProposal(null);
              }}>{t(lang, "common.cancel")}</button>
              <button className="action-btn" onClick={async () => {
                try {
                  const res = await postJson<{ ok: boolean; backup?: string }>("/api/files/confirm", {
                    approve_token: fileProposal.approve_token, confirmed: true,
                  });
                  setMessages((prev) => [...prev, {
                    role: "assistant",
                    content: lang === "en"
                      ? `✅ File **${fileProposal.name}** saved${res.backup ? `, backup: \`${res.backup}\`` : ""}.`
                      : `✅ Файл **${fileProposal.name}** сохранён${res.backup ? `, резервная копия: \`${res.backup}\`` : ""}.`,
                  }]);
                  setFileProposal(null);
                } catch (err) {
                  flash(err instanceof Error ? err.message : t(lang, "common.error"));
                  setFileProposal(null);
                }
              }}>{fileNotice || t(lang, "chat.fileConfirmSave")}</button>
            </div>
          </div>
        </div>
      )}

      <div className="glass composer input-bar" id="chatComposer">
        <button className="icon-btn" title={t(lang, "chat.browse")}
          onClick={() => setInput((prev) => (prev ? prev : "найди в интернете: "))}>
          <Icon name="globe" />
        </button>
        <button className="icon-btn" title={t(lang, "chat.attach")} onClick={() => void attachFiles().catch(console.error)}>
          <Icon name="paperclip" />
        </button>
        <textarea id="chatInput" rows={1} placeholder={t(lang, "chat.placeholder")}
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button className={`icon-btn ${wakeListening ? "active" : ""}`}
          title={wakeListening ? t(lang, "chat.wakeOn") : t(lang, "chat.wakeOff")}
          onClick={() => void toggleWakeListening()}>
          <Icon name={wakeListening ? "close" : "mic"} />
        </button>
        <button className="icon-btn" title={t(lang, "chat.mic")} onClick={async () => {
          try {
            const res = await postJson<{
              heard?: string; status?: string; text?: string; spoken?: string; error?: string;
            }>("/api/voice/command", {});
            if (res.spoken) {
              await postJson("/api/voice/speak", { text: res.spoken }).catch(console.error);
              setActionNotice(res.spoken);
              setTimeout(() => setActionNotice(""), 4000);
            }
            if (res.error) setActionNotice(`⚠️ ${res.error}`);
            if ((res.status === "ignored" || res.status === "needs_button") && res.text) {
              setInput((prev) => (prev ? prev + " " : "") + res.text);
            }
          } catch (err) { console.error(err); }
        }}><Icon name="mic" /></button>
        <button className="send-btn" id="chatSend" title={t(lang, "chat.send")} onClick={submit}
          style={{ opacity: generating ? 0.45 : 1, pointerEvents: generating ? "none" : undefined }}>
          <Icon name="send" />
        </button>
      </div>
    </div>
  );
}
