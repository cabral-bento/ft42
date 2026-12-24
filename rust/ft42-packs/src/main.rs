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
//!   ft42-packs shell-2 FILE   # the same, with the fields that came later; the
//!                             # file says `format = "shell-2"`. Also make-2.
//!   ft42-packs c FILE         # C (exam) exercises -> JSON array; also c-2
//!   ft42-packs make FILE      # Makefile exercises -> JSON array
//!   ft42-packs concepts FILE  # curriculum concepts -> JSON array
//!   ft42-packs items FILE     # curriculum items -> JSON array
//!   ft42-packs library CONCEPT LANG   # a library page (text on stdin) -> JSON object
//!   ft42-packs i18n DIR       # a language's translations -> JSON object {id: entry}
//!   ft42-packs curriculum     # {concepts,items} JSON on stdin -> {order} (validated)

use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashMap};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::exit;

use serde_json::{json, Value as J};
use toml::Value as T;

/// A validation/parse problem. The text is for a human reading stderr while
/// debugging; the contract is the exit code, since Python falls back on it.
type R<X> = Result<X, String>;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let usage = "usage: ft42-packs <shell[-2]|c[-2]|make[-2]|concepts|items> FILE\n       ft42-packs library CONCEPT LANG   (page text on stdin)";

    // `library` is the odd one out: a single page, its text on stdin, concept
    // and language as arguments, a JSON object out.
    if args.first().map(String::as_str) == Some("library") {
        let [_, concept, lang] = args.as_slice() else {
            eprintln!("{usage}");
            exit(2);
        };
        let mut text = String::new();
        if std::io::stdin().read_to_string(&mut text).is_err() {
            eprintln!("ft42-packs: could not read stdin");
            exit(1);
        }
        match parse_library(&text, concept, lang) {
            Ok(obj) => println!("{obj}"),
            Err(e) => {
                eprintln!("ft42-packs: {e}");
                exit(1);
            }
        }
        return;
    }

    // `i18n` walks a language directory and merges every translation file into
    // one JSON object, keyed by exercise id.
    if args.first().map(String::as_str) == Some("i18n") {
        let [_, dir] = args.as_slice() else {
            eprintln!("{usage}");
            exit(2);
        };
        match parse_i18n(dir) {
            Ok(obj) => println!("{obj}"),
            Err(e) => {
                eprintln!("ft42-packs: {e}");
                exit(1);
            }
        }
        return;
    }

    // `curriculum` validates the concept/item graph and returns the concept
    // order. Its input is a JSON object {concepts, items} on stdin, because the
    // graph is already-parsed data, not a file.
    if args.first().map(String::as_str) == Some("curriculum") {
        let mut input = String::new();
        if std::io::stdin().read_to_string(&mut input).is_err() {
            eprintln!("ft42-packs: could not read stdin");
            exit(1);
        }
        match parse_curriculum(&input) {
            Ok(obj) => println!("{obj}"),
            Err(e) => {
                eprintln!("ft42-packs: {e}");
                exit(1);
            }
        }
        return;
    }

    let [kind, file] = args.as_slice() else {
        eprintln!("{usage}");
        exit(2);
    };
    let result = match kind.as_str() {
        "shell" | "shell-2" => parse_file(file, kind, parse_shell),
        "c" | "c-2" => parse_file(file, kind, parse_c),
        "make" | "make-2" => parse_file(file, kind, parse_make),
        "concepts" => parse_file(file, kind, parse_concepts),
        "items" => parse_file(file, kind, parse_items),
        _ => {
            eprintln!("{usage}");
            exit(2);
        }
    };
    match result {
        Ok(list) => println!("{}", J::Array(list)),
        Err(e) => {
            eprintln!("ft42-packs: {e}");
            exit(1);
        }
    }
}

