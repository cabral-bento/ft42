//! ft42-jail — the execution core: supervisor (Phase 1) and sandbox builder
//! (Phase 2).
//!
//! Two modes, chosen by whether `--jail` appears in the arguments:
//!
//! **Supervise mode** (no `--jail`). Runs ONE command with resource limits, a
//! timeout and an output cap, in its own session so the timeout kills the whole
//! process group. The Python caller builds the command, the environment and the
//! stdin, and reads back the captured streams and the exit status.
//!
//!   ft42-jail --cwd DIR --timeout-ms N --max-output BYTES
//!             [--max-memory BYTES] [--max-file-size BYTES]
//!             --stdout-file FILE --stderr-file FILE -- CMD ARGS...
//!   - the child inherits THIS process's environment (the caller sets it);
//!   - this process's stdin is forwarded to the child;
//!   - the child's stdout/stderr are captured, each capped at --max-output, and
//!     written to the two files;
//!   - a single JSON object is printed to stdout:
//!       {"exit":<int|null>,"signal":<int|null>,
//!        "timed_out":<bool>,"overflow":<bool>,"spawn_error":<bool>}
//!
//! **Jail mode** (`--jail`). Builds the kernel-isolation command around CMD and
//! `exec`s it, replacing itself. The isolation INVARIANTS live here, in the
//! compiled core, not in Python: the read-only system paths, `/proc`, `/dev`, a
//! `/tmp` tmpfs, `--unshare-all` (no network, pids or IPC), `--die-with-parent`
//! and `--new-session`. Python only states the variable mounts. The boundary
//! itself is still `bwrap`: on modern Ubuntu an arbitrary binary cannot open an
//! unprivileged user namespace (AppArmor allows it only to binaries that ship a
//! profile, which bwrap has), so re-implementing it would be a portability
//! regression, not a gain.
//!
//!   ft42-jail --jail [--bwrap PATH] [--seccomp] [--clearenv]
//!             [--ro DIR]... [--ro-bind SRC DST]... [--rw DIR]...
//!             [--chdir DIR] [--setenv K=V]... -- CMD ARGS...
//!
//! With `--clearenv` the sandbox starts from an empty environment and gets only
//! the `--setenv` variables, so nothing from the caller leaks in.
//!
//! With `--seccomp` it also hands bwrap a classic-BPF filter (on by
//! default from the Python side, `FT42_SECCOMP=0` opts out) that denies a few
//! syscalls no exercise needs. See the crate README.
//!
//! In normal use a supervise-mode ft42-jail wraps a jail-mode one, so one
//! process applies the limits/timeout and the other (after exec: bwrap) is the
//! sandbox: ft42-jail(limits) -> ft42-jail(--jail) -> bwrap -> CMD. On a system
//! without this binary, Python keeps using its own path (it builds bwrap
//! itself, or falls back to its pattern screen when there is no bwrap).

