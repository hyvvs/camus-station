// Explicit isolated diagnostics only: fixed synthetic port, hidden windows,
// fresh browser data, no Docker operations and no system-browser launch.
use std::{
    io::Write,
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
};
#[derive(Clone)]
pub struct Diagnostic {
    pub root: PathBuf,
    pub platform_only: bool,
    pub fail_startup_once: bool,
    pub startup_attempted: Arc<AtomicBool>,
    pub startup_retry_verified: Arc<AtomicBool>,
    pub debug_port: Option<u16>,
    pub download_verified: Arc<AtomicBool>,
    pub external_requested: Arc<AtomicBool>,
}
pub fn from_args() -> Option<Diagnostic> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if !args.iter().any(|a| a == "--isolated-diagnostic") {
        return None;
    }
    let root = args
        .iter()
        .position(|a| a == "--diagnostic-dir")
        .and_then(|i| args.get(i + 1))
        .map(PathBuf::from)
        .expect("Provide a new diagnostic directory");
    assert!(
        root.is_absolute()
            && root.is_dir()
            && root
                .file_name()
                .unwrap()
                .to_string_lossy()
                .starts_with("camus-desktop-smoke-")
    );
    assert!(!root.join("report.json").exists());
    assert!(!root.join("desktop-download.txt").exists());
    let debug_port = args
        .iter()
        .position(|a| a == "--debug-port")
        .and_then(|i| args.get(i + 1))
        .map(|s| s.parse::<u16>().expect("Invalid diagnostic port"));
    Some(Diagnostic {
        platform_only: args.iter().any(|a| a == "--platform-smoke"),
        fail_startup_once: args.iter().any(|a| a == "--startup-failure-once"),
        startup_attempted: Arc::new(AtomicBool::new(false)),
        startup_retry_verified: Arc::new(AtomicBool::new(false)),
        root,
        debug_port,
        download_verified: Arc::new(AtomicBool::new(false)),
        external_requested: Arc::new(AtomicBool::new(false)),
    })
}
impl Diagnostic {
    pub fn finish(&self, app: &tauri::AppHandle, url: &tauri::Url) {
        let payload = url
            .query_pairs()
            .find(|(k, _)| k == "result")
            .map(|(_, v)| v.into_owned())
            .unwrap_or_default();
        let mut report: serde_json::Value = serde_json::from_str(&payload).unwrap_or_else(
            |_| serde_json::json!({"ok":false,"reason":"Invalid diagnostic result"}),
        );
        report["startupFailureRetryVerified"] =
            (!self.fail_startup_once || self.startup_retry_verified.load(Ordering::Relaxed)).into();
        report["nativeDownloadVerified"] = self.download_verified.load(Ordering::Relaxed).into();
        report["externalBrowserRequestSuppressed"] =
            self.external_requested.load(Ordering::Relaxed).into();
        let ok = report["ok"] == true
            && report["nativeDownloadVerified"] == true
            && report["externalBrowserRequestSuppressed"] == true
            && report["startupFailureRetryVerified"] == true;
        report["ok"] = ok.into();
        if let Ok(mut file) = std::fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(self.root.join("report.json"))
        {
            let _ = file.write_all(serde_json::to_string_pretty(&report).unwrap().as_bytes());
        }
        app.exit(if ok { 0 } else { 1 });
    }
}
