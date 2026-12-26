//! Bounded CLI supervision. Startup must recover when the Docker CLI stalls.
use std::{
    io::{Read, Write},
    process::{Command, Output, Stdio},
    sync::mpsc,
    time::{Duration, Instant},
};

#[derive(Debug, PartialEq, Eq)]
pub enum Failure {
    Start,
    Timeout,
    OutputLimit,
    Read,
}

pub fn run(command: &mut Command, timeout: Duration, max_bytes: usize) -> Result<Output, Failure> {
    run_input(command, timeout, max_bytes, None)
}

pub fn run_input(
    command: &mut Command,
    timeout: Duration,
    max_bytes: usize,
    input: Option<Vec<u8>>,
) -> Result<Output, Failure> {
    command.stdin(if input.is_some() {
        Stdio::piped()
    } else {
        Stdio::null()
    });
    let mut child = command
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| Failure::Start)?;
    if let Some(bytes) = input {
        let mut stdin = child.stdin.take().ok_or(Failure::Read)?;
        std::thread::spawn(move || {
            let _ = stdin.write_all(&bytes);
        });
    }
    let stdout = child.stdout.take().ok_or(Failure::Read)?;
    let (sender, receiver) = mpsc::channel();
    std::thread::spawn(move || {
        let mut bytes = Vec::new();
        let result = stdout.take(max_bytes as u64 + 1).read_to_end(&mut bytes);
        let _ = sender.send(result.map(|_| bytes));
    });
    let deadline = Instant::now() + timeout;
    let mut captured = None;
    loop {
        if captured.is_none() {
            match receiver.try_recv() {
                Ok(Ok(bytes)) if bytes.len() <= max_bytes => captured = Some(bytes),
                Ok(Ok(_)) => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(Failure::OutputLimit);
                }
                Ok(Err(_)) | Err(mpsc::TryRecvError::Disconnected) => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(Failure::Read);
                }
                Err(mpsc::TryRecvError::Empty) => {}
            }
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                let stdout = match captured {
                    Some(bytes) => bytes,
                    None => receiver
                        .recv_timeout(Duration::from_secs(1))
                        .map_err(|_| Failure::Read)?
                        .map_err(|_| Failure::Read)?,
                };
                if stdout.len() > max_bytes {
                    return Err(Failure::OutputLimit);
                }
                return Ok(Output {
                    status,
                    stdout,
                    stderr: Vec::new(),
                });
            }
            Err(_) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(Failure::Read);
            }
            Ok(None) => {}
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            let _ = child.wait();
            return Err(Failure::Timeout);
        }
        std::thread::sleep(Duration::from_millis(20));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn subprocess_fixture() {
        match std::env::var("CAMUS_TEST_SUBPROCESS").as_deref() {
            Ok("sleep") => std::thread::sleep(Duration::from_secs(30)),
            Ok("output") => println!("{}", "x".repeat(65536)),
            _ => {}
        }
    }
    fn fixture(mode: &str) -> Command {
        let mut command = Command::new(std::env::current_exe().unwrap());
        command.args([
            "--exact",
            "process::tests::subprocess_fixture",
            "--nocapture",
        ]);
        command.env("CAMUS_TEST_SUBPROCESS", mode);
        command
    }
    #[test]
    fn hung_startup_process_is_killed_and_reaped() {
        let start = Instant::now();
        assert_eq!(
            run(&mut fixture("sleep"), Duration::from_millis(250), 8192).unwrap_err(),
            Failure::Timeout
        );
        assert!(start.elapsed() < Duration::from_secs(3));
    }
    #[test]
    fn unbounded_cli_output_is_refused() {
        assert_eq!(
            run(&mut fixture("output"), Duration::from_secs(5), 1024).unwrap_err(),
            Failure::OutputLimit
        );
    }
}
