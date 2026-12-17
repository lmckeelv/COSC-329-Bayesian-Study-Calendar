import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)
# pgmpy divides 0 by 0 inside DBNInference when a state is impossible.
# The answers are still correct, so the warning is hidden.
warnings.filterwarnings("ignore", category=RuntimeWarning)

from pgmpy.inference import DBNInference
from dbn_model import dbn_model
from dbn_planner import (get_today_belief, predict, pr_understanding, pr_tired, pr_stress,
                         get_hours, get_load, make_month_plan)
from dbn_calendar import get_start_understanding, get_day_actions, SESSION_NOTE

inference = DBNInference(dbn_model)

# Action 0 = rest, 1 = light, 2 = intense
# Load 0 = none, 1 = light (1-4 hours), 2 = heavy (5-7 hours), 3 = very heavy (8+ hours)
# Understanding 0 = low, 1 = medium, 2 = high
# Fatigue 0 = rested, 1 = tired
# Stress 0 = low, 1 = high
# PracticeTest 0 = poor, 1 = okay, 2 = good

# Starting point for most tests: low understanding and rested yesterday
start = {('Understanding', 0): 0, ('Fatigue', 0): 0}


def test_stress_after_intense_day():
    """
    Low understanding => rested => intense study session.
    What is the Pr(Stress_1 = high)?

    Understanding:
    low = 0.2
    med = 0.6
    high = 0.2
    
    Fatigue:
    rested = 0.3
    tired = 0.7
    
    
    Pr(high stress) (rested and tired):
    
    Understanding low: 0.3 * 0.50 + 0.7 * 0.80 = 0.71 * 0.2 = 0.142
    Understanding medium: 0.3 * 0.25 + 0.7 * 0.55 = 0.46 * 0.6 = 0.276
    Understanding high: 0.3 * 0.05 + 0.7 * 0.15 = 0.12 * 0.2 = 0.024
      
    Pr(Stress_1 = high) = (understanding low + medium + high) =  0.142 + 0.276 + 0.024 = 0.442
    """
    evidence = {**start, ('Action', 1): 2, ('Load', 1): 2}
    result = inference.query(variables=[('Stress', 1)], evidence=evidence)
    pr_stress_high = result[('Stress', 1)].values[1]
    assert abs(pr_stress_high - 0.442) < 0.0001
    print(f"Passed Test #1: {pr_stress_high:.4f}, answer = 0.4420")


def test_two_intense_days():
    """
    
    Low understanding => rested => 2 intense study sessions.
    What is the Pr(Understanding_2 = high)?
    
    Understanding:
    low = 0.2
    med = 0.6
    high = 0.2
    
    Fatigue:
    rested = 0.3
    tired = 0.7
    
    Pr(high on day 2 | intense):
    
    low: 0.3 * 0.20 + 0.7 * 0.10 = 0.13 * 0.2 = 0.026
    medium: 0.3 * 0.55 + 0.7 * 0.35 = 0.41 * 0.6 = 0.246
    high: 0.3 * 0.99 + 0.7 * 0.97 = 0.976 * 0.2 = 0.1952
        
    Pr(high on day 2 | intense) = (low + medium + high) =  0.026 + 0.246 + 0.1952 = 0.4672

    """
    evidence = {**start, ('Action', 1): 2, ('Load', 1): 2,
                         ('Action', 2): 2, ('Load', 2): 2}
    result = inference.query(variables=[('Understanding', 2)], evidence=evidence)
    pr_high = result[('Understanding', 2)].values[2]
    assert abs(pr_high - 0.4672) < 0.0001
    print(f"Passed Test #2: Pr(high) = {pr_high:.4f}, answer = 0.4672")


def test_good_practice_test():
    """
    Low understanding => rested => 2 intense study sessions then good practice test.

    Before test:    
    Understanding:
    low = 0.2
    med = 0.6
    high = 0.2
    
    Bayes' rule Pr(good | understanding) = 0.05, 0.20, 0.70:
    
    Pr(high on day 2 | intense):
    
    low: 0.2 * 0.05 = 0.01
    medium: 0.6 * 0.20 = 0.12
    high: 0.2 * 0.70 = 0.14
        
    Pr(high | good) = 0.14 / 0.27 = 0.518519
    
    Pr(tired) = 0.70 (not dependent on test score)
    
    Pr(high, tired) = 0.518519 * 0.70 = 0.362963
    """
    exam = {"understanding": 0}
    history = [{"actions": (2,), "tests": (2,)}]
    belief = get_today_belief(0, exam, 0, history)
    assert abs(belief[2][1] - 0.362963) < 0.0001
    print(f"Passed test #3: good practice test, Pr(high, tired) = {belief[2][1]:.4f}, answer = 0.3630")


