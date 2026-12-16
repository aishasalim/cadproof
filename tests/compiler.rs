use cadproof::{checks, device, mcp, model, pcb, revision};
use serde_json::json;

fn one(body: &str) -> checks::Check {
    let p = model::parse(&format!("[project]\nname='test'\n{body}")).unwrap();
    checks::run(&p, None).unwrap().checks.remove(0)
}

#[test]
fn finite_thermal_rc() {
    let c=one("[[thermal]]\nname='load'\nambient_c=25\npower_w=2\nresistance_k_w=10\nmax_c=44\ncapacity_j_k=6\nseconds=60");
    assert_eq!(c.values["steady_c"], 45.);
    assert!((c.values["transient_c"] - 37.642411).abs() < 1e-6);
    assert!(!c.pass && c.fix.is_some());
}

#[test]
fn process_limits() {
    for (input, required) in [
        ("process='fdm'\nwall=1\nline_width=0.4\nperimeters=4", 1.6),
        ("process='cnc'\ninside_radius=1\ncutter_diameter=6", 3.),
        (
            "process='sheet_metal'\nbend_radius=1\nthickness=2\nmin_ratio=1.5",
            3.,
        ),
        ("process='injection'\ndraft_deg=1\nmin_draft_deg=2", 2.),
    ] {
        let c = one(&format!("[[manufacturing]]\nname='trial'\n{input}"));
        assert_eq!(c.values["required"], required);
        assert!(!c.pass && c.fix.is_some() && !c.basis.is_empty());
    }
}
fn board(text: &str) -> Result<String, String> {
    let mut src: toml::Table = toml::from_str(text).unwrap();
    src.remove("kind");
    pcb::blank(src.try_into().unwrap())
}
#[test]
fn routing_uses_both_layers_and_a_via() {
    let input = include_str!("../examples/crossing.toml");
    let data = board(input).unwrap();
    assert_eq!(data, board(input).unwrap());
    assert_eq!(data.matches("(via (at").count(), 1);
    assert!(data.contains("(zone (net 1)"));
    assert_eq!(data.matches("(segment ").count(), 5);
    let svg = pcb::overlay(&data, &pcb::read(&data).unwrap()).unwrap();
    assert_eq!(svg.matches("<path ").count(), 5);
    assert!(board(&format!("{input}\nkeepouts=[[14,0,2,30]]")).is_err());
    assert!(board(&input.replace("zone=\"A\"", "zone=\"bad\"")).is_err());
}
#[test]
fn route_fails_closed_on_blocked_net() {
    let input="width=20\nheight=20\nthickness=1.6\nheaders=[{reference='J1',at=[5,10],pitch=2.54,nets=['A']},{reference='J2',at=[15,10],pitch=2.54,nets=['A']}]\nautoroute={width=0.25,clearance=0.25}\nkeepouts=[[9,0,2,20]]";
    assert!(board(input).unwrap_err().contains("no path"));
}
#[test]
fn memory_retains_input_and_mcp_returns_annotation() {
    let dir = std::env::temp_dir().join(format!("cadproof-memory-{}", std::process::id()));
    let req = json!({"id":1,"method":"tools/call","params":{"name":"cadproof_design","arguments":{"base_dir":"examples/device.toml","design_toml":include_str!("../examples/revise.toml"),"output_dir":dir}}});
    let r = mcp::handle(&req).unwrap();
    assert_eq!(r["result"]["isError"], false, "{r}");
    let report: serde_json::Value =
        serde_json::from_str(r["result"]["content"][0]["text"].as_str().unwrap()).unwrap();
    assert_eq!(report["verdict"], "fail");
    assert_eq!(report["issues"][0]["minimum_mm"], 9.6);
    assert!(dir.join("dimensions.svg").exists());
    let diff = revision::diff("examples/device.toml", dir.to_str().unwrap()).unwrap();
    assert_eq!(diff["changes"].as_array().unwrap().len(), 2);
    assert!(device::EXAMPLE.contains("headroom = 12"));
    std::fs::remove_dir_all(dir).unwrap();
}

#[test]
fn repair_limits_override_unbounded_fix() {
    let dir = std::env::temp_dir().join(format!("cadproof-cap-{}", std::process::id()));
    let report = revision::revise(
        "examples/device.toml",
        "[case]\nheadroom=6\nwall=1\n[repair]\nmax_headroom=8\nmax_wall=2",
        &dir,
        true,
    )
    .unwrap();
    assert_eq!(report["verdict"], "fail");
    assert_eq!(report["preflight_attempts"], 2);
    assert_eq!(report["issues"][0]["field"], "case.headroom");
    assert_eq!(report["fixes"][0]["minimum_mm"], 1.8);
    assert!(!dir.join("mechanical").exists());
    std::fs::remove_dir_all(&dir).unwrap();
}
