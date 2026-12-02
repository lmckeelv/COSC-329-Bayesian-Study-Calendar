import os
import datetime
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# An exam is any event with "exam", "midterm" or "final" in its title.
# Its description can say how hard the concepts are and the student's
# confidence in the subject (see read_exam_details).
# Every event the planner creates gets a hidden tag: planner = bayes
# Deletion only affects events w/ this tag.


TIMEZONE = ZoneInfo("America/Vancouver")

# Read/Write permission
SCOPES = ["https://www.googleapis.com/auth/calendar"]


def connect_to_google():

    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # If login expired, refresh it automatically
            creds.refresh(Request())
        else:
            # If not logged in, open the browser to log in
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)

        # Save login for next time
        with open("token.json", "w") as f:
            f.write(creds.to_json())

    service = build("calendar", "v3", credentials=creds)
    return service


# Start = midnight, end = next midnight of a day (defines "one day")
def start_and_end_of_day(day):

    start = datetime.datetime(day.year, day.month, day.day, 0, 0, tzinfo=TIMEZONE)
    end = start + datetime.timedelta(days=1)
    return start, end


# exam keywords, case insensitive
EXAM_WORDS = ["exam", "midterm", "final"]

# get upcoming exams within the next 60 days (exams only if it contains keywords, 
# ex. "COSC 329 Final Exam" or "Image Processing Midterm")
def get_exams(service, calendar_id, today):

    start, end = start_and_end_of_day(today)
    end = start + datetime.timedelta(days=60)

    response = service.events().list(
        calendarId=calendar_id,
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        singleEvents=True, # a repeating event is split into multiple
        orderBy="startTime"
    ).execute()

    events = response.get("items", [])

    exams = []
    for event in events:
        title = event.get("summary", "")

        is_exam = False
        for word in EXAM_WORDS:
            if word in title.lower():
                is_exam = True

        if not is_exam:
            continue

        # don't count planner-created events
        tags = event.get("extendedProperties", {}).get("private", {})
        if tags.get("planner") == "bayes":
            continue

        if "date" in event["start"]:
            date_text = event["start"]["date"]
        else:
            date_text = event["start"]["dateTime"][:10] # Timed events have a "dateTime" (YYYY-MM-DD)

        exam_date = datetime.date.fromisoformat(date_text)
        description = event.get("description", "") 

        exams.append({"id": event["id"], "title": title, "date": exam_date, "description": description})

    return exams

# Event description informs course difficulty and student confidence in the subject
# (student must self-assess and include in desc.)
# Either can be left out, since Bayes Net can work out missing info.
# Returns student profile.
def read_exam_details(exam):

    student = {"name": exam["title"],
               "confidence": None,
               "difficulty": [None, None, None],
               "concepts": ["", "", ""], # concept names (user ui only, not used by planner)
               "notes": ""} # student notes (user ui only, not used by planner)

    description = exam["description"].replace("<br>", "\n")

    notes = []
    for original_line in description.split("\n"):
        line = original_line.strip().lower()

        if line.startswith("concepts:"):
            names = original_line.strip()[len("concepts:"):].split(",")
            for i in range(len(names)):
                if i >= 3:
                    break
                student["concepts"][i] = names[i].strip()

        elif line.startswith("confidence:"):
            word = line.replace("confidence:", "").strip()
            if word == "low":
                student["confidence"] = 0
            elif word == "moderate":
                student["confidence"] = 1
            elif word == "high":
                student["confidence"] = 2

        elif line.startswith("difficulty:"):
            words = line.replace("difficulty:", "").split(",")
            for i in range(len(words)):
                if i >= 3:
                    break
                word = words[i].strip()
                if word == "easy":
                    student["difficulty"][i] = 0
                elif word == "hard":
                    student["difficulty"][i] = 1

        else:
            notes.append(original_line.rstrip())

    student["notes"] = "\n".join(notes).strip()

    return student

# Turns student profiles into exam descriptions (such as for testing)
# Ex. confidence 0, difficulty [1, 0, 1] -> "difficulty: hard, easy, hard\nconfidence: low"
# If the profile has notes and concept names (from the ui/app), also added.
def make_description(student):

    description = ""

    # the student's own notes go first (.get, because students.py doesn't have them)
    notes = student.get("notes", "")
    if notes != "":
        description = notes + "\n\n"

    concepts = student.get("concepts", ["", "", ""])
    if concepts != ["", "", ""]:
        description = description + "concepts: " + ", ".join(concepts) + "\n"

    words = []
    for d in student["difficulty"]:
        if d == 0:
            words.append("easy")
        elif d == 1:
            words.append("hard")
        else:
            words.append("unknown")

    description = description + "difficulty: " + ", ".join(words)

    if student["confidence"] == 0:
        description = description + "\nconfidence: low"
    elif student["confidence"] == 1:
        description = description + "\nconfidence: moderate"
    elif student["confidence"] == 2:
        description = description + "\nconfidence: high"

    return description


def clear_planner_events(service, calendar_id, day):

    start, end = start_and_end_of_day(day)

    response = service.events().list(
        calendarId=calendar_id,
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        privateExtendedProperty="planner=bayes", # tag
        singleEvents=True
    ).execute()

    events = response.get("items", [])

    for event in events:
        service.events().delete(calendarId=calendar_id, eventId=event["id"]).execute()

    return len(events)


DAYTIME = (9, 18) # 9am to 6pm, (intense block)
MORNING = (9, 14) # 9am to 2pm, (for the 1-hour light review)
WHOLE_DAY = (9, 24) # 9am to midnight


