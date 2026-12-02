import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

import copy
from pgmpy.inference import DBNInference
from pgmpy.factors.discrete import TabularCPD
from dbn_model import dbn_model


# Plans every day from today until the last exam (look-ahead month planner)
#
# How it works:
# 0. Belief update (inference): today's belief about understanding and fatigue, given what happened
#    on past days (actions and practice tests), using pgmpy's DBNInference
# 1. A plan says what to do for each exam on each day (rest, light or intense)
# 2. Using the DBN, predict how understanding, fatigue and stress change day by day under that plan
#    (next_belief does this with the DBN's own CPTs. pgmpy's DBNInference gives the same answers,
#    see unit_tests/test_dbn.py, but it is too slow for the thousands of plans tried here)
# 3. The plan's expected utility (EU) = exam success on each exam day - stress before each exam - fatigue
# 4. Look-ahead: to pick a day's actions, try every option for that day, keep the rest of the
#    plan the same, and compute the EU of the whole month. Keep the option with the highest EU.
#    Also try swapping that day with the next day (e.g. moving an intense block one day earlier).
#    Do this for every day, then go through the days again until nothing changes.
# 5. Do steps 1-4 twice, starting from "rest every day" and from "light every day",
#    and keep the plan with the higher EU (this avoids getting stuck on a worse plan)


# Settings
LIGHT_HOURS = 1        # hours in a light session (I'd use 2)
INTENSE_HOURS = 5      # hours in an intense block
MAX_HOURS = 16         # most hours of studying in one day (all exams together)
                       # (also: at most one intense block per day, since it uses the whole day's layout)
MAX_PASSES = 10        # how many times to go through the days (stops early when nothing changes)

ACTIONS = ["rest", "light", "intense"]   # 0 = rest, 1 = light, 2 = intense


# CPTs from the DBN (same numbers as dbn_model.py, so they are only written once)
# .values lets us look up a probability by state numbers, in the same order as the parents:
# understanding_table[today][yesterday][fatigue yesterday][action]
# fatigue_table[today][fatigue yesterday][load]
# stress_table[stress][understanding][fatigue]
understanding_table = dbn_model.get_cpds(('Understanding', 1)).values
fatigue_table = dbn_model.get_cpds(('Fatigue', 1)).values
stress_table = dbn_model.get_cpds(('Stress', 1)).values


def get_hours(actions):
    """
    Returns the total study hours for one day.
    actions = one action per exam, e.g. (2, 1) = intense for exam 1, light for exam 2
    """
    hours = 0
    for action in actions:
        if action == 1:
            hours = hours + LIGHT_HOURS
        elif action == 2:
            hours = hours + INTENSE_HOURS
    return hours


def get_load(hours):
    """
    Turns study hours into the DBN's Load state.
    0 = none (0 hours), 1 = light (1-4), 2 = heavy (5-7), 3 = very heavy (8+)
    """
    if hours == 0:
        return 0
    elif hours <= 4:
        return 1
    elif hours <= 7:
        return 2
    else:
        return 3


# Inference: today's belief (belief update)
#
# history = one entry per past day, oldest first:
#   {"actions": one action per exam, "tests": one practice test score per exam (None = no test)}
# The starting understanding can be known for sure ("understanding": 0, 1 or 2)
# or a probability for each state ("start": [Pr(low), Pr(medium), Pr(high)], e.g. from the static BN)

def get_start(exam):
    """
    Returns [Pr(low), Pr(medium), Pr(high)] for the starting understanding of one exam.
    """
    if "start" in exam:
        return exam["start"]
    start = [0.0, 0.0, 0.0]
    start[exam["understanding"]] = 1.0   # known for sure
    return start


def get_inference(start):
    """
    Returns DBNInference for a copy of the DBN where Pr(Understanding_0) = start
    (instead of the uniform 1/3 in dbn_model.py). The original DBN is not changed.
    """
    model = copy.deepcopy(dbn_model)

    # every column is the same (yesterday's action says nothing about it, see dbn_model.py)
    cpd_start = TabularCPD(
        variable=('Understanding', 0),
        variable_card=3,
        values=[[start[0]] * 3, [start[1]] * 3, [start[2]] * 3],
        evidence=[('Action', 0)],
        evidence_card=[3]
    )
    model.remove_cpds(model.get_cpds(('Understanding', 0)))
    model.add_cpds(cpd_start)
    return DBNInference(model)


