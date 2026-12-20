//! ft42-jail — Phase 1: the execution supervisor.
//!
//! Runs ONE command with resource limits, a timeout and an output cap, in its
//! own session so the timeout kills the whole process group. It is a drop-in
//! for the core of `ft42.core.runner.run`: the Python caller still builds the
//! command (including any `bwrap` wrapper), the environment and the stdin, and
//! reads back the captured streams and the exit status.
//!
//! It does NOT isolate yet — namespaces, read-only mounts and seccomp are later
//! phases. On a system without this binary, Python keeps using its own path.
//!
//! Contract:
//!   ft42-jail --cwd DIR --timeout-ms N --out-cap BYTES
//!             [--mem BYTES] [--fsize BYTES]
//!             --stdout FILE --stderr FILE -- CMD ARGS...
//!   - the child inherits THIS process's environment (the caller sets it);
//!   - this process's stdin is forwarded to the child;
//!   - the child's stdout/stderr are captured, each capped at --out-cap, and
//!     written to the two files;
//!   - a single JSON object is printed to stdout:
//!       {"exit":<int|null>,"signal":<int|null>,
//!        "timed_out":<bool>,"overflow":<bool>,"spawn_error":<bool>}

use std::fs;
use std::io::{Read, Write};
use std::os::unix::process::{CommandExt, ExitStatusExt};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

struct Args {
    cwd: Option<String>,
    timeout_ms: u64,
    out_cap: usize,
    mem: Option<u64>,
    fsize: Option<u64>,
    stdout_file: String,
    stderr_file: String,
    cmd: Vec<String>,
}

fn fail(msg: &str) -> ! {
    eprintln!("ft42-jail: {msg}");
    std::process::exit(2);
}

fn parse() -> Args {
    let mut a = Args {
        cwd: None,
        timeout_ms: 0,
        out_cap: 0,
        mem: None,
        fsize: None,
        stdout_file: String::new(),
        stderr_file: String::new(),
        cmd: Vec::new(),
    };
    let mut it = std::env::args().skip(1);
    let mut want = |it: &mut dyn Iterator<Item = String>, name: &str| -> String {
        it.next().unwrap_or_else(|| fail(&format!("{name} needs a value")))
    };
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "--cwd" => a.cwd = Some(want(&mut it, "--cwd")),
            "--timeout-ms" => {
                a.timeout_ms = want(&mut it, "--timeout-ms")
                    .parse()
                    .unwrap_or_else(|_| fail("--timeout-ms must be an integer"))
            }
            "--out-cap" => {
                a.out_cap = want(&mut it, "--out-cap")
                    .parse()
                    .unwrap_or_else(|_| fail("--out-cap must be an integer"))
            }
            "--mem" => {
                a.mem = Some(
                    want(&mut it, "--mem")
                        .parse()
                        .unwrap_or_else(|_| fail("--mem must be an integer")),
                )
            }
            "--fsize" => {
                a.fsize = Some(
                    want(&mut it, "--fsize")
                        .parse()
                        .unwrap_or_else(|_| fail("--fsize must be an integer")),
                )
            }
            "--stdout" => a.stdout_file = want(&mut it, "--stdout"),
            "--stderr" => a.stderr_file = want(&mut it, "--stderr"),
            "--" => {
                a.cmd = it.by_ref().collect();
                break;
            }
            other => fail(&format!("unknown argument: {other}")),
        }
    }
    if a.cmd.is_empty() {
        fail("no command after --");
    }
    if a.stdout_file.is_empty() || a.stderr_file.is_empty() {
        fail("--stdout and --stderr are required");
    }
    a
}

/// Set one rlimit (soft = hard) in the forked child, before exec.
fn set_rlimit(resource: libc::__rlimit_resource_t, value: Option<u64>) -> std::io::Result<()> {
    if let Some(v) = value {
        let lim = libc::rlimit {
            rlim_cur: v as libc::rlim_t,
            rlim_max: v as libc::rlim_t,
        };
        // SAFETY: a single syscall with a valid pointer; no allocation.
        if unsafe { libc::setrlimit(resource, &lim) } != 0 {
            return Err(std::io::Error::last_os_error());
        }
    }
    Ok(())
}

/// Reader thread: copy a pipe into a shared buffer, capped. On reaching the cap
/// it sets `overflow` and stops (the supervisor then kills the group).
fn drain<R: Read + Send + 'static>(
    mut pipe: R,
    buf: Arc<Mutex<Vec<u8>>>,
    cap: usize,
    overflow: Arc<AtomicBool>,
) -> std::thread::JoinHandle<()> {
    std::thread::spawn(move || {
        let mut chunk = [0u8; 65536];
        loop {
            match pipe.read(&mut chunk) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    let mut b = buf.lock().unwrap();
                    if b.len() < cap {
                        let room = cap - b.len();
                        b.extend_from_slice(&chunk[..n.min(room)]);
                    }
                    if b.len() >= cap {
                        overflow.store(true, Ordering::SeqCst);
                        break;
                    }
                }
            }
        }
    })
}

