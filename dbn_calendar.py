import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

import os
import json
import datetime

from calendar_api import (TIMEZONE, connect_to_google, get_exams, read_exam_details,
                          clear_planner_events, start_and_end_of_day, get_busy_times,
                          find_free_time, find_free_blocks, add_study_session, add_rest_day,
                          MORNING, WHOLE_DAY)
from decision import inference as static_inference
from dbn_planner import (ACTIONS, LIGHT_HOURS, INTENSE_HOURS, make_month_plan, print_plan,
                         get_today_eus, pr_understanding, get_today_belief)


# File does the following:
# 
# - Find upcoming exams in the calendar, same as main.py
# - Use model.py/Bayes net to obtain starting "Understanding" for each exam (based on topic/concept difficulties
# and confidence in the exam's description)
# - Read sessions from planner on the past couple days, since the exam was first planned
# (deleted sessions were assumed skipped). May use practice test results to inform history.
# - Obtain current belief create new plan until last exam (dbn_planner.py)
# - Clear all planner events from today to add sessions from new plan.


# Settings
CALENDAR_ID = "e4502ea1f44a530ce3b33889a05aafac7808874397064de967a6674759d9ae12@group.calendar.google.com"
START_FILE = "plan_start.json" # remembers the day each exam was first planned

# Layouts (HIGHLY PERSONALIZED to my own habits, please feel free to customize, may not be accurate to yours)
# intense: a focused morning block, the afternoon free, then the rest in the evening
INTENSE_MORNING = (9, 12) # 9am to 12pm (3 hours, a short break every hour)
EVENING = (17, 24) # 5pm to midnight (the remaining 2 hours)
# light: a focused morning session (MORNING = 9am to 2pm, see calendar_api.py)

INTENSE_TITLE = "Intense study: "
LIGHT_TITLE = "Light review: "

SESSION_NOTE = ("Planned by the Bayesian Study Planner! (TM)\n"
                "Take a short break every hour.\n"
                "\n"
                "Optional: after studying, test yourself and write down your score (poor, okay or good):\n"
                "practice test: ")


# Starting understanding (from Bayes net)

def get_mastery_evidence(student):
    evidence = {}
    if student["confidence"] is not None:
        evidence['Confidence'] = student["confidence"]
    for i in range(3):
        if student["difficulty"][i] is not None:
            evidence['Difficulty' + str(i + 1)] = student["difficulty"][i]
    return evidence


def get_start_understanding(student):
   
    result = static_inference.query(variables=['Mastery1', 'Mastery2', 'Mastery3'],
                                    evidence=get_mastery_evidence(student), joint=True)

    start = [0.0, 0.0, 0.0]
    for m1 in range(2):
        for m2 in range(2):
            for m3 in range(2):
                pr = float(result.get_value(Mastery1=m1, Mastery2=m2, Mastery3=m3))
                mastered = m1 + m2 + m3
                if mastered <= 1:
                    start[0] += pr
                elif mastered == 2:
                    start[1] += pr
                else:
                    start[2] += pr
    return start


# Past studying history

def get_exam_key(exam):
    
    return exam["title"] + " " + exam["date"].isoformat()


def load_start_dates():

    if not os.path.exists(START_FILE):
        return {}
    with open(START_FILE, "r") as f:
        saved = json.load(f)
    start_dates = {}
    for exam_key in saved:
        start_dates[exam_key] = datetime.date.fromisoformat(saved[exam_key])
    return start_dates


def save_start_dates(start_dates):

    saved = {}
    for exam_key in start_dates:
        saved[exam_key] = start_dates[exam_key].isoformat()
    with open(START_FILE, "w") as f:
        json.dump(saved, f, indent=2)


def read_practice_test(description):
  
    scores = {"poor": 0, "okay": 1, "good": 2}
    for line in description.replace("<br>", "\n").split("\n"):
        line = line.strip().lower()
        if line.startswith("practice test:"):
            word = line.replace("practice test:", "").strip()
            if word in scores:
                return scores[word]
    return None


def get_day_actions(events, exams):
   
    actions = []
    tests = []
    for exam in exams:
        action = 0
        test = None
        for event in events:
            title = event.get("summary", "")
            if exam["title"] not in title:
                continue
            if title.startswith(INTENSE_TITLE):
                action = 2
            elif title.startswith(LIGHT_TITLE) and action == 0:
                action = 1
            score = read_practice_test(event.get("description", ""))
            if score is not None:
                test = score
        actions.append(action)
        tests.append(test)
    return tuple(actions), tuple(tests)


def get_planner_events(service, calendar_id, day):

    start, end = start_and_end_of_day(day)
    response = service.events().list(
        calendarId=calendar_id,
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        privateExtendedProperty="planner=bayes",   # tag
        singleEvents=True
    ).execute()
    return response.get("items", [])


def get_history(service, calendar_id, exams, first_day, today):
   
    history = []
    day = first_day
    while day < today:
        events = get_planner_events(service, calendar_id, day)
        actions, tests = get_day_actions(events, exams)
        history.append({"actions": actions, "tests": tests})
        day = day + datetime.timedelta(days=1)
    return history


# Write plan to the calendar

