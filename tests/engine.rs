use cadproof::{checks::{self, Check, Verdict}, mcp, model, standards, step::{self, Kind}, SCHEMA};
use serde_json::json;

fn one(body: &str) -> Check {
    let p = model::parse(&format!("[project]\nname='t'\n{body}")).unwrap();
    checks::run(&p, None).unwrap().checks.remove(0)
}
fn err(body: &str) -> String {
    model::parse(&format!("[project]\nname='t'\n{body}"))
        .and_then(|p| checks::run(&p, None).map(|_| ()))
        .unwrap_err()
}
fn near(a: f64, b: f64) {
    assert!((a - b).abs() <= 1e-3 * b.abs().max(1e-3), "{a} != {b}");
}

#[test]
fn iso286_known_fits() {
    // 25 H7/g6: hole 0/+21, shaft -20/-7. 25 p6: +22/+35.
    assert_eq!(standards::hole("H7", 25.).unwrap(), (0., 21.));
    assert_eq!(standards::shaft("g6", 25.).unwrap(), (-20., -7.));
    assert_eq!(standards::shaft("p6", 25.).unwrap(), (22., 35.));
    // A boundary size belongs to the lower range.
    assert_eq!(standards::hole("H7", 30.).unwrap().1, 21.);
    assert_eq!(standards::hole("H7", 30.01).unwrap().1, 25.);
    assert!(standards::hole("H7", 121.).is_err());
}

#[test]
fn wrong_fit_fails_with_a_fix() {
    let c = one("[[fit]]\nname='a'\ndiameter=25\nhole='H7'\nshaft='p6'\nwant='clearance'");
    assert!(!c.pass && c.fix.is_some());
}

#[test]
fn beam_matches_hand_calculation() {
    // I = 20*10^3/12 = 1666.67; stress = 100*100*5/I = 30; d = F L^3 / 3EI = 0.1
    let b = "[[beam]]\nname='a'\nsupport='SUP'\nlength=100\nload_n=100\nyield_mpa=300\ne_gpa=200\nwidth=20\nheight=10\nsafety_factor=10";
    let c = one(&b.replace("SUP", "cantilever"));
    near(c.values["stress_mpa"], 30.);
    near(c.values["deflection_mm"], 0.1);
    let s = one(&b.replace("SUP", "simply_supported"));
    near(s.values["stress_mpa"], 7.5);
    near(s.values["deflection_mm"], 0.1 / 16.);
}

const STACK: &str = "[[stack]]\nname='a'\nmin=MIN\nmax=0.6\nmethod='METHOD'\nlink=[{name='x',nominal=10.4,plus=0.3,minus=0.1,dir=1},{name='y',nominal=10,plus=0.1,minus=0.1,dir=-1}]";

#[test]
fn stack_handles_unequal_tolerances() {
    let c = one(&STACK.replace("MIN", "0").replace("METHOD", "worst_case"));
    near(c.values["worst_min_mm"], 0.2);
    near(c.values["worst_max_mm"], 0.8);
    near(c.values["rss_max_mm"], 0.5 + 0.05f64.sqrt());
    near(c.values["share_pct:x"], 80.);
    assert!(!c.pass);
    // Mean 0.5, sigma 0.0745, limit 0.6: P(z < 1.342) = 0.9102
    assert!((c.values["monte_carlo_yield_pct"] - 91.02).abs() < 0.5);
}

#[test]
fn exact_limit_passes() {
    let s = STACK.replace("MIN", "0.2").replace("METHOD", "worst_case").replace("max=0.6", "max=0.8");
    assert!(one(&s).pass);
}

#[test]
fn bolt_matches_hand_calculation() {
    let c = one("[[bolt]]\nname='a'\nsize='M10'\nclass='8.8'\nload_n=10000\nsafety_factor=2");
    near(c.values["proof_load_n"], 33640.);
    near(c.values["torque_nm"], 50.46);
    // Separation governs: 25230 / 7500 = 3.364; proof: 8410 / 2500 = 3.364
    near(c.values["load_factor"], 3.364);
}

#[test]
fn bad_input_is_an_error_not_a_pass() {
    assert!(err("[[derate]]\nname='a'\nquantity='V'\nactual=nan\nrating=5\nlimit=0.5").contains("actual"));
    assert!(err("[[derate]]\nname='a'\nquantity='V'\nactual=1\nrating=5\nlimit=0.5\ntypo=1").contains("typo"));
    let empty = model::parse("[project]\nname='t'").unwrap();
    assert!(checks::run(&empty, Some(&[])).unwrap().verdict == Verdict::Incomplete);
}

// tests/plate.step: build123d, 80x60x10 plate, 4 holes of 6.6, one bore of 10, one boss of 20, filleted corners.
const PLATE: &str = include_str!("plate.step");

