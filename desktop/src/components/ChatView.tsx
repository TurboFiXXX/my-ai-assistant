import { useEffect, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, streamChat } from "../api";
import { downloadExport, postJson, type FilePlan, type FileProposal } from "../api";
import { Icon } from "./Icon";
import { Markdown } from "./Markdown";
import { ScreenHeader } from "./ScreenHeader";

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

export function ChatView() {
  const {
    messages, streamingText, notice, generating, currentModel, currentProvider, chatTitle,
    activeConversationId, attachments, setAttachments, attachFiles,
    pinnedSnippets, setPinnedSnippets, wakeListening, toggleWakeListening,
    sendMessage, stopGeneration, startNewChat, showView, selectNav,
    setMessages, setGenerating, setStreamingText, setActiveConversationId, setChatTitle,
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
          { role: "assistant", content: `Содержимое **${plan.name}**:\n\n\`\`\`\n${plan.content}\n\`\`\`` },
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
          const errText = err instanceof Error ? err.message : String(err);
          setMessages((prev) => [...prev, { role: "assistant", content: `⚠️ ${errText}` }]);
        }
        setGenerating(false);
        setStreamingText("");
        const clean = proposed.replace(/^```[a-z]*\n?/i, "").replace(/\n?```$/, "").trim();
        if (!clean) {
          setMessages((prev) => [...prev, { role: "assistant", content: "Не удалось подготовить содержимое файла." }]);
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
    if (/^(?:напомни(?:\s+мне)?|поставь\s+напоминание)\s*[: ]/i.test(text)) {
      try {
        const result = await apiFetch<{ reminder_created?: boolean; message?: string; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.reminder_created) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: result.message || "Напоминание сохранено." }]);
          return;
        }
        if (result.error) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${result.error}` }]);
          return;
        }
      } catch (err) {
        const errText = err instanceof Error ? err.message : String(err);
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:найди|поищи|найти|поиск)\s+(?:в\s+интернете|в\s+сети|в\s+браузере)\s*[: ]/i.test(text)) {
      try {
        const result = await apiFetch<{ search_opened?: boolean; message?: string; error?: string }>(
          "/api/chat",
          { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) },
        );
        if (result.search_opened) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: result.message || "Открыл поиск в браузере." }]);
          return;
        }
        if (result.error) {
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${result.error}` }]);
          return;
        }
      } catch (err) {
        const errText = err instanceof Error ? err.message : String(err);
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:включи|выключи|переключи|зажги|погаси|открой|закрой|подними|опусти|заблокируй|разблокируй|останови)\b/i.test(text)) {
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
            { role: "assistant", content: `⚠️ ${result.ha_error || result.error}` },
          ]);
          return;
        }
      } catch (err) {
        const errText = err instanceof Error ? err.message : String(err);
        setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${errText}` }]);
        return;
      }
    }
    if (/^(?:открой\s+(?:сайт|ссылку|папку|диспетчер\s+задач|программу|приложение)|запусти\s+(?:программу|приложение))\b/i.test(text)) {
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
          setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: `⚠️ ${result.error}` }]);
          return;
        }
      } catch (err) {
        const errText = err instanceof Error ? err.message : String(err);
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
      setActionNotice(confirmed ? `✓ ${res.summary || "Действие выполнено"}` : "Действие отменено");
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
      setActionNotice(confirmed ? `✓ Выполнено ${res.service || haProposal.service}` : "Команда отменена");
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
        <button className="back-btn" title="Все диалоги"
          onClick={() => { selectNav("Диалоги"); showView("history"); }}><Icon name="chat" /></button>
        {activeConversationId && (
          <div className="card-menu-holder">
            <button className="back-btn" title="Экспорт диалога" onClick={() => setExportOpen((v) => !v)}>
              <Icon name="doc" />
            </button>
            {exportOpen && (
              <div className="dropdown" style={{ top: 40, right: 0 }}>
                <button className="dropdown-item" onClick={() => {
                  setExportOpen(false);
                  void downloadExport(activeConversationId, "md").catch(console.error);
                }}><Icon name="doc" />Экспорт в Markdown</button>
                <button className="dropdown-item" onClick={() => {
                  setExportOpen(false);
                  void downloadExport(activeConversationId, "json").catch(console.error);
                }}><Icon name="db" />Архив JSON</button>
              </div>
            )}
          </div>
        )}
        <button className="stop-btn" hidden={!generating} onClick={stopGeneration}>Остановить</button>
        <button className="back-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>

      <div className="glass chat-messages" id="chatMessages">
        {!messages.length && !generating ? (
          <div className="welcome">
            <div className="orb" style={{ width: 104, height: 104 }} />
            <h2>Я — Алекс 👋</h2>
            <p>{currentProvider === "openai_compatible" ? "Облачная модель" : "Локальный ИИ"} на базе {currentModel}. Диалоги и память сохраняются автоматически.</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s, i) => (
                <button className="suggestion" key={s} onClick={() => void handlePrompt(s)}>
                  {["Что ты умеешь?", "План на сегодня", "Что ты помнишь обо мне?"][i]}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((m, i) => (
              <div className={`msg-row ${m.role}`} key={i}>
                <div className={`avatar ${m.role === "user" ? "me" : "alex"}`}>{m.role === "user" ? "М" : "А"}</div>
                <div className="bubble"><Markdown text={m.content} /></div>
                {m.role === "assistant" && m.content && (
                  <button className="card-icon-btn" title="Озвучить ответ" onClick={() => void speak(m.content, i)}>
                    <Icon name={speakingIdx === i ? "close" : "mic"} style={{ width: 15, height: 15 }} />
                  </button>
                )}
              </div>
            ))}
            {(generating || streamingText || notice) && (
              <div className="msg-row assistant">
                <div className="avatar alex">А</div>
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
              <button className="card-icon-btn" onClick={() => setAttachments(attachments.filter((x) => x !== name))} title="Убрать">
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
                Контекст из «{s.title}»: {s.content.slice(0, 90)}
              </span>
              <button className="card-icon-btn" title="Убрать фрагмент"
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
              <Icon name="pulse" />Подтверждение команды Home Assistant
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              <b>{haProposal.service}</b> · {haProposal.entity_id}
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>
              Сущность разрешена вами в whitelist. Действие будет записано в локальный журнал аудита ha_audit.jsonl. Срок токена — {haProposal.expires_in} сек.
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => void confirmHaAction(false)}>Отменить</button>
              <button className="action-btn" onClick={() => void confirmHaAction(true)}>Подтвердить и выполнить</button>
            </div>
          </div>
        </div>
      )}

      {actionProposal && (
        <div className="overlay">
          <div className="glass overlay-card" style={{ width: 520 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>
              <Icon name="doc" />Подтверждение действия на компьютере
            </div>
            <div className="diag-rec" style={{ marginBottom: 8 }}>
              {actionProposal.summary}
            </div>
            <div className="diag-desc" style={{ marginBottom: 8 }}>
              Цель: <b>{actionProposal.target}</b>
            </div>
            <div className="form-note" style={{ marginBottom: 14 }}>
              Действие будет выполнено только после вашего нажатия «Подтвердить». Оно записывается в локальный журнал аудита. Срок действия токена — {actionProposal.expires_in} сек.
            </div>
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end" }}>
              <button className="action-btn" onClick={() => void confirmSystemAction(false)}>Отменить</button>
              <button className="action-btn" onClick={() => void confirmSystemAction(true)}>Подтвердить и выполнить</button>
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
              Файл: {fileProposal.name}{fileProposal.kind === "edit" ? " · перед записью будет создан .bak" : " · перезапись существующих файлов запрещена"}
            </div>
            <textarea value={draftContent} onChange={(e) => setDraftContent(e.target.value)}
              style={{ width: "100%", minHeight: 220, background: "rgba(10,14,22,.72)", border: "1px solid var(--chip-border)", borderRadius: 12, color: "var(--text)", font: "13px Consolas, monospace", padding: 12, outline: "none", resize: "vertical" }} />
            <div style={{ display: "flex", gap: 9, justifyContent: "flex-end", marginTop: 12 }}>
              <button className="action-btn" onClick={() => {
                setMessages((prev) => [...prev, { role: "assistant", content: "_Подготовленный файл не сохранён._" }]);
                setFileProposal(null);
              }}>Отмена</button>
              <button className="action-btn" onClick={async () => {
                try {
                  const res = await postJson<{ ok: boolean; backup?: string }>("/api/files/confirm", {
                    approve_token: fileProposal.approve_token, confirmed: true,
                  });
                  setMessages((prev) => [...prev, {
                    role: "assistant",
                    content: `✅ Файл **${fileProposal.name}** сохранён${res.backup ? `, резервная копия: \`${res.backup}\`` : ""}.`,
                  }]);
                  setFileProposal(null);
                } catch (err) {
                  flash(err instanceof Error ? err.message : "Ошибка сохранения");
                  setFileProposal(null);
                }
              }}>{fileNotice || "Подтвердить и сохранить"}</button>
            </div>
          </div>
        </div>
      )}

      <div className="glass composer input-bar" id="chatComposer">
        <button className="icon-btn" title="Открыть поиск в системном браузере"
          onClick={() => setInput((prev) => (prev ? prev : "найди в интернете: "))}>
          <Icon name="globe" />
        </button>
        <button className="icon-btn" title="Прикрепить документ" onClick={() => void attachFiles().catch(console.error)}>
          <Icon name="paperclip" />
        </button>
        <textarea id="chatInput" rows={1} placeholder="Спросите что угодно..."
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button className={`icon-btn ${wakeListening ? "active" : ""}`}
          title={wakeListening ? "Остановить режим пробуждения" : "Режим пробуждения: слушать ключевое слово"}
          onClick={() => void toggleWakeListening()}>
          <Icon name={wakeListening ? "close" : "mic"} />
        </button>
        <button className="icon-btn" title="Голосовой ввод: «Алекс, включи свет» → «да»" onClick={async () => {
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
            if (res.status === "ignored" && res.text) {
              setInput((prev) => (prev ? prev + " " : "") + res.text);
            }
          } catch (err) { console.error(err); }
        }}><Icon name="mic" /></button>
        <button className="send-btn" id="chatSend" title="Отправить" onClick={submit}
          style={{ opacity: generating ? 0.45 : 1, pointerEvents: generating ? "none" : undefined }}>
          <Icon name="send" />
        </button>
      </div>
    </div>
  );
}
