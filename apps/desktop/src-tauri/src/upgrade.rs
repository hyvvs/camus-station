//! Explicit, offline, side-by-side upgrade of the original desktop bundle.
//! The existing receipt and project remain intact. Only a verified ready
//! installation is promoted. No resume path downloads images or copies data.
use super::*;

const TARGET: &str = include_str!("../../runtime/profile-skills.json");
const COPY: &str = include_str!("../../runtime/copy_volume.py");
const PENDING: &str = "skills-pending";
const READY: &str = "skills-ready";

const PROVIDER_TARGET: &str = include_str!("../../runtime/profile-provider-skills.json");

fn replacement_profile(source: &Value) -> Result<Value, String> {
    // Diagnostic recipes have isolated networks. Use the same reviewed
    // image and archive identities for both setup and archive-free restart.
    let index = reviewed_profiles()
        .iter()
        .position(|original| {
            ["images", "archive", "optionalProfiles"]
                .iter()
                .all(|&key| source[key] == original[key])
        })
        .ok_or("Unknown upgrade source. Existing providers and data were preserved.")?;
    let target: Value = serde_json::from_str([TARGET, PROVIDER_TARGET][index]).unwrap();
    if target["optionalProfiles"] != source["optionalProfiles"] {
        return Err(error("The upgrade would change your optional providers."));
    }
    Ok(target)
}

fn reader_env(mut env: Vec<u8>) -> Result<Vec<u8>, String> {
    let text = std::str::from_utf8(&env).map_err(|_| error("Invalid saved environment."))?;
    let key = "CAMUS_CLASSROOM_SKILLS_KEY";
    let mut existing = false;
    for line in text.lines().filter(|l| l.contains(key)) {
        let value = line
            .strip_prefix("CAMUS_CLASSROOM_SKILLS_KEY='")
            .and_then(|v| v.strip_suffix('\''));
        if existing
            || value.is_none_or(|v| v.len() != 64 || !v.bytes().all(|c| c.is_ascii_hexdigit()))
        {
            return Err(error("Review the existing Classroom reader configuration."));
        }
        existing = true;
    }
    if !existing {
        if !env.ends_with(b"\n") {
            env.push(b'\n');
        }
        let mut bytes = [0u8; 32];
        fill(&mut bytes).map_err(|_| error("Secure local randomness is unavailable."))?;
        let secret: String = bytes.iter().map(|b| format!("{b:02x}")).collect();
        env.extend_from_slice(format!("{key}='{secret}'\n").as_bytes());
    }
    Ok(env)
}

pub fn manual_upgrade(state: PathBuf, manifest: PathBuf) -> Result<Value, String> {
    let cli = crate::docker().ok_or("Docker Desktop is required.")?;
    let saved = saved_manifest(&state)?;
    let source = Setup::base_production(cli, state, saved)?;
    source.upgrade_skills(manifest, |message| eprintln!("{message}"))
}

impl Setup {
    fn replacement(
        &self,
        state: PathBuf,
        manifest: PathBuf,
        project: String,
    ) -> Result<Self, String> {
        let suffix = project
            .strip_prefix(&format!("{}-skills-", self.project))
            .ok_or("Invalid upgrade project.")?;
        if suffix.len() != 16
            || !suffix.bytes().all(|v| v.is_ascii_hexdigit())
            || !manifest.is_absolute()
        {
            return Err(error("Invalid upgrade identity."));
        }
        Ok(Self {
            cli: self.cli.clone(),
            state,
            manifest,
            profile: replacement_profile(&self.profile)?,
            platform: self.platform.clone(),
            project,
            port: self.port,
            diagnostic_stop_after_bootstrap: false,
        })
    }

    pub(super) fn active_installation(self) -> Result<Self, String> {
        let folder = self.state.join(READY);
        if self
            .state
            .join(PENDING)
            .try_exists()
            .map_err(|_| error("Check the upgrade folder."))?
        {
            return Err(error(
                "An upgrade was interrupted. Retry the same offline upgrade to recover.",
            ));
        }
        if !folder
            .try_exists()
            .map_err(|_| error("Check the upgraded installation."))?
        {
            return Ok(self);
        }
        if folder.is_symlink() || !folder.is_dir() {
            return Err(error("Check the upgraded installation."));
        }
        let old = read_json(&self.state.join("installation.json"))?;
        self.validate_saved(&old)?;
        let record = read_json(&folder.join("installation.json"))?;
        let next = self.replacement(
            folder.clone(),
            saved_manifest(&folder)?,
            record["project"].as_str().unwrap_or("").into(),
        )?;
        next.validate_saved(&record)?;
        if record["stage"] != "ready"
            || old["stage"] != "ready"
            || record["installationId"] != old["installationId"]
            || record["fileSha256"][FILES[2]] != old["fileSha256"][FILES[2]]
        {
            return Err(error("Check the recovered installation identity."));
        }
        Ok(next)
    }

