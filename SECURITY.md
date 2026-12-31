# Security policy

ft42 runs code — exercise answers and projects that may belong to someone else —
so isolation is taken seriously. This page explains how to report a problem and
what is already known.

## Reporting a vulnerability

If you find a way for ft42 to write, read or run something outside the working
folder, or to manipulate the terminal of whoever is grading, **do not open a
public issue**. Use GitHub's private channel instead:

- **Security advisories** → *Report a vulnerability*, at
  <https://github.com/cabral-bento/ft42/security/advisories/new>

In that private channel, include if you can:

- what you managed to do (read a file, write outside the folder, etc.);
- the mode it happened in (`ft42 doctor` tells you whether you are **JAILED**
  with `bwrap` or **REDIRECTED** without it);
- a minimal example that reproduces it, using fictitious bait files — **never
  real secrets**.

If that page does not let you write, open a public issue that says only «I have
a security problem to report», and **nothing from the list above**: you will be
told where to send it.

Expected response: an acknowledgement within a few days and a fix or an
explanation once the problem is confirmed.

## Threat model, in two lines

- **With `bwrap` (JAILED):** the system is read-only, only the working folder is
  writable, no network. This is isolation guaranteed by the kernel.
- **Without `bwrap` (REDIRECTED):** there is a pattern-based safety net, but it
  **is not a boundary** — whoever wants to escape, escapes. Install
  `bubblewrap` for real isolation.

The log of attacks already carried out against ft42 itself, and of what was
fixed, is in [`docs/SECURITY-FINDINGS.md`](docs/SECURITY-FINDINGS.md).

## What ft42 never does

- It sends nothing off your machine: there is no telemetry and no network.
- Your progress lives in `~/.ft42/`, never in the repository.
