//! Trusted bundled-startup provisioning of the exact offline personal runtime.
//! No checkout, host Python, image pull, account import or existing-data reset.
use crate::process;
use getrandom::fill;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    net::{SocketAddr, TcpListener},
    path::{Path, PathBuf},
    process::Command,
    time::{Duration, Instant},
};

#[path = "upgrade.rs"]
mod upgrade;
pub use upgrade::manual_upgrade;
const PROFILE: &str = include_str!("../../runtime/profile.json");
const PROVIDER_PROFILE: &str = include_str!("../../runtime/profile-providers.json");

fn reviewed_profiles() -> [Value; 2] {
    [PROFILE, PROVIDER_PROFILE].map(|json| serde_json::from_str(json).unwrap())
}

// Existing installs are pinned by the original receipt even when the offline
// archive was moved. A fresh install must match an entire embedded manifest.
fn reviewed_profile(state: &Path, manifest: &Path) -> Result<Value, String> {
    let receipt = state.join("installation.json");
    if receipt.exists() {
        let saved = read_json(&receipt)?;
        return reviewed_profiles()
            .into_iter()
            .find(|profile| {
                saved["images"] == profile["images"]
                    && saved["profileSha256"] == sha(&serde_json::to_vec(profile).unwrap())
            })
            .ok_or_else(|| {
                error("Saved setup belongs to another runtime and was not overwritten.")
            });
    }
    let selected = read_json(manifest)?;
    reviewed_profiles()
        .into_iter()
        .find(|profile| *profile == selected)
        .ok_or_else(|| error("Choose a reviewed Camus runtime bundle manifest."))
}

const LABEL: &str = "app.camus.station.installation";
const FILES: [&str; 3] = ["compose.json", "runtime.env", "native-auth.json"];
const SERVICES: [&str; 10] = [
    "caddy",
    "classroom",
    "gateway",
    "manim-worker",
    "postgres",
    "redis",
    "sandbox-runner-core",
    "shell",
    "tutor-core-api",
    "tutor-core-web",
];
const GIB: u64 = 1024 * 1024 * 1024;

