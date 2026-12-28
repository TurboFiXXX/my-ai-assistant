#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::Serialize;
use std::net::{TcpListener, TcpStream};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct BridgeInfo {
    port: u16,
    token: String,
}

struct BridgeState {
    child: Mutex<Option<Child>>,
    info: Mutex<Option<BridgeInfo>>,
}

impl Drop for BridgeState {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(child) = guard.as_mut() {
                let _ = child.kill();
            }
        }
    }
}

// --- Нативное стекло Windows (DWM Acrylic) ---

#[cfg(windows)]
#[repr(C)]
struct AccentPolicy {
    accent_state: u32,
    accent_flags: u32,
    gradient_color: u32, // 0xAABBGGRR
    animation_id: u32,
}

#[cfg(windows)]
#[repr(C)]
struct WindowCompositionAttributeData {
    attribute: u32,
    data: *const std::ffi::c_void,
    size_of_data: u32,
}

#[cfg(windows)]
type SetWindowCompositionAttributeFn =
    extern "system" fn(isize, *mut WindowCompositionAttributeData) -> i32;

#[cfg(windows)]
#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleA(module_name: *const i8) -> isize;
    fn GetProcAddress(module: isize, proc_name: *const i8) -> isize;
}

#[cfg(windows)]
#[link(name = "user32")]
extern "system" {
    fn SetProcessDpiAwarenessContext(value: isize) -> i32;
}

#[cfg(windows)]
fn enable_dpi_awareness() {
    // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2: WebView2 всегда совпадает с размером окна
    unsafe { SetProcessDpiAwarenessContext(-4); }
}

#[cfg(windows)]
#[link(name = "dwmapi")]
extern "system" {
    fn DwmSetWindowAttribute(
        hwnd: isize,
        attribute: u32,
        value: *const std::ffi::c_void,
        size: u32,
    ) -> i32;
}

#[cfg(windows)]
fn apply_acrylic(hwnd: isize, night: bool) -> String {
    unsafe {
        let accent = AccentPolicy {
            accent_state: 4, // ACCENT_ENABLE_ACRYLICBLURBEHIND
            accent_flags: 0,
            // Основная тема: тёмно-серое стекло (#222732), ночной режим: почти чёрный (#0E121C)
            gradient_color: if night { 0xF01C120E } else { 0xD0322722 },
            animation_id: 0,
        };
        let mut wcad = WindowCompositionAttributeData {
            attribute: 19, // WCA_ACCENT_POLICY
            data: &accent as *const AccentPolicy as *const std::ffi::c_void,
            size_of_data: std::mem::size_of::<AccentPolicy>() as u32,
        };
        let user32 = GetModuleHandleA(b"user32.dll\0".as_ptr() as *const i8);
        let proc = if user32 != 0 {
            GetProcAddress(
                user32,
                b"SetWindowCompositionAttribute\0".as_ptr() as *const i8,
            )
        } else {
            0
        };
        let hr_accent = if proc != 0 {
            let func: SetWindowCompositionAttributeFn = std::mem::transmute(proc);
            func(hwnd, &mut wcad)
        } else {
            -1
        };

        let backdrop: u32 = 3; // DWMSBT_TRANSIENTWINDOW (Acrylic)
        let hr_backdrop = DwmSetWindowAttribute(
            hwnd,
            38,
            &backdrop as *const u32 as *const std::ffi::c_void,
            std::mem::size_of::<u32>() as u32,
        );
        let dark: u32 = 1;
        let _ = DwmSetWindowAttribute(
            hwnd,
            20,
            &dark as *const u32 as *const std::ffi::c_void,
            std::mem::size_of::<u32>() as u32,
        );

        format!(
            "hwnd={} | Acrylic={} | DWM=0x{:08X} | theme={}",
            hwnd,
            hr_accent,
            hr_backdrop as u32,
            if night { "night" } else { "glass" }
        )
    }
}

#[tauri::command]
fn enable_acrylic(window: tauri::WebviewWindow) -> Result<String, String> {
    #[cfg(windows)]
    {
        let hwnd = window.hwnd().map_err(|e| e.to_string())?.0 as isize;
        Ok(apply_acrylic(hwnd, false))
    }
    #[cfg(not(windows))]
    {
        let _ = window;
        Ok("Acrylic доступен только на Windows".into())
    }
}

#[tauri::command]
fn set_night_mode(window: tauri::WebviewWindow, enabled: bool) -> Result<String, String> {
    #[cfg(windows)]
    {
        let hwnd = window.hwnd().map_err(|e| e.to_string())?.0 as isize;
        Ok(apply_acrylic(hwnd, enabled))
    }
    #[cfg(not(windows))]
    {
        let _ = (window, enabled);
        Ok("Acrylic доступен только на Windows".into())
    }
}