def book_hours(service, calendar_id, busy, day, windows, hours, title):
    """
    Books "hours" of studying on one day.
    First attempts one block in the first window with enough free time,
    then splits into smaller blocks over the whole day if there's large enough free gap.
    """
    for window in windows:
        start = find_free_time(busy, day, window, hours)
        if start is not None:
            add_study_session(service, calendar_id, start, hours, title, SESSION_NOTE)
            busy.append((start, start + datetime.timedelta(hours=hours)))
            return 0

    hours_left = hours
    for start, block_hours in find_free_blocks(busy, day, WHOLE_DAY, hours):
        add_study_session(service, calendar_id, start, block_hours, title, SESSION_NOTE)
        busy.append((start, start + datetime.timedelta(hours=block_hours)))
        hours_left = hours_left - block_hours
    return hours_left


def write_plan(service, calendar_id, exams, plan, today):
    messages = []
    exam_days = [today + datetime.timedelta(days=exam["days_left"]) for exam in exams]

    for day_number in range(len(plan)):
        day = today + datetime.timedelta(days=day_number)
        actions = plan[day_number]
        clear_planner_events(service, calendar_id, day)

        # if the plan has no studying today add a rest day (but not on an exam day)
        if actions.count(0) == len(actions):
            if day not in exam_days:
                add_rest_day(service, calendar_id, day, "Planned by the Bayesian study planner, DBN version.")
            continue

        busy = get_busy_times(service, calendar_id, day)

        for exam_number in range(len(exams)):
            if actions[exam_number] == 2:
                title = INTENSE_TITLE + exams[exam_number]["title"]
                morning_hours = INTENSE_MORNING[1] - INTENSE_MORNING[0]
                missed = book_hours(service, calendar_id, busy, day, [INTENSE_MORNING],
                                    morning_hours, title)
                missed += book_hours(service, calendar_id, busy, day, [EVENING],
                                     INTENSE_HOURS - morning_hours, title)
                if missed > 0:
                    messages.append(f"{day}: {missed} hours of intense study didn't fit")

        for exam_number in range(len(exams)):
            if actions[exam_number] == 1:
                title = LIGHT_TITLE + exams[exam_number]["title"]
                missed = book_hours(service, calendar_id, busy, day, [MORNING, WHOLE_DAY],
                                    LIGHT_HOURS, title)
                if missed > 0:
                    messages.append(f"{day}: {missed} hours of light review didn't fit")

    return messages


def plan_month(service, calendar_id, today):
    """
    Does the following:
    
    - Find upcoming exams in the calendar, same as main.py
    - Use model.py/Bayes net to obtain starting "Understanding" for each exam (based on topic/concept difficulties
    and confidence in the exam's description)
    - Read sessions from planner on the past couple days, since the exam was first planned
    (deleted sessions were assumed skipped). May use practice test results to inform history.
    - Obtain current belief create new plan until last exam (dbn_planner.py)
    - Clear all planner events from today to add sessions from new plan.
    """

    # upcoming exams (double check: only a light review is allowed on exam day)
    exams = []
    for exam in get_exams(service, calendar_id, today):
        if exam["date"] >= today:
            exams.append(exam)
    if len(exams) == 0:
        return [], [], ["No upcoming exams found"]

    start_dates = load_start_dates()
    for exam in exams:
        if get_exam_key(exam) not in start_dates:
            start_dates[get_exam_key(exam)] = today
    save_start_dates(start_dates)

    first_day = min(start_dates[get_exam_key(exam)] for exam in exams)
    history = get_history(service, calendar_id, exams, first_day, today)

    exams_today = []
    for exam_number in range(len(exams)):
        exam = exams[exam_number]
        student = read_exam_details(exam)
        start_exam = {"start": get_start_understanding(student)}

        days_planned = (today - start_dates[get_exam_key(exam)]).days
        exam_history = history[len(history) - days_planned:] if days_planned > 0 else []

        exams_today.append({
            "name": exam["title"],
            "title": exam["title"],
            "days_left": (exam["date"] - today).days,
            "belief": get_today_belief(exam_number, start_exam, 0, exam_history),
        })

    plan = make_month_plan(exams_today, 0)

    messages = write_plan(service, calendar_id, exams_today, plan, today)
    return exams_today, plan, messages


if __name__ == "__main__":
    service = connect_to_google()
    today = datetime.datetime.now(TIMEZONE).date()

    exams_today, plan, messages = plan_month(service, CALENDAR_ID, today)

    for exam in exams_today:
        pr_u = pr_understanding(exam["belief"])
        print(f"{exam['title']}: {exam['days_left']} days left, "
              f"Pr(understanding = low, medium, high) = {pr_u[0]:.2f}, {pr_u[1]:.2f}, {pr_u[2]:.2f}")
    print()

    if len(plan) > 0:
        print("Plan (day 0 = today):")
        print_plan(exams_today, plan)
        print()
        print("EU of each option for today:")
        for option, eu in get_today_eus(exams_today, 0, plan):
            names = ", ".join(ACTIONS[action] for action in option)
            print(f"  {names:30} EU = {eu:6.2f}")

    for message in messages:
        print(message)
