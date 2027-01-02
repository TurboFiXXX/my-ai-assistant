import { invoke } from "@tauri-apps/api/core";

export type ViewName =
  | "home" | "history" | "chat" | "memory" | "models" | "settings"
  | "diagnostics" | "files" | "computer" | "tools" | "homeassistant" | "systemActions" | "reminders";

export interface BridgeInfo { port: number; token: string }
export interface ActivityPoint { date: string; label: string; count: number }
export interface Dashboard {
  generated_at: string;
  ollama: { ok: boolean; model: string; model_present: boolean; models: string[] };
  database: { ok: boolean; path: string; conversations: number; messages: number };
  memory: { active: boolean; count: number };
  activity: ActivityPoint[];
  recent: { title: string; time: string }[];
  system: {
    cpu: number; ram: number; ram_used_gb: number; ram_total_gb: number;
    gpu: number | null;
    disks: Record<string, { free_gb: number; total_gb: number; percent: number }>;
  };
}
export interface Conversation {
  id: string; title: string; updated_at: string; time: string;
  created_at?: string; message_count?: number;
}
export interface HistorySnippet {
  conversation_id: string; title: string; role: string; content: string;
  created_at: string; score: number;
}
export interface HistorySearchResult {
  results: HistorySnippet[]; query: string; period: string; topic: string;
}
export interface ChatMessage { role: "user" | "assistant" | "system"; content: string }
export interface MemoryRow {
  id?: number | null;
  category: string;
  content: string;
  source: string;
  created_at?: string;
  updated_at?: string;
}
export interface CloudSettingsData {
  provider: string;
  service: string;
  base_url: string;
  model: string;
  has_key: boolean;
  key_error: string;
}
export interface SettingsData {
  model: { provider: string; local_model: string };
  cloud: CloudSettingsData;
  generation: { temperature: number; top_p: number; num_ctx: number; max_tokens: number };
  personality: Record<string, string | number>;
  theme: "light" | "dark";
  language?: string;
  voice: {
    voice: string; rate: number; volume: number;
    wake_word: string; timeout: number; sensitivity: number; speak_confirmations: boolean;
  };
  models: string[];
  ollama_ok: boolean;
}
export interface DiagnosticResult {
  name: string; status: "OK" | "WARNING" | "ERROR";
  description: string; recommendation: string;
}
export interface TaskItem { id: string; title: string; done: boolean; progress: number }
export interface UserFile { name: string; size_kb: number; modified: string }
export interface ComputerInfo {
  available: boolean; os: string; cpu_count: number; cpu_freq_mhz: number | null;
  uptime: string; ram: Dashboard["system"];
  top_processes: { name: string; pid: number; mem_mb: number }[];
}
export interface ToolsInfo {
  version: string; capabilities: string;
  backups: { name: string; size_kb: number; modified: string }[];
}
export interface BackupSettings {
  auto_enabled: boolean;
  interval_hours: number;
  keep_count: number;
}
export interface UpdateInfo {
  current: string;
  release: { tag: string; name: string; html_url: string } | null;
  error: string;
}
export interface HAStatus {
  configured: boolean; url: string; has_token: boolean; connected: boolean;
  entity_count: number | null; allowed_entities: string[]; note: string; error: string;
}
export interface SSEEvent {
  delta?: string; done?: boolean; stopped?: boolean; error?: string;
  conversation_id?: string; title?: string;
  attached?: string[]; truncated?: string[];
}

let bridgePromise: Promise<BridgeInfo> | null = null;
let activeLanguage: "ru" | "en" = "ru";

export function setBridgeLanguage(lang: "ru" | "en") {
  activeLanguage = lang;
}

export function resetBridgeConnection() {
  bridgePromise = null;
}

export function connectBridge(): Promise<BridgeInfo> {
  if (!bridgePromise) {
    bridgePromise = invoke<BridgeInfo>("start_bridge").catch((err) => {
      bridgePromise = null;
      throw err;
    });
  }
  return bridgePromise;
}

export async function enableAcrylic(): Promise<string> {
  return invoke<string>("enable_acrylic");
}

export async function pickerOwnerHwnd(): Promise<number> {
  return invoke<number>("picker_owner_hwnd");
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const b = await connectBridge();
  const res = await fetch(`http://127.0.0.1:${b.port}${path}`, {
    ...options,
    signal: options.signal ?? AbortSignal.timeout(15000),
    headers: { "X-Bridge-Token": b.token, "X-App-Language": activeLanguage, ...(options.headers || {}) },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json() as { error?: string };
      if (body.error) detail = body.error;
    } catch { /* keep status */ }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function apiText(path: string): Promise<string> {
  const b = await connectBridge();
  const res = await fetch(`http://127.0.0.1:${b.port}${path}`, {
    signal: AbortSignal.timeout(15000),
    headers: { "X-Bridge-Token": b.token, "X-App-Language": activeLanguage },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json() as { error?: string };
      if (body.error) detail = body.error;
    } catch { /* keep status */ }
    throw new Error(detail);
  }
  return await res.text();
}

export function postJson<T>(path: string, payload: unknown): Promise<T> {
  return apiFetch<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function streamChat(
  payload: {
    message: string; conversation_id: string | null; model: string; provider?: string;
    attachments?: string[]; context_snippets?: { title: string; content: string }[];
  },
  onEvent: (event: SSEEvent) => void,
): Promise<void> {
  const b = await connectBridge();
  const res = await fetch(`http://127.0.0.1:${b.port}/api/chat`, {
    method: "POST",
    headers: { "X-Bridge-Token": b.token, "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json() as { error?: string };
      if (body.error) detail = body.error;
    } catch { /* keep status */ }
    throw new Error(detail);
  }
  if (!res.body) throw new Error("Пустой поток ответа");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const line = frame.split("\n").find((l) => l.startsWith("data: "));
      if (line) onEvent(JSON.parse(line.slice(6)) as SSEEvent);
    }
  }
}

export interface FileProposal {
  approve_token: string; kind: "create" | "edit"; name: string; path: string;
  summary: string; content: string; original: string; expires_in: number;
}
export interface FilePlan {
  command: "read" | "create" | "edit" | null;
  name?: string; path?: string; content?: string; original?: string; instruction?: string;
}

export async function downloadExport(conversationId: string, format: "md" | "json"): Promise<void> {
  const b = await connectBridge();
  const res = await fetch(`http://127.0.0.1:${b.port}/api/conversations/${encodeURIComponent(conversationId)}/export?format=${format}`, {
    headers: { "X-Bridge-Token": b.token },
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = format === "json" ? `myai_chat_${conversationId.slice(0, 8)}.json` : `myai_chat_${conversationId.slice(0, 8)}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

export function toGrayBytes(value: number): string {
  return `${value >= 1024 ? (value / 1024).toFixed(1) + " ТБ" : value + " ГБ"} свободно`;
}