def get_evidence(exam_number, fatigue_start, history):
    """
    Returns the evidence dictionary for one exam:
    fatigue at the start (day 0), then each past day's action, load and practice test score.
    (The starting understanding is in the DBN's prior, see get_inference.)
    """
    evidence = {('Fatigue', 0): fatigue_start}

    for day in range(len(history)):
        actions = history[day]["actions"]
        test = history[day]["tests"][exam_number]

        evidence[('Action', day + 1)] = actions[exam_number]
        evidence[('Load', day + 1)] = get_load(get_hours(actions))
        if test is not None:   # no practice test that day -> left out
            evidence[('PracticeTest', day + 1)] = test

    return evidence


def get_today_belief(exam_number, exam, fatigue_start, history):
    """
    Returns today's belief[u][f] = Pr(Understanding = u, Fatigue = f | evidence) for one exam.

    The planner needs both together, so it uses the product rule:
      Pr(u, f) = Pr(f) x Pr(u | f)
    Pr(f) is one query, Pr(u | f) is one query per fatigue state (with f added as evidence).
    """
    day = len(history)
    start = get_start(exam)

    if day == 0:   # nothing has happened yet, so the belief is the start
        belief = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
        for u in range(3):
            belief[u][fatigue_start] = start[u]
        return belief

    inference = get_inference(start)
    evidence = get_evidence(exam_number, fatigue_start, history)

    # Pr(Fatigue_t)
    result = inference.query(variables=[('Fatigue', day)], evidence=evidence)
    pr_f = result[('Fatigue', day)].values

    belief = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
    for f in range(2):
        # Pr(Understanding_t | Fatigue_t = f)
        evidence_with_f = {**evidence, ('Fatigue', day): f}
        result = inference.query(variables=[('Understanding', day)], evidence=evidence_with_f)
        pr_u_given_f = result[('Understanding', day)].values
        for u in range(3):
            belief[u][f] = pr_f[f] * pr_u_given_f[u]

    return belief


# Prediction: how the belief changes under a plan

def next_belief(belief, action, load):
    """
    Predicts tomorrow's belief from today's (one step forward in the DBN).

    belief[u][f] = Pr(Understanding = u, Fatigue = f), a 3 x 2 table that adds up to 1
    For every way to be today (u, f) and every way to be tomorrow (new_u, new_f):
      Pr(new_u, new_f) += Pr(u, f) x Pr(new_u | u, f, action) x Pr(new_f | f, load)
    This is the same as "Inference over time" in the DBN slides:
    take the marginal of one day, enter it into the next day, repeat.
    """
    new_belief = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
    for u in range(3):
        for f in range(2):
            for new_u in range(3):
                for new_f in range(2):
                    new_belief[new_u][new_f] += (belief[u][f]
                                                 * understanding_table[new_u][u][f][action]
                                                 * fatigue_table[new_f][f][load])
    return new_belief


def pr_understanding(belief):
    """Returns [Pr(low), Pr(medium), Pr(high)] (adds up the fatigue columns)."""
    return [belief[u][0] + belief[u][1] for u in range(3)]


def pr_tired(belief):
    """Returns Pr(Fatigue = tired)."""
    return belief[0][1] + belief[1][1] + belief[2][1]


def pr_stress(belief):
    """Returns Pr(Stress = high) = sum of Pr(u, f) x Pr(high stress | u, f)."""
    total = 0.0
    for u in range(3):
        for f in range(2):
            total += belief[u][f] * stress_table[1][u][f]
    return total


