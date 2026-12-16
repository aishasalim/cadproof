use cadproof::{mcp, plate::Plate, step};
use serde_json::json;
use std::fs;

#[test]
fn plate_mcp_matches_cli_spec_and_preserves_files() {
    let path = std::env::temp_dir().join(format!("cadproof-test-{}.step", std::process::id()));
    let args =
        json!({"width":90,"height":60,"thickness":3,"screw":"M3","inset":5,"step_path":path});
    let call = || {
        mcp::handle(&json!({"id":1,"method":"tools/call","params":{"name":"cadproof_plate","arguments":args}})).unwrap()
    };
    assert_eq!(call()["result"]["isError"], false);
    let data = fs::read_to_string(&path).unwrap();
    assert_eq!(data, include_str!("../examples/backplate.step"));
    let holes = step::read(&data).unwrap();
    assert_eq!(holes.len(), 4);
    for hole in holes {
        assert_eq!(hole.diameter_mm, 3.4);
        assert_eq!(hole.origin_mm.map(f64::abs), [40., 25., 0.]);
    }
    fs::write(&path, "existing").unwrap();
    assert_eq!(call()["result"]["isError"], true);
    assert_eq!(fs::read_to_string(&path).unwrap(), "existing");
    fs::remove_file(&path).unwrap();
    let spec: Plate = toml::from_str(include_str!("../examples/backplate.toml")).unwrap();
    spec.generate(path.to_str().unwrap()).unwrap();
    assert_eq!(fs::read_to_string(&path).unwrap(), data);
    fs::remove_file(path).unwrap();
}

#[test]
fn rejects_ambiguous_or_impossible_patterns_before_writing() {
    let path = std::env::temp_dir().join(format!("invalid-{}.step", std::process::id()));
    for pattern in [
        "",
        "inset=1",
        "pitch=[2,40]",
        "pitch=[80,50]\ninset=5",
        "pitch=[90,20]",
        "inset=30",
    ] {
        let spec: Plate = toml::from_str(&format!(
            "width=90\nheight=60\nthickness=3\nscrew='M3'\n{pattern}"
        ))
        .unwrap();
        assert!(spec.generate(path.to_str().unwrap()).is_err());
        assert!(!path.exists());
    }
}