#[test]
fn step_tells_holes_from_shafts_and_fillets() {
    let f = step::read(PLATE).unwrap();
    let n = |k: Kind, d: f64| f.iter().filter(|x| x.kind == k && (x.diameter_mm - d).abs() < 1e-6).count();
    assert_eq!((n(Kind::Hole, 6.6), n(Kind::Hole, 10.), n(Kind::Shaft, 20.), n(Kind::Partial, 10.)), (4, 1, 1, 4));
    assert_eq!(f.len(), 10);
}

#[test]
fn model_is_compared_with_the_declaration() {
    let f = step::read(PLATE).unwrap();
    let run = |size: &str, extra: &str| {
        let t = format!("[project]\nname='t'\n[[hole]]\nname='h'\npurpose='clearance'\nsize='{size}'\ncount=4\n[[fit]]\nname='b'\ndiameter=10\nhole='H7'\nshaft='g6'\nwant='clearance'\n{extra}");
        checks::run(&model::parse(&t).unwrap(), Some(&f)).unwrap()
    };
    let r = run("M6", "");
    assert_eq!(r.verdict, Verdict::Incomplete);
    assert_eq!(r.open.len(), 1, "only the boss is undeclared: {:?}", r.open);
    let boss = "[[fit]]\nname='c'\ndiameter=20\nhole='H7'\nshaft='g6'\nwant='clearance'";
    assert_eq!(run("M6", boss).verdict, Verdict::Pass);
    assert_eq!(run("M5", boss).verdict, Verdict::Fail);
}

#[test]
fn bad_step_files_are_errors() {
    assert!(step::read("hello").is_err());
    assert!(step::read(&PLATE[..PLATE.len() / 2]).is_err());
    assert!(step::read(&PLATE.replace("MANIFOLD_SOLID_BREP", "OTHER")).is_err());
}

#[test]
fn mcp_replies() {
    let call = |n: &str, t: &str| mcp::handle(&json!({"id":1,"method":"tools/call","params":{"name":n,"arguments":{"project_toml":t}}})).unwrap();
    assert_eq!(call("cadproof_check", SCHEMA)["result"]["isError"], false);
    assert_eq!(call("cadproof_check", "nonsense")["result"]["isError"], true);
    assert!(mcp::handle(&json!({"method":"notifications/initialized"})).is_none());
}

#[test]
fn column_euler_and_johnson() {
    let c = |l: &str| one(&format!("[[column]]\nname='a'\nends='pinned'\nlength={l}\nload_n=1000\nyield_mpa=250\ne_gpa=200\ndiameter=20\nsafety_factor=1"));
    // Euler: pi^2 * 200000 * 7853.98 / 1000^2
    near(c("1000").values["critical_load_n"], 15503.1);
    // Johnson, KL/r = 20: 314.159 * 250 * (1 - 250*400/(4 pi^2 200000))
    near(c("100").values["critical_load_n"], 77545.1);
}

#[test]
fn shaft_fatigue_matches_hand_calculation() {
    // Su 440: ka .8988, kb .9281, Se = .8988*.9281*.814*220 = 149.4; bend = 32*17000/(pi*3375) = 51.31
    // twist = sqrt3*16*7500/(pi*3375) = 19.60; 1/n = 51.31/149.4 + 19.60/440
    let c = one("[[shaft]]\nname='a'\ndiameter=15\nbending_nmm=10000\ntorque_nmm=5000\nmaterial='1018-CD'\nkf_bending=1.7\nkf_torsion=1.5\nsafety_factor=2");
    assert!((c.values["endurance_limit_mpa"] - 149.4).abs() < 0.5, "{:?}", c.values);
    assert!((c.values["fatigue_safety_factor"] - 2.58).abs() < 0.02, "{:?}", c.values);
    assert!(err("[[shaft]]\nname='a'\ndiameter=15\nbending_nmm=1\ntorque_nmm=0\nmaterial='6061-T6'\nkf_bending=1\nkf_torsion=1\nsafety_factor=2").contains("no fatigue data"));
}

#[test]
fn shear_plate_and_bearing_match_hand_calculation() {
    let c = one("[[shear]]\nname='a'\nsize='M6'\nclass='8.8'\nload_n=1000\nplate_thickness=2\nplate_yield_mpa=250\nsafety_factor=3");
    near(c.values["bolt_shear_n"], 6726.7);
    near(c.values["safety_factor"], 3.0);
    let c = one("[[plate]]\nname='a'\nload_n=1500\nwidth=40\nthickness=5\nhole_diameter=10\nyield_mpa=250\nsafety_factor=2");
    near(c.values["peak_stress_mpa"], 24.223);
    let c = one("[[bearing]]\nname='a'\nkind='ball'\nrating_n=10000\nload_n=1000\nrpm=1000\nmin_hours=20000");
    near(c.values["l10_hours"], 16666.7);
    assert!(!c.pass && c.fix.is_some());
}