def predict(exam_number, exams, fatigue_start, plan):
    """
    Returns the belief for every day for one exam, following the plan.
    beliefs[0] = yesterday (the start), beliefs[1] = end of today, beliefs[2] = end of tomorrow, ...
    """
    exam = exams[exam_number]
    if "belief" in exam:
        belief = exam["belief"]   # today's belief (see get_today_belief)
    else:
        belief = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
        belief[exam["understanding"]][fatigue_start] = 1.0   # start is known (evidence)

    beliefs = [belief]
    for actions in plan:
        action = actions[exam_number]
        load = get_load(get_hours(actions))
        belief = next_belief(belief, action, load)
        beliefs.append(belief)
    return beliefs


# Utility functions (same style as decision.py: reference point val = 0)

def util_exam(understanding, fatigue):
    """
    Utility of walking into the exam with this understanding and fatigue.
    understanding = 0 (low), 1 (medium), 2 (high)
    fatigue = 0 (rested), 1 (tired)
    value in [-8, +6]
    """
    val = 0
    if understanding == 0:
        val = val - 6     # likely to fail
    elif understanding == 1:
        val = val + 2     # likely to pass
    else:
        val = val + 6     # likely to do well

    if fatigue == 1:
        val = val - 2     # tired on exam day (e.g. cramming the night before)
    return val


def util_stress(stress):
    """
    Utility of one day's stress for one exam (counted every day until the exam).
    stress = 0 (low), 1 (high)
    """
    val = 0
    if stress == 1:
        val = val - 1     # stressed about the exam that day
    return val


def util_fatigue(fatigue):
    """
    Utility of one day's fatigue (counted every day, shared by all exams).
    fatigue = 0 (rested), 1 (tired)
    """
    val = 0
    if fatigue == 1:
        val = val - 1     # being worn out
    return val


def get_month_eu(exams, fatigue_start, plan):
    """
    Returns the expected utility of the whole plan:
      for each exam: EU of understanding and fatigue on exam day + EU of stress every day before it
      for each day: EU of fatigue
    """
    eu = 0.0

    for exam_number in range(len(exams)):
        beliefs = predict(exam_number, exams, fatigue_start, plan)
        days_left = exams[exam_number]["days_left"]

        # how I do on the exam = belief on exam day (after the optional morning review)
        exam_belief = beliefs[days_left + 1]
        for u in range(3):
            for f in range(2):
                eu += exam_belief[u][f] * util_exam(u, f)

        # stress on each day from today until the exam (exam day included)
        for day in range(1, days_left + 2):
            pr_high = pr_stress(beliefs[day])
            eu += pr_high * util_stress(1) + (1 - pr_high) * util_stress(0)

        # fatigue is the same for every exam (it only depends on the load), so keep exam 0's
        if exam_number == 0:
            fatigue_beliefs = beliefs

    # fatigue on each day
    for day in range(1, len(plan) + 1):
        tired = pr_tired(fatigue_beliefs[day])
        eu += tired * util_fatigue(1) + (1 - tired) * util_fatigue(0)

    return eu


def get_options(exams, day):
    """
    Returns every possible set of actions for one day (one action per exam).
    day = 0 is today. On exam day, only a light review (or rest) for that exam. Nothing after it.
    Left out: more than one intense block (an intense day uses the whole day's layout),
    and more than MAX_HOURS hours.
    """
    options = [()]
    for exam in exams:
        if day < exam["days_left"]:
            choices = [0, 1, 2]
        elif day == exam["days_left"]:
            choices = [0, 1]   # exam day: a light review (refresh, practice test) is allowed
        else:
            choices = [0]   # exam already done
        # add each choice for this exam to every option so far
        options = [option + (choice,) for option in options for choice in choices]

    allowed = []
    for option in options:
        if option.count(2) <= 1 and get_hours(option) <= MAX_HOURS:
            allowed.append(option)
    return allowed


