import warnings
# Suppress internal library warnings to keep the output clean
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

import pickle
from pgmpy.models import DynamicBayesianNetwork as DBN
from pgmpy.factors.discrete import TabularCPD
import networkx as nx
import matplotlib.pyplot as plt


# 1 time slice = one day
# slice 0 = yesterday, slice 1 = today

# Added load, which represents total hours studied 1 day, for all exams together
# 0 = none (0 hours), 1 = light (1-4 hours), 2 = heavy (5-7 hours), 3 = very heavy (8+ hours)

# Fatigue = how tired the student is at the end of the day
# 0 = rested, 1 = tired

# Understanding = how well the student understands the exam material
# 0 = low,  1 = medium, 2 = high

# Stress = stress level (for specific exam) at the end of the day
# 0 = low,  1 = high

# PracticeTest = score on a practice test that day (used to update beliefs)
# 0 = poor, 1 = okay score, 2 = good
# A practice exam IS NOT an action (just a form of studying w/ results/scores we can use)

dbn_model = DBN()
dbn_model.add_edges_from([
    
    
    # total study hours today affect tiredness
    (('Load', 0), ('Fatigue', 0)),

    # action affects understanding
    (('Action', 0), ('Understanding', 0)),

    # Not understanding the material raises stress, being tired also raises stress
    (('Understanding', 0), ('Stress', 0)),
    (('Fatigue', 0), ('Stress', 0)),

    # A practice test score demonstrates understanding
    (('Understanding', 0), ('PracticeTest', 0)),

    # Understanding is the same the start of the next day (accumulates)
    (('Understanding', 0), ('Understanding', 1)),

    # Having been tired yesterday impacts learning today
    (('Fatigue', 0), ('Understanding', 1)),

    # Tiredness carries over day-to-day
    (('Fatigue', 0), ('Fatigue', 1)),
])

# Priors (slice 0 = yesterday)

# Pr(Action_0)
# Yesterday's action is given; entered as evidence. Uniform prior.
cpd_action0 = TabularCPD(
    variable=('Action', 0),
    variable_card=3,
    values=[[1/3], [1/3], [1/3]]
)


# Pr(Load_0)
# Yesterday's study hours are given; entered as evidence. Uniform prior.
cpd_load0 = TabularCPD(
    variable=('Load', 0),
    variable_card=4,
    values=[[1/4], [1/4], [1/4], [1/4]]
)


# Pr(Fatigue_0 | Load_0)
#
# No studying yesterday: almost never tired (5%, not 0%, so being tired after a rest day is still possible)
# light load yesterday: rarely tired (10%)
# heavy load yesterday: usually tired (70%)
# very heavy load yesterday: almost always tired (90%)
#
# Load: none  light heavy very heavy
fatigue0_matrix = [
    [0.95, 0.90, 0.30, 0.10], # Fatigue = rested
    [0.05, 0.10, 0.70, 0.90], # Fatigue = tired
]

cpd_fatigue0 = TabularCPD(
    variable=('Fatigue', 0),
    variable_card=2,
    values=fatigue0_matrix,
    evidence=[('Load', 0)], # parents
    evidence_card=[4]
)


# Pr(Understanding_0 | Action_0)
#
# Starting understanding is unknown, therefore uniform (1/3 each).
# Yesterday's action on its own proves nothing, so every column is the same.
# Real students get Understanding_0 entered as evidence.
#
# Action: rest  light intense
understanding0_matrix = [
    [1/3, 1/3, 1/3],
    [1/3, 1/3, 1/3],
    [1/3, 1/3, 1/3],
]

cpd_understanding0 = TabularCPD(
    variable=('Understanding', 0),
    variable_card=3,
    values=understanding0_matrix,
    evidence=[('Action', 0)],
    evidence_card=[3]
)


# Pr(Stress | Understanding, Fatigue), used for every day
#
# Being tired on its own doesn't cause stress, but it makes existing stress worse:
# low understanding: stressed (50%), even more when tired (80%)
# medium understanding: sometimes stressed (25%), more when tired (55%)
# high understanding: hardly ever stressed (5%), a bit more when tired (15%)
#
# Understanding: low    low    med    med    high   high
# Fatigue:       rested tired  rested tired  rested tired
stress_matrix = [
    [0.50, 0.20, 0.75, 0.45, 0.95, 0.85], # Stress = low
    [0.50, 0.80, 0.25, 0.55, 0.05, 0.15], # Stress = high
]

cpd_stress0 = TabularCPD(
    variable=('Stress', 0),
    variable_card=2,
    values=stress_matrix,
    evidence=[('Understanding', 0), ('Fatigue', 0)],
    evidence_card=[3, 2]
)


# Observation function: Pr(PracticeTest | Understanding), used for every day
#
# low understanding: usually a poor score (70%)
# medium understanding: usually okay score (55%)
# high understanding: usually good (70%)
# scores are noisy: a good student can have a bad day (especially when stressed),
# a weak student can get lucky (ex. multiple choice exam)
#
# Understanding: low   med   high
practice_matrix = [
    [0.70, 0.25, 0.05], # PracticeTest = poor
    [0.25, 0.55, 0.25], # PracticeTest = okay
    [0.05, 0.20, 0.70], # PracticeTest = good
]

cpd_practice0 = TabularCPD(
    variable=('PracticeTest', 0),
    variable_card=3,
    values=practice_matrix,
    evidence=[('Understanding', 0)],
    evidence_card=[3]
)


# Transition functions (yesterday to today)

# Pr(Action_1)
# Today's action is chosen by the planner; entered as evidence. Uniform prior.
cpd_action1 = TabularCPD(
    variable=('Action', 1),
    variable_card=3,
    values=[[1/3], [1/3], [1/3]]
)