    fn stopped_source(&self, record: &Value) -> Result<Vec<String>, String> {
        self.validate_saved(record)?;
        let inventory = self.complete_inventory(record)?;
        let config = read_json(&self.state.join(FILES[0]))?;
        validate_config(&config, &self.profile)?;
        let mut volumes = Vec::new();
        for key in config["volumes"].as_object().unwrap().keys() {
            let name = format!("{}_{}", self.project, key);
            let rows = inventory["volume"]
                .as_array()
                .ok_or("Missing volume inventory.")?;
            if !rows.iter().any(|v| {
                v["Name"] == name
                    && v["Driver"] == "local"
                    && v["Options"].is_null()
                    && v["Labels"]["com.docker.compose.volume"] == key.as_str()
            }) {
                return Err(error("A local data volume is missing or has changed."));
            }
            // Other projects can mount an existing named volume. A stopped
            // source project alone does not guarantee a quiescent snapshot.
            let shared = self.checked(
                strings(&["ps", "--quiet", "--filter", &format!("volume={name}")]),
                None,
                30,
            )?;
            if !shared.is_empty() {
                return Err(error("Close Camus and stop the packaged workspace and other users of its storage before upgrading."));
            }
            volumes.push(key.clone());
        }
        if volumes.len() != 8 || inventory["volume"].as_array().unwrap().len() != volumes.len() {
            return Err(error("A complete eight-volume installation is required."));
        }
        for item in inventory["container"].as_array().unwrap() {
            let service = item["Config"]["Labels"]["com.docker.compose.service"]
                .as_str()
                .unwrap();
            if item["State"]["Status"] != "exited" || item["State"]["Running"] != false {
                return Err(error(
                    "Close Camus and stop the packaged workspace before upgrading.",
                ));
            }
            let mounts = item["Mounts"]
                .as_array()
                .ok_or("Unknown installed mounts.")?;
            let expected = config["services"][service]["volumes"].as_array();
            for mount in expected.into_iter().flatten() {
                let name = format!(
                    "{}_{}",
                    self.project,
                    mount["source"].as_str().ok_or("Invalid volume.")?
                );
                if !mounts.iter().any(|m| {
                    m["Type"] == "volume"
                        && m["Name"] == name
                        && m["Destination"] == mount["target"]
                }) {
                    return Err(error("A saved volume mapping changed."));
                }
            }
            if mounts.iter().any(|m| {
                m["Type"] == "volume"
                    && !volumes
                        .iter()
                        .any(|k| m["Name"] == format!("{}_{}", self.project, k))
            }) {
                return Err(error("An additional data volume requires manual review."));
            }
        }
        volumes.sort();
        Ok(volumes)
    }

    fn volume_task(&self, original: &str, key: &str, mode: &str) -> Result<String, String> {
        let mut args = strings(&[
            "run",
            "--rm",
            "--label",
            "com.docker.compose.project=camus-desktop-upgrade-copy",
            "--pull=never",
            "--network=none",
            "--read-only",
            "--user=0:0",
            "--log-driver=none",
            "--security-opt=no-new-privileges:true",
            "--mount",
        ]);
        args.push(format!(
            "type=volume,source={original}_{key},target=/previous,readonly,volume-nocopy"
        ));
        if mode == "copy" {
            args.push("--mount".into());
            args.push(format!(
                "type=volume,source={}_{key},target=/replacement,volume-nocopy",
                self.project
            ));
        }
        args.extend(strings(&[
            "--entrypoint",
            "python",
            self.profile["images"]["gateway"].as_str().unwrap(),
            "-IB",
            "-c",
            COPY,
            mode,
        ]));
        let result = self.checked(args, None, 1800).map_err(|_| {
            format!("Storage check failed for {key} during {mode}. Original data was preserved.")
        })?;
        Ok(String::from_utf8_lossy(&result).trim().to_owned())
    }

