import os
import json
import matplotlib.pyplot as plt

# 2 graphs per results file, and saves them to plots/<label>.png
def plot_results(path):

    with open(path, "r") as f:
        data_package = json.load(f)
    names = data_package["names"]
    ready = data_package["ready_history"]
    stress = data_package["stress_history"]
    eu_intense = data_package["intense_util_history"]
    eu_light = data_package["light_util_history"]
    eu_rest = data_package["rest_util_history"]
    actions = data_package["action_history"]
    label = data_package["label"]

    # subplots side-by-side
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # one pt per scenario
    scenarios = list(range(len(names)))

    scenario_labels = []
    for i in scenarios:
        scenario_labels.append(names[i] + "\n(best: " + actions[i] + ")")

    # Graph: Pr(Ready = yes) and Pr(Stress = high) (Left)
    ax1.plot(scenarios, ready, marker='o', linestyle='-', color='dimgray', linewidth=2, label='Pr(Ready = yes)')
    ax1.plot(scenarios, stress, marker='^', linestyle=':', color='darkgray', linewidth=2, label='Pr(Stress = high)')

    ax1.set_ylim(-0.05, 1.05)
    ax1.set_xticks(scenarios)
    ax1.set_xticklabels(scenario_labels)
    ax1.set_ylabel("Probability", fontsize=12)
    ax1.set_title("Probability of Being Ready and Being Stressed", fontsize=13, pad=10)
    ax1.grid(axis='y', linestyle='--', alpha=0.5)
    ax1.legend(loc='upper right')

    # Graph: EU of each action (Right)
    ax2.plot(scenarios, eu_intense, marker='s', linestyle='-', color='#6C88C4', linewidth=2, label='EU(Intense)')
    ax2.plot(scenarios, eu_light, marker='*', linestyle=':', color='#FFBF65', linewidth=2, label='EU(Light)')
    ax2.plot(scenarios, eu_rest, marker='D', linestyle='--', color='#CFF800', linewidth=2, label='EU(Rest)')

    # Total utility in [-10, +10]
    ax2.set_ylim(-10.5, 10.5)
    ax2.set_xticks(scenarios)
    ax2.set_xticklabels(scenario_labels)
    ax2.set_ylabel("Expected Utility Score", fontsize=12)
    ax2.set_title("Expected Utility of Each Action", fontsize=13, pad=10)
    ax2.grid(axis='y', linestyle='--', alpha=0.5)

    ax2.axhline(y=0.0, color='red', linestyle=':', alpha=0.7)
    ax2.legend(loc='upper right')


    fig.suptitle(label, fontsize=14)
    plt.tight_layout()

    os.makedirs("plots", exist_ok=True)
    plt.savefig(f"plots/{label}.png", dpi=300)
    print(f"Success: saved as 'plots/{label}.png'")


if not os.path.exists("results"):
    print("Error: 'results' folder not found, run 'simulation.py' first")
    exit()

for file_name in sorted(os.listdir("results")):
    if file_name.endswith(".json"):
        plot_results("results/" + file_name)

plt.show()