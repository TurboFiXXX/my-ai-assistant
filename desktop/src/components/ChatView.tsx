import { useEffect, useRef, useState } from "react";
import { useApp } from "../AppContext";
import { postJson } from "../api";
import { Icon } from "./Icon";
import { Markdown } from "./Markdown";
import { ScreenHeader } from "./ScreenHeader";

const SUGGESTIONS = [
  "Привет! Расскажи коротко, что ты умеешь.",
  "Помоги составить план на сегодня",
  "Что у меня сохранено в долговременной памяти?",
];

export function ChatView() {
  const {
    messages, streamingText, notice, generating, currentModel, chatTitle,
    sendMessage, stopGeneration, startNewChat, showView, selectNav,
  } = useApp();
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, streamingText, notice]);

  const submit = () => {
    const text = input.trim();
    if (!text || generating) return;
    setInput("");
    void sendMessage(text);
  };

  return (
    <div className="view" id="chatView">
      <ScreenHeader title={chatTitle} pill={currentModel}>
        <button className="back-btn" title="Все диалоги"
          onClick={() => { selectNav("Диалоги"); showView("history"); }}><Icon name="chat" /></button>
        <button className="stop-btn" hidden={!generating} onClick={stopGeneration}>Остановить</button>
        <button className="back-btn" title="Новый чат" onClick={startNewChat}><Icon name="plus-chat" /></button>
      </ScreenHeader>

      <div className="glass chat-messages" id="chatMessages">
        {!messages.length && !generating ? (
          <div className="welcome">
            <div className="orb" style={{ width: 104, height: 104 }} />
            <h2>Я — Алекс 👋</h2>
            <p>Локальный ИИ на базе {currentModel}. Диалоги и память сохраняются автоматически.</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button className="suggestion" key={s} onClick={() => void sendMessage(s)}>
                  {s === SUGGESTIONS[0] ? "Что ты умеешь?" : s === SUGGESTIONS[1] ? "План на сегодня" : "Что ты помнишь обо мне?"}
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

      <div className="glass composer input-bar" id="chatComposer">
        <button className="icon-btn" title="Прикрепить файл" onClick={() => void postJson("/api/files/attach", {}).catch(console.error)}>
          <Icon name="paperclip" />
        </button>
        <textarea id="chatInput" rows={1} placeholder="Спросите что угодно..."
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button className="icon-btn" title="Голосовой ввод" onClick={async () => {
          try {
            const res = await postJson<{ text: string }>("/api/voice/transcribe", {});
            if (res.text) setInput((prev) => (prev ? prev + " " : "") + res.text);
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
