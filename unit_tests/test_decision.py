from decision import get_probabilities, get_meu_action, util_success, util_stress


# REMEMBER to run model.py first!

# Days 0 = few (0-3 days), 1 = some (4-10 days), 2 = many (11+ days)
# Difficulty 0 = easy, 1 = hard
# Confidence 0 = low, 1 = moderate, 2 = high

struggling = {'Days': 0, 'Difficulty1': 1, 'Difficulty2': 1, 'Difficulty3': 1, 'Confidence': 0}
average = {'Days': 1, 'Difficulty1': 1, 'Difficulty2': 0, 'Difficulty3': 1, 'Confidence': 1}
advanced = {'Days': 2, 'Difficulty1': 0, 'Difficulty2': 0, 'Difficulty3': 1, 'Confidence': 2}


def test_pr_ready_by_hand():
    """
    Struggling student => low confidence => 3 hard concepts.
    What is the Pr(Ready = yes)?

    Pr(Mastery = high) = 0.15 (for each concept)

    0 mastered: 0.85 * 0.85 * 0.85 = 0.614125 * 0.05 = 0.030706
    1 mastered: 3 * 0.15 * 0.85 * 0.85 = 0.325125 * 0.25 = 0.081281
    2 mastered: 3 * 0.15 * 0.15 * 0.85 = 0.057375 * 0.60 = 0.034425
    3 mastered: 0.15 * 0.15 * 0.15 = 0.003375 * 0.95 = 0.003206

    Pr(Ready = yes) = (0 + 1 + 2 + 3 mastered) = 0.030706 + 0.081281 + 0.034425 + 0.003206 = 0.149618
    """
    pr_ready, pr_stress = get_probabilities(struggling)
    assert abs(pr_ready - 0.149618) < 0.0001
    print(f"Passed test #1: Pr(Ready = yes) = {pr_ready:.4f}, answer = 0.1496")


def test_pr_stress_by_hand():
    """
    Struggling student => few days left.
    What is the Pr(Stress = high)?

    Ready (from test #1):
    no = 0.850382
    yes = 0.149618

    Pr(high stress | not ready, few days) = 0.90
    Pr(high stress | ready, few days) = 0.20

    Pr(Stress = high) = 0.850382 * 0.90 + 0.149618 * 0.20 = 0.765344 + 0.029924 = 0.795268
    """
    pr_ready, pr_stress = get_probabilities(struggling)
    assert abs(pr_stress - 0.795268) < 0.0001
    print(f"Passed test #2: Pr(Stress = high) = {pr_stress:.4f}, answer = 0.7953")


def test_probabilities_in_range():
    """
    Every probability is between 0 and 1.
    """
    for evidence in [struggling, average, advanced]:
        pr_ready, pr_stress = get_probabilities(evidence)
        assert 0 <= pr_ready <= 1
        assert 0 <= pr_stress <= 1
    print("Passed test #3: all probabilities are between 0 and 1")


def test_utility_in_range():
    """
    Total utility (success + stress) stays within [-10, +10] (every action, ready and stress state).
    """
    for action in ["intense", "light", "rest"]:
        for ready in [0, 1]:
            for stress in [0, 1]:
                total = util_success(action, ready) + util_stress(action, stress)
                assert -10 <= total <= 10
    print("Passed test #4: every total utility is within [-10, +10]")


def test_meu_picks_highest_eu():
    """
    Check that get_meu_action returns the action w/ highest EU.
    """
    for evidence in [struggling, average, advanced]:
        pr_ready, pr_stress = get_probabilities(evidence)
        action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)

        best_eu = max(eu_intense, eu_light, eu_rest)
        if action == "intense":
            assert eu_intense == best_eu
        elif action == "light":
            assert eu_light == best_eu
        else:
            assert eu_rest == best_eu
    print("Passed test #5: the chosen action has the highest EU")


def test_students_get_different_actions():
    expected = [(struggling, "intense"), (average, "light"), (advanced, "rest")]

    for evidence, expected_action in expected:
        pr_ready, pr_stress = get_probabilities(evidence)
        action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)
        assert action == expected_action, f"expected {expected_action}, got {action}"

    print("Passed test #6: struggling -> intense, average -> light, advanced -> rest")


def test_difficulty_changes_action():
    """
    Only the concept difficulties change (confidence unknown, 11+ days left).
    3 hard concepts => intense, 2 hard concepts => light, 0 hard concepts => rest.
    """
    all_hard = {'Days': 2, 'Difficulty1': 1, 'Difficulty2': 1, 'Difficulty3': 1}
    all_easy = {'Days': 2, 'Difficulty1': 0, 'Difficulty2': 0, 'Difficulty3': 0}
    two_hard = {'Days': 2, 'Difficulty1': 1, 'Difficulty2': 0, 'Difficulty3': 1}

    action_hard, *_ = get_meu_action(*get_probabilities(all_hard))
    action_easy, *_ = get_meu_action(*get_probabilities(all_easy))
    action_two, *_ = get_meu_action(*get_probabilities(two_hard))

    assert action_hard == "intense"
    assert action_two == "light"
    assert action_easy == "rest"
    print("Passed test #7: 3 hard -> intense, 2 hard -> light, 0 hard -> rest")


test_pr_ready_by_hand()
test_pr_stress_by_hand()
test_probabilities_in_range()
test_utility_in_range()
test_meu_picks_highest_eu()
test_students_get_different_actions()
test_difficulty_changes_action()
print()
print("Finished test_decision.py. All unit tests were passed.")