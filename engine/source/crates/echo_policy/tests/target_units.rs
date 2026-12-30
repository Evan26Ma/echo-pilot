use echo_policy::{
    CostModel, InternalScorer, JointPolicySolver, LinearScorer, RerollPolicySolver, ScorerError,
    UpgradePolicySolver, UpgradePolicySolverError,
};

#[test]
fn linear_conversion_removes_main_score_once_for_all_solvers() {
    let scorer = LinearScorer::mc_boost_assistant_scorer([
        1., 1., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0.,
    ])
    .unwrap();
    let target = scorer.target_from_display(120.).unwrap();
    assert_eq!(target, 7000);
    assert_eq!(scorer.target_from_display(50.).unwrap(), 0);
    assert_eq!(scorer.target_from_display(40.).unwrap(), 0);
    let full = [(0, 105), (1, 210), (2, 64), (3, 81), (4, 64)];
    assert_eq!(scorer.echo_score_internal(&full).unwrap(), target);
    let mut upgrade = UpgradePolicySolver::new(&scorer, target, CostModel::tuner_only()).unwrap();
    upgrade.lambda_search(1e-9, 100).unwrap();
    let mut reroll = RerollPolicySolver::with_scorer(&scorer).unwrap();
    reroll.set_target(target).unwrap();
    reroll.solve().unwrap();
    let mut joint =
        JointPolicySolver::new(&scorer, CostModel::tuner_only(), 1000., target).unwrap();
    joint.derive_policy(1e-9, 100).unwrap();
    assert_eq!(upgrade.get_success_probability_for_echo(&full).unwrap(), 1.);
    assert_eq!(reroll.expected_lock_cost_for_echo(&full).unwrap(), 0.);
    assert_eq!(
        joint.get_decision(&full).unwrap(),
        echo_policy::JointDecision::Keep
    );
    // Lowering one roll drops the echo below target in every solver.
    let short = [(0, 63), (1, 210), (2, 64), (3, 81), (4, 64)];
    assert!(scorer.echo_score_internal(&short).unwrap() < target);
    assert_eq!(
        upgrade.get_success_probability_for_echo(&short).unwrap(),
        0.
    );
    assert!(reroll.expected_lock_cost_for_echo(&short).unwrap() > 0.);
    assert_ne!(
        joint.get_decision(&short).unwrap(),
        echo_policy::JointDecision::Keep
    );
}

#[test]
fn display_conversion_validates_range_and_documents_rounding() {
    let scorer = LinearScorer::default([1.; 13]).unwrap();
    for invalid in [
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
        -1.,
        f64::MAX,
        655.36,
    ] {
        assert!(matches!(
            scorer.target_from_display(invalid),
            Err(ScorerError::InvalidTargetScore { .. })
        ));
    }
    assert_eq!(scorer.target_from_display(0.).unwrap(), 0);
    assert_eq!(scorer.target_from_display(0.004).unwrap(), 0);
    assert_eq!(scorer.target_from_display(0.005).unwrap(), 1);
    assert_eq!(scorer.target_from_display(80.).unwrap(), 8000);
    assert_eq!(scorer.target_from_display(655.35).unwrap(), u16::MAX);
    let impossible = scorer.target_from_display(101.).unwrap();
    assert!(matches!(
        UpgradePolicySolver::new(&scorer, impossible, CostModel::tuner_only()),
        Err(UpgradePolicySolverError::TargetScoreImpossible { .. })
    ));
}
