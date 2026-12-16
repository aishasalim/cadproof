# For AI agents

**To use cadproof:** follow `skills/cadproof/SKILL.md`. Install with `install.sh`, then register the stdio MCP server `cadproof mcp`. Without MCP, use `cadproof check project.toml part.step` (JSON on stdout; exit 0 pass, 1 fail, 2 error, 3 incomplete).

**To change cadproof:** run `cargo test`. Each check is one function in `src/checks.rs`, one struct in `src/model.rs` and one example in `src/schema.toml`. Standard values go in `src/standards.rs`. A new check needs a test against a hand calculation, a `fix`, and a `basis` that says what it does not cover.