#[tauri::command]
fn picker_owner_hwnd(window: tauri::WebviewWindow) -> Result<u64, String> {
    #[cfg(windows)]
    {
        let hwnd = window.hwnd().map_err(|e| e.to_string())?.0 as u64;
        Ok(hwnd)
    }
    #[cfg(not(windows))]
    {
        let _ = window;
        Ok(0)
    }
}

// --- Локальный Python-мост к существующему myai.core ---

#[cfg(windows)]
use std::os::windows::process::CommandExt;

fn find_python() -> Option<String> {
    for candidate in ["python", "py -3.11"] {
        let mut parts = candidate.split_whitespace();
        let program = parts.next().unwrap_or("");
        let ok = Command::new(program)
            .args(parts)
            .arg("-c")
            .arg("import sys; assert sys.version_info >= (3, 10)")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map(|s| s.success())
            .unwrap_or(false);
        if ok {
            return Some(program.to_string());
        }
    }
    None
}

#[tauri::command]
fn start_bridge(app: tauri::AppHandle, state: tauri::State<'_, BridgeState>) -> Result<BridgeInfo, String> {
    use tauri::Manager;
    let mut info_guard = state.info.lock().map_err(|e| e.to_string())?;
    if let Some(info) = info_guard.clone() {
        return Ok(info);
    }

    let resource_dir = app.path().resource_dir().ok();
    let bundled_bridge = resource_dir
        .as_deref()
        .map(|d| d.join("bridge").join("bridge.exe"))
        .filter(|p| p.is_file());

    let listener = TcpListener::bind("127.0.0.1:0").map_err(|e| e.to_string())?;
    let port = listener.local_addr().map_err(|e| e.to_string())?.port();
    drop(listener);

    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|e| e.to_string())?
        .as_nanos();
    let token = format!("{:x}{:x}", nanos, std::process::id());

    let mut cmd = match bundled_bridge {
        Some(exe) => {
            let mut c = Command::new(&exe);
            c.args(["--port", &port.to_string(), "--token", &token]);
            c
        }
        None => {
            let python = find_python().ok_or_else(|| "Python 3.10+ не найден и автономный мост не встроен".to_string())?;
            let dev_root = Path::new(env!("CARGO_MANIFEST_DIR"))
                .parent()
                .and_then(Path::parent);
            let repo_root = dev_root
                .filter(|p| p.join("myai").is_dir())
                .ok_or("Не найдена папка с модулем myai")?;
            let mut c = Command::new(&python);
            c.args([
                "-m", "myai.bridge.server",
                "--port", &port.to_string(),
                "--token", &token,
            ])
            .current_dir(repo_root)
            .env("PYTHONPATH", repo_root);
            c
        }
    };
    if let Some(dir) = resource_dir.as_deref() {
        let model = dir.join("vosk-model-small-ru-0.22");
        if model.is_dir() {
            cmd.env("MYAI_VOSK_MODEL", &model);
        }
    }
    cmd.stdout(Stdio::null()).stderr(Stdio::null());
    #[cfg(windows)]
    cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW

    let child = cmd
        .spawn()
        .map_err(|e| format!("Не удалось запустить Python-мост: {e}"))?;

    // Ждём, пока сервер начнёт слушать порт
    let mut ready = false;
    for _ in 0..50 {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            ready = true;
            break;
        }
        thread::sleep(Duration::from_millis(150));
    }
    if !ready {
        return Err("Python-мост не ответил за 7,5 с".to_string());
    }

    let info = BridgeInfo { port, token };
    *state.child.lock().map_err(|e| e.to_string())? = Some(child);
    *info_guard = Some(info.clone());
    println!("[myai-desktop] bridge ready on 127.0.0.1:{}", port);
    Ok(info)
}

fn main() {
    #[cfg(windows)]
    enable_dpi_awareness();
    tauri::Builder::default()
        .manage(BridgeState {
            child: Mutex::new(None),
            info: Mutex::new(None),
        })
        .invoke_handler(tauri::generate_handler![enable_acrylic, set_night_mode, picker_owner_hwnd, start_bridge])
        .setup(|app| {
            use tauri::Manager;
            #[cfg(windows)]
            if let Some(window) = app.get_webview_window("main") {
                if let Ok(hwnd) = window.hwnd() {
                    let status = apply_acrylic(hwnd.0 as isize, false);
                    println!("[myai-desktop] {}", status);
                }
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