    fn preserve_failed(&self, record: &Value, base: &Path) -> Result<(), String> {
        let inventory = self.owned(record)?;
        let mut args = strings(&["stop"]);
        for item in inventory["container"].as_array().unwrap() {
            args.push(
                item["Id"]
                    .as_str()
                    .ok_or("Unknown upgrade container.")?
                    .into(),
            );
        }
        if args.len() > 1 {
            self.checked(args, None, 240)?;
        }
        fs::rename(&self.state, base.join(format!("retained-{}", self.project)))
            .map_err(|_| error("Check the interrupted installation. Original data was preserved."))
    }

    pub(super) fn upgrade_skills(
        &self,
        manifest: PathBuf,
        progress: impl Fn(&str),
    ) -> Result<Value, String> {
        if self.state.join(READY).exists() || self.state.is_symlink() || !manifest.is_absolute() {
            return Err(error("This upgrade requires the original desktop profile. Existing providers and data were preserved."));
        }
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.state.join("native-setup.lock"))
            .map_err(|_| error("No completed installation was found."))?;
        lock.try_lock()
            .map_err(|_| error("Another setup is busy."))?;
        let source = read_json(&self.state.join("installation.json"))?;
        if source["stage"] != "ready" {
            return Err(error("Finish the original setup first."));
        }
        let context: Value =
            serde_json::from_slice(&self.checked(strings(&["context", "inspect"]), None, 30)?)
                .map_err(|_| error("Docker context unavailable."))?;
        let host = context[0]["Endpoints"]["docker"]["Host"]
            .as_str()
            .unwrap_or("");
        if !(host.starts_with("npipe://") || host.starts_with("unix://")) {
            return Err(error("A local Docker Desktop context is required."));
        }
        let keys = self.stopped_source(&source)?;
        let folder = self.state.join(PENDING);
        let project = format!("{}-skills-{}", self.project, &secret_id()?[..16]);
        let next = self.replacement(folder.clone(), manifest, project)?;
        let (mut config, archive) = next.bundle(&progress)?;
        if config["volumes"].as_object().unwrap().len() != keys.len()
            || keys.iter().any(|k| config["volumes"].get(k).is_none())
            || !empty_inventory(&next.inventory()?)
        {
            return Err(error("The replacement storage inventory differs."));
        }
        if self.project.starts_with("camus-native-setup-check-") {
            for value in config["networks"].as_object_mut().unwrap().values_mut() {
                value["internal"] = true.into();
            }
            config["networks"]["test-ingress"] = json!({});
            config["services"]["caddy"]["networks"]["test-ingress"] = Value::Null;
        }
        for category in ["services", "networks", "volumes"] {
            for value in config[category].as_object_mut().unwrap().values_mut() {
                if value.get("labels").is_none() {
                    value["labels"] = json!({});
                }
                value["labels"][LABEL] = source["installationId"].clone();
            }
        }
        next.prepare_images(&archive, &progress)?;
        let mut size = 0u64;
        for key in &keys {
            let bytes = next
                .volume_task(&self.project, key, "measure")?
                .parse::<u64>()
                .map_err(|_| error("Could not measure storage."))?;
            size = size.checked_add(bytes).ok_or("Installation too large.")?;
        }
        // storage_guard reserves 10 GiB plus four times its input. Keep at
        // least two additional GiB beyond the measured eight-volume copy.
        if size > u64::MAX / 8 {
            return Err(error("Installation too large."));
        }
        storage_guard(size / 2 + GIB / 2)?;
        if folder
            .try_exists()
            .map_err(|_| error("Check the staging folder."))?
        {
            if folder.is_symlink() {
                return Err(error("Invalid staging folder."));
            }
            let saved = read_json(&folder.join("installation.json"))?;
            let interrupted = self.replacement(
                folder.clone(),
                saved_manifest(&folder)?,
                saved["project"].as_str().unwrap_or("").into(),
            )?;
            interrupted.validate_saved(&saved)?;
            if saved["installationId"] != source["installationId"]
                || interrupted.manifest != next.manifest
            {
                return Err(error("Choose the same upgrade bundle to recover."));
            }
            interrupted.preserve_failed(&saved, &self.state)?;
        }
        let draft = self.state.join(format!("prepare-{}", next.project));
        private_directory(&draft)?;
        let mut record = source.clone();
        record["project"] = json!(next.project);
        record["manifestPath"] = json!(next.manifest);
        record["profileSha256"] = sha(&serde_json::to_vec(&next.profile).unwrap()).into();
        record["images"] = next.profile["images"].clone();
        record["stage"] = "configured".into();
        for file in FILES {
            let data = match file {
                "compose.json" => serde_json::to_vec_pretty(&config).unwrap(),
                "runtime.env" => reader_env(
                    fs::read(self.state.join(file))
                        .map_err(|_| error("Missing runtime settings."))?,
                )?,
                _ => fs::read(self.state.join(file))
                    .map_err(|_| error("Missing native identity."))?,
            };
            fresh_write(&draft.join(file), &data)?;
            record["fileSha256"][file] = sha(&data).into();
        }
        save_record(&draft.join("installation.json"), &record)?;
        self.stopped_source(&source)?;
        fs::rename(&draft, &folder).map_err(|_| error("Could not stage this upgrade."))?;
        let result = (|| -> Result<bool, String> {
            next.validate_saved(&record)?;
            progress("Copying and verifying your workspace…");
            let mut snapshots = Vec::new();
            for key in &keys {
                snapshots.push(next.volume_task(&self.project, key, "fingerprint")?);
            }
            for (index, key) in keys.iter().enumerate() {
                storage_guard(GIB / 2)?;
                let dest = format!("{}_{}", next.project, key);
                if next
                    .docker(&strings(&["volume", "inspect", &dest]), None, 30)?
                    .status
                    .success()
                {
                    return Err(error("Unexpected replacement volume."));
                }
                next.checked(
                    strings(&[
                        "volume",
                        "create",
                        "--label",
                        &format!("{LABEL}={}", source["installationId"].as_str().unwrap()),
                        "--label",
                        &format!("com.docker.compose.project={}", next.project),
                        "--label",
                        &format!("com.docker.compose.volume={key}"),
                        &dest,
                    ]),
                    None,
                    30,
                )?;
                if next.volume_task(&self.project, key, "copy")? != "verified" {
                    return Err(error("Volume verification failed."));
                }
                if index == 0
                    && self.diagnostic_stop_after_bootstrap
                    && self.project.starts_with("camus-native-setup-check-")
                {
                    return Ok(false);
                }
            }
            self.stopped_source(&source)?;
            storage_guard(GIB / 2)?;
            progress("Checking upgraded services…");
            next.compose(
                strings(&["up", "-d", "--no-build", "--pull", "never"]),
                None,
            )?;
            next.wait_ready()?;
            next.complete_inventory(&record)?;
            for (key, snapshot) in keys.iter().zip(snapshots) {
                if snapshot.len() != 64
                    || next.volume_task(&self.project, key, "fingerprint")? != snapshot
                {
                    return Err(error(
                        "The original data changed during upgrade. Close other users and retry.",
                    ));
                }
            }
            self.stopped_source(&source)?;
            record["stage"] = "ready".into();
            save_record(&folder.join("installation.json"), &record)?;
            fs::rename(&folder, self.state.join(READY))
                .map_err(|_| error("Could not activate this upgrade."))?;
            Ok(true)
        })();
        match result {
            Ok(true) => Ok(next.report()),
            Ok(false) => Err(error("Diagnostic interruption after one volume.")),
            Err(message) => {
                next.preserve_failed(&record, &self.state)?;
                Err(message)
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn replacement_preserves_exact_source_profile() {
        let [base, providers] = reviewed_profiles();
        let plain = replacement_profile(&base).unwrap();
        let extra = replacement_profile(&providers).unwrap();
        assert_eq!(plain["optionalProfiles"], Value::Null);
        assert_eq!(
            extra["optionalProfiles"],
            json!(["graph", "light", "matrix"])
        );
        for service in SERVICES {
            assert_eq!(
                plain["images"][service] == extra["images"][service],
                service != "tutor-core-api"
            );
        }
        for key in ["archive", "images", "optionalProfiles"] {
            let mut mixed = base.clone();
            mixed[key] = providers[key].clone();
            assert!(replacement_profile(&mixed).is_err());
        }
        assert!(replacement_profile(&extra).is_err());
    }

    #[test]
    fn legacy_reader_is_additive_and_existing_credentials_are_stable() {
        let original = b"NAME='original'\r\n";
        let result = reader_env(original.to_vec()).unwrap();
        assert!(result.starts_with(original));
        assert_eq!(reader_env(result.clone()).unwrap(), result);
        assert!(reader_env([result.clone(), result].concat()).is_err());
        assert!(reader_env(b"CAMUS_CLASSROOM_SKILLS_KEY=''\n".to_vec()).is_err());
    }
}
