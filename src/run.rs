//! `rebis run FILE` — execute a program with a host that answers training routes.
//!
//! The plain CLI has no model, so the only prompts it can answer are the ones a training server
//! answers: `(/ train:<island>:<op> "…")` reaches a Fool autotrain server (`POST /host`), the same
//! one Kaos's `train:` routes reach. A `(/ fool:… body)` route names Fool as a learned block's
//! student — configuration, not a model — so its body runs unrouted. Every other prompt fails
//! with a diagnostic that says so; programs that need models run under Kaos (`kaos rebis run`).
//!
//! Settings, environment first: `REBIS_TRAIN_URL` or `KAOS_TRAIN_URL` (default
//! `http://127.0.0.1:8791`), `REBIS_TRAIN_KEY` or `KAOS_TRAIN_KEY`, else the `KAOS_TRAIN_KEY`
//! line of `~/.config/kaos/credentials`. Plain HTTP over `std::net`, no dependencies.

use std::fmt::Write as _;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::process::ExitCode;
use std::time::Duration;

use rebis_lang::{orchestrate, parse, ExecutionEvent, Oracle, OracleCall, Record};

struct TrainHost {
    address: String,
    key: Option<String>,
}

fn setting(names: &[&str]) -> Option<String> {
    names
        .iter()
        .find_map(|n| std::env::var(n).ok())
        .map(|v| v.trim().to_string())
        .filter(|v| !v.is_empty())
}

fn credentials_key() -> Option<String> {
    let home = std::env::var_os("HOME")?;
    let text =
        std::fs::read_to_string(std::path::Path::new(&home).join(".config/kaos/credentials"))
            .ok()?;
    text.lines()
        .find_map(|l| l.strip_prefix("KAOS_TRAIN_KEY="))
        .map(|v| v.trim().to_string())
        .filter(|v| !v.is_empty())
}

impl TrainHost {
    fn from_env() -> Self {
        let url = setting(&["REBIS_TRAIN_URL", "KAOS_TRAIN_URL"])
            .unwrap_or_else(|| "http://127.0.0.1:8791".to_string());
        let address = url
            .trim_start_matches("http://")
            .trim_end_matches('/')
            .to_string();
        Self {
            address,
            key: setting(&["REBIS_TRAIN_KEY", "KAOS_TRAIN_KEY"]).or_else(credentials_key),
        }
    }

    fn post(&self, body: &str) -> Result<String, String> {
        let mut stream = TcpStream::connect(&self.address)
            .map_err(|e| format!("training server {}: {e}", self.address))?;
        stream
            .set_read_timeout(Some(Duration::from_secs(3600)))
            .ok();
        let key = self
            .key
            .as_ref()
            .map(|k| format!("X-Fool-Key: {k}\r\n"))
            .unwrap_or_default();
        write!(
            stream,
            "POST /host HTTP/1.1\r\nHost: {}\r\nConnection: close\r\nContent-Type: application/json\r\n{key}Content-Length: {}\r\n\r\n{body}",
            self.address,
            body.len()
        )
        .map_err(|e| e.to_string())?;
        let mut reader = BufReader::new(stream);
        let mut status = String::new();
        reader.read_line(&mut status).map_err(|e| e.to_string())?;
        let mut length = None;
        loop {
            let mut header = String::new();
            reader.read_line(&mut header).map_err(|e| e.to_string())?;
            let header = header.trim_end();
            if header.is_empty() {
                break;
            }
            if let Some(v) = header.to_ascii_lowercase().strip_prefix("content-length:") {
                length = v.trim().parse::<usize>().ok();
            }
        }
        let mut reply = Vec::new();
        match length {
            Some(n) => {
                reply.resize(n, 0);
                reader.read_exact(&mut reply).map_err(|e| e.to_string())?;
            }
            None => {
                reader.read_to_end(&mut reply).map_err(|e| e.to_string())?;
            }
        }
        let reply = String::from_utf8_lossy(&reply).to_string();
        if !status.contains(" 200 ") {
            let why = string_field(&reply, "error").unwrap_or(reply);
            return Err(format!("training server: {} {why}", status.trim()));
        }
        Ok(reply)
    }
}

