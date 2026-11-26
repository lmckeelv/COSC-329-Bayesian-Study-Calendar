import datetime

import students
from decision import get_probabilities, get_meu_action
from calendar_api import (TIMEZONE, connect_to_google, get_exams, clear_planner_events, add_study_session, add_rest_day, add_exam,
                          read_exam_details, make_description)


# 1. Find next exam (on Google Calendar, or a test exam)
# 2. Count the days left until the exam
# 3. Build the evidence for the Bayes net
# 4. Pick the best action (inference + expected utility, in decision.py)
# 5. Put the action on the calendar


# Use a calendar API to build a personalized, Bayesian study planning system. 
# The system should take as input upcoming exam dates and dynamically schedule 
# study sessions based on the user's mastery of course concepts. These scheduling
# needs should be modeled using a Bayesian network that considers variables like 
# concept difficulty, current stress level, and days remaining until the exam. The
# system's decision-making process must use a utility function that balances exam success
# against student stress. The system will choose between three or more specific actions 
# (e.g., (i) schedule an intense, mandatory 5-hour study block today, (ii) schedule a light 
#  1-hour review session, or (iii) clear the calendar for a rest day). To demonstrate your 
# system works as intended, you'll need to simulate different types of student scenarios
# (e.g., a struggling student vs. an advanced student) and show that the system adapts its
# scheduling behavior accordingly.

# 1-person option: Create a simple Bayes net with variables that model difficulty of 3+ concepts
# and develops a study plan that maximizes exam success and minimizes last minute cramming stress 
# (use additional variables in your model as needed, but keep your network to ~10 variables or less).
# Handcraft the model variables and CPTs clearly with an explanation of the parameters, identify the
# inference task and which variable(s) you query (be sure to document this), define 3+ specific actions 
# for the system, define a utility function that expresses exam success and stress while depending on
# the query variables, use a built-in inference algorithm to make your query, compute the expected utility
# of each system action, take the best action, incorporate this into the calendar API and demonstrate this
# with different concept difficulties that will result in the system taking different actions.


# The way main.py works is that it searches for the next exam,
# counts the days left, builds the evidence for the Bayes net, and then picks the best action. 
# It then puts that action on the calendar (or prints it, if USE_GOOGLE is False).

# Settings

# Which student to plan for: students.struggling, students.average, or students.advanced
STUDENT = students.struggling

# Whether it uses the real Google Calendar, or just prints
USE_GOOGLE = True

# Replace with your own Google Calendar ID ("Calendar" -> "Settings" -> "Integrate calendar" -> "Calendar ID")
CALENDAR_ID = "e4502ea1f44a530ce3b33889a05aafac7808874397064de967a6674759d9ae12@group.calendar.google.com"

# Add student test exams.
ADD_TEST_EXAM = True

# Days left as states for the Bayes net (0 = few (0-3 days), 1 = some (4-10), 2 = many (11+))
def days_to_state(days_left):

    if days_left <= 3:
        return 0 # few days left
    elif days_left <= 10:
        return 1 # some days left
    else:
        return 2 # many days left

# Evidence for the Bayes net
def build_evidence(student, days_left):

    evidence = {}
    evidence['Days'] = days_to_state(days_left)
    
    if student["difficulty"][0] is not None:
        evidence['Difficulty1'] = student["difficulty"][0]
        
    if student["difficulty"][1] is not None:
        evidence['Difficulty2'] = student["difficulty"][1]
        
    if student["difficulty"][2] is not None:
        evidence['Difficulty3'] = student["difficulty"][2]

    # If the student's confidence in the subject is known... 
    if student["confidence"] is not None:
        evidence['Confidence'] = student["confidence"]

    return evidence


# Main

today = datetime.datetime.now(TIMEZONE).date()


# Finding the next exam
if USE_GOOGLE:
    
    service = connect_to_google()

    if ADD_TEST_EXAM:
        test_exam_date = today + datetime.timedelta(days = STUDENT["days_to_exam"])
        
        add_exam(service, CALENDAR_ID, STUDENT, test_exam_date)
        
        print("A test exam has been added on the following date:", test_exam_date) # to double check

    exams = get_exams(service, CALENDAR_ID, today)

else:
    
    # Test mode: fake exam added from the student profile
    test_exam_date = today + datetime.timedelta(days = STUDENT["days_to_exam"])
    
    exams = [{"title": STUDENT["course"] + " Final Exam",
              "date": test_exam_date,
              "description": make_description(STUDENT)}]


if len(exams) == 0:
    
    print("There are no upcoming exams on the calendar.")
    
    exit()

# Since the list has exams sorted by date, the first one is the soonest exam.
exam = exams[0]


# Count the days left
days_left = (exam["date"] - today).days

# Read the difficulties and confidence from the exam's description
student = read_exam_details(exam)


# Build the evidence
evidence = build_evidence(student, days_left)


# Inference, then pick the best action
pr_ready, pr_stress = get_probabilities(evidence)
best_action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)


print("Next exam: ", exam["title"], "on", exam["date"], f"({days_left} days left)")
print("Evidence:  ", evidence)
print()
print(f"Pr(Ready = yes)   = {pr_ready:.3f}")
print(f"Pr(Stress = high) = {pr_stress:.3f}")
print()
print(f"EU(intense) = {eu_intense:.2f}")
print(f"EU(light)   = {eu_light:.2f}")
print(f"EU(rest)    = {eu_rest:.2f}")
print("Best action:", best_action)
print()


# Put the action on the calendar
# Add note to event's description, to show why it was chosen?
note = (f"Chosen by the study planner. "
        f"EU: intense={eu_intense:.2f}, light={eu_light:.2f}, rest={eu_rest:.2f}")

if USE_GOOGLE:

    clear_planner_events(service, CALENDAR_ID, today)

    if best_action == "intense":
        add_study_session(service, CALENDAR_ID, today, 5,
                          "Intense study: " + exam["title"] + " (mandatory)", note)
    elif best_action == "light":
        add_study_session(service, CALENDAR_ID, today, 1,
                          "Light review: " + exam["title"], note)
    elif best_action == "rest":
        add_rest_day(service, CALENDAR_ID, today, note)

    print("Calendar updated for", today)

else:
    # Test mode
    print(f"Test mode. This is what would go on the calendar for {today}:")
    if best_action == "intense":
        print("   1:00pm-6:00pm  Intense study: " + exam["title"] + " (mandatory)")
    elif best_action == "light":
        print("   6:00pm-7:00pm  Light review: " + exam["title"])
    elif best_action == "rest":
        print("   All day        Rest day (study planner)")