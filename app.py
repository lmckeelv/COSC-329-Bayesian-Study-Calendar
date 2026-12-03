import datetime
import threading
from flask import Flask, render_template, request, redirect, url_for, flash

from main import plan_today, CALENDAR_ID
from dbn_calendar import plan_month
from dbn_planner import get_hours, get_today_eus, pr_understanding
from calendar_api import (TIMEZONE, connect_to_google, get_exams, read_exam_details,
                          add_new_exam, update_exam, delete_exam)


app = Flask(__name__)

app.secret_key = "study-planner" # temporary, doesn't matter since I'm only running it locally

service = connect_to_google()

lock = threading.Lock()

@app.before_request
def wait_turn():
    lock.acquire()

@app.teardown_request
def done(error=None):
    lock.release()

EXAM_TYPES = ["Midterm", "Final", "Exam"]
DIFFICULTIES = ["Easy", "Hard"]
CONFIDENCES = ["Low", "Moderate", "High"]
ACTION_NAMES = {"intense": "Intense study day", "light": "Light review", "rest": "Rest day"}
DBN_ACTIONS = ["rest", "light", "intense"] # same order as the DBN (0 = rest, 1 = light, 2 = intense)


def get_today():
    return datetime.datetime.now(TIMEZONE).date()

def format_date(day):
    return day.strftime("%A, %B ") + str(day.day)

def format_time(time):
    return time.strftime("%I:%M %p").lstrip("0")

def split_title(title):

    words = title.split()
    if len(words) > 1 and words[-1] in EXAM_TYPES:
        return " ".join(words[:-1]), words[-1]
    return title, "Exam"


# Submitted form converted into the exam info for calendar_api.py
def read_form(form):

    concepts = []
    difficulty = []
    for i in range(3):
        concepts.append(form.get(f"concept_{i}", "").strip())
        difficulty.append(int(form.get(f"difficulty_{i}", "0")))

    exam_info = {"course": form.get("course", "").strip(),
                 "exam_type": form.get("exam_type", "Exam"),
                 "date": datetime.date.fromisoformat(form.get("date")),
                 "concepts": concepts,
                 "difficulty": difficulty,
                 "confidence": int(form.get("confidence", "1")),
                 "notes": form.get("notes", "").strip()}
    return exam_info


def find_exam(exam_id):

    for exam in get_exams(service, CALENDAR_ID, get_today()):
        if exam["id"] == exam_id:
            return exam
    return None


# Main page + planning button
@app.route("/", methods=["GET", "POST"])
def plan_page():

    today = get_today()
    exams = get_exams(service, CALENDAR_ID, today)

    next_exam = None
    if len(exams) > 0:
        next_exam = {"title": exams[0]["title"],
                     "date": format_date(exams[0]["date"]),
                     "days_left": (exams[0]["date"] - today).days}

    plan = None
    if request.method == "POST":
        result = plan_today(service, CALENDAR_ID, exams, today)

        times = []
        for start, hours, title in result["sessions"]:
            end = start + datetime.timedelta(hours=hours)
            times.append(format_time(start) + " - " + format_time(end))

        plan = {"action": result["best_action"],
                "action_name": ACTION_NAMES.get(result["best_action"], ""),
                "times": times,
                "messages": result["messages"],
                "pr_ready": result["pr_ready"],
                "pr_stress": result["pr_stress"],
                "eu_intense": result["eu_intense"],
                "eu_light": result["eu_light"],
                "eu_rest": result["eu_rest"]}

    return render_template("plan.html", page="plan", next_exam=next_exam, plan=plan)


# Month plan (DBN version for dbn_calendar.py) + planning button
@app.route("/month", methods=["GET", "POST"])
def month_page():

    today = get_today()
    exams = get_exams(service, CALENDAR_ID, today)

    month = None
    if request.method == "POST":
        exams_today, plan, messages = plan_month(service, CALENDAR_ID, today)

        # Exam understanding: Pr(low), Pr(medium), Pr(high)
        exam_rows = []
        for exam in exams_today:
            pr_u = pr_understanding(exam["belief"])
            exam_rows.append({"title": exam["title"],
                              "days_left": exam["days_left"],
                              "low": pr_u[0], "medium": pr_u[1], "high": pr_u[2]})

        days = []
        for day_number in range(len(plan)):
            actions = plan[day_number]
            sessions = []
            exams_on_day = []
            for exam_number in range(len(exams_today)):
                action = DBN_ACTIONS[actions[exam_number]]
                if action != "rest":
                    sessions.append({"action": action, "title": exams_today[exam_number]["title"]})
                if exams_today[exam_number]["days_left"] == day_number:
                    exams_on_day.append(exams_today[exam_number]["title"])

            days.append({"date": format_date(today + datetime.timedelta(days=day_number)),
                         "exams": exams_on_day,
                         "sessions": sessions,
                         "hours": get_hours(actions)})

        # EU of each option for today (highest picked)
        today_eus = []
        if len(plan) > 0:
            for option, eu in get_today_eus(exams_today, 0, plan):
                names = []
                for exam_number in range(len(option)):
                    names.append(exams_today[exam_number]["title"] + ": " + DBN_ACTIONS[option[exam_number]])
                today_eus.append({"names": ", ".join(names), "eu": eu, "chosen": option == plan[0]})

        month = {"exams": exam_rows, "days": days, "today_eus": today_eus, "messages": messages}

    return render_template("month.html", page="month", has_exams=len(exams) > 0, month=month)


