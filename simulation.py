import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

import os
import json
from decision import get_probabilities, get_meu_action

# Case 1 = 3 student profiles (struggling, average, advanced)
# Case 2 = only the concept difficulties change (0, 1, 2 or 3 hard concepts)
# Case 3 = only the days left change (few, some, many)

# Confidence in the subject (0 = low, 1 = moderate, 2 = high, None = unknown)
case2_confidence = None
case2_days = 2

case3_confidence = 1
case3_difficulty = [1, 1, 1]

def get_scenarios(case):

    scenarios = []

    if case == 1:
        # Same as students.py w/ struggling 2 days left, average 7, advanced 14
        scenarios.append(("Struggling", {'Days': 0, 'Difficulty1': 1, 'Difficulty2': 1, 'Difficulty3': 1, 'Confidence': 0}))
        scenarios.append(("Average", {'Days': 1, 'Difficulty1': 1, 'Difficulty2': 0, 'Difficulty3': 1, 'Confidence': 1}))
        scenarios.append(("Advanced", {'Days': 2, 'Difficulty1': 0, 'Difficulty2': 0, 'Difficulty3': 1, 'Confidence': 2}))

    elif case == 2:
        # 3 hard concepts, then 2, 1 and 0
        for difficulty, name in [([1, 1, 1], "3 hard"), ([1, 0, 1], "2 hard"),
                                 ([0, 0, 1], "1 hard"), ([0, 0, 0], "0 hard")]:
            evidence = {'Days': case2_days,
                        'Difficulty1': difficulty[0],
                        'Difficulty2': difficulty[1],
                        'Difficulty3': difficulty[2]}

            # only add confidence if known
            if case2_confidence is not None:
                evidence['Confidence'] = case2_confidence

            scenarios.append((name, evidence))

    elif case == 3:
        for days, name in [(2, "Many days (11+)"), (1, "Some days (4-10)"), (0, "Few days (0-3)")]:
            evidence = {'Days': days,
                        'Difficulty1': case3_difficulty[0],
                        'Difficulty2': case3_difficulty[1],
                        'Difficulty3': case3_difficulty[2],
                        'Confidence': case3_confidence}
            scenarios.append((name, evidence))

    return scenarios


def get_label(case):

    if case == 1:
        return "Case 1, Student Profiles"

    elif case == 2:
        confidence_names = {None: "Unknown", 0: "Low", 1: "Moderate", 2: "High"}
        days_names = {0: "Few", 1: "Some", 2: "Many"}
        return (f"Case 2, Difficulty Only, Confidence {confidence_names[case2_confidence]}, "
                f"{days_names[case2_days]} Days Left")

    else:
        confidence_names = {0: "Low", 1: "Moderate", 2: "High"}
        hard = sum(case3_difficulty)
        return f"Case 3, Days Left Only, Confidence {confidence_names[case3_confidence]}, {hard} Hard"


def run_case(case):

    names = []
    evidence_history = []
    ready_history = []
    stress_history = []
    intense_util_history = []
    light_util_history = []
    rest_util_history = []
    action_history = []

    label = get_label(case)
    print(label)

    for name, evidence in get_scenarios(case):

        pr_ready, pr_stress = get_probabilities(evidence)
        action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)

        names.append(name)
        evidence_history.append(evidence)
        ready_history.append(pr_ready)
        stress_history.append(pr_stress)
        intense_util_history.append(eu_intense)
        light_util_history.append(eu_light)
        rest_util_history.append(eu_rest)
        action_history.append(action)

        print(f"   {name:<18} Pr(Ready) = {pr_ready:.3f}  Pr(High stress) = {pr_stress:.3f}  "
              f"EU: intense = {eu_intense:5.2f}, light = {eu_light:5.2f}, rest = {eu_rest:5.2f}  -> {action}")

    data_package = {
        "label": label,
        "names": names,
        "evidence_history": evidence_history,
        "ready_history": ready_history,
        "stress_history": stress_history,
        "intense_util_history": intense_util_history,
        "light_util_history": light_util_history,
        "rest_util_history": rest_util_history,
        "action_history": action_history,
    }

    os.makedirs("results", exist_ok=True)
    with open(f"results/{label}.json", "w") as f:
        json.dump(data_package, f, indent=2)

    print(f"   Results saved to 'results/{label}.json'")
    print()


for case in [1, 2, 3]:
    run_case(case)