fn error(message: &str) -> String {
    message.into()
}
fn sha(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}
fn file_sha(path: &Path) -> Result<String, String> {
    let mut file = File::open(path).map_err(|_| error("A setup file could not be opened."))?;
    let mut hash = Sha256::new();
    let mut buffer = vec![0; 4 * 1024 * 1024];
    loop {
        let count = file
            .read(&mut buffer)
            .map_err(|_| error("A setup file could not be read."))?;
        if count == 0 {
            break;
        }
        hash.update(&buffer[..count]);
    }
    Ok(hash.finalize().iter().map(|b| format!("{b:02x}")).collect())
}
fn read_json(path: &Path) -> Result<Value, String> {
    let meta = fs::symlink_metadata(path).map_err(|_| error("Setup metadata is missing."))?;
    if !meta.is_file() || meta.len() > 1024 * 1024 {
        return Err(error("Invalid setup metadata."));
    }
    serde_json::from_slice(&fs::read(path).map_err(|_| error("Setup metadata could not be read."))?)
        .map_err(|_| error("Setup metadata is invalid."))
}
fn fresh_write(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path).map_err(|_| {
        error("Private setup files could not be created without replacing existing files.")
    })?;
    file.write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(|_| error("Private setup files could not be saved."))
}
fn save_record(path: &Path, record: &Value) -> Result<(), String> {
    let next = path.with_extension("next");
    // Only the protected receipt's own interrupted atomic write is removable.
    if next.exists() {
        fs::remove_file(&next).map_err(|_| error("Setup state is busy."))?;
    }
    fresh_write(&next, &serde_json::to_vec_pretty(record).unwrap())?;
    #[cfg(target_os = "windows")]
    {
        // MoveFileEx preserves an atomic replace without a delete-first gap.
        use std::os::windows::ffi::OsStrExt;
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn MoveFileExW(from: *const u16, to: *const u16, flags: u32) -> i32;
        }
        let from: Vec<u16> = next.as_os_str().encode_wide().chain(Some(0)).collect();
        let to: Vec<u16> = path.as_os_str().encode_wide().chain(Some(0)).collect();
        if unsafe { MoveFileExW(from.as_ptr(), to.as_ptr(), 1 | 8) } == 0 {
            return Err(error("Setup state could not be saved."));
        }
    }
    #[cfg(not(target_os = "windows"))]
    fs::rename(&next, path).map_err(|_| error("Setup state could not be saved."))?;
    Ok(())
}
fn secret_id() -> Result<String, String> {
    let mut bytes = [0u8; 24];
    fill(&mut bytes).map_err(|_| error("Secure local randomness is unavailable."))?;
    Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
}
fn system_command(command: &mut Command, seconds: u64) -> Result<Vec<u8>, String> {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let result =
        process::run(command, Duration::from_secs(seconds), 1024 * 1024).map_err(|_| {
            error("A setup prerequisite did not respond. Retry after checking Docker Desktop.")
        })?;
    if !result.status.success() {
        return Err(error(
            "A local setup step failed. Existing data was retained.",
        ));
    }
    Ok(result.stdout)
}
fn private_directory(path: &Path) -> Result<(), String> {
    let parent = path.parent().ok_or("Invalid private setup location.")?;
    fs::create_dir_all(parent)
        .map_err(|_| error("The private app folder could not be created."))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new()
            .mode(0o700)
            .create(path)
            .map_err(|_| {
                error("The private setup folder already exists or could not be created.")
            })?;
    }
    #[cfg(target_os = "windows")]
    {
        fs::create_dir(path).map_err(|_| {
            error("The private setup folder already exists or could not be created.")
        })?;
        let system = PathBuf::from(
            std::env::var_os("SystemRoot").ok_or("Windows system folder is unavailable.")?,
        )
        .join("System32");
        let raw = system_command(
            Command::new(system.join("whoami.exe")).args(["/user", "/fo", "csv", "/nh"]),
            15,
        )?;
        let text = String::from_utf8_lossy(&raw);
        let sid = text
            .trim()
            .rsplit(',')
            .next()
            .unwrap_or("")
            .trim_matches('"');
        if !sid.starts_with("S-1-")
            || !sid
                .bytes()
                .all(|c| c == b'S' || c == b'-' || c.is_ascii_digit())
        {
            return Err(error("The local Windows user could not be verified."));
        }
        system_command(
            Command::new(system.join("icacls.exe")).arg(path).args([
                "/inheritance:r",
                "/grant:r",
                &format!("*{sid}:(OI)(CI)F"),
                "*S-1-5-18:(OI)(CI)F",
            ]),
            15,
        )?;
    }
    Ok(())
}
fn storage_guard(import_bytes: u64) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::ffi::OsStrExt;
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn GetDiskFreeSpaceExW(
                path: *const u16,
                available: *mut u64,
                total: *mut u64,
                free: *mut u64,
            ) -> i32;
        }
        let path: Vec<u16> = std::ffi::OsStr::new("C:\\")
            .encode_wide()
            .chain(Some(0))
            .collect();
        let mut available = 0;
        let mut total = 0;
        let mut free = 0;
        if unsafe { GetDiskFreeSpaceExW(path.as_ptr(), &mut available, &mut total, &mut free) } == 0
        {
            return Err(error("C: free space could not be checked."));
        }
        let required = 10 * GIB + import_bytes.saturating_mul(4);
        if available < required {
            return Err(format!("Setup needs {:.1} GiB free on C: ({:.1} GiB available). Free disposable space or move Docker's disk in Docker Settings, then retry. Existing data was retained.",required as f64/GIB as f64,available as f64/GIB as f64));
        }
    }
    #[cfg(target_os = "macos")]
    {
        let home = std::env::var_os("HOME").ok_or("The home volume could not be checked.")?;
        let raw = system_command(Command::new("/bin/df").arg("-Pk").arg(home), 15)?;
        let text = String::from_utf8_lossy(&raw);
        let fields: Vec<_> = text
            .lines()
            .last()
            .unwrap_or("")
            .split_whitespace()
            .collect();
        let free = fields
            .get(3)
            .and_then(|v| v.parse::<u64>().ok())
            .ok_or("Available disk space could not be checked.")?
            .saturating_mul(1024);
        let required = 10 * GIB + import_bytes.saturating_mul(4);
        if free < required {
            return Err(format!("Setup needs {:.1} GiB free on the app volume ({:.1} GiB available). Free disposable space, then retry. Existing data was retained.",required as f64/GIB as f64,free as f64/GIB as f64));
        }
    }
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    {
        let _ = import_bytes;
    }
    Ok(())
}

pub fn select_manifest() -> Result<Option<PathBuf>, String> {
    #[cfg(target_os = "windows")]
    let mut command = {
        let system = PathBuf::from(
            std::env::var_os("SystemRoot").ok_or("Windows system folder is unavailable.")?,
        )
        .join("System32/WindowsPowerShell/v1.0/powershell.exe");
        let mut c = Command::new(system);
        c.args(["-NoLogo","-NoProfile","-STA","-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.OpenFileDialog; $d.Title='Choose the Camus runtime bundle manifest'; $d.Filter='Camus runtime manifest (manifest.private.json)|manifest.private.json'; if($d.ShowDialog() -eq 'OK'){[Console]::Write($d.FileName)}"]);
        c
    };
    #[cfg(target_os = "macos")]
    let mut command = {
        let mut c = Command::new("/usr/bin/osascript");
        c.args(["-e","try\nset f to choose file with prompt \"Choose the Camus runtime bundle manifest\" of type {\"public.json\"}\nreturn POSIX path of f\non error number -128\nreturn \"\"\nend try"]);
        c
    };
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    return Err(error("Native setup is supported on Windows and macOS."));
    #[cfg(any(target_os = "windows", target_os = "macos"))]
    {
        let bytes = system_command(&mut command, 3600)?;
        let path = String::from_utf8(bytes)
            .map_err(|_| error("The selected runtime path could not be read."))?;
        if path.trim().is_empty() {
            return Ok(None);
        }
        Ok(Some(PathBuf::from(path.trim())))
    }
}

