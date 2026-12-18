#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::Write;
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x08000000;

const SERVER_HOST: &str = "127.0.0.1";
const SERVER_PORT: u16 = 8765;

fn is_port_ready() -> bool {
    let addr: SocketAddr = format!("{SERVER_HOST}:{SERVER_PORT}")
        .parse()
        .expect("valid socket addr");
    TcpStream::connect_timeout(&addr, Duration::from_millis(250)).is_ok()
}

fn send_shutdown_request() {
    if let Ok(addr) = format!("{SERVER_HOST}:{SERVER_PORT}").parse::<SocketAddr>() {
        if let Ok(mut stream) = TcpStream::connect_timeout(&addr, Duration::from_millis(400)) {
            let req = format!(
                "POST /api/shutdown HTTP/1.1\r\nHost: {SERVER_HOST}:{SERVER_PORT}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
            );
            let _ = stream.write_all(req.as_bytes());
            let _ = stream.flush();
        }
    }
}

fn find_project_root() -> PathBuf {
    if let Ok(exe) = std::env::current_exe() {
        let mut cur = exe.parent().map(|p| p.to_path_buf());
        for _ in 0..5 {
            if let Some(dir) = cur {
                if dir.join("app.py").exists() {
                    return dir;
                }
                cur = dir.parent().map(|p| p.to_path_buf());
            } else {
                break;
            }
        }
    }
    if let Ok(cwd) = std::env::current_dir() {
        if cwd.join("app.py").exists() {
            return cwd;
        }
        if let Some(parent) = cwd.parent() {
            if parent.join("app.py").exists() {
                return parent.to_path_buf();
            }
        }
    }
    PathBuf::from(r"C:\Antigravity\frame\video-winning-unpacker")
}

fn spawn_python_backend(project_root: &PathBuf) -> Option<Child> {
    let candidates = [
        project_root.join(".venv").join("Scripts").join("pythonw.exe"),
        project_root.join(".venv").join("Scripts").join("python.exe"),
        project_root.join(".venv").join("bin").join("python3"),
        project_root.join(".venv").join("bin").join("python"),
    ];

    let python_bin: String = candidates
        .iter()
        .find(|p| p.exists())
        .map(|p| p.to_string_lossy().to_string())
        .unwrap_or_else(|| "python".to_string());

    let mut cmd = Command::new(python_bin);
    cmd.arg("app.py")
        .arg("--headless")
        .env("UNPACKER_HEADLESS", "1")
        .env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .current_dir(project_root)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());

    #[cfg(target_os = "windows")]
    cmd.creation_flags(CREATE_NO_WINDOW);

    cmd.spawn().ok()
}

fn main() {
    let child_holder: Arc<Mutex<Option<Child>>> = Arc::new(Mutex::new(None));
    let spawned_by_us = Arc::new(Mutex::new(false));

    let child_setup = Arc::clone(&child_holder);
    let spawned_setup = Arc::clone(&spawned_by_us);

    let app = tauri::Builder::default()
        .setup(move |app| {
            let project_root = find_project_root();

            if !is_port_ready() {
                if let Some(child) = spawn_python_backend(&project_root) {
                    if let Ok(mut guard) = child_setup.lock() {
                        *guard = Some(child);
                    }
                    if let Ok(mut flag) = spawned_setup.lock() {
                        *flag = true;
                    }
                }
            }

            let handle = app.handle().clone();
            thread::spawn(move || {
                let deadline = Instant::now() + Duration::from_secs(14);
                while Instant::now() < deadline {
                    if is_port_ready() {
                        if let Some(win) = handle.get_webview_window("main") {
                            let js = format!(
                                "window.location.replace('http://{SERVER_HOST}:{SERVER_PORT}');"
                            );
                            let _ = win.eval(&js);
                        }
                        return;
                    }
                    thread::sleep(Duration::from_millis(150));
                }

                if let Some(win) = handle.get_webview_window("main") {
                    let _ = win.eval(
                        "document.getElementById('status').textContent = 'Không khởi động được Python server trên cổng 8765. Kiểm tra .venv và server.log.';",
                    );
                }
            });

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Video Winning Unpacker Tauri app");

    let child_exit = Arc::clone(&child_holder);
    let spawned_exit = Arc::clone(&spawned_by_us);

    app.run(move |_app_handle, event| {
        if let RunEvent::Exit = event {
            let owned = spawned_exit.lock().map(|g| *g).unwrap_or(false);
            if owned {
                send_shutdown_request();
                if let Ok(mut guard) = child_exit.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                        let _ = child.wait();
                    }
                }
            }
        }
    });
}
