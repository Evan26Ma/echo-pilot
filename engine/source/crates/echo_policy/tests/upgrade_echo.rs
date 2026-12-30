use echo_policy::{
    CostModel, FixedScorer, InternalScorer, ScorerError, UpgradePolicySolver,
    UpgradePolicySolverError as Error,
};

fn fixed_solver() -> UpgradePolicySolver {
    let scorer = FixedScorer::new([1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]).unwrap();
    UpgradePolicySolver::new(&scorer, 2, CostModel::tuner_only()).unwrap()
}

#[test]
fn rejects_invalid_echoes_even_when_fixed_scoring_ignores_values() {
    let mut solver = fixed_solver();
    solver.lambda_search(1e-9, 100).unwrap();
    let invalid: &[&[(usize, u16)]] = &[
        &[(13, 63)],
        &[(usize::MAX, 63)],
        &[(0, 64)],
        &[(0, 0)],
        &[(0, u16::MAX)],
        &[(0, 63), (0, 105)],
        &[(0, 63), (1, 126), (2, 64), (3, 81), (4, 64), (5, 30)],
    ];
    for echo in invalid {
        assert!(matches!(
            solver.get_decision_for_echo(echo),
            Err(Error::InvalidEcho)
        ));
        assert!(matches!(
            solver.get_success_probability_for_echo(echo),
            Err(Error::InvalidEcho)
        ));
    }
}

#[test]
fn queries_obey_policy_and_resource_cache_lifecycle() {
    let mut solver = fixed_solver();
    for echo in [&[][..], &[(0, 63), (1, 126)][..]] {
        assert!(matches!(
            solver.get_decision_for_echo(echo),
            Err(Error::PolicyNotDerived)
        ));
        assert!(matches!(
            solver.get_success_probability_for_echo(echo),
            Err(Error::PolicyNotDerived)
        ));
    }
    solver.derive_policy_at_lambda(0.0);
    assert!(matches!(
        solver.get_success_probability_for_echo(&[]),
        Err(Error::ExpectedResourcesNotComputed)
    ));
    solver.calculate_expected_resources().unwrap();
    // Without abandonment, drawing both specified types among five of thirteen has probability 5/39.
    assert!((solver.get_success_probability_for_echo(&[]).unwrap() - 5.0 / 39.0).abs() < 1e-12);
    // A rejected target keeps the derived policy; an accepted one invalidates it.
    assert!(matches!(
        solver.update_target_score(3),
        Err(Error::TargetScoreImpossible { .. })
    ));
    assert!(solver.is_policy_derived());
    solver.update_target_score(1).unwrap();
    assert!(matches!(
        solver.get_success_probability_for_echo(&[(0, 63)]),
        Err(Error::PolicyNotDerived)
    ));
    solver.lambda_search(1e-9, 100).unwrap();
    assert_eq!(
        solver.get_success_probability_for_echo(&[(0, 63)]).unwrap(),
        1.0
    );
}

struct InconsistentScorer;
impl InternalScorer for InconsistentScorer {
    fn buff_score_internal(&self, _: usize, _: u16) -> Result<u16, ScorerError> {
        Ok(2)
    }
    fn build_score_pmfs(&self) -> Vec<Vec<(u16, f64)>> {
        vec![vec![(1, 1.)]; 13]
    }
}
#[test]
fn rejects_scores_absent_from_custom_pmfs() {
    assert!(matches!(
        UpgradePolicySolver::new(&InconsistentScorer, 1, CostModel::tuner_only()),
        Err(Error::InvalidScore)
    ));
}
