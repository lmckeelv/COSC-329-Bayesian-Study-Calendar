import datetime

import students
from decision import get_probabilities, get_meu_action
from calendar_api import (TIMEZONE, connect_to_google, get_exams, clear_planner_events, add_study_session, add_rest_day, add_exam,
                          read_exam_details, make_description, get_busy_times, find_free_time, find_free_blocks,
                          DAYTIME, MORNING, WHOLE_DAY)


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
# Use CALENDAR_ID = "primary" to have it edit your main calendar

# Add student test exams.
ADD_TEST_EXAM = False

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


# Service = None => test mode (nothing is added to the calendar).
# Returns dictionary so it's easier to print/display in app.py.
def plan_today(service, calendar_id, exams, today):

    result = {"exam": None, "days_left": None, "evidence": None,
              "pr_ready": None, "pr_stress": None,
              "eu_intense": None, "eu_light": None, "eu_rest": None,
              "best_action": None, "sessions": [], "messages": []}

    if len(exams) == 0:
        result["messages"].append("There are no upcoming exams on the calendar.")
        return result

    # Since the list has exams sorted by date, the first one is the soonest exam.
    exam = exams[0]
    result["exam"] = exam


    # Count the days left
    days_left = (exam["date"] - today).days
    result["days_left"] = days_left

    # No studying on the day of the exam
    if days_left == 0:
        result["messages"].append("An exam is scheduled today. No study session planned. Exam: " + exam["title"] + ".")
        return result

    # Read the difficulties and confidence from the exam's description
    student = read_exam_details(exam)


    # Build the evidence
    evidence = build_evidence(student, days_left)


    # Inference, then pick the best action
    pr_ready, pr_stress = get_probabilities(evidence)
    best_action, eu_intense, eu_light, eu_rest = get_meu_action(pr_ready, pr_stress)


    # Put the action on the calendar
    # Add note to event's description, to show why it was chosen?
    note = (f"Chosen by the study planner. "
            f"EU: intense={eu_intense:.2f}, light={eu_light:.2f}, rest={eu_rest:.2f}")

    # Find free times for the sessions.
    # Intense = one 5-hour block during the day (split into smaller blocks only 
    # if there's no 5-hour gap). Light = 1 hour, in the morning if possible (my personal preference),
    # otherwise any time until the end of the day.
    if service is not None:
        clear_planner_events(service, calendar_id, today)
        busy = get_busy_times(service, calendar_id, today)
    else:
        busy = [] 

    sessions = []

    if best_action == "intense":
        intense_start = find_free_time(busy, today, DAYTIME, 5)

        if intense_start is not None:
            sessions.append((intense_start, 5, "Intense study: " + exam["title"]))
        else:
            # No free 5-hour gap, so split it into study blocks
            blocks = find_free_blocks(busy, today, DAYTIME, 5)

            part = 1
            for start, hours in blocks:
                title = f"Intense study (part {part} of {len(blocks)}): " + exam["title"]
                sessions.append((start, hours, title))
                part = part + 1

            total_hours = 0
            for start, hours in blocks:
                total_hours = total_hours + hours

            if len(blocks) == 0:
                result["messages"].append("No free time today, so no intense study session was scheduled.")
            else:
                result["messages"].append(f"No free 5-hour block today, so it was split into {len(blocks)} parts. Total hours: {total_hours:g}.")

    elif best_action == "light":
        light_start = find_free_time(busy, today, MORNING, 1)

        # If the morning is full, try the rest of the day
        if light_start is None:
            light_start = find_free_time(busy, today, WHOLE_DAY, 1)

        if light_start is not None:
            sessions.append((light_start, 1, "Light review: " + exam["title"]))
        else:
            result["messages"].append("No free time today, so no light review session was scheduled.")


    if service is not None:

        for start, hours, title in sessions:
            add_study_session(service, calendar_id, start, hours, title, note)

        if best_action == "rest":
            add_rest_day(service, calendar_id, today, note)

    # Save everything that was decided
    result["evidence"] = evidence
    result["pr_ready"] = pr_ready
    result["pr_stress"] = pr_stress
    result["eu_intense"] = eu_intense
    result["eu_light"] = eu_light
    result["eu_rest"] = eu_rest
    result["best_action"] = best_action
    result["sessions"] = sessions

    return result


# Main (only runs with "python main.py", not when the app imports this file)
if __name__ == "__main__":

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
        service = None
        test_exam_date = today + datetime.timedelta(days = STUDENT["days_to_exam"])
        
        exams = [{"title": STUDENT["course"] + " Final Exam",
                  "date": test_exam_date,
                  "description": make_description(STUDENT)}]


    # Steps 2-5
    result = plan_today(service, CALENDAR_ID, exams, today)

    # Stopped early (no exams, or an exam today)
    if result["best_action"] is None:
        print(result["messages"][0])
        exit()

    exam = result["exam"]
    print("Next exam: ", exam["title"], "on", exam["date"], f"({result['days_left']} days left)")
    print("Evidence:  ", result["evidence"])
    print()
    print(f"Pr(Ready = yes)   = {result['pr_ready']:.3f}")
    print(f"Pr(Stress = high) = {result['pr_stress']:.3f}")
    print()
    print(f"EU(intense) = {result['eu_intense']:.2f}")
    print(f"EU(light)   = {result['eu_light']:.2f}")
    print(f"EU(rest)    = {result['eu_rest']:.2f}")
    print("Best action:", result["best_action"])
    print()

    for message in result["messages"]:
        print(message)

    if USE_GOOGLE:
        print("Calendar updated for", today)

    else:
        # Test mode
        print(f"Test mode. This is what would go on the calendar for {today}:")

        for start, hours, title in result["sessions"]:
            end = start + datetime.timedelta(hours=hours)
            print("   " + start.strftime("%I:%M%p") + "-" + end.strftime("%I:%M%p") + "  " + title)

        if result["best_action"] == "rest":
            print("   All day        Rest day (study planner)")