/// A library page: first `# ` line is the title, `## ` lines are the sections,
/// the rest is the body. Mirrors `ft42.core.library.parse`.
fn parse_library(text: &str, concept: &str, lang: &str) -> R<J> {
    let trimmed = text.trim();
    let lines: Vec<&str> = trimmed.split('\n').collect();
    let first = lines.first().copied().unwrap_or("");
    if !first.starts_with("# ") {
        return Err(format!("{concept}.{lang}: the first line must be the title, with `# `"));
    }
    let title = first[2..].trim();
    if title.is_empty() {
        return Err(format!("{concept}.{lang}: the title is empty"));
    }
    let body = lines[1..].join("\n");
    let body = body.trim();
    if body.is_empty() {
        return Err(format!("{concept}.{lang}: the page has no body"));
    }
    let sections: Vec<String> = lines[1..]
        .iter()
        .filter(|l| l.starts_with("## "))
        .map(|l| l[3..].trim().to_string())
        .collect();
    Ok(json!({
        "concept": concept,
        "lang": lang,
        "title": title,
        "body": body,
        "sections": sections,
    }))
}

/// A language's exercise translations, merged into one object keyed by id.
/// Mirrors `ft42.core.traducao.carrega`: every `*.toml` under the directory
/// (sorted, but curriculum.toml and textos.toml skipped), each `[[exercise]]`
/// stored whole; a missing id or a repeated one is an error. A directory that
/// does not exist yields an empty object, as in Python.
fn parse_i18n(dir: &str) -> R<J> {
    let mut files: Vec<PathBuf> = Vec::new();
    collect_toml(Path::new(dir), &mut files);
    files.sort();

    let mut map = serde_json::Map::new();
    for file in files {
        let name = file.file_name().and_then(|n| n.to_str()).unwrap_or("");
        if name == "curriculum.toml" || name == "textos.toml" {
            continue;
        }
        let text = std::fs::read_to_string(&file)
            .map_err(|e| format!("{}: {e}", file.display()))?;
        let doc: T = text
            .parse()
            .map_err(|e| format!("{}: {e}", file.display()))?;
        let entries = match doc.get("exercise") {
            None => continue,
            Some(T::Array(a)) => a,
            Some(_) => return Err(format!("{name}: 'exercise' must be an array of tables")),
        };
        for entry in entries {
            let e = entry.as_table().ok_or("exercise must be a table")?;
            let id = match e.get("id") {
                Some(T::String(s)) if !s.is_empty() => s.clone(),
                _ => return Err(format!("{name}: entry with no id")),
            };
            if map.contains_key(&id) {
                return Err(format!("{name}: {id} twice"));
            }
            map.insert(id, to_json(entry));
        }
    }
    Ok(J::Object(map))
}

/// Collects every `*.toml` under `dir`, recursively. A path that cannot be read
/// is simply skipped, so a missing directory yields nothing (as Python's
/// `is_dir()` guard does).
fn collect_toml(dir: &Path, out: &mut Vec<PathBuf>) {
    let Ok(entries) = std::fs::read_dir(dir) else {
        return;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        if path.is_dir() {
            collect_toml(&path, out);
        } else if path.extension().and_then(|x| x.to_str()) == Some("toml") {
            out.push(path);
        }
    }
}

