import { useCallback, useEffect, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type ActivityPoint, type TaskItem } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { t } from "../i18n";
import { Icon } from "./Icon";
import alexIcon from "../alex-icon.png";

type RangeKey = "day" | "week" | "month";

const DEFAULT_TASKS: TaskItem[] = [
  { id: "1", title: "Курсовой проект", done: true, progress: 80 },
  { id: "2", title: "Практика (отчёт)", done: false, progress: 60 },
  { id: "3", title: "Развитие ассистента 6.0", done: false, progress: 35 },
];

function ActivityChart({ series, dayMode }: { series: ActivityPoint[]; dayMode: boolean }) {
  if (!series.length) return null;
  const x0 = 36, x1 = 492, y0 = 140, span = 118;
  const xs = series.map((_, i) => x0 + i * ((x1 - x0) / (series.length - 1)));
  const max = Math.max(...series.map((p) => p.count), 1);
  const ys = series.map((p) => y0 - (p.count / max) * span);
  let line = `M${xs[0]} ${ys[0]}`;
  for (let i = 0; i < xs.length - 1; i++) {
    const half = (xs[i + 1] - xs[i]) / 2;
    line += ` C${xs[i] + half} ${ys[i]}, ${xs[i + 1] - half} ${ys[i + 1]}, ${xs[i + 1]} ${ys[i + 1]}`;
  }
  const peakIdx = series.reduce((best, p, i) => (p.count > series[best].count ? i : best), 0);
  const step = dayMode ? 4 : series.length > 10 ? 5 : 1;
  return (
    <div className="chart-wrap">
      <div className="chart-area">
        <div className="chart-tip" style={{ left: `${(xs[peakIdx] / 500) * 100}%`, top: `${Math.max(0, (ys[peakIdx] / 150) * 100 - 15)}%` }}>
          {series[peakIdx].count > 0 ? `${series[peakIdx].count} сообщ.` : "нет сообщений"}
        </div>
        <svg className="chart-svg" viewBox="0 0 500 150" preserveAspectRatio="none">
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#8aa8c8" stopOpacity="0.45" />
              <stop offset="100%" stopColor="#8aa8c8" stopOpacity="0.02" />
            </linearGradient>
            <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#6b8fb5" /><stop offset="100%" stopColor="#b6cde5" />
            </linearGradient>
          </defs>
          <g className="chart-grid">
            {[10, 45, 80, 115, 148].map((y) => <line key={y} x1="0" y1={y} x2="500" y2={y} />)}
          </g>
          <g className="chart-axis">
            {[[14, "100%"], [49, "75%"], [84, "50%"], [119, "25%"], [146, "0%"]].map(([y, label]) => (
              <text key={label as string} x="4" y={y as number}>{label}</text>
            ))}
          </g>
          <path d={`${line} L${x1} 148 L${x0} 148 Z`} fill="url(#fill)" />
          <path d={line} fill="none" stroke="url(#line)" strokeWidth="2.6" strokeLinecap="round" />
          <circle cx={xs[peakIdx]} cy={ys[peakIdx]} r="6" fill="var(--glass-bg-strong)" />
          <circle cx={xs[peakIdx]} cy={ys[peakIdx]} r="10" fill="none" stroke="var(--accent)" strokeWidth="2" />
        </svg>
      </div>
      <div className="chart-days">
        {series.map((p, i) => <span key={p.date}>{i % step === 0 ? p.label : ""}</span>)}
      </div>
    </div>
  );
}

