//! Minimal MCP server: newline-delimited JSON-RPC on stdio. Tools take text, not paths.
use crate::{checks, model, step, SCHEMA};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};

/// The host puts this text in the agent's context.
const INSTRUCTIONS: &str = "cadproof checks CAD parts and engineering numbers against standards. \
Use it whenever you create or change a CAD model, or choose a hole, fit, tolerance, bolt, section or part rating. \
Do not state from memory that a design meets a standard. Workflow: \
1. Call cadproof_schema once. \
2. Write the model as code (for example build123d or CadQuery) and export each part as STEP. \
3. Call cadproof_check with the project text and step_path. \
4. On 'fail', apply the fix to the model, export again and check again. Do not weaken a requirement, a count or a safety factor to get a pass. \
5. On 'incomplete', declare each item in 'open', or tell the user why it stays open. \
Ask the user for loads and safety factors that you do not know; do not invent them. \
Report the verdict together with what each 'basis' does not include. A pass is not a safety approval.";

fn call(name: &str, args: &Value) -> Result<Value, String> {
    let cad = || args["step_path"].as_str().map(step::load).transpose();
    match name {
        "cadproof_schema" => Ok(json!(SCHEMA)),
        "cadproof_inspect" => Ok(json!({ "features": cad()?.ok_or("step_path is required")? })),
        "cadproof_check" => {
            let text = args["project_toml"].as_str().ok_or("project_toml is required")?;
            Ok(json!(checks::run(&model::parse(text)?, cad()?.as_deref())?))
        }
        _ => Err(format!("unknown tool '{name}'")),
    }
}

pub fn handle(req: &Value) -> Option<Value> {
    let id = req.get("id")?.clone(); // no id: a notification, no reply
    let result = match req["method"].as_str().unwrap_or("") {
        "initialize" => json!({
            "protocolVersion": "2024-11-05",
            "capabilities": { "tools": {} },
            "instructions": INSTRUCTIONS,
            "serverInfo": { "name": "cadproof", "version": env!("CARGO_PKG_VERSION") }
        }),
        "ping" => json!({}),
        "tools/list" => {
            let path = json!({ "type": "string", "description": "Absolute path of a STEP file with one part" });
            json!({ "tools": [
                { "name": "cadproof_schema", "description": "Get the project format with every section and allowed value.", "inputSchema": { "type": "object", "properties": {} } },
                { "name": "cadproof_inspect", "description": "List the holes, shafts and partial cylinders that a STEP file really contains.",
                  "inputSchema": { "type": "object", "required": ["step_path"], "properties": { "step_path": path } } },
                { "name": "cadproof_check", "description": "Check a design against ISO 273, ISO 286, ISO 898-1, ISO 281, tolerance stack-up, beam, buckling, shaft fatigue, shear, stress concentration and derating rules, and compare it with the STEP file. Returns verdict pass, fail or incomplete, with fixes and open items.",
                  "inputSchema": { "type": "object", "required": ["project_toml"], "properties": {
                      "project_toml": { "type": "string", "description": "Project text in the cadproof_schema format" }, "step_path": path } } },
            ] })
        }
        "tools/call" => {
            let p = &req["params"];
            let (text, is_error) = match call(p["name"].as_str().unwrap_or(""), &p["arguments"]) {
                Ok(Value::String(s)) => (s, false),
                Ok(v) => (v.to_string(), false),
                Err(e) => (e, true),
            };
            json!({ "content": [{ "type": "text", "text": text }], "isError": is_error })
        }
        m => return Some(json!({ "jsonrpc": "2.0", "id": id, "error": { "code": -32601, "message": format!("unknown method '{m}'") } })),
    };
    Some(json!({ "jsonrpc": "2.0", "id": id, "result": result }))
}

pub fn serve() -> io::Result<()> {
    let mut out = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }
        let reply = match serde_json::from_str(&line) {
            Ok(v) => handle(&v),
            Err(_) => Some(json!({ "jsonrpc": "2.0", "id": null, "error": { "code": -32700, "message": "parse error" } })),
        };
        if let Some(r) = reply {
            writeln!(out, "{r}")?;
            out.flush()?;
        }
    }
    Ok(())
}
