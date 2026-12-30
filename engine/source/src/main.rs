//! Offline JSON Lines bridge to the original Echo Studio solver.
use echo_app::{AppError, Service, SolveRequest};
use serde_json::{Value, json};
use std::io::{self, BufRead, Write};

fn solve_line(line: &str, service: &mut Service) -> Result<Value, AppError> {
    let request: SolveRequest = serde_json::from_str(line.trim_start_matches('\u{feff}'))
        .map_err(|e| AppError::input(format!("请求格式错误：{e}")))?;
    let response = service.solve(request)?;
    serde_json::to_value(response).map_err(|e| AppError::input(e.to_string()))
}

fn main() -> io::Result<()> {
    let mut service = Service::default();
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let line = line?;
        let value = solve_line(&line, &mut service).unwrap_or_else(|error| json!({"error":error}));
        writeln!(output, "{value}")?;
        output.flush()?;
    }
    Ok(())
}