use std::fs;
use std::io::{Read, Write};
use std::os::unix::process::{CommandExt, ExitStatusExt};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// System paths the sandboxed command needs to see, read-only. Kept in step
/// with `ft42.core.jail._SYSTEM_PATHS` (the Python fallback uses the same list).
const SYSTEM_PATHS: [&str; 7] = ["/usr", "/etc", "/bin", "/sbin", "/lib", "/lib32", "/lib64"];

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
    let want = |it: &mut dyn Iterator<Item = String>, name: &str| -> String {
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
            "--max-output" => {
                a.out_cap = want(&mut it, "--max-output")
                    .parse()
                    .unwrap_or_else(|_| fail("--max-output must be an integer"))
            }
            "--max-memory" => {
                a.mem = Some(
                    want(&mut it, "--max-memory")
                        .parse()
                        .unwrap_or_else(|_| fail("--max-memory must be an integer")),
                )
            }
            "--max-file-size" => {
                a.fsize = Some(
                    want(&mut it, "--max-file-size")
                        .parse()
                        .unwrap_or_else(|_| fail("--max-file-size must be an integer")),
                )
            }
            "--stdout-file" => a.stdout_file = want(&mut it, "--stdout-file"),
            "--stderr-file" => a.stderr_file = want(&mut it, "--stderr-file"),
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
        fail("--stdout-file and --stderr-file are required");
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

// --- seccomp (on by default; FT42_SECCOMP=0 opts out) -----------------------
//
// A classic-BPF blocklist, passed to bwrap's `--seccomp FD`. bwrap applies it to
// the sandboxed process only (after its own mount/pivot_root setup), so it never
// trips bwrap itself. Default action is ALLOW; a short list of syscalls that no
// 42 exercise legitimately uses returns EPERM (it does NOT kill — a program that
// probes the syscall sees the error and carries on, which keeps false positives
// out). On a non-x86_64 arch the filter is a no-op (ALLOW), so it never misfires
// on numbers that would mean something else.

const BPF_LD_W_ABS: u16 = 0x00 | 0x00 | 0x20;
const BPF_JEQ_K: u16 = 0x05 | 0x10 | 0x00;
const BPF_RET_K: u16 = 0x06 | 0x00;
const AUDIT_ARCH_X86_64: u32 = 0xC000_003E;
const SECCOMP_RET_ALLOW: u32 = 0x7fff_0000;
const SECCOMP_RET_ERRNO_EPERM: u32 = 0x0005_0000 | (libc::EPERM as u32 & 0xffff);

/// One `struct sock_filter { u16 code; u8 jt; u8 jf; u32 k; }`, little-endian.
fn insn(code: u16, jt: u8, jf: u8, k: u32) -> [u8; 8] {
    let mut b = [0u8; 8];
    b[0..2].copy_from_slice(&code.to_le_bytes());
    b[2] = jt;
    b[3] = jf;
    b[4..8].copy_from_slice(&k.to_le_bytes());
    b
}

/// The BPF program bytes for the blocklist.
fn seccomp_program() -> Vec<u8> {
    // Clearly-dangerous, never needed by a student's shell/C/Python answer:
    // mounting, kernel modules, kexec, bpf/perf, keyrings, the clock.
    //
    // NOT ptrace: AddressSanitizer's LeakSanitizer uses PTRACE_ATTACH for its
    // stop-the-world leak scan, and ft42 grades memory with ASan. Blocking it
    // would make a leak go undetected — a false PASS, the one unacceptable
    // outcome. The pid namespace already confines ptrace to the exercise's own
    // processes, so there is nothing to gain by blocking it here.
    let blocked: [libc::c_long; 19] = [
        libc::SYS_mount,
        libc::SYS_umount2,
        libc::SYS_pivot_root,
        libc::SYS_swapon,
        libc::SYS_swapoff,
        libc::SYS_reboot,
        libc::SYS_init_module,
        libc::SYS_finit_module,
        libc::SYS_delete_module,
        libc::SYS_kexec_load,
        libc::SYS_kexec_file_load,
        libc::SYS_bpf,
        libc::SYS_perf_event_open,
        libc::SYS_add_key,
        libc::SYS_request_key,
        libc::SYS_keyctl,
        libc::SYS_settimeofday,
        libc::SYS_clock_settime,
        libc::SYS_adjtimex,
    ];
    let mut v: Vec<u8> = Vec::new();
    let mut push = |x: [u8; 8]| v.extend_from_slice(&x);
    // A = arch (offset 4 in struct seccomp_data); if not x86_64, allow everything.
    push(insn(BPF_LD_W_ABS, 0, 0, 4));
    push(insn(BPF_JEQ_K, 1, 0, AUDIT_ARCH_X86_64));
    push(insn(BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW));
    // A = nr (offset 0).
    push(insn(BPF_LD_W_ABS, 0, 0, 0));
    for nr in blocked {
        // if nr == blocked: fall through to the EPERM return; else skip it.
        push(insn(BPF_JEQ_K, 0, 1, nr as u32));
        push(insn(BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO_EPERM));
    }
    push(insn(BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW));
    v
}

/// Write the BPF program to a pipe and return the read fd (with FD_CLOEXEC
/// cleared, so it survives the exec into bwrap). bwrap reads the program from
/// this fd. The program is ~170 bytes, well under the pipe buffer, so the write
/// never blocks.
fn seccomp_fd() -> libc::c_int {
    let prog = seccomp_program();
    let mut fds = [0 as libc::c_int; 2];
    // SAFETY: fds is a valid 2-element array for pipe().
    if unsafe { libc::pipe(fds.as_mut_ptr()) } != 0 {
        fail("seccomp: pipe failed");
    }
    let (rfd, wfd) = (fds[0], fds[1]);
    let mut off = 0usize;
    while off < prog.len() {
        // SAFETY: writing prog.len()-off bytes from a valid slice to wfd.
        let n = unsafe {
            libc::write(
                wfd,
                prog[off..].as_ptr() as *const libc::c_void,
                prog.len() - off,
            )
        };
        if n <= 0 {
            fail("seccomp: write failed");
        }
        off += n as usize;
    }
    // SAFETY: closing the write end gives bwrap EOF after the program; clearing
    // CLOEXEC on the read end keeps it open across exec.
    unsafe {
        libc::close(wfd);
        let fl = libc::fcntl(rfd, libc::F_GETFD);
        if fl >= 0 {
            libc::fcntl(rfd, libc::F_SETFD, fl & !libc::FD_CLOEXEC);
        }
    }
    rfd
}

/// Jail mode: build the `bwrap` isolation command around CMD and `exec` it.
/// Never returns on success (the process image becomes bwrap). On failure to
/// exec bwrap it exits 127, which the supervising parent reports as the child's
/// exit code.
fn jail_exec() -> ! {
    let mut bwrap = String::from("bwrap");
    let mut ro: Vec<String> = Vec::new();
    let mut ro_at: Vec<(String, String)> = Vec::new();
    let mut rw: Vec<String> = Vec::new();
    let mut chdir: Option<String> = None;
    let mut setenvs: Vec<(String, String)> = Vec::new();
    let mut seccomp = false;
    let mut clearenv = false;
    let mut cmd: Vec<String> = Vec::new();

    let mut it = std::env::args().skip(1);
    let want = |it: &mut dyn Iterator<Item = String>, name: &str| -> String {
        it.next().unwrap_or_else(|| fail(&format!("{name} needs a value")))
    };
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "--jail" => {}
            "--seccomp" => seccomp = true,
            "--clearenv" => clearenv = true,
            "--bwrap" => bwrap = want(&mut it, "--bwrap"),
            "--ro" => ro.push(want(&mut it, "--ro")),
            "--ro-bind" => {
                let src = want(&mut it, "--ro-bind");
                let dst = want(&mut it, "--ro-bind");
                ro_at.push((src, dst));
            }
            "--rw" => rw.push(want(&mut it, "--rw")),
            "--chdir" => chdir = Some(want(&mut it, "--chdir")),
            "--setenv" => {
                let kv = want(&mut it, "--setenv");
                match kv.split_once('=') {
                    Some((k, v)) => setenvs.push((k.to_string(), v.to_string())),
                    None => fail("--setenv needs K=V"),
                }
            }
            "--" => {
                cmd = it.by_ref().collect();
                break;
            }
            other => fail(&format!("unknown jail argument: {other}")),
        }
    }
    if cmd.is_empty() {
        fail("no command after -- in jail mode");
    }

    let mut argv: Vec<String> = Vec::new();
    // Read-only system. A symlink (e.g. /bin -> usr/bin on Ubuntu) is recreated
    // as a symlink; a real directory is bound read-only. `exists()` follows the
    // link, so a dangling one is skipped — same rule as the Python fallback.
    for p in SYSTEM_PATHS {
        let path = Path::new(p);
        if !path.exists() {
            continue;
        }
        let is_link = fs::symlink_metadata(path)
            .map(|m| m.file_type().is_symlink())
            .unwrap_or(false);
        if is_link {
            if let Ok(target) = fs::read_link(path) {
                argv.push("--symlink".into());
                argv.push(target.to_string_lossy().into_owned());
                argv.push(p.to_string());
            }
        } else {
            argv.push("--ro-bind".into());
            argv.push(p.to_string());
            argv.push(p.to_string());
        }
    }
    argv.extend(["--proc".into(), "/proc".into()]);
    argv.extend(["--dev".into(), "/dev".into()]);
    // tmpfs on /tmp BEFORE any --ro-bind that targets /tmp (e.g. the answer
    // script bound to /tmp/resposta.sh), so the bind lands on the tmpfs.
    argv.extend(["--tmpfs".into(), "/tmp".into()]);
    for r in &ro {
        argv.push("--ro-bind".into());
        argv.push(r.clone());
        argv.push(r.clone());
    }
    for (src, dst) in &ro_at {
        argv.push("--ro-bind".into());
        argv.push(src.clone());
        argv.push(dst.clone());
    }
    // The ONLY writable things.
    for w in &rw {
        argv.push("--bind".into());
        argv.push(w.clone());
        argv.push(w.clone());
    }
    if let Some(d) = &chdir {
        argv.push("--chdir".into());
        argv.push(d.clone());
    }
    // Wipe the inherited environment BEFORE re-setting it, so nothing from the
    // caller (tokens, LD_PRELOAD, an SSH agent socket) reaches the sandbox. The
    // --setenv entries below are the whole environment the command gets.
    if clearenv {
        argv.push("--clearenv".into());
    }
    for (k, v) in &setenvs {
        argv.push("--setenv".into());
        argv.push(k.clone());
        argv.push(v.clone());
    }
    argv.push("--unshare-all".into()); // no network, no pids, no system IPC
    argv.push("--die-with-parent".into()); // the supervisor dies, this dies too
    argv.push("--new-session".into()); // prevents terminal injection tricks
    if seccomp {
        // bwrap applies the filter to the sandboxed process, after its own setup.
        let fd = seccomp_fd();
        argv.push("--seccomp".into());
        argv.push(fd.to_string());
    }
    argv.extend(cmd);

    // exec replaces this process with bwrap, keeping pid, pgid (the supervisor
    // put us in our own session) and the inherited rlimits and environment.
    let err = Command::new(&bwrap).args(&argv).exec();
    eprintln!("ft42-jail: could not exec {bwrap}: {err}");
    std::process::exit(127);
}

fn main() {
    // Jail mode is a distinct, exec-only path; it never falls through to the
    // supervisor below. It is selected by the FIRST argument being `--jail`, so
    // a supervisor whose wrapped command happens to contain `--jail` (after its
    // own `--`) is not mistaken for it.
    if std::env::args().nth(1).as_deref() == Some("--jail") {
        jail_exec();
    }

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