/// Validates the concept/item graph and returns the concept order. Mirrors
/// `Curriculum.validate` + `Curriculum.concept_order`: references must exist, a
/// concept may not require a higher level than its own, item references must
/// exist, and there must be no cycle. Input is `{concepts, items}` JSON on
/// stdin; concepts carry id/level/requires, items id/level/requires/teaches.
/// On any violation this errors, and the Python side falls back to raise the
/// exact author-facing message.
fn parse_curriculum(input: &str) -> R<J> {
    let v: J = serde_json::from_str(input).map_err(|e| format!("input json: {e}"))?;
    let concepts = v.get("concepts").and_then(J::as_array).ok_or("'concepts' missing")?;
    let items = v.get("items").and_then(J::as_array).ok_or("'items' missing")?;

    // Concept levels (for the "not a higher level" check and the sort key) and
    // requires, keeping input order for a stable, Python-matching walk.
    let mut level: HashMap<String, i64> = HashMap::with_capacity(concepts.len());
    let mut ids: Vec<String> = Vec::with_capacity(concepts.len());
    let mut requires: HashMap<String, Vec<String>> = HashMap::with_capacity(concepts.len());
    for c in concepts {
        let id = c.get("id").and_then(J::as_str).ok_or("concept id missing")?.to_string();
        let lvl = c.get("level").and_then(J::as_i64).ok_or("concept level missing")?;
        let reqs = json_str_list(c.get("requires"));
        level.insert(id.clone(), lvl);
        requires.insert(id.clone(), reqs);
        ids.push(id);
    }

    // References exist, and no requirement is of a higher level.
    for id in &ids {
        for req in &requires[id] {
            let req_level = level
                .get(req)
                .ok_or_else(|| format!("concept '{id}' requires '{req}', which does not exist"))?;
            if *req_level > level[id] {
                return Err(format!(
                    "concept '{id}' requires '{req}', which is a higher level"
                ));
            }
        }
    }

    // Every concept an item refers to (requires or teaches) must exist.
    for it in items {
        let iid = it.get("id").and_then(J::as_str).unwrap_or("?");
        for field in ["requires", "teaches"] {
            for r in json_str_list(it.get(field)) {
                if !level.contains_key(&r) {
                    return Err(format!("item '{iid}' refers to the concept '{r}', which does not exist"));
                }
            }
        }
    }

    // Stable topological order: a min-heap keyed by (level, id), as in Python.
    let mut incoming: HashMap<String, i64> = ids.iter().map(|i| (i.clone(), 0)).collect();
    let mut dependents: HashMap<String, Vec<String>> = HashMap::new();
    for id in &ids {
        for req in &requires[id] {
            dependents.entry(req.clone()).or_default().push(id.clone());
            *incoming.get_mut(id).unwrap() += 1;
        }
    }
    let mut heap: BinaryHeap<Reverse<(i64, String)>> = ids
        .iter()
        .filter(|id| incoming[*id] == 0)
        .map(|id| Reverse((level[id], id.clone())))
        .collect();
    let mut order: Vec<String> = Vec::with_capacity(ids.len());
    while let Some(Reverse((_, current))) = heap.pop() {
        if let Some(deps) = dependents.get(&current) {
            for dep in deps.clone() {
                let n = incoming.get_mut(&dep).unwrap();
                *n -= 1;
                if *n == 0 {
                    heap.push(Reverse((level[&dep], dep)));
                }
            }
        }
        order.push(current);
    }
    if order.len() != ids.len() {
        return Err("circular dependency between concepts".into());
    }

    Ok(json!({ "order": order }))
}

/// A JSON value's string array, or empty when absent/null (content's `_strings`
/// already turned a missing list into `()` before it reached here).
fn json_str_list(v: Option<&J>) -> Vec<String> {
    match v.and_then(J::as_array) {
        Some(a) => a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect(),
        None => Vec::new(),
    }
}

/// Read and TOML-parse a file, then map it with `f`.
fn parse_file(path: &str, kind: &str, f: fn(&T) -> R<Vec<J>>) -> R<Vec<J>> {
    let text = std::fs::read_to_string(path).map_err(|e| format!("read {path}: {e}"))?;
    let doc: T = text.parse::<T>().map_err(|e| format!("toml: {e}"))?;
    if matches!(kind, "shell" | "shell-2" | "c" | "c-2" | "make" | "make-2") {
        check_format(&doc, kind)?;
    }
    f(&doc)
}

/// The fields that came with the second format of each kind: of the exercise,
/// and of its cases. They are only copied when the file names that format,
/// because a parser from before them would drop them without a word.
fn new_fields(base: &str) -> (&'static [&'static str], &'static [&'static str]) {
    match base {
        "shell" => (&["precisa", "filename", "starter"], &["verifica", "cena"]),
        "c" => (
            &["hidden_main", "asked", "hidden_helpers", "norm"],
            &["hidden", "files", "without", "creates", "permissions", "buffer_size"],
        ),
        // Those of a shell case are refused below in any Makefile.
        _ => (&["precisa", "starter"], &["verifica", "cena"]),
    }
}

