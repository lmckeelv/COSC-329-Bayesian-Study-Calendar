import warnings
# Suppress internal library warnings to keep the output clean
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

import pickle
from pgmpy.models import DiscreteBayesianNetwork
from pgmpy.factors.discrete import TabularCPD
import networkx as nx
import matplotlib.pyplot as plt



# builds Bayes net + creates model.pkl


# Confidence = student confidence in the subject (can indicate student ability level,
# knowledge in area: I am confident in subjects I am familar with/have strong skills in)
# 0 = low, 1 = moderate, 2 = high

# Difficulty1-3 = difficulty of concept 1-3
# 0 = easy, 1 = hard

# Mastery1-3 = mastery of concept 1-3
# 0 = low,  1 = high

# Days = days left until the exam
# 0 = few  (0-3 days), 1 = some (4-10 days), 2 = many (11+ days)

# Ready = ready for the exam (exam success)
# 0 = no,   1 = yes

# Stress = stress level
# 0 = low,  1 = high

# Example:
# concepts: probability, bayes nets, expected utility
# difficulty: hard, easy, hard
# confidence: moderate

model = DiscreteBayesianNetwork([
    # Confidence affects mastery
    ('Confidence', 'Mastery1'),
    ('Confidence', 'Mastery2'),
    ('Confidence', 'Mastery3'),

    # Concept difficulty affects concept mastery
    ('Difficulty1', 'Mastery1'),
    ('Difficulty2', 'Mastery2'),
    ('Difficulty3', 'Mastery3'),

    # Mastering a concept indicates readiness
    ('Mastery1', 'Ready'),
    ('Mastery2', 'Ready'),
    ('Mastery3', 'Ready'),

    # The time left until an exam and readiness affects stress
    ('Ready', 'Stress'),
    ('Days', 'Stress'),
])

# Priors

# Pr(Confidence)
# Student info is unknown, therefore uniform prior
cpd_confidence = TabularCPD(
    variable='Confidence',
    variable_card=3,
    values=[[1/3], [1/3], [1/3]] 
)


# Pr(Difficulty1), Pr(Difficulty2), Pr(Difficulty3)
# Concept difficulty is given; entered as evidence. Uniform prior.
cpd_difficulty1 = TabularCPD(variable='Difficulty1', variable_card=2, values=[[0.5], [0.5]])
cpd_difficulty2 = TabularCPD(variable='Difficulty2', variable_card=2, values=[[0.5], [0.5]])
cpd_difficulty3 = TabularCPD(variable='Difficulty3', variable_card=2, values=[[0.5], [0.5]])


# Pr(Days)
# Days left is given; calculated based on exam date. Uniform prior.
cpd_days = TabularCPD(
    variable='Days',
    variable_card=3,
    values=[[1/3], [1/3], [1/3]]
)

# Pr(Mastery | Confidence, Difficulty)
#
# low confidence: probably okay on easy material (60%), likely to struggle on hard (15%)
# moderate confidence: usually masters easy concepts (80%), could master hard, but less likely (40%)
# high confidence: near guaranteed mastery of easy (95%), usually achieves hard with exceptions (65%)
#
# Confidence: low   low   mod   mod   high  high
# Difficulty: easy  hard  easy  hard  easy  hard
mastery_matrix = [
    [0.40, 0.85, 0.20, 0.60, 0.05, 0.35], # Mastery = low
    [0.60, 0.15, 0.80, 0.40, 0.95, 0.65], # Mastery = high
]

cpd_mastery1 = TabularCPD(
    variable='Mastery1',
    variable_card=2,
    values=mastery_matrix,
    evidence=['Confidence', 'Difficulty1'], # parents
    evidence_card=[3, 2] 
)

cpd_mastery2 = TabularCPD(
    variable='Mastery2',
    variable_card=2,
    values=mastery_matrix,
    evidence=['Confidence', 'Difficulty2'],
    evidence_card=[3, 2]
)

cpd_mastery3 = TabularCPD(
    variable='Mastery3',
    variable_card=2,
    values=mastery_matrix,
    evidence=['Confidence', 'Difficulty3'],
    evidence_card=[3, 2]
)


# Pr(Ready | Mastery1, Mastery2, Mastery3) 
# 
# greater mastery = greater readiness, regardless of specific concepts mastered (all concepts equally important)
# 0 mastered = 5%
# 1/3 concepts mastered = 25%
# 2/3 concepts mastered = 60%, (higher than 50/50, but not quite 66%)
# 3/3 concepts mastered = 95% (always a chance to be an exception)
#
# Mastery1: low   low   low   low   high  high  high  high
# Mastery2: low   low   high  high  low   low   high  high
# Mastery3: low   high  low   high  low   high  low   high
# # of cpts: 0     1     1     2     1     2     2     3
ready_matrix = [
    [0.95, 0.75, 0.75, 0.40, 0.75, 0.40, 0.40, 0.05], # Ready = no
    [0.05, 0.25, 0.25, 0.60, 0.25, 0.60, 0.60, 0.95], # Ready = yes
]

cpd_ready = TabularCPD(
    variable='Ready',
    variable_card=2,
    values=ready_matrix,
    evidence=['Mastery1', 'Mastery2', 'Mastery3'],
    evidence_card=[2, 2, 2]
)


# Pr(Stress | Ready, Days)

# not ready: stress goes up as the exam gets closer (30% with many days left, 60% with some,
# 90% with few since that indicates last-minute cramming)
# ready: stress stays mostly low, a bit higher close to the exam (5%, 10%, 20%) (I get stressed out regardless of how "ready" I feel)

# Ready: no    no    no    yes   yes   yes
# Days: few   some  many  few   some  many
stress_matrix = [
    [0.10, 0.40, 0.70, 0.80, 0.90, 0.95], # Stress = low
    [0.90, 0.60, 0.30, 0.20, 0.10, 0.05], # Stress = high
]

cpd_stress = TabularCPD(
    variable='Stress',
    variable_card=2,
    values=stress_matrix,
    evidence=['Ready', 'Days'],
    evidence_card=[2, 3]          # Ready has 2 states, Days has 3
)


model.add_cpds(cpd_confidence,
               cpd_difficulty1, cpd_difficulty2, cpd_difficulty3,
               cpd_days,
               cpd_mastery1, cpd_mastery2, cpd_mastery3,
               cpd_ready, cpd_stress)

assert model.check_model()

with open("model.pkl", "wb") as f:
    pickle.dump(model, f)

print("Bayes net saved to 'model.pkl'")



def draw_model(path):
    graph = nx.DiGraph(model.edges())
    positions = {
        "Difficulty1": (-3, 3),
        "Difficulty2": (-1, 3),
        "Difficulty3": (1, 3),
        "Confidence": (3, 3),
        "Mastery1": (-3, 2),
        "Mastery2": (-1, 2),
        "Mastery3": (1, 2),
        "Ready": (-1, 1),
        "Days": (1, 1),
        "Stress": (0, 0),
    }
    nx.draw(graph, positions, with_labels=True, node_size=3000, node_color="lightblue",
            arrowsize=20, font_size=8)
    plt.savefig(path)
    plt.show()


for cpd in model.get_cpds():
    print(cpd)

draw_model("model.png")