/// The text a primitive works on: the delivered data when it carries a program, else the prompt.
fn primitive_text(prompt: &str) -> String {
    match prompt.split_once("\n\nINPUT:\n") {
        Some((own, data)) if data.contains("(' ") && !own.contains("(' ") => {
            data.trim().to_string()
        }
        Some((own, _)) => own.trim().to_string(),
        None => prompt.trim().to_string(),
    }
}

fn quote(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// The string value of `"field"` in a flat JSON object, unescaped.
fn string_field(json: &str, field: &str) -> Option<String> {
    let key = format!("\"{field}\":");
    let rest = json[json.find(&key)? + key.len()..].trim_start();
    let mut chars = rest.strip_prefix('"')?.chars();
    let mut out = String::new();
    while let Some(c) = chars.next() {
        match c {
            '"' => return Some(out),
            '\\' => match chars.next()? {
                'n' => out.push('\n'),
                't' => out.push('\t'),
                'r' => out.push('\r'),
                'u' => {
                    let hex: String = chars.by_ref().take(4).collect();
                    out.push(char::from_u32(u32::from_str_radix(&hex, 16).ok()?).unwrap_or('?'));
                }
                other => out.push(other),
            },
            c => out.push(c),
        }
    }
    None
}

impl Oracle for TrainHost {
    fn fire(&self, _prompt: &str) -> Option<String> {
        None
    }

    fn try_fire_call(&self, request: OracleCall<'_>) -> Result<Option<String>, String> {
        let model = request
            .model
            .filter(|m| *m != "fool" && !m.starts_with("fool:"));
        let Some(selector) = model else {
            return Err("rebis run has no model: only (/ train:ISLAND:OP …) prompts are answered here — run model prompts under kaos".into());
        };
        let Some(route) = selector.strip_prefix("train:") else {
            return Err(format!(
                "rebis run cannot reach model `{selector}` — run it under kaos"
            ));
        };
        let (island, op) = route
            .rsplit_once(':')
            .ok_or_else(|| format!("a training route is train:<island>:<op>, got {selector}"))?;
        let body = format!(
            r#"{{"island":{},"op":{},"prompt":{}}}"#,
            quote(island),
            quote(op),
            quote(&primitive_text(request.prompt))
        );
        let reply = self.post(&body)?;
        if let Some(error) = string_field(&reply, "error") {
            return Err(format!("train:{island}:{op}: {error}"));
        }
        Ok(string_field(&reply, "answer"))
    }

    fn permits_model(&self, model: &str) -> bool {
        model.starts_with("train:") || model == "fool" || model.starts_with("fool:")
    }
}

pub fn run_cmd(path: &str) -> ExitCode {
    let source = match std::fs::read_to_string(path) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("rebis: could not read {path}: {error}");
            return ExitCode::FAILURE;
        }
    };
    let expr = match parse(&source) {
        Ok(expr) => expr,
        Err(error) => {
            eprintln!("rebis: {error}");
            return ExitCode::FAILURE;
        }
    };
    let host = TrainHost::from_env();
    let run = orchestrate(&expr, &mut Record::from_texts::<&str>(&[]), &host);
    for event in &run.events {
        if let ExecutionEvent::PromptFinished(firing) = event {
            let head = firing.prompt.lines().next().unwrap_or_default();
            println!("{head} → {}", firing.answer.as_deref().unwrap_or("nothing"));
        }
    }
    for diagnostic in &run.diagnostics {
        eprintln!("rebis: {diagnostic:?}");
    }
    match &run.output {
        Some(output) => {
            println!("{output}");
            if run.diagnostics.is_empty() {
                ExitCode::SUCCESS
            } else {
                ExitCode::FAILURE
            }
        }
        None => ExitCode::FAILURE,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn json_round_trips_the_answer() {
        let body = format!(r#"{{"answer":{}}}"#, quote("(' \"a\\b\")\nnext"));
        assert_eq!(
            string_field(&body, "answer").as_deref(),
            Some("(' \"a\\b\")\nnext")
        );
    }

    #[test]
    fn a_program_in_the_input_is_what_a_primitive_reads() {
        assert_eq!(primitive_text("Score\n\nINPUT:\n(' \"x\")"), "(' \"x\")");
        assert_eq!(primitive_text("Champion"), "Champion");
    }
}
