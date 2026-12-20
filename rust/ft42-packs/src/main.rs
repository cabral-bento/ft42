//! ft42-packs — the native pack parser.
//!
//! Reads an exercise TOML file and prints, on stdout, the parsed exercises as a
//! JSON array. It reproduces the mapping and validation of the Python loaders
//! (`ft42.core.shellpack` and friends): the ft42-specific part — which fields
//! are required, their types, the defaults — not just the raw TOML read.
//!
//! It is a drop-in for the TOML loaders: on success it prints JSON and exits 0;
//! on ANY problem (bad TOML, a missing or wrong-typed field) it exits non-zero
//! and prints nothing useful, and the Python caller falls back to its own
//! `tomllib` path, which re-validates and raises the exact author-facing error.
//! A parity test over every shipped pack file guards the two against drift.
//!
//! Usage:
//!   ft42-packs shell FILE     # shell exercises -> JSON array
//!
//! (c and make come in later phases; the schemas are close.)

use std::process::exit;

use serde_json::{json, Value as J};
use toml::Value as T;

/// A validation/parse problem. The text is for a human reading stderr while
/// debugging; the contract is the exit code, since Python falls back on it.
type R<X> = Result<X, String>;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [kind, file] if kind == "shell" => match parse_shell_file(file) {
            Ok(list) => {
                println!("{}", J::Array(list));
            }
            Err(e) => {
                eprintln!("ft42-packs: {e}");
                exit(1);
            }
        },
        _ => {
            eprintln!("usage: ft42-packs shell FILE");
            exit(2);
        }
    }
}

fn parse_shell_file(path: &str) -> R<Vec<J>> {
    let text = std::fs::read_to_string(path).map_err(|e| format!("read {path}: {e}"))?;
    let doc: T = text.parse::<T>().map_err(|e| format!("toml: {e}"))?;
    parse_shell(&doc)
}

fn parse_shell(doc: &T) -> R<Vec<J>> {
    // `exercise` absent -> empty list (matches `data.get("exercise", [])`).
    let entries = match doc.get("exercise") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'exercise' must be an array of tables".into()),
    };
    let mut out = Vec::with_capacity(entries.len());
    for entry in entries {
        let e = entry.as_table().ok_or("exercise must be a table")?;
        out.push(shell_exercise(e)?);
    }
    Ok(out)
}

fn shell_exercise(e: &toml::Table) -> R<J> {
    // id: a non-empty string (Python checks `not identifier`, i.e. empty, not
    // stripped — so whitespace counts as present).
    let id = match e.get("id") {
        Some(T::String(s)) if !s.is_empty() => s.clone(),
        _ => return Err("'id' is missing".into()),
    };
    // level: an integer 0..=5 (a TOML boolean is a different variant, so the
    // `isinstance(bool)` guard is automatic).
    let level = match e.get("level") {
        Some(T::Integer(n)) if (0..=5).contains(n) => *n,
        _ => return Err(format!("{id}: 'level' must be an integer 0..5")),
    };
    // case: a non-empty array of tables.
    let raw_cases = match e.get("case") {
        Some(T::Array(a)) if !a.is_empty() => a,
        _ => return Err(format!("{id}: needs at least one [[exercise.case]]")),
    };
    let mut cases = Vec::with_capacity(raw_cases.len());
    for c in raw_cases {
        let ct = c.as_table().ok_or_else(|| format!("{id}: a case must be a table"))?;
        cases.push(shell_case(ct)?);
    }

    Ok(json!({
        "id": id,
        "title": req_str(e, "title")?,
        "level": level,
        "statement": req_str(e, "statement")?,
        "solution": req_str(e, "solution")?,
        "explanation": opt_str(e, "explanation")?,
        "cases": cases,
        "teaches": str_list(e, "teaches", &[])?,
        "requires": str_list(e, "requires", &[])?,
        "hints": str_list(e, "hints", &[])?,
        "reveal_after": opt_int(e, "reveal_after", 3)?,
    }))
}

fn shell_case(c: &toml::Table) -> R<J> {
    Ok(json!({
        "setup": opt_str(c, "setup")?,
        "args": str_list(c, "args", &[])?,
        "stdin": opt_str(c, "stdin")?,
        "compare": str_list(c, "compare", &["stdout", "status"])?,
        "name": opt_str(c, "name")?,
        "timeout": opt_float(c, "timeout", 10.0)?,
    }))
}

// --- field helpers, mirroring shellpack._text / _tuple -----------------------

/// A required string: present, a string, and non-empty after strip.
fn req_str(t: &toml::Table, key: &str) -> R<String> {
    match t.get(key) {
        Some(T::String(s)) if !s.trim().is_empty() => Ok(s.clone()),
        Some(T::String(_)) | None => Err(format!("'{key}' is missing")),
        Some(_) => Err(format!("'{key}' must be text")),
    }
}

/// An optional string: absent -> ""; present must be a string (unstripped).
fn opt_str(t: &toml::Table, key: &str) -> R<String> {
    match t.get(key) {
        None => Ok(String::new()),
        Some(T::String(s)) => Ok(s.clone()),
        Some(_) => Err(format!("'{key}' must be text")),
    }
}

/// An optional list of strings: absent -> default; else every item a string.
fn str_list(t: &toml::Table, key: &str, default: &[&str]) -> R<Vec<String>> {
    match t.get(key) {
        None => Ok(default.iter().map(|s| s.to_string()).collect()),
        Some(T::Array(a)) => {
            let mut out = Vec::with_capacity(a.len());
            for v in a {
                match v {
                    T::String(s) => out.push(s.clone()),
                    _ => return Err(format!("'{key}' must be a list of text")),
                }
            }
            Ok(out)
        }
        Some(_) => Err(format!("'{key}' must be a list of text")),
    }
}

/// An optional integer with a default (Python `int(entry.get(key, default))`).
fn opt_int(t: &toml::Table, key: &str, default: i64) -> R<i64> {
    match t.get(key) {
        None => Ok(default),
        Some(T::Integer(n)) => Ok(*n),
        Some(_) => Err(format!("'{key}' must be an integer")),
    }
}

/// An optional float with a default (Python `float(entry.get(key, default))`),
/// accepting an integer too (`float(5)` -> 5.0).
fn opt_float(t: &toml::Table, key: &str, default: f64) -> R<f64> {
    match t.get(key) {
        None => Ok(default),
        Some(T::Float(f)) => Ok(*f),
        Some(T::Integer(n)) => Ok(*n as f64),
        Some(_) => Err(format!("'{key}' must be a number")),
    }
}