pub struct Setup {
    pub cli: PathBuf,
    pub state: PathBuf,
    pub manifest: PathBuf,
    pub profile: Value,
    pub platform: String,
    pub project: String,
    pub port: u16,
    pub diagnostic_stop_after_bootstrap: bool,
}
impl Setup {
    pub fn production(cli: PathBuf, state: PathBuf, manifest: PathBuf) -> Result<Self, String> {
        Self::base_production(cli, state, manifest)?.active_installation()
    }
    fn base_production(cli: PathBuf, state: PathBuf, manifest: PathBuf) -> Result<Self, String> {
        let profile = reviewed_profile(&state, &manifest)?;
        let original = Self {
            cli,
            state,
            manifest,
            profile,
            platform: if cfg!(target_os = "macos") {
                "macos"
            } else {
                "windows"
            }
            .into(),
            project: crate::runtime::PROJECT.into(),
            port: 8081,
            diagnostic_stop_after_bootstrap: false,
        };
        Ok(original)
    }
    fn docker(
        &self,
        args: &[String],
        input: Option<Vec<u8>>,
        timeout: u64,
    ) -> Result<std::process::Output, String> {
        let mut c = Command::new(&self.cli);
        c.args(args);
        let allowed = [
            "PATH",
            "PATHEXT",
            "SYSTEMROOT",
            "WINDIR",
            "HOME",
            "USERPROFILE",
            "HOMEDRIVE",
            "HOMEPATH",
            "TEMP",
            "TMP",
            "COMSPEC",
            "APPDATA",
            "LOCALAPPDATA",
            "PROGRAMDATA",
            "DOCKER_CONFIG",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "PROGRAMW6432",
            "ALLUSERSPROFILE",
            "DOCKER_CLI_PLUGIN_EXTRA_DIRS",
        ];
        let vars: Vec<_> = std::env::vars_os()
            .filter(|(k, _)| allowed.contains(&k.to_string_lossy().to_ascii_uppercase().as_str()))
            .collect();
        c.env_clear()
            .envs(vars)
            .env("COMPOSE_DISABLE_ENV_FILE", "1")
            .env("NEXT_TELEMETRY_DISABLED", "1");
        #[cfg(target_os = "windows")]
        {
            use std::os::windows::process::CommandExt;
            c.creation_flags(0x08000000);
        }
        process::run_input(&mut c, Duration::from_secs(timeout), 1024 * 1024, input).map_err(|_| {
            error("Docker did not respond. Check Docker Desktop and retry; setup data is retained.")
        })
    }
    fn checked(
        &self,
        args: Vec<String>,
        input: Option<Vec<u8>>,
        timeout: u64,
    ) -> Result<Vec<u8>, String> {
        let output = self.docker(&args, input, timeout)?;
        if !output.status.success() {
            return Err(error("A local service setup step failed. Check Docker Desktop and retry; saved data is retained."));
        }
        Ok(output.stdout)
    }
    fn compose(&self, parts: Vec<String>, input: Option<Vec<u8>>) -> Result<Vec<u8>, String> {
        let mut args = vec![
            "compose".into(),
            "--env-file".into(),
            self.state.join("runtime.env").to_string_lossy().into(),
            "-f".into(),
            self.state.join("compose.json").to_string_lossy().into(),
            "-p".into(),
            self.project.clone(),
        ];
        for profile in ["local", "identity", "tutor-core", "classroom"] {
            args.extend(["--profile".into(), profile.into()]);
        }
        args.extend(parts);
        self.checked(args, input, 300)
    }
    fn inventory(&self) -> Result<Value, String> {
        let mut result = json!({});
        for (kind, base) in [
            ("container", vec!["ps", "-aq"]),
            ("volume", vec!["volume", "ls", "-q"]),
            ("network", vec!["network", "ls", "-q"]),
        ] {
            let mut args: Vec<String> = base.iter().map(|v| v.to_string()).collect();
            args.extend([
                "--filter".into(),
                format!("label=com.docker.compose.project={}", self.project),
            ]);
            let raw = self.checked(args, None, 30)?;
            let ids: Vec<String> = String::from_utf8_lossy(&raw)
                .split_whitespace()
                .map(str::to_owned)
                .collect();
            if ids.len() > 64 {
                return Err(error(
                    "Unexpected service inventory. Existing data was retained.",
                ));
            }
            result[kind] = if ids.is_empty() {
                json!([])
            } else {
                let mut args = if kind == "container" {
                    vec![]
                } else {
                    vec![kind.into()]
                };
                args.push("inspect".into());
                args.extend(ids);
                serde_json::from_slice(&self.checked(args, None, 30)?)
                    .map_err(|_| error("The installed inventory could not be read."))?
            };
        }
        Ok(result)
    }
    fn owned(&self, record: &Value) -> Result<Value, String> {
        if record["installationId"]
            .as_str()
            .is_none_or(|id| id.len() != 48 || !id.bytes().all(|b| b.is_ascii_hexdigit()))
        {
            return Err(error(
                "The saved installation identity is invalid. Existing data was retained.",
            ));
        }
        let inventory = self.inventory()?;
        for kind in ["container", "volume", "network"] {
            for item in inventory[kind].as_array().ok_or("Invalid inventory.")? {
                let labels = if kind == "container" {
                    &item["Config"]["Labels"]
                } else {
                    &item["Labels"]
                };
                if labels[LABEL] != record["installationId"] {
                    return Err(error(
                        "Existing resources do not belong to this setup; they were not replaced.",
                    ));
                }
                if kind == "container" {
                    let service = labels["com.docker.compose.service"]
                        .as_str()
                        .ok_or("Unknown installed service.")?;
                    if self.profile["images"][service] != item["Image"]
                        || item["Mounts"]
                            .as_array()
                            .is_none_or(|m| m.iter().any(|m| m["Type"] == "bind"))
                    {
                        return Err(error(
                            "An installed image or mount changed; it was not replaced.",
                        ));
                    }
                }
            }
        }
        Ok(inventory)
    }
    fn bundle(&self, progress: &impl Fn(&str)) -> Result<(Value, PathBuf), String> {
        let selected = read_json(&self.manifest)?;
        if selected != self.profile {
            return Err(error(
                "This runtime bundle is not the exact reviewed Camus profile.",
            ));
        }
        let folder = self.manifest.parent().ok_or("Invalid runtime location.")?;
        let recipe = &self.profile["recipes"][&self.platform];
        let name = format!("runtime-{}.compose.json", self.platform);
        if recipe["file"] != name {
            return Err(error("Invalid runtime recipe."));
        }
        let path = folder.join(name);
        let config = read_json(&path)?;
        if file_sha(&path)?
            != recipe["sha256"]
                .as_str()
                .ok_or("Invalid recipe checksum.")?
        {
            return Err(error("The runtime recipe checksum differs."));
        }
        validate_config(&config, &self.profile)?;
        let archive = folder.join("camus-runtime-images.tar");
        let info = fs::symlink_metadata(&archive)
            .map_err(|_| error("Keep the original runtime image archive beside its manifest."))?;
        if !info.is_file() || info.len() != self.profile["archive"]["bytes"].as_u64().unwrap_or(0) {
            return Err(error("The runtime archive is missing or incomplete."));
        }
        progress("Verifying the original service bundle…");
        if file_sha(&archive)?
            != self.profile["archive"]["sha256"]
                .as_str()
                .ok_or("Invalid archive checksum.")?
        {
            return Err(error("The original runtime archive checksum differs."));
        }
        Ok((config, archive))
    }
    fn validate_saved(&self, record: &Value) -> Result<(), String> {
        if record["version"] != 1
            || record["profileSha256"] != sha(&serde_json::to_vec(&self.profile).unwrap())
            || record["project"] != self.project
            || record["platform"] != self.platform
            || record["port"] != self.port
            || record["images"] != self.profile["images"]
        {
            return Err(error(
                "Saved setup belongs to another runtime and was not overwritten.",
            ));
        }
        if record["fileSha256"]
            .as_object()
            .is_none_or(|m| m.len() != 3)
        {
            return Err(error("Saved setup file inventory differs."));
        }
        for name in FILES {
            if record["fileSha256"][name] != file_sha(&self.state.join(name))? {
                return Err(error(
                    "Saved setup settings changed. They were not overwritten.",
                ));
            }
        }
        Ok(())
    }
    fn complete_inventory(&self, record: &Value) -> Result<Value, String> {
        let inventory = self.owned(record)?;
        let rows = inventory["container"].as_array().unwrap();
        let names: std::collections::BTreeSet<_> = rows
            .iter()
            .filter_map(|v| v["Config"]["Labels"]["com.docker.compose.service"].as_str())
            .collect();
        if rows.len() != 10 || !SERVICES.iter().all(|s| names.contains(s)) {
            return Err(error(
                "The installed inventory changed. No service was recreated or data reset.",
            ));
        }
        Ok(inventory)
    }
    fn wait_ready(&self) -> Result<(), String> {
        let host = if self.platform == "macos" {
            "localhost"
        } else {
            "shell.localhost"
        };
        let origin = format!("http://{host}:{}/", self.port).parse().unwrap();
        let deadline = Instant::now() + Duration::from_secs(180);
        while Instant::now() < deadline {
            if crate::runtime::ready_at(&origin) && self.compose(strings(&["exec","-T","gateway","python","-c","import urllib.request as u; assert u.urlopen('http://tutor-core-api:8001/api/auth/status',timeout=3).status==200; assert u.urlopen('http://classroom:3000/api/health',timeout=3).status==200"]),None).is_ok(){return Ok(());}
            std::thread::sleep(Duration::from_secs(1));
        }
        Err(error(
            "The services are still starting. Try again to resume; your data is retained.",
        ))
    }
    fn report(&self) -> Value {
        json!({"ready":true,"services":10,"runtimeHostname":if self.platform=="macos"{"localhost"}else{"shell.localhost"},"port":self.port,"automaticNativeFirstRunIncluded":true,"privateEngineImagesPublished":false})
    }
    fn resume_ready(&self, progress: &impl Fn(&str)) -> Result<Value, String> {
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.state.join("native-setup.lock"))
            .map_err(|_| error("Setup state is unavailable."))?;
        lock.try_lock()
            .map_err(|_| error("Another Camus setup is running. Wait and retry."))?;
        let record = read_json(&self.state.join("installation.json"))?;
        self.validate_saved(&record)?;
        let context: Value =
            serde_json::from_slice(&self.checked(strings(&["context", "inspect"]), None, 30)?)
                .map_err(|_| error("The Docker context could not be verified."))?;
        let endpoint = context[0]["Endpoints"]["docker"]["Host"]
            .as_str()
            .ok_or("Missing Docker context.")?;
        if !endpoint.starts_with("npipe://") && !endpoint.starts_with("unix://") {
            return Err(error("Setup requires a local Docker Desktop context."));
        }
        let inventory = self.complete_inventory(&record)?;
        progress("Resuming your learning workspace…");
        let mut start = strings(&["start"]);
        for item in inventory["container"].as_array().unwrap() {
            if matches!(item["State"]["Status"].as_str(), Some("created" | "exited")) {
                start.push(item["Id"].as_str().unwrap().into());
            }
        }
        if start.len() > 1 {
            self.checked(start, None, 120)?;
        }
        self.wait_ready()?;
        self.complete_inventory(&record)?;
        Ok(self.report())
    }
    pub fn install(&self, progress: impl Fn(&str)) -> Result<Value, String> {
        storage_guard(0)?;
        if self.state.join("installation.json").exists()
            && read_json(&self.state.join("installation.json"))?["stage"] == "ready"
        {
            return self.resume_ready(&progress);
        }
        let (config, archive) = self.bundle(&progress)?;
        if String::from_utf8_lossy(&self.checked(
            strings(&["info", "--format", "{{.OSType}}"]),
            None,
            30,
        )?)
        .trim()
            != "linux"
        {
            return Err(error(
                "Start Docker Desktop with Linux containers, then retry.",
            ));
        }
        let context: Value =
            serde_json::from_slice(&self.checked(strings(&["context", "inspect"]), None, 30)?)
                .map_err(|_| error("The Docker context could not be verified."))?;
        let endpoint = context[0]["Endpoints"]["docker"]["Host"]
            .as_str()
            .ok_or("Missing Docker context.")?;
        if !endpoint.starts_with("npipe://") && !endpoint.starts_with("unix://") {
            return Err(error("Setup requires a local Docker Desktop context."));
        }
        let initial = self.inventory()?;
        if !self.state.exists() {
            if !empty_inventory(&initial) {
                return Err(error("This workspace already has data. Open its existing installation instead of fresh setup."));
            }
            let address: SocketAddr = format!("127.0.0.1:{}", self.port).parse().unwrap();
            TcpListener::bind(address).map_err(|_| {
                error("The workspace port is in use. Open the existing installation instead.")
            })?;
            private_directory(&self.state)?;
        }
        if !fs::symlink_metadata(&self.state).is_ok_and(|m| m.is_dir() && !m.is_symlink()) {
            return Err(error("Invalid private setup location."));
        }
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.state.join("native-setup.lock"))
            .map_err(|_| error("Setup state is unavailable."))?;
        lock.try_lock()
            .map_err(|_| error("Another Camus setup is running. Wait and retry."))?;
        let receipt = self.state.join("installation.json");
        let record = if receipt.exists() {
            let record = read_json(&receipt)?;
            if record["version"] != 1
                || record["profileSha256"] != sha(&serde_json::to_vec(&self.profile).unwrap())
                || record["project"] != self.project
                || record["platform"] != self.platform
                || record["port"] != self.port
                || record["images"] != self.profile["images"]
            {
                return Err(error(
                    "Saved setup belongs to another runtime and was not overwritten.",
                ));
            }
            if !matches!(
                record["stage"].as_str(),
                Some("prepared" | "configured" | "bootstrapped" | "ready")
            ) {
                return Err(error("Invalid saved setup state."));
            }
            self.owned(&record)?;
            record
        } else {
            if !empty_inventory(&initial)
                || fs::read_dir(&self.state)
                    .map_err(|_| error("Setup state is unavailable."))?
                    .any(|entry| {
                        entry.is_err() || entry.unwrap().file_name() != "native-setup.lock"
                    })
            {
                return Err(error(
                    "Unknown setup state or workspace data was not overwritten.",
                ));
            }
            let record = json!({"version":1,"profileSha256":sha(&serde_json::to_vec(&self.profile).unwrap()),"images":self.profile["images"],"project":self.project,"platform":self.platform,"port":self.port,"installationId":secret_id()?,"manifestPath":self.manifest,"stage":"prepared"});
            save_record(&receipt, &record)?;
            record
        };
        self.prepare_images(&archive, &progress)?;
        self.finish_install(config, receipt, record, progress)
    }

    fn prepare_images(&self, archive: &Path, progress: &impl Fn(&str)) -> Result<(), String> {
        progress("Checking the installed service images…");
        let mut inspect = strings(&["image", "inspect"]);
        inspect.extend(
            self.profile["images"]
                .as_object()
                .unwrap()
                .values()
                .map(|v| v.as_str().unwrap().into()),
        );
        let present = self.docker(&inspect, None, 60)?;
        if !present.status.success() {
            storage_guard(self.profile["archive"]["bytes"].as_u64().unwrap())?;
            progress("Installing the verified service images. This can take several minutes…");
            self.checked(
                vec![
                    "image".into(),
                    "load".into(),
                    "--platform".into(),
                    "linux/amd64".into(),
                    "--input".into(),
                    archive.to_string_lossy().into(),
                ],
                None,
                1800,
            )?;
        }
        let images: Value = serde_json::from_slice(&self.checked(inspect, None, 60)?)
            .map_err(|_| error("Installed image identities could not be verified."))?;
        for id in self.profile["images"].as_object().unwrap().values() {
            if !images.as_array().unwrap().iter().any(|v| v["Id"] == *id) {
                return Err(error(
                    "Installed service images differ from the exact profile.",
                ));
            }
        }
        Ok(())
    }

    fn finish_install(
        &self,
        mut config: Value,
        receipt: PathBuf,
        mut record: Value,
        progress: impl Fn(&str),
    ) -> Result<Value, String> {
        if record["stage"] == "prepared" {
            progress("Preparing your private workspace…");
            let create = strings(&[
                "run",
                "--rm",
                "--label",
                "com.docker.compose.project=camus-desktop-bootstrap",
                "--network",
                "none",
                "--read-only",
                "--tmpfs",
                "/tmp",
                "--entrypoint",
                "python",
                self.profile["images"]["gateway"].as_str().unwrap(),
                "-c",
                include_str!("../../runtime/create_identity.py"),
            ]);
            let identity: Value = serde_json::from_slice(&self.checked(create, None, 120)?)
                .map_err(|_| error("Private identity preparation failed."))?;
            let mut env = identity["environment"]
                .as_object()
                .ok_or("Invalid private identity.")?
                .clone();
            // Reproduce pre-reader identity creation only inside the isolated legacy fixture.
            if self.diagnostic_stop_after_bootstrap
                && self.project.starts_with("camus-native-setup-check-")
                && !config.to_string().contains("CAMUS_CLASSROOM_SKILLS_KEY")
            {
                env.remove("CAMUS_CLASSROOM_SKILLS_KEY");
            }
            env.insert("MERGE_PROXY_PORT".into(), self.port.to_string().into());
            let auth = self.checked(
                strings(&[
                    "run",
                    "--rm",
                    // The pinned legacy image carries an owner project label.
                    // Never let an ephemeral helper enter that inventory.
                    "--label",
                    "com.docker.compose.project=camus-desktop-bootstrap",
                    "-i",
                    "--network",
                    "none",
                    "--read-only",
                    "--tmpfs",
                    "/tmp",
                    "--entrypoint",
                    "python",
                    self.profile["images"]["tutor-core-api"].as_str().unwrap(),
                    "-c",
                    include_str!("../../runtime/hash_native_auth.py"),
                ]),
                Some(
                    identity["nativeBootstrapPassword"]
                        .as_str()
                        .ok_or("Invalid native bootstrap.")?
                        .as_bytes()
                        .to_vec(),
                ),
                120,
            )?;
            for category in ["services", "networks", "volumes"] {
                for value in config[category].as_object_mut().unwrap().values_mut() {
                    if value.get("labels").is_none() {
                        value["labels"] = json!({});
                    }
                    value["labels"][LABEL] = record["installationId"].clone();
                }
            }
            let env: String = env
                .iter()
                .map(|(k, v)| format!("{k}='{}'\n", v.as_str().unwrap()))
                .collect();
            if !empty_inventory(&self.inventory()?) {
                return Err(error(
                    "Unexpected resources appeared before identity preparation.",
                ));
            }
            for (name, data) in [
                (FILES[0], serde_json::to_vec_pretty(&config).unwrap()),
                (FILES[1], env.into_bytes()),
                (FILES[2], auth),
            ] {
                let path = self.state.join(name);
                if path.exists() {
                    fs::remove_file(&path)
                        .map_err(|_| error("Interrupted setup files could not be recovered."))?;
                }
                fresh_write(&path, &data)?;
                record["fileSha256"][name] = file_sha(&path)?.into();
            }
            record["stage"] = "configured".into();
            save_record(&receipt, &record)?;
        }
        if record["fileSha256"]
            .as_object()
            .is_none_or(|m| m.len() != 3)
        {
            return Err(error("Saved setup file inventory differs."));
        }
        for name in FILES {
            if record["fileSha256"][name] != file_sha(&self.state.join(name))? {
                return Err(error(
                    "Saved setup settings changed. They were not overwritten.",
                ));
            }
        }
        self.owned(&record)?;
        self.compose(strings(&["config", "--quiet"]), None)?;
        if record["stage"] == "configured" {
            progress("Preparing local learning services…");
            self.compose(
                strings(&[
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "--pull",
                    "never",
                    "--entrypoint",
                    "python",
                    "gateway",
                    "-c",
                    include_str!("../../runtime/key_bootstrap.py"),
                ]),
                None,
            )?;
            self.compose(
                strings(&[
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "--pull",
                    "never",
                    "--entrypoint",
                    "python",
                    "tutor-core-api",
                    "-c",
                    include_str!("../../runtime/auth_bootstrap.py"),
                ]),
                Some(
                    fs::read(self.state.join("native-auth.json"))
                        .map_err(|_| error("Native bootstrap metadata is unavailable."))?,
                ),
            )?;
            record["stage"] = "bootstrapped".into();
            save_record(&receipt, &record)?;
            if self.diagnostic_stop_after_bootstrap {
                return Err(error("Isolated test interruption after bootstrap."));
            }
        }
        storage_guard(0)?;
        let installed = self.owned(&record)?;
        progress("Starting your learning workspace…");
        if record["stage"] == "ready" {
            let containers = installed["container"].as_array().unwrap();
            if containers.len() != 10 {
                return Err(error("The installed service inventory changed. No service was recreated or data reset."));
            }
            let mut args = strings(&["start"]);
            for item in containers {
                if matches!(item["State"]["Status"].as_str(), Some("created" | "exited")) {
                    args.push(item["Id"].as_str().unwrap().into());
                }
            }
            if args.len() > 1 {
                self.checked(args, None, 120)?;
            }
        } else {
            self.compose(
                strings(&["up", "-d", "--no-build", "--pull", "never"]),
                None,
            )?;
        }
        self.wait_ready()?;
        self.complete_inventory(&record)?;
        record["stage"] = "ready".into();
        save_record(&receipt, &record)?;
        Ok(self.report())
    }
}
fn strings(values: &[&str]) -> Vec<String> {
    values.iter().map(|v| v.to_string()).collect()
}
fn empty_inventory(value: &Value) -> bool {
    ["container", "volume", "network"]
        .iter()
        .all(|k| value[*k].as_array().is_some_and(|v| v.is_empty()))
}
fn validate_config(config: &Value, profile: &Value) -> Result<(), String> {
    let services = config["services"]
        .as_object()
        .ok_or("Invalid service recipe.")?;
    if services.len() != 10 || !SERVICES.iter().all(|s| services.contains_key(*s)) {
        return Err(error(
            "The complete original service inventory is required.",
        ));
    }
    for (name, item) in services {
        if item["platform"] != "linux/amd64"
            || item["image"] != profile["images"][name]
            || item.get("build").is_some()
            || item.get("env_file").is_some()
        {
            return Err(error("The reviewed service recipe differs."));
        }
        if item["volumes"]
            .as_array()
            .is_some_and(|v| v.iter().any(|m| m["type"] != "volume"))
        {
            return Err(error("A fresh runtime cannot bind host or checkout data."));
        }
        if item["ports"]
            .as_array()
            .is_some_and(|v| v.iter().any(|m| m["host_ip"] != "127.0.0.1"))
        {
            return Err(error("Learning services may only publish to loopback."));
        }
    }
    for category in ["volumes", "networks"] {
        if config[category]
            .as_object()
            .ok_or("Invalid resource recipe.")?
            .values()
            .any(|v| v.get("name").is_some() || v["external"] == true)
        {
            return Err(error("Fresh setup cannot borrow existing named resources."));
        }
    }
    Ok(())
}