# Get the times that are already busy on a day and return 
# start and end times for potential study sessions.
# All-day events can still have study time.
def get_busy_times(service, calendar_id, day):

    start, end = start_and_end_of_day(day)

    response = service.events().list(
        calendarId=calendar_id,
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        singleEvents=True
    ).execute()

    busy = []
    for event in response.get("items", []):

        # skip all-day events
        if "dateTime" not in event["start"]:
            continue

        # skip pre-exisitng planner events
        tags = event.get("extendedProperties", {}).get("private", {})
        if tags.get("planner") == "bayes":
            continue

        event_start = datetime.datetime.fromisoformat(event["start"]["dateTime"])
        event_end = datetime.datetime.fromisoformat(event["end"]["dateTime"])
        busy.append((event_start, event_end))

    return busy


# Find the earliest free time for a session within DAYTIME or MORNING first. 
# Returns the start time, or None if there's no free time in the window.
def find_free_time(busy, day, window, hours):

    earliest_start, latest_end = window

    start = datetime.datetime(day.year, day.month, day.day, earliest_start, 0, tzinfo=TIMEZONE)
    midnight = datetime.datetime(day.year, day.month, day.day, 0, 0, tzinfo=TIMEZONE)
    window_end = midnight + datetime.timedelta(hours=latest_end)

    while start + datetime.timedelta(hours=hours) <= window_end:
        end = start + datetime.timedelta(hours=hours)

        # check for overlaps (check if already busy)
        overlaps = False
        for busy_start, busy_end in busy:
            if start < busy_end and busy_start < end:
                overlaps = True

        if not overlaps:
            return start

        start = start + datetime.timedelta(minutes=30)

    return None


# If there's no single gap that's big enough, split the session into smaller
# blocks that fit in the free periods of time window (earliest gaps first).
def find_free_blocks(busy, day, window, hours):

    earliest_start, latest_end = window

    slot = datetime.datetime(day.year, day.month, day.day, earliest_start, 0, tzinfo=TIMEZONE)
    midnight = datetime.datetime(day.year, day.month, day.day, 0, 0, tzinfo=TIMEZONE)
    window_end = midnight + datetime.timedelta(hours=latest_end)   # works for 24 (midnight) too
    half_hour = datetime.timedelta(minutes=30)

    gaps = [] # gap: potential study session time, slot: free gap
    gap_start = None

    while slot < window_end:
        slot_end = slot + half_hour

        is_free = True
        for busy_start, busy_end in busy:
            if slot < busy_end and busy_start < slot_end:
                is_free = False

        if is_free and gap_start is None:
            gap_start = slot  
        elif not is_free and gap_start is not None:
            gaps.append((gap_start, slot))
            gap_start = None

        slot = slot_end

    if gap_start is not None:
        gaps.append((gap_start, window_end))  

    blocks = []
    hours_left = hours

    for gap_start, gap_end in gaps:
        if hours_left <= 0:
            break

        gap_hours = (gap_end - gap_start).total_seconds() / 3600

        # skip gaps shorter than 1 hour
        if gap_hours < 1:
            continue

        block_hours = min(gap_hours, hours_left)
        blocks.append((gap_start, block_hours))
        hours_left = hours_left - block_hours

    return blocks


# Add a study session that starts at "start" and lasts "hours" hours.
def add_study_session(service, calendar_id, start, hours, title, description):

    end = start + datetime.timedelta(hours=hours)

    event = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        # Hidden tag for deletion
        "extendedProperties": {"private": {"planner": "bayes"}},
    }

    service.events().insert(calendarId=calendar_id, body=event).execute()

def add_rest_day(service, calendar_id, day, description):

    next_day = day + datetime.timedelta(days=1)

    event = {
        "summary": "Rest day (study planner)",
        "description": description,
        "start": {"date": day.isoformat()},
        "end": {"date": next_day.isoformat()},
        "extendedProperties": {"private": {"planner": "bayes"}},
    }

    service.events().insert(calendarId=calendar_id, body=event).execute()

# Adds a test exam to the calendar FOR TESTING PURPOSES ONLY

# TODO: more abstraction, file only for testing?
def add_exam(service, calendar_id, student, day):
    next_day = day + datetime.timedelta(days=1)

    event = {
        "summary": student["course"] + " Final Exam",
        "description": make_description(student),
        "start": {"date": day.isoformat()},
        "end": {"date": next_day.isoformat()},
    }

    service.events().insert(calendarId=calendar_id, body=event).execute()


# Used by user ui/app.py to manage exams.
# Creates Google event for 1 exam:
def make_exam_event(exam_info):

    next_day = exam_info["date"] + datetime.timedelta(days=1)

    event = {
        "summary": exam_info["course"] + " " + exam_info["exam_type"],
        "description": make_description(exam_info),
        "start": {"date": exam_info["date"].isoformat()}, # all-day event
        "end": {"date": next_day.isoformat()},
    }
    return event

def add_new_exam(service, calendar_id, exam_info):

    event = make_exam_event(exam_info)
    service.events().insert(calendarId=calendar_id, body=event).execute()

# Edits pre-existing exam.
def update_exam(service, calendar_id, exam_id, exam_info):

    event = service.events().get(calendarId=calendar_id, eventId=exam_id).execute()

    new_event = make_exam_event(exam_info)
    event["summary"] = new_event["summary"]
    event["description"] = new_event["description"]
    event["start"] = new_event["start"] # replaces start to end (all-day event)
    event["end"] = new_event["end"]

    service.events().update(calendarId=calendar_id, eventId=exam_id, body=event).execute()

def delete_exam(service, calendar_id, exam_id):

    service.events().delete(calendarId=calendar_id, eventId=exam_id).execute()