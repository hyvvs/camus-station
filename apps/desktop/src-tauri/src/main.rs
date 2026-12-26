#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
mod native_check;
mod process;
mod runtime;
mod setup;
use std::{
    process::{Command, Stdio},
    sync::atomic::{AtomicU64, Ordering},
    time::{Duration, Instant},
};
use tauri::{Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};
static POPUPS: AtomicU64 = AtomicU64::new(1);
#[derive(Clone)]
struct DesktopOptions {
    origin: tauri::Url,
    diagnostic: Option<native_check::Diagnostic>,
}
impl DesktopOptions {
    fn same_origin(&self, url: &tauri::Url) -> bool {
        if self.diagnostic.is_none() {
            runtime::first_party(url)
        } else {
            url.origin() == self.origin.origin()
                && url.username().is_empty()
                && url.password().is_none()
        }
    }
    fn external(&self, url: &tauri::Url) -> Result<(), String> {
        if let Some(test) = &self.diagnostic {
            test.external_requested.store(true, Ordering::Relaxed);
            return Err("External navigation is suppressed during isolated diagnostics.".into());
        }
        open_external(url)
    }
}

fn hidden(command: &mut Command) -> &mut Command {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    command.stdout(Stdio::null()).stderr(Stdio::null())
}
fn open_external(url: &tauri::Url) -> Result<(), String> {
    if !runtime::external_url(url) {
        return Err("This link cannot be opened from Camus Station.".into());
    }
    #[cfg(target_os = "windows")]
    let mut command = {
        let root = std::env::var_os("SystemRoot").ok_or("Windows could not open this link.")?;
        let mut c = Command::new(std::path::PathBuf::from(root).join("System32/rundll32.exe"));
        c.arg("url.dll,FileProtocolHandler").arg(url.as_str());
        c
    };
    #[cfg(target_os = "macos")]
    let mut command = {
        let mut c = Command::new("/usr/bin/open");
        c.arg(url.as_str());
        c
    };
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    let mut command = {
        let mut c = Command::new("false");
        c.arg(url.as_str());
        c
    };
    hidden(&mut command).spawn().map(|_| ()).map_err(|_| {
        "Your browser could not open this link. Try opening it from the web app.".into()
    })
}
fn docker() -> Option<std::path::PathBuf> {
    #[cfg(target_os = "windows")]
    let candidates: Vec<std::path::PathBuf> = vec![std::env::var_os("ProgramFiles")
        .map(std::path::PathBuf::from)?
        .join("Docker/Docker/resources/bin/docker.exe")];
    #[cfg(target_os = "macos")]
    let candidates: Vec<std::path::PathBuf> = vec![
        "/usr/local/bin/docker".into(),
        "/opt/homebrew/bin/docker".into(),
        "/Applications/Docker.app/Contents/Resources/bin/docker".into(),
    ];
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    let candidates: Vec<std::path::PathBuf> = vec![];
    candidates.into_iter().find(|p| p.is_file())
}
fn resume_services() -> Result<(), String> {
    if runtime::ready() {
        return Ok(());
    }
    let cli = docker().ok_or(
        "Install and start Docker Desktop, then follow the setup guide for the learning services.",
    )?;
    let mut command = Command::new(&cli);
    command.args([
        "ps",
        "--all",
        "--filter",
        &format!("label=com.docker.compose.project={}", runtime::PROJECT),
        "--format",
        "{{.ID}}|{{.Label \"com.docker.compose.service\"}}|{{.State}}",
    ]);
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let output = process::run(&mut command, Duration::from_secs(15), 65536)
        .map_err(|_| "Docker is not responding. Check Docker Desktop, then try again.")?;
    if !output.status.success() {
        return Err("Start Docker Desktop and wait for its engine, then try again.".into());
    }
    let text = std::str::from_utf8(&output.stdout)
        .map_err(|_| "The learning services could not be read.")?;
    let ids = runtime::stopped_containers(text).map_err(str::to_owned)?;
    if !ids.is_empty() {
        let mut start = Command::new(&cli);
        start.arg("start").args(ids);
        hidden(&mut start);
        let result = process::run(&mut start, Duration::from_secs(30), 65536).map_err(|_| {
            "The learning services did not respond. Check Docker Desktop, then try again."
        })?;
        if !result.status.success() {
            return Err(
                "The learning services could not start. Check Docker Desktop and try again.".into(),
            );
        }
    }
    let deadline = Instant::now() + Duration::from_secs(90);
    while Instant::now() < deadline {
        if runtime::ready() {
            return Ok(());
        }
        std::thread::sleep(Duration::from_secs(1));
    }
    Err("The learning services are still starting. Wait a moment, then try again.".into())
}
#[tauri::command]
async fn connect_runtime(
    window: WebviewWindow,
    options: tauri::State<'_, DesktopOptions>,
) -> Result<(), String> {
    if !runtime::trusted_setup(&window.url().map_err(|_| "Workspace unavailable")?) {
        return Err("Unavailable outside startup.".into());
    }
    let context = options.inner().clone();
    if context.diagnostic.is_some() {
        eprintln!("CAMUS_DIAGNOSTIC startup-command");
    }
    let target = context.origin.clone();
    let setup_state = window
        .app_handle()
        .path()
        .app_local_data_dir()
        .map_err(|_| "Private app folder unavailable.")?
        .join("runtime");
    let setup_window = window.clone();
    tauri::async_runtime::spawn_blocking(move || {
        if let Some(test) = &context.diagnostic {
            if test.fail_startup_once && !test.startup_attempted.swap(true, Ordering::Relaxed) {
                return Err("The isolated diagnostic fixture is unavailable. Try again.".into());
            }
            if runtime::ready_at(&context.origin) {
                eprintln!("CAMUS_DIAGNOSTIC loopback-health-ready");
                Ok(())
            } else {
                eprintln!("CAMUS_DIAGNOSTIC loopback-health-failed");
                Err("The isolated diagnostic fixture is unavailable.".to_owned())
            }
        } else if setup_state.join("installation.json").exists()
            && (!runtime::ready()
                || setup_state.join("skills-pending").exists()
                || setup_state.join("skills-ready").exists())
        {
            let cli = docker().ok_or("Start Docker Desktop, then retry.")?;
            let manifest = setup::saved_manifest(&setup_state)?;
            setup::Setup::production(cli, setup_state, manifest)?
                .install(|message| startup_progress(&setup_window, message))
                .map(|_| ())
        } else {
            resume_services()
        }
    })
    .await
    .map_err(|_| "The workspace could not open.")??;
    if options.diagnostic.is_some() {
        eprintln!("CAMUS_DIAGNOSTIC navigate-workspace");
    }
    window.navigate(target).map_err(|_| {
        if options.diagnostic.is_some() {
            eprintln!("CAMUS_DIAGNOSTIC navigation-refused");
        }
        "Your workspace could not open. Try again.".into()
    })
}
fn startup_progress(window: &WebviewWindow, message: &str) {
    if window.url().is_ok_and(|url| runtime::trusted_setup(&url)) {
        let _ = window.eval(format!(
            "document.getElementById('status').textContent={};",
            serde_json::to_string(message).unwrap()
        ));
    }
}
#[tauri::command]
async fn setup_runtime(
    window: WebviewWindow,
    options: tauri::State<'_, DesktopOptions>,
) -> Result<(), String> {
    if !runtime::trusted_setup(&window.url().map_err(|_| "Startup unavailable.")?)
        || options.diagnostic.is_some()
    {
        return Err(
            "Service setup is available only in the trusted desktop startup screen.".into(),
        );
    }
    let state = window
        .app_handle()
        .path()
        .app_local_data_dir()
        .map_err(|_| "Private app folder unavailable.")?
        .join("runtime");
    let target = options.origin.clone();
    let progress = window.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let cli =
            docker().ok_or("Install Docker Desktop and start its Linux engine, then retry.")?;
        let manifest = if state.join("installation.json").exists() {
            setup::saved_manifest(&state)?
        } else {
            setup::select_manifest()?.ok_or("Setup cancelled. Your existing data is unchanged.")?
        };
        setup::Setup::production(cli, state, manifest)?
            .install(|message| startup_progress(&progress, message))?;
        Ok::<(), String>(())
    })
    .await
    .map_err(|_| "Service setup could not finish. Retry resumes saved setup.")??;
    window
        .navigate(target)
        .map_err(|_| "The workspace could not open. Try again.".into())
}
#[tauri::command]
fn open_setup_guide(
    window: WebviewWindow,
    options: tauri::State<'_, DesktopOptions>,
) -> Result<(), String> {
    if !runtime::trusted_setup(&window.url().map_err(|_| "Workspace unavailable")?) {
        return Err("Unavailable outside startup.".into());
    }
    options.external(
        &"https://github.com/hyvvs/camus-station/blob/v0.1.0/docs/DESKTOP-SETUP.md"
            .parse()
            .unwrap(),
    )
}
fn main() {
    if let Some(code) = setup::diagnostic_cli() {
        std::process::exit(code);
    }
    // Read-only probe for installation checks; never opens a window or an AI connection.
    if std::env::args().skip(1).any(|arg| arg == "--runtime-probe") {
        std::process::exit(if runtime::ready() { 0 } else { 1 });
    }
    let test = native_check::from_args();
    let options = DesktopOptions {
        origin: if test.is_some() {
            runtime::DIAGNOSTIC_URL.parse().unwrap()
        } else {
            runtime::RUNTIME_URL.parse().unwrap()
        },
        diagnostic: test,
    };
    let context = options.clone();
    tauri::Builder::default()
        .manage(options)
        .invoke_handler(tauri::generate_handler![
            connect_runtime,
            open_setup_guide,
            setup_runtime
        ])
        .setup(move |app| {
            // Local operator action only. No upgrade command is exposed to web content.
            if std::env::args_os()
                .nth(1)
                .is_some_and(|a| a == "--upgrade-skills")
            {
                let mut args = std::env::args_os().skip(2);
                let Some(manifest) = args.next().filter(|_| args.next().is_none()) else {
                    eprintln!("Provide one absolute path to the reviewed local Skills manifest.");
                    std::process::exit(2);
                };
                let state = app.path().app_local_data_dir()?.join("runtime");
                let result = setup::manual_upgrade(state, std::path::PathBuf::from(manifest));
                if let Err(message) = result {
                    eprintln!("{message}");
                    std::process::exit(1);
                }
                std::process::exit(0);
            }
            let handle = app.handle().clone();
            let nav = context.clone();
            let nav_handle = handle.clone();
            let popup = context.clone();
            let download = context.clone();
            let loaded = context.clone();
            let title_context = context.clone();
            let mut builder =
                WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                    .title("Camus Station")
                    .inner_size(1440.0, 900.0)
                    .min_inner_size(320.0, 480.0)
                    .disable_drag_drop_handler()
                    .visible(context.diagnostic.is_none())
                    .focused(context.diagnostic.is_none());
            if let Some(test) = &context.diagnostic {
                builder = builder.incognito(true).initialization_script(&format!(
                    "window.__camusDiagnosticInstance={};",
                    serde_json::to_string(&test.root.file_name().unwrap().to_string_lossy())
                        .unwrap()
                ));
                #[cfg(target_os = "windows")]
                {
                    builder = builder.data_directory(test.root.join("profile"));
                    if let Some(port) = test.debug_port {
                        builder = builder.additional_browser_args(&format!(
                            "--remote-debugging-port={} --remote-debugging-address=127.0.0.1",
                            port
                        ));
                    }
                }
            }
            builder
                .on_navigation(move |url| {
                    if let Some(test) = &nav.diagnostic {
                        if nav.same_origin(url)
                            && url.path() == "/__camus_desktop_diagnostic__/complete"
                        {
                            test.finish(&nav_handle, url);
                            return false;
                        }
                    }
                    if runtime::trusted_setup(url) || nav.same_origin(url) {
                        true
                    } else {
                        let _ = nav.external(url);
                        false
                    }
                })
                .on_document_title_changed(move |_, title| {
                    if title_context.diagnostic.is_some()
                        && title.starts_with("CAMUS_NATIVE_STAGE_")
                    {
                        eprintln!("CAMUS_DIAGNOSTIC {}", title);
                    }
                    if title == "CAMUS_STARTUP_RETRY_CHECK_PASSED" {
                        if let Some(test) = &title_context.diagnostic {
                            test.startup_retry_verified.store(true, Ordering::Relaxed);
                        }
                    }
                })
                .on_page_load(move |window, event| {
                    if loaded.diagnostic.is_some() {
                        eprintln!(
                            "CAMUS_DIAGNOSTIC page {:?} {}",
                            event.event(),
                            event.url().origin().ascii_serialization()
                        );
                    }
                    if loaded
                        .diagnostic
                        .as_ref()
                        .is_some_and(|test| test.fail_startup_once)
                        && runtime::trusted_setup(event.url())
                        && event.event() == tauri::webview::PageLoadEvent::Finished
                    {
                        let _ = window.eval(include_str!("startup-check.js"));
                    }

                    if loaded.diagnostic.is_some()
                        && loaded.same_origin(event.url())
                        && event.event() == tauri::webview::PageLoadEvent::Finished
                    {
                        let script = if loaded.diagnostic.as_ref().unwrap().platform_only {
                            include_str!("platform-check.js")
                        } else {
                            include_str!("diagnostic.js")
                        };
                        let _ = window.eval(script);
                    }
                })
                .on_download(move |webview, event| {
                    if let Some(test) = &download.diagnostic {
                        match event {
                            tauri::webview::DownloadEvent::Requested { destination, .. } => {
                                *destination = test.root.join("desktop-download.txt");
                            }
                            tauri::webview::DownloadEvent::Finished {
                                path,
                                success: true,
                                ..
                            } => {
                                // WKWebView reports success without a final path.
                                // Read the exact private destination set above;
                                // native byte verification remains mandatory.
                                let path =
                                    path.unwrap_or_else(|| test.root.join("desktop-download.txt"));
                                if std::fs::read(path)
                                    .is_ok_and(|bytes| bytes == b"CAMUS_NATIVE_DOWNLOAD")
                                {
                                    test.download_verified.store(true, Ordering::Relaxed);
                                    let _ = webview.eval("window.__camusNativeDownload=true");
                                }
                            }
                            _ => {}
                        }
                    }
                    true
                })
                .on_new_window(move |url, features| {
                    if runtime::external_url(&url) && !popup.same_origin(&url) {
                        let _ = popup.external(&url);
                        return tauri::webview::NewWindowResponse::Deny;
                    }
                    if url.as_str() != "about:blank"
                        && !url.as_str().starts_with("blob:")
                        && !popup.same_origin(&url)
                    {
                        return tauri::webview::NewWindowResponse::Deny;
                    }
                    let label = format!("popup-{}", POPUPS.fetch_add(1, Ordering::Relaxed));
                    let owner = handle.clone();
                    let closing = label.clone();
                    let policy = popup.clone();
                    let window =
                        WebviewWindowBuilder::new(&handle, &label, WebviewUrl::External(url))
                            .window_features(features)
                            .title("Camus Station")
                            .disable_drag_drop_handler()
                            .visible(popup.diagnostic.is_none())
                            .focused(popup.diagnostic.is_none())
                            .incognito(popup.diagnostic.is_some())
                            .on_navigation(move |next| {
                                if next.as_str() == "about:blank"
                                    || next.as_str().starts_with("blob:")
                                    || policy.same_origin(next)
                                {
                                    return true;
                                }
                                let opened = policy.external(next).is_ok();
                                if opened || policy.diagnostic.is_some() {
                                    if let Some(window) = owner.get_webview_window(&closing) {
                                        let _ = window.close();
                                    }
                                }
                                false
                            })
                            .build();
                    match window {
                        Ok(window) => tauri::webview::NewWindowResponse::Create { window },
                        Err(error) => {
                            if let Some(test) = &popup.diagnostic {
                                let _ = std::fs::write(
                                    test.root.join("popup-error.private.txt"),
                                    error.to_string(),
                                );
                            }
                            tauri::webview::NewWindowResponse::Deny
                        }
                    }
                })
                .build()?;
            if context.diagnostic.is_some() {
                eprintln!("CAMUS_DIAGNOSTIC native-window-created");
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Camus Station could not start");
}