pub fn saved_manifest(state: &Path) -> Result<PathBuf, String> {
    let record = read_json(&state.join("installation.json"))?;
    let path = PathBuf::from(
        record["manifestPath"]
            .as_str()
            .ok_or("Saved runtime source is unavailable.")?,
    );
    if !path.is_absolute() {
        return Err(error("Invalid saved runtime source."));
    }
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn frozen_profile_retains_the_complete_original_image_set() {
        let profile: Value = serde_json::from_str(PROFILE).unwrap();
        assert_eq!(profile["images"].as_object().unwrap().len(), 10);
        assert!(SERVICES.iter().all(|s| profile["images"][*s]
            .as_str()
            .is_some_and(|v| v.starts_with("sha256:") && v.len() == 71)));
    }
    #[test]
    fn existing_receipt_wins_over_bundle_selection() {
        let dir = std::env::temp_dir().join(secret_id().unwrap());
        fs::create_dir(&dir).unwrap();
        let file = dir.join("manifest.private.json");
        let receipt = dir.join("installation.json");
        let [original, providers] = reviewed_profiles();
        assert_ne!(original["images"], providers["images"]);
        assert_eq!(providers["publicRedistributionCleared"], false);
        for expected in [original, providers] {
            fs::write(&file, serde_json::to_vec(&expected).unwrap()).unwrap();
            assert_eq!(reviewed_profile(&dir, &file).unwrap(), expected);
            let mut altered = expected.clone();
            altered["archive"]["sha256"] = json!("invalid");
            fs::write(&file, serde_json::to_vec(&altered).unwrap()).unwrap();
            assert!(reviewed_profile(&dir, &file).is_err());
            let mut saved = json!({
                "images": expected["images"],
                "profileSha256": sha(&serde_json::to_vec(&expected).unwrap())
            });
            fs::write(&receipt, serde_json::to_vec(&saved).unwrap()).unwrap();
            assert_eq!(reviewed_profile(&dir, &file).unwrap(), expected);
            saved["profileSha256"] = json!("invalid");
            fs::write(&receipt, serde_json::to_vec(&saved).unwrap()).unwrap();
            assert!(reviewed_profile(&dir, &file).is_err());
            fs::remove_file(&receipt).unwrap();
        }
        fs::remove_file(&file).unwrap();
        fs::remove_dir(&dir).unwrap();
    }
    #[test]
    fn hashes_and_random_installation_ids_are_real() {
        assert_eq!(
            sha(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
        assert_ne!(secret_id().unwrap(), secret_id().unwrap());
    }
}

pub fn diagnostic_cli() -> Option<i32> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let i = args.iter().position(|a| a == "--isolated-runtime-setup")?;
    let context = PathBuf::from(args.get(i + 1)?);
    let run = || -> Result<Value, String> {
        let root = context
            .parent()
            .ok_or("Missing diagnostic directory.")?
            .canonicalize()
            .map_err(|_| "Missing diagnostic directory.")?;
        if !root
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .starts_with("camus-native-setup-check-")
        {
            return Err("Invalid isolated setup directory.".into());
        }
        let c = read_json(&context)?;
        let project = c["project"].as_str().ok_or("Missing isolated project.")?;
        if !project.starts_with("camus-native-setup-check-")
            || !project
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
        {
            return Err("Invalid isolated project.".into());
        }
        let platform = c["platform"].as_str().ok_or("Missing isolated platform.")?;
        if !matches!(platform, "windows" | "macos") {
            return Err("Invalid isolated platform.".into());
        }
        let manifest = root.join("bundle/manifest.private.json");
        let profile = read_json(&manifest)?;
        if !reviewed_profiles().iter().any(|original| {
            profile["images"] == original["images"] && profile["archive"] == original["archive"]
        }) {
            return Err("Isolated setup must retain the exact approved original images.".into());
        }
        let cli = crate::docker().ok_or("Docker unavailable for isolated setup.")?;
        let setup = Setup {
            cli,
            state: root.join("state"),
            manifest,
            profile,
            platform: platform.into(),
            project: project.into(),
            port: 18109,
            diagnostic_stop_after_bootstrap: c["stopAfterBootstrap"] == true,
        };
        let progress = |message: &str| eprintln!("CAMUS_SETUP_DIAGNOSTIC {message}");
        if c["upgrade"] == true {
            return setup.upgrade_skills(root.join("skills/manifest.private.json"), progress);
        }
        setup.active_installation()?.install(progress)
    };
    let result = run();
    let ok = result.is_ok();
    let report = match result {
        Ok(value) => value,
        Err(e) => json!({"ready":false,"error":e}),
    };
    if let Some(parent) = context.parent() {
        let _ = save_record(&parent.join("native-result.private.json"), &report);
    }
    Some(if ok { 0 } else { 1 })
}