# All exams
@app.route("/exams")
def exams_page():

    today = get_today()

    exam_cards = []
    for exam in get_exams(service, CALENDAR_ID, today):
        details = read_exam_details(exam)

        concepts = []
        for i in range(3):
            name = details["concepts"][i]
            if name == "":
                name = f"Concept {i + 1}"
            if details["difficulty"][i] is None:
                level = "unknown"
            else:
                level = DIFFICULTIES[details["difficulty"][i]].lower()
            concepts.append({"name": name, "level": level})

        if details["confidence"] is None:
            confidence = "Unknown"
        else:
            confidence = CONFIDENCES[details["confidence"]]

        exam_cards.append({"id": exam["id"],
                           "title": exam["title"],
                           "date": format_date(exam["date"]),
                           "days_left": (exam["date"] - today).days,
                           "concepts": concepts,
                           "confidence": confidence,
                           "notes": details["notes"]})

    return render_template("exams.html", page="exams", exams=exam_cards)


@app.route("/delete/<exam_id>", methods=["POST"])
def delete_page(exam_id):

    delete_exam(service, CALENDAR_ID, exam_id)
    flash("Exam deleted.")
    return redirect(url_for("exams_page"))


# Adding an exam
@app.route("/add", methods=["GET", "POST"])
def add_page():

    today = get_today()

    if request.method == "POST":
        exam_info = read_form(request.form)
        add_new_exam(service, CALENDAR_ID, exam_info)
        flash(f"Added {exam_info['course']} {exam_info['exam_type']} on {format_date(exam_info['date'])}.")
        return redirect(url_for("exams_page"))

    values = {"course": "", "exam_type": "Midterm",
              "date": (today + datetime.timedelta(days=7)).isoformat(),
              "concepts": ["", "", ""], "difficulty": [0, 0, 0],
              "confidence": 1, "notes": ""}

    return render_template("exam_form.html", page="add", heading="Add an exam",
                           button="Add exam", values=values, min_date=today.isoformat(),
                           exam_types=EXAM_TYPES, difficulties=DIFFICULTIES, confidences=CONFIDENCES)


# Editing an exam (+ filled values)
@app.route("/edit/<exam_id>", methods=["GET", "POST"])
def edit_page(exam_id):

    if request.method == "POST":
        exam_info = read_form(request.form)
        update_exam(service, CALENDAR_ID, exam_id, exam_info)
        flash("Exam updated.")
        return redirect(url_for("exams_page"))

    exam = find_exam(exam_id)
    if exam is None:
        flash("That exam wasn't found.")
        return redirect(url_for("exams_page"))

    details = read_exam_details(exam)
    course, exam_type = split_title(exam["title"])

    difficulty = []
    for d in details["difficulty"]:
        if d is None:
            difficulty.append(0)
        else:
            difficulty.append(d)
    confidence = details["confidence"]
    if confidence is None:
        confidence = 1

    values = {"course": course, "exam_type": exam_type, "date": exam["date"].isoformat(),
              "concepts": details["concepts"], "difficulty": difficulty,
              "confidence": confidence, "notes": details["notes"]}

    return render_template("exam_form.html", page="exams", heading="Edit exam",
                           button="Save changes", values=values,
                           min_date=min(get_today(), exam["date"]).isoformat(),
                           exam_types=EXAM_TYPES, difficulties=DIFFICULTIES, confidences=CONFIDENCES)


# Main
if __name__ == "__main__":
    print("Study planner running at http://localhost:5000")

    # threaded=True: an open browser tab can't block other tabs (the lock above still
    # handles one click at a time to prevent button spamming internal server error)
    app.run(port=5000, threaded=True)