export function HomeView({ onOpenSearch }: { onOpenSearch: () => void }) {
  const { dashboard, bridgeError, bridgeErrorDetail, bridgeRetrying, retryBridge, generating, sendMessage, showView, selectNav, attachFiles, lang } = useApp();
  const [tasks, setTasks] = useState<TaskItem[]>(DEFAULT_TASKS);
  const [input, setInput] = useState("");
  const [hint, setHint] = useState("");
  const [range, setRange] = useState<RangeKey>("week");
  const [series, setSeries] = useState<ActivityPoint[]>(dashboard?.activity ?? []);
  const [rangeOpen, setRangeOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const flash = useCallback((text: string) => {
    setHint(text);
    setTimeout(() => setHint(""), 1800);
  }, []);

  const refreshTasks = useCallback(async () => {
    try {
      const data = await apiFetch<{ tasks: TaskItem[] }>("/api/tasks");
      if (data.tasks.length) setTasks(data.tasks);
    } catch (err) { console.error("[tasks]", err); }
  }, []);

  const refreshActivity = useCallback(async (key: RangeKey) => {
    try {
      const data = await apiFetch<{ activity: ActivityPoint[] }>(`/api/activity?range=${key}`);
      setSeries(data.activity);
    } catch (err) { console.error("[activity]", err); }
  }, []);

  const loadHome = useCallback(() => {
    void refreshTasks();
    void refreshActivity(range);
  }, [refreshTasks, refreshActivity, range]);
  useBridgeLoad(loadHome);

  const changeRange = (key: RangeKey) => {
    setRange(key);
    setRangeOpen(false);
    void refreshActivity(key);
  };

  const saveTasks = async (next: TaskItem[], message?: string) => {
    setTasks(next);
    if (message) flash(message);
    try {
      const data = await postJson<{ tasks: TaskItem[] }>("/api/tasks", { tasks: next });
      setTasks(data.tasks);
    } catch (err) { console.error("[tasks save]", err); }
  };

  const now = new Date();
  const h = now.getHours();
  const greeting = lang === "en"
    ? (h < 12 ? t(lang, "home.greeting") : h < 18 ? t(lang, "home.greetingDay") : t(lang, "home.greetingEvening"))
    : (h < 6 ? "Доброй ночи" : h < 12 ? "Доброе утро" : h < 18 ? "Добрый день" : "Добрый вечер");
  const locale = lang === "en" ? "en-US" : "ru-RU";
  const month = now.toLocaleDateString(locale, { month: "short" }).replace(".", "");
  const weekday = now.toLocaleDateString(locale, { weekday: "short" }).replace(".", "");
  const today = `${now.getDate()} ${month} ${now.getFullYear()}, ${weekday}`;

  const handleSend = () => {
    const text = input.trim();
    if (!text || generating) return;
    setInput("");
    void sendMessage(text);
  };

  const handleAttach = async () => {
    try {
      const names = await attachFiles();
      if (names.length) flash(t(lang, "home.attached", { names: names.join(", ") }));
    } catch (err) { console.error("[attach]", err); }
  };

  useEffect(() => {
    const onText = (e: Event) => {
      const value = (e as CustomEvent<string>).detail;
      if (value) setInput(value);
    };
    window.addEventListener("voice-overlay-text", onText);
    return () => window.removeEventListener("voice-overlay-text", onText);
  }, []);

  const handleMic = () => {
    window.dispatchEvent(new Event("voice-overlay-open"));
  };

  const goTo = (label: string, view: Parameters<typeof showView>[0]) => {
    setMenuOpen(false);
    selectNav(label);
    showView(view);
  };

  const quickAccess = [
    { key: "files", icon: "doc", label: t(lang, "home.files"), go: () => goTo(t(lang, "nav.files"), "files") },
    { key: "search", icon: "globe", label: t(lang, "home.web"), go: onOpenSearch },
    { key: "pc", icon: "monitor", label: t(lang, "home.pc"), go: () => goTo(t(lang, "nav.computer"), "computer") },
    { key: "hassistant", icon: "hass", label: "Home Assistant", go: () => goTo("Home Assistant", "homeassistant") },
  ];

  return (
    <div className="view" id="homeView">
      <section className="glass hero">
        <div className="orb"><img src={alexIcon} alt="" /></div>
        <div className="hero-text">
          <div className="hero-title">{greeting}, {lang === "en" ? "Mikhail" : "Михаил"} 👋</div>
          <div className="hero-sub" style={{ whiteSpace: "pre-line" }}>{t(lang, "home.sub")}</div>
        </div>
        <div className="time-card">
          <div className="time-date"><Icon name="calendar" style={{ width: 15, height: 15 }} />{today}</div>
          <div className="time-value" id="clock">{now.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" })}</div>
        </div>
      </section>

      <div className="row-mid">
        <section className="glass card">
          <div className="card-title">
            <Icon name="chart" />{t(lang, "home.activity")}
            <div className="card-menu-holder" style={{ marginLeft: "auto" }}>
              <button className="chip" onClick={() => setRangeOpen((v) => !v)}>{t(lang, `home.range.${range}`)} ⌄</button>
              {rangeOpen && (
                <div className="dropdown" style={{ top: 34, right: 0 }}>
                  {(["day", "week", "month"] as RangeKey[]).map((key) => (
                    <button className="dropdown-item" key={key} onClick={() => changeRange(key)}>
                      {t(lang, `home.range.${key}`)}{range === key ? " ✓" : ""}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
          <ActivityChart series={series.length ? series : (dashboard?.activity ?? [])} dayMode={range === "day"} />
        </section>

        <section className="glass card">
          <div className="card-title">
            <div className="card-menu-holder">
              <button className="card-icon-btn" title={t(lang, "home.quickMenu")} onClick={() => setMenuOpen((v) => !v)}>
                <Icon name="dots" />
              </button>
              {menuOpen && (
                <div className="dropdown" style={{ top: 30, left: 0, right: "auto" }}>
                  <button className="dropdown-item" onClick={() => goTo(t(lang, "nav.files"), "files")}><Icon name="doc" />{t(lang, "home.files")}</button>
                  <button className="dropdown-item" onClick={() => { setMenuOpen(false); onOpenSearch(); }}><Icon name="globe" />{t(lang, "home.web")}</button>
                  <button className="dropdown-item" onClick={() => goTo(t(lang, "nav.computer"), "computer")}><Icon name="monitor" />{t(lang, "nav.computer")}</button>
                  <button className="dropdown-item" onClick={() => goTo("Home Assistant", "homeassistant")}><Icon name="hass" />Home Assistant</button>
                  <button className="dropdown-item" onClick={() => goTo(t(lang, "nav.settings"), "settings")}><Icon name="gear" />{t(lang, "nav.settings")}</button>
                </div>
              )}
            </div>
            {t(lang, "home.quick")}
          </div>
          <div className="tile-grid">
            {quickAccess.map((tile) => (
              <div className="tile" key={tile.key} onClick={tile.go}>
                <Icon name={tile.icon} /><span className="tile-label">{tile.label}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="row-low">
        <section className="glass card">
          <div className="card-title">
            <Icon name="layers" />{t(lang, "home.tasks")}
            <button className="action-btn" style={{ marginLeft: "auto", padding: "4px 10px", fontSize: 11.5 }}
              onClick={() => {
                const title = window.prompt(t(lang, "home.newTaskPrompt"));
                if (title?.trim()) void saveTasks([{ id: String(Date.now()), title: title.trim(), done: false, progress: 0 }, ...tasks], t(lang, "home.taskAdded"));
              }}>{t(lang, "home.addTask")}</button>
          </div>
          <div className="task-hint">{t(lang, "home.taskHint")}</div>
          <div className="task-list">
            {tasks.map((task, i) => (
              <div className={`task ${task.done ? "done" : ""}`} key={task.id}
                onClick={() => {
                  const done = !task.done;
                  void saveTasks(
                    tasks.map((t, j) => j === i ? { ...t, done, progress: done ? 100 : 50 } : t),
                    `${task.title}: ${done ? t(lang, "home.taskDone") : t(lang, "home.taskUndone")}`,
                  );
                }}>
                <span className={`check ${task.done ? "done" : ""}`}><Icon name="check" /></span>
                <span className="task-name" title={t(lang, "home.renamePrompt")}
                  onClick={(e) => {
                    e.stopPropagation();
                    const title = window.prompt(t(lang, "home.renamePrompt"), task.title);
                    if (title?.trim()) void saveTasks(tasks.map((t, j) => j === i ? { ...t, title: title.trim() } : t), t(lang, "home.renamed"));
                  }}>{task.title}</span>
                <span className="progress"><i style={{ width: `${task.progress}%` }} /></span>
                <span className="task-pct">{task.progress}%</span>
                <button className="history-del" title={t(lang, "home.deleteTask")} onClick={(e) => {
                  e.stopPropagation();
                  void saveTasks(tasks.filter((_, j) => j !== i), t(lang, "home.taskDeleted"));
                }}><Icon name="close" style={{ width: 14, height: 14 }} /></button>
              </div>
            ))}
          </div>
        </section>

        <section className="glass card">
          <div className="card-title"><Icon name="clock" />{t(lang, "home.recent")}</div>
          <div className="activity-list">
            {dashboard?.recent.length ? dashboard.recent.map((item, i) => (
              <div className="activity-row" key={i}>
                <Icon name="chat" /><span className="activity-label">{t(lang, "home.dialog", { title: item.title })}</span>
                <span className="activity-time">{item.time}</span>
              </div>
            )) : (
              <div className="activity-row"><Icon name="chat" /><span className="activity-label">{lang === "en" ? "No conversation history yet" : "История диалогов пока пуста"}</span></div>
            )}
          </div>
        </section>
      </div>

      <div className="glass input-bar" id="homeInputBar">
        <button className="icon-btn" title={t(lang, "chat.attach")} onClick={() => void handleAttach()}><Icon name="paperclip" /></button>
        <input type="text" id="homeInput" placeholder={hint || t(lang, "home.placeholder")}
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleSend(); } }} />
        <button className="icon-btn" title={t(lang, "chat.mic")} onClick={() => void handleMic()}><Icon name="mic" /></button>
        <button className="icon-btn" title="Параметры генерации"
          onClick={() => { selectNav("Настройки"); showView("settings"); }}><Icon name="sliders" /></button>
        <button className="send-btn" title="Отправить в чат" onClick={handleSend}><Icon name="send" /></button>
      </div>
      {bridgeError && <div className="bridge-down" role="alert">
        <div className="bridge-down-title">⚠ {t(lang, "bridge.downTitle")}</div>
        <div className="bridge-down-desc">
          {/bridge\.exe|Python 3\.10|модулем myai/i.test(bridgeErrorDetail)
            ? t(lang, "bridge.missing")
            : /не ответил|7,5/i.test(bridgeErrorDetail)
              ? t(lang, "bridge.timeout")
              : t(lang, "bridge.downHint")}
        </div>
        {bridgeErrorDetail && <div className="bridge-down-detail">{bridgeErrorDetail}</div>}
        <button className="action-btn" disabled={bridgeRetrying} onClick={() => void retryBridge()}>
          {bridgeRetrying ? t(lang, "bridge.connecting") : t(lang, "bridge.retry")}
        </button>
      </div>}
    </div>
  );
}
