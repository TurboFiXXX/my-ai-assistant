import { useCallback, useState } from "react";
import { useApp } from "../AppContext";
import { apiFetch, postJson, type ActivityPoint, type TaskItem } from "../api";
import { useBridgeLoad } from "../useBridgeLoad";
import { Icon } from "./Icon";

type RangeKey = "day" | "week" | "month";
const RANGE_LABELS: Record<RangeKey, string> = { day: "За день", week: "За неделю", month: "За месяц" };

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
  const { dashboard, bridgeError, generating, sendMessage, showView, selectNav } = useApp();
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
  const greeting = h < 6 ? "Доброй ночи" : h < 12 ? "Доброе утро" : h < 18 ? "Добрый день" : "Добрый вечер";
  const month = now.toLocaleDateString("ru-RU", { month: "short" }).replace(".", "");
  const weekday = now.toLocaleDateString("ru-RU", { weekday: "short" }).replace(".", "");
  const today = `${now.getDate()} ${month} ${now.getFullYear()}, ${weekday}`;

  const handleSend = () => {
    const text = input.trim();
    if (!text || generating) return;
    setInput("");
    void sendMessage(text);
  };

  const handleAttach = async () => {
    try {
      const res = await postJson<{ files: string[] }>("/api/files/attach", {});
      if (res.files?.length) flash(`Добавлено файлов: ${res.files.length}`);
    } catch (err) { console.error("[attach]", err); }
  };

  const handleMic = async () => {
    try {
      const res = await postJson<{ text: string; error: string }>("/api/voice/transcribe", {});
      if (res.text) setInput(res.text);
      else if (res.error) flash("Модель голоса не найдена");
    } catch (err) { console.error("[mic]", err); }
  };

  const goTo = (label: string, view: Parameters<typeof showView>[0]) => {
    setMenuOpen(false);
    selectNav(label);
    showView(view);
  };

  const quickAccess = [
    { key: "files", icon: "doc", label: "Работа с файлами", go: () => goTo("Файлы", "files") },
    { key: "search", icon: "globe", label: "Поиск в интернете", go: onOpenSearch },
    { key: "pc", icon: "monitor", label: "Управление ПК", go: () => goTo("Компьютер", "computer") },
    { key: "hassistant", icon: "hass", label: "Home Assistant", go: () => goTo("Home Assistant", "homeassistant") },
  ];

  return (
    <div className="view" id="homeView">
      <section className="glass hero">
        <div className="orb" />
        <div className="hero-text">
          <div className="hero-title">{greeting}, Михаил 👋</div>
          <div className="hero-sub">Я — Алекс, ваш интеллектуальный помощник.<br />Чем могу помочь сегодня?</div>
        </div>
        <div className="time-card">
          <div className="time-date"><Icon name="calendar" style={{ width: 15, height: 15 }} />{today}</div>
          <div className="time-value" id="clock">{now.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</div>
        </div>
      </section>

      <div className="row-mid">
        <section className="glass card">
          <div className="card-title">
            <Icon name="chart" />Активность
            <div className="card-menu-holder" style={{ marginLeft: "auto" }}>
              <button className="chip" onClick={() => setRangeOpen((v) => !v)}>{RANGE_LABELS[range]} ⌄</button>
              {rangeOpen && (
                <div className="dropdown" style={{ top: 34, right: 0 }}>
                  {(["day", "week", "month"] as RangeKey[]).map((key) => (
                    <button className="dropdown-item" key={key} onClick={() => changeRange(key)}>
                      {RANGE_LABELS[key]}{range === key ? " ✓" : ""}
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
              <button className="card-icon-btn" title="Меню быстрого доступа" onClick={() => setMenuOpen((v) => !v)}>
                <Icon name="dots" />
              </button>
              {menuOpen && (
                <div className="dropdown" style={{ top: 30, left: 0, right: "auto" }}>
                  <button className="dropdown-item" onClick={() => goTo("Файлы", "files")}><Icon name="doc" />Работа с файлами</button>
                  <button className="dropdown-item" onClick={() => { setMenuOpen(false); onOpenSearch(); }}><Icon name="globe" />Поиск в интернете</button>
                  <button className="dropdown-item" onClick={() => goTo("Компьютер", "computer")}><Icon name="monitor" />Компьютер</button>
                  <button className="dropdown-item" onClick={() => goTo("Home Assistant", "homeassistant")}><Icon name="hass" />Home Assistant</button>
                  <button className="dropdown-item" onClick={() => goTo("Настройки", "settings")}><Icon name="gear" />Настройки</button>
                </div>
              )}
            </div>
            Быстрый доступ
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
            <Icon name="layers" />Проекты и задачи
            <button className="action-btn" style={{ marginLeft: "auto", padding: "4px 10px", fontSize: 11.5 }}
              onClick={() => {
                const title = window.prompt("Новая задача:");
                if (title?.trim()) void saveTasks([{ id: String(Date.now()), title: title.trim(), done: false, progress: 0 }, ...tasks], "Задача добавлена");
              }}>+ Задача</button>
          </div>
          <div className="task-hint">Нажми на строку: галочка = выполнено, прогресс 100% · по названию — переименовать</div>
          <div className="task-list">
            {tasks.map((task, i) => (
              <div className={`task ${task.done ? "done" : ""}`} key={task.id}
                onClick={() => {
                  const done = !task.done;
                  void saveTasks(
                    tasks.map((t, j) => j === i ? { ...t, done, progress: done ? 100 : 50 } : t),
                    `${task.title}: ${done ? "выполнено ✓" : "отметка снята"}`,
                  );
                }}>
                <span className={`check ${task.done ? "done" : ""}`}><Icon name="check" /></span>
                <span className="task-name" title="Нажми, чтобы переименовать"
                  onClick={(e) => {
                    e.stopPropagation();
                    const title = window.prompt("Название задачи:", task.title);
                    if (title?.trim()) void saveTasks(tasks.map((t, j) => j === i ? { ...t, title: title.trim() } : t), "Название обновлено");
                  }}>{task.title}</span>
                <span className="progress"><i style={{ width: `${task.progress}%` }} /></span>
                <span className="task-pct">{task.progress}%</span>
                <button className="history-del" title="Удалить задачу" onClick={(e) => {
                  e.stopPropagation();
                  void saveTasks(tasks.filter((_, j) => j !== i), "Задача удалена");
                }}><Icon name="close" style={{ width: 14, height: 14 }} /></button>
              </div>
            ))}
          </div>
        </section>

        <section className="glass card">
          <div className="card-title"><Icon name="clock" />Последняя активность</div>
          <div className="activity-list">
            {dashboard?.recent.length ? dashboard.recent.map((item, i) => (
              <div className="activity-row" key={i}>
                <Icon name="chat" /><span className="activity-label">Диалог: {item.title}</span>
                <span className="activity-time">{item.time}</span>
              </div>
            )) : (
              <div className="activity-row"><Icon name="chat" /><span className="activity-label">История диалогов пока пуста</span></div>
            )}
          </div>
        </section>
      </div>

      <div className="glass input-bar" id="homeInputBar">
        <button className="icon-btn" title="Прикрепить файл" onClick={() => void handleAttach()}><Icon name="paperclip" /></button>
        <input type="text" id="homeInput" placeholder={hint || "Спросите что угодно..."}
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleSend(); } }} />
        <button className="icon-btn" title="Голосовой ввод" onClick={() => void handleMic()}><Icon name="mic" /></button>
        <button className="icon-btn" title="Параметры генерации"
          onClick={() => { selectNav("Настройки"); showView("settings"); }}><Icon name="sliders" /></button>
        <button className="send-btn" title="Отправить в чат" onClick={handleSend}><Icon name="send" /></button>
      </div>
      {bridgeError && <div className="diag-rec" style={{ textAlign: "center" }}>Локальный мост не запущен</div>}
    </div>
  );
}
