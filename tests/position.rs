use cadproof::{
    checks::{self, Verdict},
    model,
    step::{self, Kind},
};

const SPEC: &str = include_str!("../examples/pattern.toml");

#[test]
fn radial_limits_and_unique_axes() {
    let p = model::parse(SPEC).unwrap();
    let original = step::load("examples/backplate.step").unwrap();
    let run = |features: &[_]| checks::run(&p, Some(features)).unwrap();
    let mut changed = original.clone();
    changed.reverse();
    changed[0].axis = [0., 0., -1.];
    changed[0].origin_mm[0] += 0.06;
    changed[0].origin_mm[1] += 0.08;
    // sqrt(0.06² + 0.08²) = 0.1 mm, inclusive.
    assert_eq!(run(&changed).verdict, Verdict::Pass);
    changed[0].origin_mm[0] += 0.001;
    let report = run(&changed);
    assert_eq!(report.verdict, Verdict::Fail);
    let c = report
        .checks
        .iter()
        .find(|c| c.kind == "hole_position")
        .unwrap();
    assert_eq!(c.values["matched"], 3.);
    assert!(c.fix.is_some());
    for mode in 0..4 {
        changed = original.clone();
        match mode {
            0 => changed[0].axis = [1., 0., 0.],
            1 => changed[0].kind = Kind::Shaft,
            2 => changed[0].diameter_mm = 4.,
            _ => changed[0] = changed[1].clone(),
        }
        assert_eq!(run(&changed).verdict, Verdict::Fail);
    }
    for spec in [
        SPEC.replace("[40,25]", "[40,-25]"),
        SPEC.replace("= 0.1", "= 100"),
    ] {
        assert_eq!(
            checks::run(&model::parse(&spec).unwrap(), Some(&original))
                .unwrap()
                .verdict,
            Verdict::Fail
        );
    }
    assert_eq!(checks::run(&p, None).unwrap().verdict, Verdict::Incomplete);
}
#[test]
fn invalid_patterns_are_errors_even_without_step() {
    for spec in [
        SPEC.replace("= 4", "= 3"),
        SPEC.replace("= 0.1", "= -1"),
        SPEC.replace("= 0.1", "= nan"),
        SPEC.replace("centers_xy", "# centers_xy"),
        SPEC.replace("position_tolerance_mm", "# position_tolerance_mm"),
    ] {
        assert!(checks::run(&model::parse(&spec).unwrap(), None).is_err());
    }
}