def improve_plan(exams, fatigue_start, plan):
    """
    Improves the plan one day at a time (look-ahead, see the top) until nothing changes.
    """
    last_day = len(plan)

    for one_pass in range(MAX_PASSES):
        old_plan = list(plan)

        for day in range(last_day):
            # the current choice for this day is the one to beat
            best_option = plan[day]
            best_eu = get_month_eu(exams, fatigue_start, plan)

            # try every option for this day (the other days stay the same)
            for option in get_options(exams, day):
                plan[day] = option
                eu = get_month_eu(exams, fatigue_start, plan)
                if eu > best_eu:
                    best_option = option
                    best_eu = eu
            plan[day] = best_option

            # try swapping this day with the next day (only if both days allow it)
            if day + 1 < last_day:
                today, tomorrow = plan[day], plan[day + 1]
                if tomorrow in get_options(exams, day) and today in get_options(exams, day + 1):
                    plan[day], plan[day + 1] = tomorrow, today
                    if get_month_eu(exams, fatigue_start, plan) <= best_eu:
                        plan[day], plan[day + 1] = today, tomorrow   # not better, swap back

        # nothing changed in this pass, so the plan is done
        if plan == old_plan:
            break

    return plan


def make_month_plan(exams, fatigue_start):
    """
    Returns the plan: one set of actions (one per exam) for every day until the last exam.
    Improves 2 starting plans ("rest every day" and "light every day") and keeps the better one.
    """
    last_day = max(exam["days_left"] for exam in exams) + 1   # up to and including the last exam day
    best_plan = None
    best_eu = None

    for start_action in [0, 1]:   # 0 = rest every day, 1 = light every day
        plan = []
        for day in range(last_day):
            options = []
            for exam in exams:
                if day <= exam["days_left"]:
                    options.append(start_action)
                else:
                    options.append(0)   # no studying for an exam after its exam day
            plan.append(tuple(options))

        plan = improve_plan(exams, fatigue_start, plan)
        eu = get_month_eu(exams, fatigue_start, plan)
        if best_eu is None or eu > best_eu:
            best_plan = plan
            best_eu = eu

    return best_plan

def get_today_eus(exams, fatigue_start, plan):
    """
    Returns the EU of every option for today (the rest of the plan stays the same).
    Used to show why today's actions were picked.
    """
    today_eus = []
    chosen = plan[0]
    for option in get_options(exams, 0):
        plan[0] = option
        today_eus.append((option, get_month_eu(exams, fatigue_start, plan)))
    plan[0] = chosen
    return today_eus


def print_plan(exams, plan):
    """Prints the plan, one line per day."""
    for day in range(len(plan)):
        line = f"  day {day:2}   "
        for exam_number in range(len(exams)):
            line += f"{exams[exam_number]['name']}: {ACTIONS[plan[day][exam_number]]:9}"
        line += f"({get_hours(plan[day])} h)"
        print(line)


if __name__ == "__main__":

    # Each exam: name, days left until the exam, starting understanding (0 = low, 1 = medium, 2 = high)
    # fatigue_start: 0 = rested, 1 = tired (yesterday)
    scenarios = {
        "Struggling student, 1 exam in 10 days": [
            {"name": "COSC 329", "days_left": 10, "understanding": 0}],
        "Advanced student, 1 exam in 10 days": [
            {"name": "COSC 329", "days_left": 10, "understanding": 2}],
        "Back-to-back exams (in 7 and 8 days)": [
            {"name": "COSC 329", "days_left": 7, "understanding": 0},
            {"name": "COSC 421", "days_left": 8, "understanding": 0}],
    }
    fatigue_start = 0

    for label, exams in scenarios.items():
        plan = make_month_plan(exams, fatigue_start)
        print(label)
        print_plan(exams, plan)

        print("  EU of each option for today:")
        for option, eu in get_today_eus(exams, fatigue_start, plan):
            names = ", ".join(ACTIONS[action] for action in option)
            print(f"    {names:20} EU = {eu:6.2f}")

        print("  Pr(understanding = low, medium, high) on each exam day:")
        for exam_number in range(len(exams)):
            beliefs = predict(exam_number, exams, fatigue_start, plan)
            pr_u = pr_understanding(beliefs[exams[exam_number]["days_left"] + 1])
            print(f"    {exams[exam_number]['name']}: {pr_u[0]:.2f}, {pr_u[1]:.2f}, {pr_u[2]:.2f}")
        print()