/// The file has to say the format it was asked for. One of the first format
/// says nothing, and using a later field in it is an error.
fn check_format(doc: &T, kind: &str) -> R<()> {
    let base = kind.trim_end_matches("-2");
    let said = match doc.get("format") {
        None => base,
        Some(T::String(s)) => s.as_str(),
        Some(_) => return Err("'format' must be text".into()),
    };
    if said != kind {
        return Err(format!("the file is in the format '{said}', not '{kind}'"));
    }
    let (new_fields, new_case_fields) = new_fields(base);
    let tables = |v: Option<&T>| -> Vec<toml::Table> {
        let list = v.and_then(T::as_array).cloned().unwrap_or_default();
        list.into_iter().filter_map(|x| x.as_table().cloned()).collect()
    };
    for e in tables(doc.get("exercise")) {
        let cases = tables(e.get("case"));
        let in_case = cases.iter().any(|c| new_case_fields.iter().any(|k| c.contains_key(*k)));
        let in_exercise = new_fields.iter().any(|k| e.contains_key(*k));
        if base == "make" && in_case {
            return Err("in a Makefile, what runs after it are the steps".into());
        }
        if kind == base && (in_case || in_exercise) {
            return Err(format!("a field of '{base}-2' in a file that does not say it"));
        }
    }
    Ok(())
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
        "precisa": names(e)?,
        "filename": file_name(e)?,
        "starter": opt_str(e, "starter")?,
    }))
}

/// Letters, digits and `._+-`, not starting with `-`: these names go into a
/// command to copy and into a path. The Python loader refuses the same.
fn plain_name(n: &str) -> bool {
    !n.is_empty()
        && !n.starts_with('-')
        && n != "."
        && n != ".."
        && n.chars().all(|c| c.is_ascii_alphanumeric() || "._+-".contains(c))
}

fn names(e: &toml::Table) -> R<Vec<String>> {
    let list = str_list(e, "precisa", &[])?;
    match list.iter().find(|n| !plain_name(n)) {
        Some(bad) => Err(format!("'precisa': not a name: {bad:?}")),
        None => Ok(list),
    }
}

fn file_name(e: &toml::Table) -> R<String> {
    let name = opt_str(e, "filename")?;
    if name.is_empty() || name.split('/').all(plain_name) {
        Ok(name)
    } else {
        Err(format!("'filename': not a name: {name:?}"))
    }
}

fn shell_case(c: &toml::Table) -> R<J> {
    Ok(json!({
        "setup": opt_str(c, "setup")?,
        "args": str_list(c, "args", &[])?,
        "stdin": opt_str(c, "stdin")?,
        "compare": str_list(c, "compare", &["stdout", "status"])?,
        "name": opt_str(c, "name")?,
        "timeout": opt_float(c, "timeout", 10.0)?,
        "verifica": str_list(c, "verifica", &[])?,
        "cena": opt_str(c, "cena")?,
    }))
}

// --- C (exam) exercises ------------------------------------------------------

fn parse_c(doc: &T) -> R<Vec<J>> {
    let entries = match doc.get("exercise") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'exercise' must be an array".into()),
    };
    let mut out = Vec::with_capacity(entries.len());
    for entry in entries {
        let e = entry.as_table().ok_or("exercise must be a table")?;
        out.push(c_exercise(e)?);
    }
    Ok(out)
}

fn c_exercise(e: &toml::Table) -> R<J> {
    let id = match e.get("id") {
        Some(T::String(s)) if !s.is_empty() => s.clone(),
        _ => return Err("'id' is missing".into()),
    };
    let level = match e.get("level") {
        Some(T::Integer(n)) if (0..=5).contains(n) => *n,
        _ => return Err(format!("{id}: 'level' must be an integer 0..5")),
    };
    let raw_cases = match e.get("case") {
        Some(T::Array(a)) if !a.is_empty() => a,
        _ => return Err(format!("{id}: needs at least one case")),
    };
    let mut cases = Vec::with_capacity(raw_cases.len());
    for c in raw_cases {
        let ct = c.as_table().ok_or_else(|| format!("{id}: a case must be a table"))?;
        cases.push(c_case(ct)?);
    }
    // given: absent -> {}; present must be a table (a map of filename -> text).
    let given = match e.get("given") {
        None => J::Object(serde_json::Map::new()),
        Some(v @ T::Table(_)) => to_json(v),
        Some(_) => return Err(format!("{id}: 'given' must be a table")),
    };
    // allowed: absent -> null (no restriction); present -> a list of strings.
    let allowed = if e.contains_key("allowed") {
        J::Array(str_list(e, "allowed", &[])?.into_iter().map(J::String).collect())
    } else {
        J::Null
    };

    Ok(json!({
        "id": id,
        "title": req_str(e, "title")?,
        "level": level,
        "statement": req_str(e, "statement")?,
        "solution": req_str(e, "solution")?,
        "filename": req_str(e, "filename")?,
        "given": given,
        "explanation": opt_str(e, "explanation")?,
        "starter": opt_str(e, "starter")?,
        "undefined_fails": opt_bool(e, "undefined_fails", false)?,
        "leaks_fail": opt_bool(e, "leaks_fail", false)?,
        "cases": cases,
        "teaches": str_list(e, "teaches", &[])?,
        "requires": str_list(e, "requires", &[])?,
        "hints": str_list(e, "hints", &[])?,
        "allowed": allowed,
        "reveal_after": opt_int(e, "reveal_after", 3)?,
        "hidden_main": opt_str(e, "hidden_main")?,
        "asked": asked(e)?,
        "hidden_helpers": strict_bool(e, "hidden_helpers")?,
        "norm": strict_bool(e, "norm")?,
    }))
}

