//! The `rebis` command: evaluate, visualize, check, and format programs.
//!
//! The record is read from stdin when piped: `cat notes.txt | rebis "<program>"`.
//! Without a record, expressions still parse and evaluate against emptiness
//! (scores degrade honestly; nothing crashes).

use std::io::{IsTerminal, Read};
use std::process::ExitCode;

use rebis_lang::{
    format, parse, resolve_modules, signatures, tree, tree_scored, ModuleName, ModuleResolver,
    Record, REBIS_SIGIL,
};

/// Resolves `(# module)` against `REBIS_COLLECTION_PATH`, exactly the way
/// kaos's own collection resolver does (`<root>/<module/path>.rebis`), so
/// `rebis check`/`rebis typecheck` run standalone see the same multi-file
/// program a real `kaos rebis run` would — a signature declared in an
/// imported module is not a promise this binary can see at all otherwise.
///
/// Read-only and best-effort: an unset `REBIS_COLLECTION_PATH`, or a module
/// this root does not contain, answers `None` — the same "nothing here"
/// [`ModuleResolver::resolve`] already means for a host with no modules —
/// rather than treating either as an error.
struct CollectionResolver {
    root: Option<std::path::PathBuf>,
}

impl CollectionResolver {
    fn from_env() -> Self {
        Self {
            root: std::env::var_os("REBIS_COLLECTION_PATH").map(std::path::PathBuf::from),
        }
    }
}

impl ModuleResolver for CollectionResolver {
    fn resolve(&self, module: &ModuleName) -> Result<Option<String>, String> {
        let Some(root) = &self.root else {
            return Ok(None);
        };
        let mut path = root.join(module.to_string());
        path.set_extension("rebis");
        match std::fs::read_to_string(&path) {
            Ok(source) => Ok(Some(source)),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
            Err(error) => Err(format!("{}: {error}", path.display())),
        }
    }
}

const USAGE: &str = "\
rebis — an atomic language to program AI  o-[]-o

usage:
  rebis \"<program>\"          evaluate against the record on stdin
  rebis tree \"<program>\"     draw the o-[]-o tree (scored when stdin is piped)
  rebis check <file>         parse a .rebis file, report ok or the error
  rebis typecheck <file>     check (_ f A B) declarations; report ok, or every mismatch
  rebis fmt <file>           print the canonical form of a .rebis file

