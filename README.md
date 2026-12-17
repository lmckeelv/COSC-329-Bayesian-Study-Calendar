# COSC 329 Bayesian Study Calendar

Laura McKeel Viciana, 2026W1, Option 3

This project is a personalized approach to the creation of a Bayesian-based study planning system. It utilizes the Google Calendar API to read upcoming student-created exam events, takes in the current course mastery, and schedules daily study sessions as needed in order to maximize academic success while balancing stress levels. To accomplish this, a 10-variable Bayes net with handcrafted variables and CPTs was utilized, based on personal student experience. The planner selects one of three actions by maximum expected utility (an intense 5-hour study block, a light 1-hour review, or a rest day) and books it into the calendar around the other events already scheduled. The planner was tested with unit tests and is able to simulate struggling, average and advanced students, as well as adapt to each. With only the basic course-suggested design, unprepared students would always be given light review sessions instead of intense ones when close to the exam date, as the initial model only had days left to affect stress. This limitation motivated an extension to the initial project guidelines: an additional dynamic Bayes net that schedules not just a single date, but selects actions for each day until the exam and manages multiple exams.

Two planners are included, both on this branch:
- the basic planner (model.py, decision.py, main.py): the project as described in the option. Plans only the current date, for the nearest exam.
- the DBN extension (dbn_model.py, dbn_planner.py, dbn_calendar.py): a dynamic Bayes net that includes every day in its planning until the last exam, takes all exams into consideration, and updates based on student-submitted practice test scores.

The full report associated with this project is viewable on Canvas, and attached here as 'Final Report - Study Calendar.'

## Original plan

- By Nov. 6: Set up the Python environment (pgmpy, Google Calendar API) and design the network.
- Nov. 8: Build the Bayes net in pgmpy and fill in the probability tables, with a short reason for each number, and test it.
- Nov. 9 to 10: Set up the three actions (a 5-hour study block, a 1-hour review, or a rest day), the utility function over success and stress, and the expected utility of each action, then select the best one.
- Nov. 10 to 13: Connect the selected action to Google Calendar so it reads exam dates and adds or removes study sessions.
- Nov. 16 to 20: Simulate struggling, average, and advanced student profiles, and test the system on them.
- Nov. 23 to 27: Write the documentation and prepare the presentation.
- Nov. 30 to Dec. 4: Record and submit the presentation video.
- Dec. 7 to 9: Clean up the code and submit everything.


## Status

| Original plan | Status | Where |
| --- | --- | --- |
| Python environment (pgmpy, Google Calendar API) and a 10-variable network | Complete | requirements.txt, model.py, model.png |
| Bayes net in pgmpy with CPTs and reasoning, tested | Complete | model.py, unit_tests/test_decision.py |
| 3 actions, utility over success and stress, expected utility of each, best action | Complete | decision.py |
| Google Calendar: read exam dates, add or clear study sessions | Complete | calendar_api.py, main.py |
| Simulate struggling, average and advanced students | Complete | students.py, simulation.py, plot_planner.py, results/, plots/ |
| Documentation and presentation | Complete | this README, the report, the video |
| Extra: web page to add, edit and delete exams | Complete | app.py, templates/, static/ |
| Extra: DBN month planner | Complete | dbn_model.py, dbn_planner.py, dbn_calendar.py, templates/month.html, unit_tests/test_dbn.py |

Known bugs:
- "Plan today" (basic) and "Plan my month" (DBN) use the same hidden tag on their events, so they will overwrite one another. Not necessarily a bug, since the DBN version is meant to replace the original, but the original was left available for grading purposes.
- Sessions are able to be booked earlier than the current time of day.
- Any event with "exam", "midterm" or "final" in its title counts as an exam, even if it's meant as an "Exam Study Session" or "Final Prep".
- The DBN remembers an exam by its title and date. Changing either one resets the exam's history.
- Google login for apps in testing mode expires after 7 days. You will need to delete token.json and log in again.


## Setup

Python 3.10+.

```
pip install -r requirements.txt
python model.py
```