/// SIGTERM then SIGKILL the whole group (negative pid). The child is a session
/// leader (setsid in pre_exec), so its pgid equals its pid.
fn kill_group(child: &mut Child) {
    let pid = child.id() as libc::pid_t;
    for sig in [libc::SIGTERM, libc::SIGKILL] {
        // SAFETY: kill with a group target; errors (already gone) are ignored.
        unsafe { libc::kill(-pid, sig) };
        let deadline = Instant::now() + Duration::from_secs(2);
        while Instant::now() < deadline {
            if let Ok(Some(_)) = child.try_wait() {
                return;
            }
            std::thread::sleep(Duration::from_millis(5));
        }
    }
    let _ = child.wait();
}

fn main() {
    let a = parse();

    let mut cmd = Command::new(&a.cmd[0]);
    cmd.args(&a.cmd[1..]);
    if let Some(dir) = &a.cwd {
        cmd.current_dir(dir);
    }
    cmd.stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());

    let (mem, fsize) = (a.mem, a.fsize);
    // SAFETY: pre_exec runs in the child between fork and exec. It only calls
    // setsid and setrlimit (async-signal-safe) and allocates nothing.
    unsafe {
        cmd.pre_exec(move || {
            // New session => own process group, so the timeout kills the group.
            // Ignore EPERM: a process that is already a group leader is fine.
            libc::setsid();
            set_rlimit(libc::RLIMIT_AS, mem)?;
            set_rlimit(libc::RLIMIT_FSIZE, fsize)?;
            Ok(())
        });
    }

    let mut child = match cmd.spawn() {
        Ok(c) => c,
        Err(e) => {
            let _ = fs::write(&a.stdout_file, b"");
            let _ = fs::write(&a.stderr_file, e.to_string().as_bytes());
            println!(
                "{{\"exit\":127,\"signal\":null,\"timed_out\":false,\"overflow\":false,\"spawn_error\":true}}"
            );
            return;
        }
    };

    let out_buf = Arc::new(Mutex::new(Vec::<u8>::new()));
    let err_buf = Arc::new(Mutex::new(Vec::<u8>::new()));
    let overflow = Arc::new(AtomicBool::new(false));

    // Forward our stdin to the child, then close it (EOF).
    if let Some(mut sin) = child.stdin.take() {
        std::thread::spawn(move || {
            let mut input = Vec::new();
            if std::io::stdin().read_to_end(&mut input).is_ok() {
                let _ = sin.write_all(&input);
            }
            // sin dropped here -> child sees EOF.
        });
    }

    let out_handle = drain(
        child.stdout.take().expect("piped"),
        Arc::clone(&out_buf),
        a.out_cap,
        Arc::clone(&overflow),
    );
    let err_handle = drain(
        child.stderr.take().expect("piped"),
        Arc::clone(&err_buf),
        a.out_cap,
        Arc::clone(&overflow),
    );

    let start = Instant::now();
    let budget = Duration::from_millis(a.timeout_ms);
    let mut timed_out = false;
    let status;
    loop {
        match child.try_wait() {
            Ok(Some(s)) => {
                status = Some(s);
                break;
            }
            Ok(None) => {
                if overflow.load(Ordering::SeqCst) {
                    kill_group(&mut child);
                    status = child.try_wait().ok().flatten();
                    break;
                }
                if start.elapsed() >= budget {
                    timed_out = true;
                    kill_group(&mut child);
                    status = child.try_wait().ok().flatten();
                    break;
                }
                std::thread::sleep(Duration::from_millis(5));
            }
            Err(_) => {
                status = None;
                break;
            }
        }
    }

    // The pipes are closed now; the readers finish.
    let _ = out_handle.join();
    let _ = err_handle.join();

    let _ = fs::write(&a.stdout_file, &*out_buf.lock().unwrap());
    let _ = fs::write(&a.stderr_file, &*err_buf.lock().unwrap());

    let overflowed = overflow.load(Ordering::SeqCst);
    let (exit_code, sig) = match status {
        Some(s) => (s.code(), s.signal()),
        None => (None, None),
    };
    let j = |v: Option<i32>| v.map(|n| n.to_string()).unwrap_or_else(|| "null".into());
    println!(
        "{{\"exit\":{},\"signal\":{},\"timed_out\":{},\"overflow\":{},\"spawn_error\":false}}",
        j(exit_code),
        j(sig),
        timed_out,
        overflowed,
    );
}