the language:
  program := expr+ EOF
  expr := primary
  primary := prompt | symbol | '\\'' primary | ',' primary | '(' form ')'
  form := '~' symbol '(' symbol* ')' expr | '#' module | '[' expr ']' expr+ | '$' expr+ | '&' symbol expr+ | '^' expr | '/' model expr+ | ':' effort expr+ | op expr expr+ | symbol expr* | expr+
  op   := '->' | '<-'
  effort := 'low' | 'medium' | 'high' | 'max' | ',' symbol

  expr expr  top-level forms share one program scope; no outer group required
  (/ model e) route every model call in e through a host-defined selector
  (: level e) think at low/medium/high/max over e; `<->` keeps the reasoning, `>-<` closes it
  ([m] a b)  run branches a and b, then execute mediator m
  (~ f (x) body)  define function f with lexical parameter x (its variables)
  (# module) import a host-resolved definition-only module
  ($ a b)    compose one string from the inert text of a and b, then fire it
  (& p body) receive external input as p, then run body; a host may block until it arrives
  (^ expr)   invert syntax orientation: recursively exchange -> and <-
  (-> a b)   flow a into b: the part of b that a explains
  (<- a b)   refine a by b: the part of a that b explains
  (a b)      compose

example:
  printf 'late commits\\nshort sleep on friday\\n' | rebis \"([\\\"Summarize the evidence\\\"] \\\"commits\\\" \\\"sleep\\\")\"";

fn stdin_record() -> Option<Record> {
    let stdin = std::io::stdin();
    if stdin.is_terminal() {
        return None;
    }
    let mut text = String::new();
    stdin.lock().read_to_string(&mut text).ok()?;
    Some(Record::from_texts(&[text]))
}

fn eval_cmd(src: &str) -> ExitCode {
    let expr = match parse(src) {
        Ok(expr) => expr,
        Err(error) => {
            eprintln!("rebis: {error}");
            return ExitCode::FAILURE;
        }
    };
    let record = stdin_record().unwrap_or_else(|| Record::from_texts::<&str>(&[]));
    let concept = rebis_lang::eval(&expr, &record);
    println!("score    {:.3}", concept.score);
    println!(
        "terms    {}",
        concept.terms.iter().cloned().collect::<Vec<_>>().join(" ")
    );
    println!("evidence {} line(s)", concept.evidence.len());
    ExitCode::SUCCESS
}

fn tree_cmd(src: &str) -> ExitCode {
    let expr = match parse(src) {
        Ok(expr) => expr,
        Err(error) => {
            eprintln!("rebis: {error}");
            return ExitCode::FAILURE;
        }
    };
    println!("{REBIS_SIGIL}");
    match stdin_record() {
        Some(record) => print!("{}", tree_scored(&expr, &record)),
        None => print!("{}", tree(&expr)),
    }
    ExitCode::SUCCESS
}

fn read_file(path: &str) -> Result<String, ExitCode> {
    std::fs::read_to_string(path).map_err(|error| {
        eprintln!("rebis: could not read {path}: {error}");
        ExitCode::FAILURE
    })
}

fn check_cmd(path: &str) -> ExitCode {
    let source = match read_file(path) {
        Ok(source) => source,
        Err(code) => return code,
    };
    match parse(&source) {
        Ok(_) => {
            println!("ok");
            ExitCode::SUCCESS
        }
        Err(error) => {
            match error.offset {
                Some(offset) => eprintln!("rebis: {error} (byte {offset})"),
                None => eprintln!("rebis: {error}"),
            }
            ExitCode::FAILURE
        }
    }
}

fn typecheck_cmd(path: &str) -> ExitCode {
    let source = match read_file(path) {
        Ok(source) => source,
        Err(code) => return code,
    };
    let expr = match parse(&source) {
        Ok(expr) => expr,
        Err(error) => {
            eprintln!("rebis: {error}");
            return ExitCode::FAILURE;
        }
    };
    let resolver = CollectionResolver::from_env();
    let merged = resolve_modules(&expr, &resolver);
    let diagnostics = rebis_lang::typecheck(&merged);
    if diagnostics.is_empty() {
        let count = signatures(&merged).len();
        if count == 0 {
            println!(
                "ok (declare a signature with `(_ f A B)` to check one — see docs/CATEGORY.md)"
            );
        } else {
            let plural = if count == 1 { "" } else { "s" };
            println!("ok ({count} signature{plural} checked)");
        }
        ExitCode::SUCCESS
    } else {
        for diagnostic in &diagnostics {
            eprintln!("rebis: {}", diagnostic.message);
        }
        ExitCode::FAILURE
    }
}

fn fmt_cmd(path: &str) -> ExitCode {
    let source = match read_file(path) {
        Ok(source) => source,
        Err(code) => return code,
    };
    match parse(&source) {
        Ok(expr) => {
            println!("{}", format(&expr));
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("rebis: {error}");
            ExitCode::FAILURE
        }
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [] => {
            eprintln!("{USAGE}");
            ExitCode::FAILURE
        }
        [one] if one == "-h" || one == "--help" || one == "help" => {
            println!("{USAGE}");
            ExitCode::SUCCESS
        }
        [cmd, rest @ ..] if cmd == "tree" && !rest.is_empty() => tree_cmd(&rest.join(" ")),
        [cmd, path] if cmd == "check" => check_cmd(path),
        [cmd, path] if cmd == "typecheck" => typecheck_cmd(path),
        [cmd, path] if cmd == "fmt" => fmt_cmd(path),
        rest => eval_cmd(&rest.join(" ")),
    }
}
