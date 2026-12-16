use cadproof::{design, mcp, pcb};
use serde_json::json;
use std::{fs, path::Path};
const BOARD: &str = include_str!("../examples/controller.kicad_pcb");
#[test]
fn coordinate_transform_and_reject_open_edge() {
    let b = pcb::read(BOARD).unwrap();
    assert_eq!(b.holes[0], [5., 5., 3.4]);
    assert_eq!(b.components[0]["at"], json!([40., 2., 0.]));
    assert!(pcb::read(&BOARD.replace("gr_rect", "gr_line")).is_err());
    let s = BOARD
        .replacen("(at 5 45)", "(at 5 45 90)", 1)
        .replacen("(at 0 0)", "(at 2 0)", 1);
    let b = pcb::read(&s).unwrap();
    assert_eq!(b.holes[0], [5., 7., 3.4]);
}
#[test]
fn blank_round_trip_and_invalid_mounts() {
    let spec = || json!({"width":20,"height":30,"thickness":1.6,"holes":[[3,7,3.4]]});
    let s = pcb::blank(serde_json::from_value(spec()).unwrap()).unwrap();
    assert_eq!(pcb::read(&s).unwrap().holes, vec![[3., 7., 3.4]]);
    for holes in [json!([[1, 1, 4]]), json!([[8, 8, 4], [9, 9, 4]])] {
        let mut data = spec();
        data["holes"] = holes;
        assert!(pcb::blank(serde_json::from_value(data).unwrap()).is_err());
    }
}
#[test]
fn board_to_plate_mcp() {
    let dir = std::env::temp_dir().join(format!("cadproof-board-{}", std::process::id()));
    let text = include_str!("../examples/board-plate.toml")
        .replace("controller.kicad_pcb", "examples/controller.kicad_pcb");
    let req = json!({"id":1,"method":"tools/call","params":{"name":"cadproof_design","arguments":{"design_toml":text,"output_dir":dir}}});
    let response = mcp::handle(&req).unwrap();
    assert_eq!(response["result"]["isError"], false, "{response}");
    assert!(dir.join("verification.json").is_file());
    assert!(dir.join("backplate.step").is_file());
    assert_eq!(mcp::handle(&req).unwrap()["result"]["isError"], true);
    fs::remove_dir_all(dir).unwrap();
}
#[test]
fn refuses_implicit_repair() {
    let error = design::run(
        "kind='plate'\nfeatures=[{op='hole',screw='M3',diameter=3}]",
        Path::new("."),
        Path::new("."),
        false,
    )
    .unwrap_err();
    assert!(error.contains("ISO 273"));
}
#[test]
fn pcb_layout_roundtrip() {
    let mut data: toml::Table = toml::from_str(include_str!("../examples/header.toml")).unwrap();
    data.remove("kind");
    let s = pcb::blank(data.try_into().unwrap()).unwrap();
    let board = pcb::read(&s).unwrap();
    assert_eq!(board.components.len(), 2);
    assert_eq!(board.holes.len(), 2);
    assert_eq!(s.matches("(segment ").count(), 2);
    assert_eq!(s.matches("(keepout ").count(), 2);
}