Don't forget to run model.py first before anything else. It builds the Bayes net, prints the CPTs, saves model.pkl and draws model.png. Everything else loads model.pkl.

### Without Google (anyone can run these)

```
python -m unit_tests.test_decision     # 7 unit tests, basic planner
python -m unit_tests.test_dbn          # 8 unit tests, DBN extension
python simulation.py                   # 3 cases -> results/*.json
python plot_planner.py                 # results -> plots/*.png
python dbn_model.py                    # builds the DBN, prints CPTs, creates dbn_model.png
python dbn_planner.py                  # month plans: struggling, advanced, back-to-back exams
python main.py                         # set USE_GOOGLE = False first: will instead just print today's study plan in the terminal
```

### With Google Calendar

This only needs to be done once.

1. Go to the Google Cloud Console (https://console.cloud.google.com) -> select new project. Make sure the new project is selected at the top of the page.
2. Enable the Calendar API: APIs & Services -> Library -> search "Google Calendar API" -> enable.
3. Set up the OAuth consent screen (this is under Google Auth Platform):
   - User type: External.
   - Fill in an app name and the email details. Everything else can be skipped.
   - Test users -> Add users -> add your own Google account. Without this, logging in fails with "403 access_denied".
4. Create the credentials: APIs & Services -> Credentials (or Google Auth Platform -> Clients) -> Create credentials -> OAuth client ID -> Application type: Desktop app -> Create -> Download JSON. Rename the file `credentials.json` and put it in the project folder. **Please ensure you have selected Desktop app.**
5. For convenience, in Google Calendar, you can make a separate calendar for the planner: next to "Other calendars" -> create a new calendar. Then open that calendar's Settings and sharing -> Integrate calendar -> copy the Calendar ID into `CALENDAR_ID` in main.py and dbn_calendar.py. To use your main calendar instead, set `CALENDAR_ID = "primary"`.
6. Add an all-day event to that calendar with "exam", "midterm" or "final" in the title (e.g. "COSC 329 Final Exam"). Optional description (anything can be left out, the Bayes net will still work):
   ```
   concepts: probability, bayes nets, expected utility
   difficulty: hard, easy, hard
   confidence: moderate
   ```
   Difficulty is easy or hard for each of the three concepts, and confidence is low, moderate or high. The web app (`python app.py`) can also be used instead (see below).
7. Make sure `USE_GOOGLE = True` in main.py, then run `python main.py` for today's plan, or `python dbn_calendar.py` for the month.
8. The first run opens the browser to log in. Google will warn that the app isn't verified. Please select "Continue" to allow calendar access. The login will be saved to token.json, but this will need to be done every 7 days, as Google's testing mode logins expire. Just delete token.json and run again to log back in.

### Web app

```
python app.py
```

Open http://localhost:5000. It's pages include: Plan today, Plan my month, My exams (edit, delete), Add an exam. The form writes the exam description for you. Uses the same login and CALENDAR_ID as main.py.


## Files

| File | Plan item | What it does |
| --- | --- | --- |
| model.py | Bayes net + CPTs | 10 variables, CPTs with reasons, check_model, saves model.pkl, draws model.png |
| decision.py | actions, utility, EU, best action | get_probabilities (the 2 queries), util_success, util_stress, get_meu_action |
| calendar_api.py | Google Calendar | login, find exams, read descriptions, find free time, add/clear sessions, add/edit/delete exams |
| main.py | calendar + decision | finds the next exam, builds the evidence, picks the action, books it (plan_today) |
| students.py | simulation | struggling / average / advanced profiles |
| simulation.py, plot_planner.py | simulation | runs the 3 cases, saves results/*.json, draws plots/*.png |
| unit_tests/test_decision.py | testing | 7 tests, basic planner |
| app.py, templates/, static/ | extra: web app | Flask pages |
| dbn_model.py | extra: DBN | the 2-step DBN (one step = one day), its CPTs, draws dbn_model.png |
| dbn_planner.py | extra: DBN | belief update (DBNInference), day-by-day prediction, month utility, look-ahead planner |
| dbn_calendar.py | extra: DBN | starting understanding from the static net, history from the calendar, plan, book the month |
| templates/month.html | extra: DBN | the "Plan my month" page |
| unit_tests/test_dbn.py | testing | 8 tests, DBN extension |
| results/, plots/ | simulation data | outputs of simulation.py and plot_planner.py |
| requirements.txt, .gitignore | setup | packages; keeps credentials.json, token.json, model.pkl, dbn_model.pkl and plan_start.json out of git |


## Tests

Testing criteria: every probability matches a manual calculation (included as a docstring) within 0.0001, the chosen action always has the highest EU, different students and difficulties give different actions, and calendar sessions are scheduled during available free time with no duplicates.

### Unit tests

```
python -m unit_tests.test_decision
python -m unit_tests.test_dbn
```

Basic planner (unit_tests/test_decision.py), all pass:

| # | Test | Expected | Result |
| --- | --- | --- | --- |
| 1 | Pr(Ready = yes), struggling student, manually | 0.149618 | 0.149618, pass |
| 2 | Pr(Stress = high), struggling student, manually | 0.795268 | 0.795268, pass |
| 3 | Every probability is between 0 and 1 (3 students) | all between 0 and 1 | pass |
| 4 | Every total utility within [-10, +10] | all within [-10, +10] | pass |
| 5 | The chosen action has the highest EU | highest EU | pass |
| 6 | Struggling -> intense, average -> light, advanced -> rest | intense, light, rest | pass |
| 7 | Only difficulty changes: 3 hard -> intense, 2 hard -> light, 0 hard -> rest | intense, light, rest | pass |

DBN extension (unit_tests/test_dbn.py), all pass:

| # | Test | Expected | Result |
| --- | --- | --- | --- |
| 1 | Pr(Stress = high) after 1 intense day, manually | 0.4420 | 0.4420, pass |
| 2 | Pr(Understanding = high) after 2 intense days, manually | 0.4672 | 0.4672, pass |
| 3 | Belief after a good practice test (Bayes' rule), manually | 0.3630 | 0.3630, pass |
| 4 | Planner's day-by-day predictions match pgmpy's DBNInference on every day, 2 exams | difference < 0.0001 on every day | pass |
| 5 | Struggling -> intense today, advanced -> light today | intense, light | pass |
| 6 | Poor practice test -> more hours planned than a good one | more hours after a poor test | 15h vs. 9h, pass |
| 7 | Starting understanding from the static net, manually | 0.9393 / 0.0574 / 0.0034 | 0.9393 / 0.0574 / 0.0034, pass |
| 8 | Past days read from the calendar, deleted session = skipped | done = session kept, skipped = deleted | pass |

### Simulation data

The student profiles are in students.py. `python simulation.py` runs the three cases and saves them to results/, and `python plot_planner.py` adds them to plots/:

- Case 1, student profiles: struggling -> intense, average -> light, advanced -> rest.
- Case 2, difficulty only (confidence unknown, many days left): 3 hard -> intense, 2 or 1 hard -> light, 0 hard -> rest.
- Case 3, days left only (moderate confidence, 3 hard): many or some days -> intense, few days -> light.

`python dbn_planner.py` prints the DBN month plans for a struggling student, an advanced student and two back-to-back exams.

### Calendar tests

Done manually on a separate "Study Planner Test" calendar, checking the result in Google Calendar after each run. All passed.

| Test | Setup | Result |
| --- | --- | --- |
| A | Struggling exam in 2 days | Correct session booked |
| B | Run A again | No duplicates |
| C | Lecture 10:00 am to 11:00 am on the calendar | Intense block moved to after 11:00 am |
| D | No free 5-hour gap | Correct division/split of study session |
| E | Description typed manually in Google Calendar | Correct session booked |
| F | Exam today | No change in calendar, expected result |
| G | Average student | Light review 9:00 am to 10:00 am |
| App | Add, plan, edit (3 students), delete | Same actions as A, G and the simulation |
| DBN | Plan my month, re-run with a practice test score, inclusion of a deleted session | Belief and plan correctly updated |

The full results, with the probabilities and expected utilities for each case, are in the report, Section 4.