/// The other files the statement asks for. A list and not a table: this parser
/// sorts the keys of a table and Python keeps the order they were written in.
fn asked(e: &toml::Table) -> R<Vec<J>> {
    let list = match e.get("asked") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'asked' must be a list of tables".into()),
    };
    let mut out = Vec::with_capacity(list.len());
    for entry in list {
        let a = entry.as_table().ok_or("'asked' must be a list of tables")?;
        out.push(json!({
            "name": req_str(a, "name")?,
            "solution": req_str(a, "solution")?,
            "starter": opt_str(a, "starter")?,
        }));
    }
    Ok(out)
}

fn strict_bool(t: &toml::Table, key: &str) -> R<bool> {
    match t.get(key) {
        None => Ok(false),
        Some(T::Boolean(b)) => Ok(*b),
        Some(_) => Err(format!("'{key}' must be true or false")),
    }
}

/// A case's own files: name -> text, and nothing else.
fn files(c: &toml::Table) -> R<J> {
    match c.get("files") {
        None => Ok(json!({})),
        Some(v @ T::Table(t)) if t.values().all(T::is_str) => Ok(to_json(v)),
        Some(_) => Err("'files' must be a table of text".into()),
    }
}

fn buffer_size(c: &toml::Table) -> R<i64> {
    match c.get("buffer_size") {
        None => Ok(0),
        Some(T::Integer(n)) if *n > 0 => Ok(*n),
        Some(_) => Err("'buffer_size' must be an integer greater than 0".into()),
    }
}

fn c_case(c: &toml::Table) -> R<J> {
    Ok(json!({
        "args": str_list(c, "args", &[])?,
        "stdin": opt_str(c, "stdin")?,
        "compare": str_list(c, "compare", &["stdout", "status"])?,
        "name": opt_str(c, "name")?,
        "timeout": opt_float(c, "timeout", 10.0)?,
        "hidden": strict_bool(c, "hidden")?,
        "files": files(c)?,
        "without": str_list(c, "without", &[])?,
        "creates": str_list(c, "creates", &[])?,
        "permissions": strict_bool(c, "permissions")?,
        "buffer_size": buffer_size(c)?,
    }))
}

/// Generic TOML -> JSON, for the free-form `given` table (filename -> content).
fn to_json(v: &T) -> J {
    match v {
        T::String(s) => J::String(s.clone()),
        T::Integer(n) => J::from(*n),
        T::Float(f) => J::from(*f),
        T::Boolean(b) => J::Bool(*b),
        T::Datetime(d) => J::String(d.to_string()),
        T::Array(a) => J::Array(a.iter().map(to_json).collect()),
        T::Table(t) => {
            J::Object(t.iter().map(|(k, val)| (k.clone(), to_json(val))).collect())
        }
    }
}

// --- Makefile exercises ------------------------------------------------------

fn parse_make(doc: &T) -> R<Vec<J>> {
    let entries = match doc.get("exercise") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'exercise' must be an array of tables".into()),
    };
    let mut out = Vec::with_capacity(entries.len());
    for entry in entries {
        let e = entry.as_table().ok_or("exercise must be a table")?;
        out.push(make_exercise(e)?);
    }
    Ok(out)
}