def test_planner_matches_pgmpy():
    """
    Next_belief must match pgmpy DBNInference.
    Tests two exams back to back (combined study load).
    """
    exams = [{"name": "COSC 329", "days_left": 7, "understanding": 0},
             {"name": "COSC 421", "days_left": 8, "understanding": 0}]
    plan = make_month_plan(exams, 0)

    for exam_number in range(len(exams)):
        beliefs = predict(exam_number, exams, 0, plan)

        evidence = {('Understanding', 0): 0, ('Fatigue', 0): 0}
        for day in range(len(plan)):
            evidence[('Action', day + 1)] = plan[day][exam_number]
            evidence[('Load', day + 1)] = get_load(get_hours(plan[day]))

        for day in range(1, len(plan) + 1):
            result = inference.query(variables=[('Understanding', day), ('Fatigue', day), ('Stress', day)],
                                     evidence=evidence)
            pgmpy_u = result[('Understanding', day)].values
            planner_u = pr_understanding(beliefs[day])
            for u in range(3):
                assert abs(planner_u[u] - pgmpy_u[u]) < 0.0001
            assert abs(pr_tired(beliefs[day]) - result[('Fatigue', day)].values[1]) < 0.0001
            assert abs(pr_stress(beliefs[day]) - result[('Stress', day)].values[1]) < 0.0001

    print("Passed test #4: planner predictions == pgmpy's DBNInference")


def test_students_get_different_plans():
    struggling = [{"name": "COSC 329", "days_left": 10, "understanding": 0}]
    advanced = [{"name": "COSC 329", "days_left": 10, "understanding": 2}]
    assert make_month_plan(struggling, 0)[0] == (2,)
    assert make_month_plan(advanced, 0)[0] == (1,)
    print("Passed test #5: struggling -> intense, advanced -> light today")


def test_poor_test_means_more_studying():
    """
    Poor test score => more study hours in the new plan than a good score.
    """
    exam = {"understanding": 0}
    hours = {}
    for score in [0, 2]:   # 0 = poor, 2 = good
        belief = get_today_belief(0, exam, 0, [{"actions": (2,), "tests": (score,)}])
        plan = make_month_plan([{"name": "COSC 329", "days_left": 9, "belief": belief}], 0)
        hours[score] = sum(get_hours(actions) for actions in plan)
    assert hours[0] > hours[2]
    print(f"Passed test #6: poor test -> {hours[0]} hours planned, good test -> {hours[2]} hours planned")


def test_start_from_static_bayes_net():
    """
    low confidence, 3 hard concepts -> Pr(Mastery = high) = 0.15 (for each concept).
    0 mastered: 0.85 * 0.85 * 0.85 = 0.614125
    1 mastered: 3 * 0.15 * 0.85 * 0.85 = 0.325125 
    0.614125 + 0.325125 = 0.93925 -> low
    2 mastered: 3 * 0.15 * 0.15 * 0.85 = 0.057375 -> medium
    3 mastered: 0.15 * 0.15 * 0.15 = 0.003375 -> high
    """
    start_u = get_start_understanding({"confidence": 0, "difficulty": [1, 1, 1]})
    assert abs(start_u[0] - 0.93925) < 0.0001
    assert abs(start_u[1] - 0.057375) < 0.0001
    assert abs(start_u[2] - 0.003375) < 0.0001
    print(f"Passed test #7: struggling start: low {start_u[0]:.4f}, medium {start_u[1]:.4f}, high {start_u[2]:.4f}")


def test_past_days_from_calendar():
    """
    Sessions still in the calendar = done, deleted sessions = skipped (which is equivalent to rest).
    """
    exams = [{"title": "COSC 329 Final Exam"}, {"title": "COSC 421 Midterm"}]
    events = [{"summary": "Intense study: COSC 329 Final Exam", "description": SESSION_NOTE + "okay"}]

    actions, tests = get_day_actions(events, exams)
    assert actions == (2, 0)
    assert tests == (1, None)

    actions, tests = get_day_actions([], exams)   # every session deleted
    assert actions == (0, 0)
    print("Passed test #8: past days are read in the calendar for history, deleted sessions are treated as rest")


test_stress_after_intense_day()
test_two_intense_days()
test_good_practice_test()
test_planner_matches_pgmpy()
test_students_get_different_plans()
test_poor_test_means_more_studying()
test_start_from_static_bayes_net()
test_past_days_from_calendar()
print()
print("Finished test_dbn.py. All unit tests were passed.")
