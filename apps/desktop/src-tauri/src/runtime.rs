use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    time::Duration,
};

// WKWebView uses the macOS resolver, which does not synthesize *.localhost.
// A packaged runtime explicitly serves the same workspace at localhost.
#[cfg(target_os = "macos")]
pub const RUNTIME_URL: &str = "http://localhost:8081/";
#[cfg(not(target_os = "macos"))]
pub const RUNTIME_URL: &str = "http://shell.localhost:8081/";
#[cfg(target_os = "macos")]
pub const DIAGNOSTIC_URL: &str = "http://localhost:18105/";
#[cfg(not(target_os = "macos"))]
pub const DIAGNOSTIC_URL: &str = "http://shell.localhost:18105/";
pub const PROJECT: &str = "merge-kit-local-owner";

pub fn validate_health(response: &[u8]) -> bool {
    let Some(split) = response.windows(4).position(|s| s == b"\r\n\r\n") else {
        return false;
    };
    let Ok(headers) = std::str::from_utf8(&response[..split]) else {
        return false;
    };
    if headers
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        != Some("200")
    {
        return false;
    }
    let Ok(body) = serde_json::from_slice::<serde_json::Value>(&response[split + 4..]) else {
        return false;
    };
    body["status"] == "ok" && body["identityMode"] == "explicit-single-local-owner"
}

pub fn ready() -> bool {
    ready_at(&RUNTIME_URL.parse().unwrap())
}

pub fn ready_at(origin: &tauri::Url) -> bool {
    let address: SocketAddr = format!(
        "127.0.0.1:{}",
        origin.port_or_known_default().unwrap_or(8081)
    )
    .parse()
    .unwrap();
    let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_secs(2)) else {
        return false;
    };
    let _ = stream.set_read_timeout(Some(Duration::from_secs(3)));
    let _ = stream.set_write_timeout(Some(Duration::from_secs(3)));
    let request = format!(
        "GET /gateway/health HTTP/1.1\r\nHost: {}:{}\r\nConnection: close\r\n\r\n",
        origin.host_str().unwrap(),
        origin.port_or_known_default().unwrap()
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }
    let mut response = Vec::new();
    if stream.take(32768).read_to_end(&mut response).is_err() || response.len() == 32768 {
        return false;
    }
    validate_health(&response)
}

pub fn stopped_containers(output: &str) -> Result<Vec<String>, &'static str> {
    let mut ids = Vec::new();
    let mut services = std::collections::BTreeSet::new();
    for line in output.lines() {
        let fields: Vec<&str> = line.split('|').collect();
        if fields.len() != 3
            || !(12..=64).contains(&fields[0].len())
            || !fields[0].bytes().all(|c| c.is_ascii_hexdigit())
        {
            return Err("The learning-service inventory could not be verified.");
        }
        if !services.insert(fields[1]) {
            return Err("More than one learning-service instance was found.");
        }
        if fields[2] == "exited" || fields[2] == "created" {
            ids.push(fields[0].to_owned());
        }
    }
    if services.len() > 32
        || ![
            "gateway",
            "shell",
            "caddy",
            "classroom",
            "tutor-core-api",
            "tutor-core-web",
        ]
        .iter()
        .all(|s| services.contains(s))
    {
        return Err(
            "The learning services are not installed yet. Follow the setup guide, then try again.",
        );
    }
    Ok(ids)
}

pub fn external_url(url: &tauri::Url) -> bool {
    matches!(url.scheme(), "https" | "http" | "mailto")
        && url.username().is_empty()
        && url.password().is_none()
}

pub fn first_party(url: &tauri::Url) -> bool {
    url.scheme() == "http"
        && url.host_str() == RUNTIME_URL.parse::<tauri::Url>().unwrap().host_str()
        && url.port_or_known_default() == Some(8081)
        && url.username().is_empty()
        && url.password().is_none()
}

pub fn trusted_setup(url: &tauri::Url) -> bool {
    url.username().is_empty()
        && url.password().is_none()
        && url.port().is_none()
        && url.query().is_none()
        && url.fragment().is_none()
        && matches!(url.path(), "" | "/" | "/index.html")
        && ((url.scheme() == "tauri" && url.host_str() == Some("localhost"))
            || (matches!(url.scheme(), "http" | "https")
                && url.host_str() == Some("tauri.localhost")))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_a_real_successful_local_service_is_ready() {
        let body = br#"{"status":"ok","identityMode":"explicit-single-local-owner"}"#;
        let mut good = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n".to_vec();
        good.extend(body);
        assert!(validate_health(&good));
        assert!(!validate_health(b"HTTP/1.1 503 Unavailable\r\n\r\n{}"));
        assert!(!validate_health(body));
        assert!(!validate_health(b"HTTP/1.1 200 OK\r\n\r\n<html>ok</html>"));
    }
    #[test]
    fn only_the_canonical_loopback_app_can_navigate_in_the_main_window() {
        assert!(first_party(&RUNTIME_URL.parse().unwrap()));
        for url in [
            "https://shell.localhost:8081/",
            "http://shell.localhost.evil.test:8081/",
            "http://shell.localhost:8082/",
            "file:///etc/passwd",
            "http://u:p@shell.localhost:8081/",
        ] {
            assert!(!first_party(&url.parse().unwrap()));
        }
        for url in [
            "file:///tmp/x",
            "javascript:alert(1)",
            "data:text/html,test",
            "https://u:p@example.test/",
        ] {
            assert!(!external_url(&url.parse().unwrap()));
        }
    }
    #[test]
    fn setup_commands_require_the_exact_bundled_page() {
        for url in [
            "tauri://localhost/index.html",
            "http://tauri.localhost/",
            "https://tauri.localhost/index.html",
        ] {
            assert!(trusted_setup(&url.parse().unwrap()));
        }
        for url in [
            "http://tauri.localhost:8081/",
            "http://user@tauri.localhost/",
            "http://tauri.localhost/remote.html",
            "http://tauri.localhost/?proxy=1",
            "https://tauri.localhost.evil.test/",
            "http://shell.localhost:8081/",
        ] {
            assert!(!trusted_setup(&url.parse().unwrap()));
        }
    }
    #[test]
    fn starts_only_stopped_ids_from_a_complete_existing_inventory() {
        let services = [
            "gateway",
            "shell",
            "caddy",
            "classroom",
            "tutor-core-api",
            "tutor-core-web",
        ];
        let rows: Vec<_> = services
            .iter()
            .enumerate()
            .map(|(i, s)| {
                format!(
                    "{:012x}|{}|{}",
                    i + 1,
                    s,
                    if i == 0 { "exited" } else { "running" }
                )
            })
            .collect();
        assert_eq!(
            stopped_containers(&rows.join("\n")).unwrap(),
            vec!["000000000001"]
        );
        assert!(stopped_containers("0123456789ab|gateway|exited").is_err());
        assert!(stopped_containers("x; command|gateway|exited").is_err());
        assert!(stopped_containers(&(rows.join("\n") + "\n0123456789ab|gateway|exited")).is_err());
    }
}