fn make_exercise(e: &toml::Table) -> R<J> {
    let id = match e.get("id") {
        Some(T::String(s)) if !s.is_empty() => s.clone(),
        _ => return Err("'id' is missing".into()),
    };
    let level = match e.get("level") {
        Some(T::Integer(n)) if (0..=5).contains(n) => *n,
        _ => return Err(format!("{id}: 'level' must be an integer 0..5")),
    };
    let raw_cases = match e.get("case") {
        Some(T::Array(a)) if !a.is_empty() => a,
        _ => return Err(format!("{id}: needs at least one [[exercise.case]]")),
    };
    let mut cases = Vec::with_capacity(raw_cases.len());
    for c in raw_cases {
        let ct = c.as_table().ok_or_else(|| format!("{id}: a case must be a table"))?;
        cases.push(make_case(ct)?);
    }
    // No `filename`: makepack does not set it, so MakeExercise keeps its default.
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
        "precisa": names(e)?,
        "starter": opt_str(e, "starter")?,
    }))
}

fn make_case(c: &toml::Table) -> R<J> {
    Ok(json!({
        "setup": opt_str(c, "setup")?,
        "steps": str_list(c, "steps", &["make"])?,
        "compare": str_list(c, "compare", &["effect", "status"])?,
        "name": opt_str(c, "name")?,
        "timeout": opt_float(c, "timeout", 30.0)?,
    }))
}

// --- curriculum: concepts and items ------------------------------------------

fn parse_concepts(doc: &T) -> R<Vec<J>> {
    let entries = match doc.get("concept") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'concept' must be an array of tables".into()),
    };
    let mut out = Vec::with_capacity(entries.len());
    for entry in entries {
        let e = entry.as_table().ok_or("concept must be a table")?;
        let id = nonempty_str(e, "id")?;
        out.push(json!({
            "id": id,
            "name": nonempty_str(e, "name")?,
            "level": level(e)?,
            "requires": str_list(e, "requires", &[])?,
            "pages": str_list(e, "pages", &[])?,
        }));
    }
    Ok(out)
}

fn parse_items(doc: &T) -> R<Vec<J>> {
    let entries = match doc.get("item") {
        None => return Ok(Vec::new()),
        Some(T::Array(a)) => a,
        Some(_) => return Err("'item' must be an array of tables".into()),
    };
    let mut out = Vec::with_capacity(entries.len());
    for entry in entries {
        let e = entry.as_table().ok_or("item must be a table")?;
        let id = nonempty_str(e, "id")?;
        let kind = match e.get("kind") {
            None => "exercise".to_string(),
            Some(T::String(s)) => s.clone(),
            Some(_) => return Err(format!("{id}: 'kind' must be text")),
        };
        out.push(json!({
            "id": id,
            "title": nonempty_str(e, "title")?,
            "level": level(e)?,
            "teaches": str_list(e, "teaches", &[])?,
            "requires": str_list(e, "requires", &[])?,
            "kind": kind,
            "reveal_after": opt_int(e, "reveal_after", 3)?,
        }));
    }
    Ok(out)
}

// --- field helpers, mirroring shellpack._text / _tuple -----------------------

/// A present, non-empty string, NOT stripped (content's `not value` check, as
/// opposed to the packs' `_text`, which strips).
fn nonempty_str(t: &toml::Table, key: &str) -> R<String> {
    match t.get(key) {
        Some(T::String(s)) if !s.is_empty() => Ok(s.clone()),
        _ => Err(format!("'{key}' is missing")),
    }
}

/// An integer level 0..=5 at key "level" (content's `_level`).
fn level(t: &toml::Table) -> R<i64> {
    match t.get("level") {
        Some(T::Integer(n)) if (0..=5).contains(n) => Ok(*n),
        _ => Err("'level' must be an integer 0..5".into()),
    }
}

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

/// An optional boolean with a default.
fn opt_bool(t: &toml::Table, key: &str, default: bool) -> R<bool> {
    match t.get(key) {
        None => Ok(default),
        Some(T::Boolean(b)) => Ok(*b),
        Some(_) => Err(format!("'{key}' must be true or false")),
    }
}
