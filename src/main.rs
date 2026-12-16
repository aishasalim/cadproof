use cadproof::{checks, mcp, model, step, SCHEMA};
use std::process::ExitCode;

const USAGE: &str = "cadproof: standards checks for AI agents that make CAD

  cadproof mcp                              serve the tools on stdio
  cadproof schema                           print the project format
  cadproof inspect <part.step>              list holes and shafts as JSON
  cadproof check <file.toml> [part.step]    print the JSON report
                                         exit 0 pass, 1 fail, 2 error, 3 incomplete";

fn run(args: &[&str]) -> Result<u8, String> {
    let print = |v: serde_json::Value| println!("{v:#}");
    match args {
        ["mcp"] => mcp::serve().map_err(|e| e.to_string())?,
        ["schema"] => print!("{SCHEMA}"),
        ["inspect", path] => print(serde_json::json!(step::load(path)?)),
        ["check", path, cad @ ..] if cad.len() < 2 => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            let cad = cad.first().map(|c| step::load(c)).transpose()?;
            let r = checks::run(&model::parse(&text)?, cad.as_deref())?;
            print(serde_json::json!(r));
            return Ok(match r.verdict {
                checks::Verdict::Pass => 0,
                checks::Verdict::Fail => 1,
                checks::Verdict::Incomplete => 3,
            });
        }
        _ => return Err(USAGE.into()),
    }
    Ok(0)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match run(&args.iter().map(String::as_str).collect::<Vec<_>>()) {
        Ok(code) => ExitCode::from(code),
        Err(e) => {
            eprintln!("{e}");
            ExitCode::from(2)
        }
    }
}