# Pr(Load_1)
# Today's study hours come from the planner's actions; entered as evidence. Uniform prior.
cpd_load1 = TabularCPD(
    variable=('Load', 1),
    variable_card=4,
    values=[[1/4], [1/4], [1/4], [1/4]]
)


# Pr(Fatigue_1 | Fatigue_0, Load_1)
#
# rested yesterday: none -> rarely tired (5%), light -> rarely (10%), heavy -> usually (70%),
# very heavy -> almost always (90%)
# tired yesterday: none -> mostly recovered (20%), light -> half the time (50%),
# heavy again -> almost always tired (90%), very heavy again -> nearly guarranteed tiredness (97%)
#
# Fatigue yesterday: rested  rested  rested   rested    tired  tired  tired    tired
# Load today:        none    light   heavy  very heavy   none   light  heavy  very heavy
fatigue_matrix = [
    [0.95, 0.90, 0.30, 0.10, 0.80, 0.50, 0.10, 0.03], # Fatigue today = rested
    [0.05, 0.10, 0.70, 0.90, 0.20, 0.50, 0.90, 0.97], # Fatigue today = tired
]

cpd_fatigue1 = TabularCPD(
    variable=('Fatigue', 1),
    variable_card=2,
    values=fatigue_matrix,
    evidence=[('Fatigue', 0), ('Load', 1)],
    evidence_card=[2, 4] 
)


# Pr(Understanding_1 | Understanding_0, Fatigue_0, Action_1)
#
# rest: no learning, understanding can lower a bit (10% chance to drop a level of understanding)
# light: a small increase (1 hour): from low, 15% chance to reach medium
# intense: a big increae (5 hours): from low, 80% chance to go up at least one level
# studying keeps high understanding high (light: 98%, intense: 99%), resting doesn't (90%) (assumes rest day has no review at all)
# tired yesterday: repeating actions is less effective

# Understanding yesterday: low    low    low     low    low    low
# Fatigue yesterday:       rested rested rested  tired  tired  tired
# Action today:            rest   light  intense rest   light  intense

# Understanding yesterday: med    med    med     med    med    med
# Fatigue yesterday:       rested rested rested  tired  tired  tired
# Action today:            rest   light  intense rest   light  intense

# Understanding yesterday: high   high   high    high   high   high
# Fatigue yesterday:       rested rested rested  tired  tired  tired
# Action today:            rest   light  intense rest   light  intense

understanding_matrix = [
    [1.00, 0.85, 0.20, 1.00, 0.92, 0.45,   0.10, 0.05, 0.03, 0.10, 0.08, 0.06,   0.00, 0.00, 0.00, 0.00, 0.00, 0.00], # Understanding today = low
    [0.00, 0.15, 0.60, 0.00, 0.08, 0.45,   0.90, 0.80, 0.42, 0.90, 0.84, 0.59,   0.10, 0.02, 0.01, 0.10, 0.04, 0.03], # Understanding today = medium
    [0.00, 0.00, 0.20, 0.00, 0.00, 0.10,   0.00, 0.15, 0.55, 0.00, 0.08, 0.35,   0.90, 0.98, 0.99, 0.90, 0.96, 0.97], # Understanding today = high
]

cpd_understanding1 = TabularCPD(
    variable=('Understanding', 1),
    variable_card=3,
    values=understanding_matrix,
    evidence=[('Understanding', 0), ('Fatigue', 0), ('Action', 1)],
    evidence_card=[3, 2, 3]
)

cpd_stress1 = TabularCPD(
    variable=('Stress', 1),
    variable_card=2,
    values=cpd_stress0.get_values(),
    evidence=[('Understanding', 1), ('Fatigue', 1)],
    evidence_card=[3, 2]
)

cpd_practice1 = TabularCPD(
    variable=('PracticeTest', 1),
    variable_card=3,
    values=cpd_practice0.get_values(),
    evidence=[('Understanding', 1)],
    evidence_card=[3]
)


dbn_model.add_cpds(cpd_action0, cpd_load0, cpd_fatigue0, cpd_understanding0, cpd_stress0, cpd_practice0,
                   cpd_action1, cpd_load1, cpd_fatigue1, cpd_understanding1, cpd_stress1, cpd_practice1)
dbn_model.initialize_initial_state()

assert dbn_model.check_model()


def draw_model(path):
    days = {0: "yesterday", 1: "today"}

    graph = nx.DiGraph()
    for parent, child in dbn_model.edges():
        graph.add_edge(parent[0] + "\n" + days[parent[1]], child[0] + "\n" + days[child[1]])

    positions = {}
    for day, shift in [(0, 0), (1, 6)]:
        positions["Load\n" + days[day]] = (-5 + shift, 3)
        positions["Action\n" + days[day]] = (-3 + shift, 3)
        positions["Fatigue\n" + days[day]] = (-5 + shift, 2)
        positions["Understanding\n" + days[day]] = (-3 + shift, 1)
        positions["Stress\n" + days[day]] = (-4 + shift, 0)
        positions["PracticeTest\n" + days[day]] = (-2 + shift, 0)

    plt.figure(figsize=(12, 6))
    nx.draw(graph, positions, with_labels=True, node_size=4000, node_color="#CFF800",
            arrowsize=20, font_size=8)
    plt.savefig(path)
    plt.show()


if __name__ == "__main__":
    with open("dbn_model.pkl", "wb") as f:
        pickle.dump(dbn_model, f)

    print("DBN saved to 'dbn_model.pkl'")

    for cpd in dbn_model.get_cpds():
        print(cpd)

    draw_model("dbn_model.png")