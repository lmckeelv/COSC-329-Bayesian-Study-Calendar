import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

import pickle
from pgmpy.inference import BeliefPropagation

# Actions:
#  "intense" = an intense, mandatory 5-hour study block today
#  "light" = a light 1-hour review session today
#  "rest" = clear today's calendar for a rest day


# TODO 
# Implement Distributed Practice and Practice Testing, personalize for ADD
# Ideas: intense -> full study day: a morning block (e.g. 9–12, breaks each hour), afternoon free, a 2-hr evening block
# light -> fcused morning: one ~2–2.5 hr block, one course, with a break
# split up rest days?
# Modeling warm-up time or the cost of switching between subjects? (hard to switch focus, not effective studying the first hour)

try:
    with open("model.pkl", "rb") as f:
        model = pickle.load(f)
except FileNotFoundError:
    print("Error: run 'model.py' first")
    exit()

inference = BeliefPropagation(model)


# Inference: retrieve from the Bayes net Pr(Ready = yes | evidence) and Pr(Stress = high | evidence)
def get_probabilities(evidence):

    # Pr(Ready | evidence)
    # values[0] = Pr(Ready = no), values[1] = Pr(Ready = yes)
    query_result = inference.query(variables=['Ready'], evidence=evidence)
    pr_ready = float(query_result.values[1]) # chance that student is ready for exam

    # Pr(Stress | evidence)
    # values[0] = Pr(Stress = low), values[1] = Pr(Stress = high)
    query_result = inference.query(variables=['Stress'], evidence=evidence)
    pr_stress = float(query_result.values[1])

    return pr_ready, pr_stress # return both

#   Step 2. Expected utility: give each action a score

# Utility function for exam success (0 = not ready 1 = ready)
def util_success(action, ready):

    # reference point
    val = 0

    # I chose the values so that exam sucess has slightly more import than stress
    # I made this decision based on the personal utility of the planner, since
    # I plan to use it for my own actual exams, post-project submission.
    # The planner doesn't take into consideration how outside sources can also be used to manage stress
    # (B.A.R.K. program, time with friends, meaningful volunteering, etc.)
    
    if action == "intense":
        if ready == 0:
            val = val + 6 # long study block is the most helpful if not ready
        else:
            val = val - 3 # if ready, a long session is redundant

    elif action == "light":
        if ready == 0:
            val = val + 2 # if not ready, helps, but less
        else:
            val = val + 3 # if ready, a light session acts as a refresher and improves confidence

    elif action == "rest":
        if ready == 0:
            val = val - 6 # don't rest if not ready
        else:
            val = val + 7 # can rest if ready (should, especially if it came after the cost of a long study session)

    return val


# Utility function, part 2: stress
def util_stress(action, stress):
    """
    Returns the stress part of the utility of an action,
    given whether the student is stressed or not
    action = "intense", "light" or "rest"
    stress = 0 ( low )
           = 1 ( high )
    """

    # reference point
    val = 0

    if action == "intense":
        if stress == 0:
            val = val + 2 # long session if low stress is doable
        else:
            val = val - 2 # high stress long session = burnout

    elif action == "light":
        if stress == 0:
            val = val + 1 # similar reasoning as above
        else:
            val = val + 0 # high stress + short session doesn't contribute as much stress

    elif action == "rest":
        if stress == 0:
            val = val + 0 
        else:
            val = val + 3 # rest will lower stress on a high-stress day

    return val



#   Expected utlity + MEU principle (action w/ the highest score gets picked)
def get_meu_action(pr_ready, pr_stress):

    # EU(A) = Pr(ready) * util_success(A, ready) + Pr(not ready) * util_success(A, not ready) + Pr(high stress) 
    # * util_stress(A, high) + Pr(low stress) * util_stress(A, low)
    
    eu_intense = (pr_ready * util_success("intense", 1) + (1 - pr_ready) * util_success("intense", 0)
                  + pr_stress * util_stress("intense", 1) + (1 - pr_stress) * util_stress("intense", 0))

    eu_light = (pr_ready * util_success("light", 1) + (1 - pr_ready) * util_success("light", 0)
                + pr_stress * util_stress("light", 1) + (1 - pr_stress) * util_stress("light", 0))

    eu_rest = (pr_ready * util_success("rest", 1) + (1 - pr_ready) * util_success("rest", 0)
               + pr_stress * util_stress("rest", 1) + (1 - pr_stress) * util_stress("rest", 0))

    # default action
    action = "intense"
    best_eu = eu_intense

    if eu_light > best_eu:
        action = "light"
        best_eu = eu_light

    if eu_rest > best_eu:
        action = "rest"
        best_eu = eu_rest

    return action, eu_intense, eu_light, eu_rest


# Test
if __name__ == "__main__":

    # Weak student => all 3 concepts hard, few days left
    evidence = {'Days': 0, 'Difficulty1': 1, 'Difficulty2': 1, 'Difficulty3': 1, 'Ability': 0}

    pr_ready, pr_stress = get_probabilities(evidence)
    action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)

    print("Evidence:", evidence)
    print(f"Pr(Ready = yes)   = {pr_ready:.3f}")
    print(f"Pr(Stress = high) = {pr_stress:.3f}")
    print(f"EU(intense) = {eu_intense:.2f}")
    print(f"EU(light)   = {eu_light:.2f}")
    print(f"EU(rest)    = {eu_rest:.2f}")
    print("Best action:", action)