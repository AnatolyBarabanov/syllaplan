"""Builds answer_key_heldout.json (past-semester syllabi, held-out test set)."""
import json
from datetime import date, timedelta

FA25 = date(2025, 8, 25)
SP26 = date(2026, 1, 12)


def wk(start, n, skip_after=None):
    """Monday of syllabus week n. skip_after: syllabus weeks after this number skip one break week."""
    extra = 1 if skip_after is not None and n > skip_after else 0
    return start + timedelta(weeks=n - 1 + extra)


def iso(d):
    return d.isoformat() if d else None


def ev(cid, slug, etype, title, *, date_=None, time=None, precision="day", window=None, week=None,
       comp=None, weight=None, derived=False, topics=None, file="", text="", notes=""):
    return {"id": f"{cid}-{slug}", "course": cid, "type": etype, "title": title,
            "date": iso(date_), "time": time, "date_precision": precision,
            "window": {"start": iso(window[0]), "end": iso(window[1])} if window else None,
            "week": week, "grading_component": comp, "weight": weight, "weight_derived": derived,
            "topics": topics or [], "source": {"file": file, "text": text}, "notes": notes}


def g(component, label, weight, tracked):
    return {"component": component, "label": label, "weight": weight, "tracked": tracked}


def meet(days, start, end, location, modality="in_person"):
    return {"days": days, "start": start, "end": end, "location": location, "modality": modality}


courses = []

# ---------------------------------------------------------------- CMPSC 412, Fall 2025
cid, f = "CMPSC412-FA25", "CMPSC 412 syllabus (Fall 2025)"
sched412 = [("2025-08-26", "Introduction"), ("2025-09-02", "Lab: 1 - Lists and Dictionaries"),
            ("2025-09-09", "Lab: 2 - Arrays and Vectors"), ("2025-09-16", "Lab: 3 - Stacks, Queues and Deques"),
            ("2025-09-23", "Lab: 4 - Algorithm Analysis and Searching & Sorting Algorithms"),
            ("2025-09-30", "Lab: 4 - Algorithm Analysis and Searching & Sorting Algorithms"),
            ("2025-10-07", "Lab: 5 - Trees"), ("2025-10-14", "Lab: 5 - Trees"), ("2025-10-21", "Lab: 6 - Trees"),
            ("2025-10-28", "Lab: 7 - Graphs"), ("2025-11-04", "Lab: 7 - Graphs"),
            ("2025-11-11", "Lab: 8 - Data Structures comparison"), ("2025-11-18", "Lab: 8 - Data Structures comparison"),
            ("2025-12-02", "Lab: 9 - Build your own data structure (Brief overview - presentation)"),
            ("2025-12-09", "Lab: 9 - Build your own data structure (Brief overview - presentation)")]
courses.append({
    "id": cid, "code": "CMPSC 412", "section": None, "semester": "Fall 2025",
    "title": "Data Structures Lab", "instructor": "Vinayak Elangovan", "department": "Computer Science",
    "course_type": "project-based",
    "meetings": [meet(["TU"], "10:35", "11:50", "Woodland Bldg 345")],
    "grading": [g("labs", "In-class Lab Assignments (Lab 1-8)", 0.8, False),
                g("final_lab", "Final Lab Exercise", 0.2, True)],
    "recurring": [],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in sched412],
    "events": [
        ev(cid, "lab9-presentation", "presentation", "Lab 9: Build your own data structure - presentation",
           precision="window", window=(date(2025, 12, 2), date(2025, 12, 9)), comp="final_lab",
           file=f, text="12/02/2025 T Lab: 9 - Build your own data structure (Brief overview - presentation); 12/09/2025 same",
           notes="Listed on two dates; which date each student presents isn't stated."),
        ev(cid, "final-lab", "project_deliverable", "Lab 9: Final submissions", precision="unknown",
           window=(date(2025, 12, 9), date(2025, 12, 18)), comp="final_lab", weight=0.2,
           file=f, text="TBD T Lab: 9 - Final submissions / Final Exercise Deliverables due dates: will be announced",
           notes="Date TBD; window runs to the end of finals week."),
    ],
    "source_file": "syllabi/heldout/CMPSC412_DataStructuresLab_FA25.txt",
    "flags": ["Same course and instructor as Ergi's Fall 2026 CMPSC 412 syllabus: the extractor should give the same structure for both.",
              "Says 'Missed quizzes ... make-up quiz' and 'missed final exam', but the grading has no quizzes or final exam (boilerplate).",
              "Labs 1-8 are tracked as homework, not events."],
})

# ---------------------------------------------------------------- CMPSC 462, Fall 2025
cid, f = "CMPSC462-FA25", "CMPSC 462 syllabus (Fall 2025)"
sched462 = [("2025-08-26", "Syllabus, Introduction to Books and Online Tools"),
            ("2025-08-28", "Python In-built Data structures (List and Dictionary) - Overview"),
            ("2025-09-02", "Python In-built Data structures (Tuple and Set) - Overview"), ("2025-09-04", "Arrays"),
            ("2025-09-09", "Recursive Algorithms"), ("2025-09-11", "Recursive Algorithms"),
            ("2025-09-16", "Stack, Queues and Deques"), ("2025-09-18", "Algorithm Analysis"),
            ("2025-09-23", "Algorithm Analysis"), ("2025-09-25", "Searching & Sorting Algorithms"),
            ("2025-09-30", "Searching & Sorting Algorithms; Trees"), ("2025-10-02", "Trees - Binary Search"),
            ("2025-10-07", "Trees/Graphs"), ("2025-10-09", "Graphs/Revision"), ("2025-10-14", "Midterm Exam"),
            ("2025-10-16", "Graphs"), ("2025-10-21", "Final Project proposal"), ("2025-10-23", "Graphs"),
            ("2025-10-28", "Graphs - spanning tree introduction"),
            ("2025-10-30", "Graphs - shortest path algorithms introduction"),
            ("2025-11-04", "Linked List - Singly, Circularly, Doubly"),
            ("2025-11-06", "Linked List - Singly, Circularly, Doubly"), ("2025-11-11", "Heaps"),
            ("2025-11-13", "Priority Queues and Hash table"), ("2025-11-18", "Balancing Tree - AVL"),
            ("2025-11-20", "Balancing Tree - AVL"), ("2025-12-02", "Revision"), ("2025-12-04", "Term-2 Exam"),
            ("2025-12-09", "Final Project peer review"), ("2025-12-11", "Final Project discussion/presentation")]
courses.append({
    "id": cid, "code": "CMPSC 462", "section": None, "semester": "Fall 2025",
    "title": "Data Structures and Algorithms", "instructor": "Vinayak Elangovan", "department": "Computer Science",
    "course_type": "mixed",
    "meetings": [meet(["TU", "TH"], "09:05", "10:20", "Woodland Building 345")],
    "grading": [g("assignments", "Assignments & Participation", 0.35, False),
                g("term1", "Term-1 Exam", 0.10, True), g("projects", "Project-1 and Project-2", 0.20, True),
                g("final_project", "Final Project", 0.20, True), g("term2", "Term-2 Exam", 0.15, True)],
    "recurring": [],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in sched462],
    "events": [
        ev(cid, "project-1", "project_deliverable", "Project-1", date_=date(2025, 9, 30), comp="projects",
           weight=0.10, derived=True, file=f, text="9/16 Stack, Queues and Deques Project-1 ... 9/30 Project-1 Due and Project-2",
           notes="Assigned 9/16, due 9/30. Weight split evenly from 'Project-1 and Project-2 20%'."),
        ev(cid, "midterm", "exam", "Midterm Exam (Term-1 Exam)", date_=date(2025, 10, 14), time="09:05",
           comp="term1", weight=0.10, topics=[t for d, t in sched462 if d < "2025-10-14"],
           file=f, text="10/14/2025 T Midterm Exam and Project-2 due",
           notes="Schedule says 'Midterm Exam'; grading table calls it 'Term-1 Exam'."),
        ev(cid, "project-2", "project_deliverable", "Project-2", date_=date(2025, 10, 14), comp="projects",
           weight=0.10, derived=True, file=f, text="10/14/2025 T Midterm Exam and Project-2 due",
           notes="Same day as the midterm."),
        ev(cid, "final-proposal", "project_deliverable", "Final Project proposal", date_=date(2025, 10, 21),
           comp="final_project", file=f, text="10/21/2025 T Final Project proposal"),
        ev(cid, "term2", "exam", "Term-2 Exam", date_=date(2025, 12, 4), time="09:05", comp="term2", weight=0.15,
           topics=[t for d, t in sched462 if "2025-10-16" <= d < "2025-12-04" and "proposal" not in t],
           file=f, text="12/04/2025 Th Term-2 Exam",
           notes="Second exam in the last class week, not a final exam. Coverage assumed: material after the midterm."),
        ev(cid, "peer-review", "project_deliverable", "Final Project peer review report", date_=date(2025, 12, 9),
           comp="final_project", file=f,
           text="12/09/2025 T Final Project peer review - report must be uploaded in CANVAS after the class"),
        ev(cid, "final-presentation-class", "presentation", "Final Project discussion/presentation",
           date_=date(2025, 12, 11), time="09:05", comp="final_project", file=f,
           text="12/11/2025 Th Final Project discussion/presentation"),
        ev(cid, "final-project", "project_deliverable", "Final Project due and final presentation",
           date_=date(2025, 12, 17), time="08:00", comp="final_project", weight=0.20, file=f,
           text="12/17/25 8:00AM - 9:50AM Final Project Due - submissions and Final project presentation",
           notes="Uses the final-exam slot for a project presentation and submission, not an exam."),
    ],
    "source_file": "syllabi/heldout/CMPSC462_DataStructures_FA25.txt",
    "flags": ["Name mismatch: 'Midterm Exam' in the schedule vs 'Term-1 Exam' in grading.",
              "Final-exam slot (12/17 8:00-9:50) is a project presentation, not an exam: must not become final_exam.",
              "Boilerplate mentions quizzes and a final exam that the grading doesn't have.",
              "One schedule cell spills onto the next line ('Trees' under 9/30)."],
})

# ---------------------------------------------------------------- CMPSC 497 ASDITO, Fall 2025
cid, f = "CMPSC497-FA25", "CMPSC 497 ASDITO syllabus (Fall 2025)"
topics497a = ["Introduction to Software Development & IT Operations (overview, lifecycle, scripting basics)",
              "Scripting for Automation (Python/Bash in system tasks)",
              "Data Structures for System Efficiency (queues, stacks, trees, graphs)",
              "Version Control and Collaboration (Git, branching, merging, workflows)",
              "Algorithms in Practice (sorting, searching, efficiency for large-scale IT tasks)",
              "Applied Machine Learning in Systems (supervised and unsupervised basics)",
              "Project-1: Automation + Version Control + ML Mini System",
              "Foundations of Distributed Systems (client-server, message passing, coordination)",
              "Reliability and Fault Tolerance in IT Systems",
              "Middleware and Communication in Distributed Environments",
              "Object-Oriented Programming for Systems Development",
              "Object-Oriented Design Patterns in Applications and IT Tools",
              "Security in Software and IT Systems (authentication, authorization, basic cryptography, secure coding practices)",
              "Project-2: Distributed + OOP + Security Application",
              "Merge Project-1 and Project-2 into a Unified Software-IT-Security Solution"]
fa_wk = lambda n: wk(FA25, n, skip_after=13)  # Thanksgiving (calendar week 14) not counted
courses.append({
    "id": cid, "code": "CMPSC 497", "section": None, "semester": "Fall 2025",
    "title": "Special Topics - Applied Software Development and IT Operations",
    "instructor": "Vinayak Elangovan; Joseph Oakes", "department": "Computer Science",
    "course_type": "project-based",
    "meetings": [meet(["MO", "WE", "FR"], "16:40", "17:30", "Zoom", "online")],
    "grading": [g("assignments", "Assignments, Case studies & Talks", 0.5, False),
                g("projects", "Projects", 0.5, True)],
    "recurring": [],
    "schedule": [{"date": None, "week": i + 1, "topic": t} for i, t in enumerate(topics497a)],
    "events": [
        ev(cid, "project-1", "project_deliverable", "Project-1: Automation + Version Control + ML Mini System",
           precision="week", window=(fa_wk(7), fa_wk(7) + timedelta(days=4)), week=7, comp="projects",
           topics=topics497a[:6], file=f, text="Week 7: Project-1: Automation + Version Control + ML Mini System",
           notes="Project week; exact due date announced later. Weights of the three projects inside 50% not given."),
        ev(cid, "project-2", "project_deliverable", "Project-2: Distributed + OOP + Security Application",
           precision="week", window=(fa_wk(14), fa_wk(14) + timedelta(days=4)), week=14, comp="projects",
           topics=topics497a[7:13], file=f, text="Week 14: Project-2: Distributed + OOP + Security Application",
           notes="Assumes week numbers skip Thanksgiving week, so week 14 = Dec 1-5."),
        ev(cid, "final-project", "project_deliverable", "Final Project: unified Software-IT-Security solution",
           precision="unknown", window=(fa_wk(15), date(2025, 12, 18)), week=15, comp="projects", file=f,
           text="Week 15: Merge Project-1 and Project-2 ... Final Project Deliverables due dates: will be announced"),
        ev(cid, "final-presentation", "presentation", "Final Project presentation", precision="unknown",
           window=(fa_wk(15), date(2025, 12, 18)), comp="projects", file=f,
           text="Students need to perform a formal presentation for the final project."),
    ],
    "source_file": "syllabi/heldout/CMPSC497_SoftwareDevITOps_FA25.txt",
    "flags": ["Classroom 'Zoom', but the policies say 'Lectures will be in-person' (copied from CMPSC 462).",
              "Two instructors.",
              "Special-topics code: 'CMPSC 497' is NOT unique - the Spring 2026 CMPSC 497-002 (Software Testing) is a different course. IDs need semester/section.",
              "Week numbers only; whether they skip Thanksgiving week is an assumption."],
})

# ---------------------------------------------------------------- ENGL 202C, Fall 2025
cid, f = "ENGL202C-FA25", "ENGL 202C syllabus (Fall 2025)"
eng = {1: "Course Introduction; Academic Writing",
       2: "Technical Manual Assignment; Introduction to Technical Communication; Purpose, Audience",
       3: "Technical Definitions; Library Research, APA Style", 4: "Film: Money, Power, and Wall Street (2012)",
       5: "Writing Workshops, Conferences", 6: "Job Application Packet Assignment; Resume & Cover Letter Writing",
       7: "Mock Interviews", 8: "Writing Workshops, Conferences",
       9: "Final Project Proposal Assignment; Topic Assessment; Proposal Example", 10: "Film: TBD",
       11: "Writing Workshops, Conferences", 12: "Final Project Assignment; Final Project Example",
       13: "Ethics, Lessons from the Past", 14: "Writing Workshops", 15: "Conferences", 16: "FINAL EXAMS"}
w = lambda n: fa_wk(n)
courses.append({
    "id": cid, "code": "ENGL 202C", "section": "002", "semester": "Fall 2025",
    "title": "Technical Writing", "instructor": "Charles Archer", "department": "English",
    "course_type": "project-based",
    "meetings": [meet(["MO", "WE", "FR"], "11:15", "12:05", "Spring House 101")],
    "grading": [g("manual", "Technical Manual", 100 / 600, True), g("job_packet", "Job Application Packet", 100 / 600, True),
                g("proposal", "Final Project: Proposal", 100 / 600, True), g("final_project", "Final Project", 100 / 600, True),
                g("article_responses", "Ten Article Responses", 100 / 600, False), g("attendance", "Attendance", 100 / 600, False)],
    "recurring": [{"type": "assignment", "grading_component": "article_responses",
                   "rule": "Article responses brought to class on Fridays (weeks listed in the calendar); all due in Canvas at the end of the semester.",
                   "dates": None}],
    "schedule": [{"date": None, "week": n, "topic": t} for n, t in eng.items()],
    "events": [
        ev(cid, "technical-manual", "project_deliverable", "Technical Manual", precision="unknown",
           window=(w(5), w(6) + timedelta(days=4)), comp="manual", weight=round(100 / 600, 4), derived=True, file=f,
           text="UNIT 1: Technical Manual ... Week 5 Writing Workshops, Conferences",
           notes="No due date in the syllabus; window inferred from the end of Unit 1."),
        ev(cid, "job-packet", "project_deliverable", "Job Application Packet", precision="unknown",
           window=(w(8), w(9) + timedelta(days=4)), comp="job_packet", weight=round(100 / 600, 4), derived=True, file=f,
           text="UNIT 2: Job Application Packet ... Week 8 Writing Workshops, Conferences",
           notes="No due date; inferred from the end of Unit 2."),
        ev(cid, "proposal", "project_deliverable", "Final Project Proposal", precision="unknown",
           window=(w(11), w(12) + timedelta(days=4)), comp="proposal", weight=round(100 / 600, 4), derived=True, file=f,
           text="UNIT 3: Final Project Proposal ... Week 11 Writing Workshops, Conferences",
           notes="No due date; inferred from the end of Unit 3."),
        ev(cid, "final-project", "project_deliverable", "Final Project", precision="unknown",
           window=(w(15), date(2025, 12, 18)), week=16, comp="final_project", weight=round(100 / 600, 4), derived=True,
           file=f, text="Final Project assignment (due at end of term) ... Week 16 FINAL EXAMS",
           notes="'Due at end of term'; there is no final exam - week 16 is finals week."),
    ],
    "source_file": "syllabi/heldout/ENGL202C_TechnicalWriting_FA25.pdf",
    "flags": ["Points (100 each of 600), not percentages: weights must be derived.",
              "No due dates at all; only unit order and week numbers. 'Week 16 FINAL EXAMS' is finals week, not an exam in this course.",
              "Week numbering must skip Thanksgiving week for week 16 to land on finals week (Dec 15-18).",
              "Course is all papers: a good test that essays/papers become project_deliverable, while article responses stay homework.",
              "Contains crisis-line phone numbers and support-office text that must not be read as dates or times."],
})

# ---------------------------------------------------------------- CMPSC 430, Spring 2026
cid, f = "CMPSC430-SP26", "CMPSC 430 syllabus (Spring 2026)"
s430 = [("2026-01-13", "Syllabus; Overview: Database Management Systems"),
        ("2026-01-20", "Database Design Basics; Relational Model"), ("2026-01-27", "Relational Model (Cont.)"),
        ("2026-02-03", "Relational Algebra"), ("2026-02-10", "Relational Algebra"), ("2026-02-17", "SQL: DML"),
        ("2026-02-24", "SQL: DML"), ("2026-03-03", "SQL: DDL"),
        ("2026-03-17", "Database Application Development; MySQL, Apache, PHP"),
        ("2026-03-24", "Database Application Development; MySQL, Apache, PHP"),
        ("2026-03-31", "Database Development Life Cycle; Fact-Finding Techniques"),
        ("2026-04-14", "Entity-Relationship Modeling"), ("2026-04-21", "Normalization")]
courses.append({
    "id": cid, "code": "CMPSC 430", "section": "001", "semester": "Spring 2026",
    "title": "Database Design", "instructor": "Md Hossain", "department": "Computer Science",
    "course_type": "project-based",
    "meetings": [meet(["TU", "TH"], "15:05", "16:20", "Online (Zoom inside Canvas)", "online")],
    "grading": [g("attendance", "Attendance", 0.05, False), g("a1", "Assignment 1", 0.05, False),
                g("a2", "Assignment 2A and 2B", 0.10, False), g("a3", "Assignment 3A and 3B", 0.15, False),
                g("project", "Project: Database Development", 0.15, True), g("a4", "Assignment 4A and 4B", 0.20, False),
                g("a5", "Assignment 5", 0.10, False), g("a6", "Assignment 6", 0.10, False), g("a7", "Assignment 7", 0.10, False)],
    "recurring": [{"type": "assignment", "grading_component": "a1-a7",
                   "rule": "Weekly assignments with due dates in the schedule table (Feb 3 ... Apr 30).", "dates": None}],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in s430],
    "events": [
        ev(cid, "project", "project_deliverable", "Project: Database Development", date_=date(2026, 3, 17),
           comp="project", weight=0.15, topics=["SQL: DDL", "SQL: DML"], file=f,
           text="Mar 3, 5 | SQL: DDL | Project: Database Development | Due: Mar 17",
           notes="The only tracked event. Assigned week of Mar 3; spring break falls between."),
    ],
    "source_file": "syllabi/heldout/CMPSC430_DatabaseDesign_SP26.docx",
    "flags": ["Almost all of the grade is homework: only one tracked event. Good test of dropping assignments.",
              "Rows are 'Week of Tue, Thu' pairs (e.g. 'Mar 31, Apr 2'); two weeks have empty topic cells (Apr 7/9, Apr 28/30).",
              "Year never written next to dates; only 'Spring 2026' at the top.",
              "Word table: needs .docx table reading, not plain paragraphs.",
              "Same instructor and template as CMPSC 487W."],
})

# ---------------------------------------------------------------- CMPSC 487W, Spring 2026
cid, f = "CMPSC487W-SP26", "CMPSC 487W syllabus (Spring 2026)"
s487 = [("2026-01-13", "Syllabus; Overview of Software Engineering; Project team Formation"),
        ("2026-01-20", "Software Process: Waterfall model, Prototyping, Agile software development; Projects assignment to teams"),
        ("2026-01-27", "Requirement Analysis: Functional and Non-functional requirements"),
        ("2026-02-03", "Use Case for Requirement Analysis; Project Management; Trello"),
        ("2026-02-10", "Class Presentation: project proposal"), ("2026-02-17", "Design and Modeling"),
        ("2026-02-24", "Design and Modeling (Continued); Version Control: Git, GitHub; Software Testing"),
        ("2026-03-03", "Class Presentation: project updates (20% implementation)"),
        ("2026-03-17", "Sit-with-the-team: code review"), ("2026-03-24", "Sit-with-the-team: code review"),
        ("2026-03-31", "Class Presentation: project updates (70% implementation)"),
        ("2026-04-07", "Sit-with-the-team: code review"), ("2026-04-14", "Sit-with-the-team: code review"),
        ("2026-04-21", "Final Project Presentation"), ("2026-04-28", "Final Project Submission")]


def tt(tue):  # a Tue/Thu week as a window
    return (tue, tue + timedelta(days=2))


courses.append({
    "id": cid, "code": "CMPSC 487W", "section": "001", "semester": "Spring 2026",
    "title": "Software Engineering and Design", "instructor": "Md Hossain", "department": "Computer Science",
    "course_type": "project-based",
    "meetings": [meet(["TU", "TH"], "13:35", "14:50", "Online (Zoom inside Canvas)", "online")],
    "grading": [g("continuous", "Continuous evaluation (attendance, code review, class presentations)", 0.20, False),
                g("proposal", "Project proposal", 0.10, True), g("report1", "Progress report I", 0.10, True),
                g("report2", "Progress report II", 0.10, True), g("final_presentation", "Final project presentation", 0.25, True),
                g("final_report", "Final project report and codes", 0.25, True)],
    "recurring": [],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in s487],
    "events": [
        ev(cid, "proposal-presentation", "presentation", "Class Presentation: project proposal", precision="week",
           window=tt(date(2026, 2, 10)), comp="continuous", file=f, text="Feb 10, 12 | Class Presentation: project proposal"),
        ev(cid, "proposal", "project_deliverable", "Project proposal submission", precision="week",
           window=tt(date(2026, 2, 10)), comp="proposal", weight=0.10, file=f,
           text="Project proposal (including requirement analysis and timeline) submission"),
        ev(cid, "update1-presentation", "presentation", "Class Presentation: project updates (20%)", precision="week",
           window=tt(date(2026, 3, 3)), comp="continuous", file=f, text="Mar 3, 5 | Class Presentation: project updates"),
        ev(cid, "report1", "project_deliverable", "Project progress report I", precision="week",
           window=tt(date(2026, 3, 3)), comp="report1", weight=0.10, file=f,
           text="Project progress report I (including design specification) submission"),
        ev(cid, "update2-presentation", "presentation", "Class Presentation: project updates (70%)", precision="week",
           window=tt(date(2026, 3, 31)), comp="continuous", file=f, text="Mar 31, Apr 2 | Class Presentation: project updates"),
        ev(cid, "report2", "project_deliverable", "Project progress report II", precision="week",
           window=tt(date(2026, 3, 31)), comp="report2", weight=0.10, file=f,
           text="Project progress report II (including test strategy specification) submission"),
        ev(cid, "final-presentation", "presentation", "Final Project Presentation", precision="week",
           window=tt(date(2026, 4, 21)), comp="final_presentation", weight=0.25, file=f,
           text="Apr 21, 23 | Final Project Presentation"),
        ev(cid, "final-submission", "project_deliverable", "Final Project Submission (report, slides, client letter, code)",
           precision="week", window=tt(date(2026, 4, 28)), comp="final_report", weight=0.25, file=f,
           text="Apr 28, 30 | Final Project Submission which includes: report, slides, evaluation letter, source code"),
    ],
    "source_file": "syllabi/heldout/CMPSC487W_SoftwareEngineering_SP26.docx",
    "flags": ["Purely project-based: 8 tracked events, no quizzes or exams.",
              "Presentations and submissions share a week; exact day (Tue or Thu) not given.",
              "Class presentations count inside 'Continuous evaluation' (20%), so they have no weight of their own.",
              "Same template as CMPSC 430 (same instructor): good check that rules generalize within a template."],
})

# ---------------------------------------------------------------- CAS 352, Spring 2026
cid, f = "CAS352-SP26", "CAS 352 syllabus (Spring 2026)"
cas_units = {1: "Introduction", 2: "Classical Approaches: Scientific and Bureaucratic Management",
             3: "Human Relations Approach", 4: "Systems Approach; Constitutive Approach (Montreal School)",
             5: "Power: Control, Resistance, Dominant vs. Minority interests", 6: "Socialization",
             7: "Decision-Making Processes: Groupthink, Workplace democracy, Collaboration, Organizational Knowledge",
             8: "Conflict Management Processes: Dissent", 9: "No Class (Spring Break)", 10: "Emotions at Workplace",
             11: "Technological Processes", 12: "Organizational Change and Crisis", 13: "Organizational Listening",
             14: "It's a Wrap; In-class Presentations", 15: "In-class Presentations", 16: "No Class"}


def cas_quiz(n, week, units, text, notes=""):
    fri = wk(SP26, week) + timedelta(days=4)
    return ev(cid, f"quiz-{n}", "quiz", f"Quiz {n}", date_=fri + timedelta(days=2), time="23:59",
              window=(fri, fri + timedelta(days=2)), week=week, comp="quizzes", weight=0.10, derived=True,
              topics=[cas_units[u] for u in units], file=f, text=text,
              notes="Online quiz: opens Friday 8am, due Sunday 11:59pm of that week. " + notes)


courses.append({
    "id": cid, "code": "CAS 352", "section": "002", "semester": "Spring 2026",
    "title": "Organizational Communication", "instructor": "Surabhi Sahay", "department": "Communication Arts & Sciences",
    "course_type": "mixed",
    "meetings": [meet(["TU"], "09:05", "10:20", "Sutherland 306", "hybrid")],
    "grading": [g("participation", "Regular class participation", 0.08, False),
                g("discussion", "Online Discussion board (8 x 4%)", 0.32, False),
                g("presentation", "Applied presentations", 0.10, True),
                g("precis", "Precis (2 papers x 10%)", 0.20, False),
                g("quizzes", "Quizzes (3 online)", 0.30, True)],
    "recurring": [{"type": "assignment", "grading_component": "discussion",
                   "rule": "Discussion boards: initial post due Wednesday 11:59pm, replies due Sunday 11:59pm, in the weeks listed.",
                   "dates": None},
                  {"type": "assignment", "grading_component": "precis",
                   "rule": "Precis 1 due week 4 (Feb 2-8); Precis 2 due week 12 (Mar 30-Apr 5).", "dates": None}],
    "schedule": [{"date": iso(wk(SP26, n) + timedelta(days=1)) if n not in (9, 16) else None, "week": n, "topic": t}
                 for n, t in cas_units.items()],
    "events": [
        cas_quiz(1, 5, [1, 2, 3, 4], "Week 5 (02/10) ... Quiz 1: Includes readings and lecture on units 1, 2, 3 and 4"),
        cas_quiz(2, 11, [4, 5, 6, 7, 8, 10], "Week 11 (03/24) ... Quiz 2: Includes readings and lectures from unit 4 to unit 10",
                 "Covers units 4-10: overlaps Quiz 1 by one unit, and unit 9 is spring break."),
        cas_quiz(3, 13, [u for u in range(1, 14) if u != 9], "Week 13 (04/7) ... Quiz 3: Includes readings throughout the semester",
                 "Cumulative."),
        ev(cid, "presentations", "presentation", "Applied presentation (team)", precision="window",
           window=(date(2026, 4, 14), date(2026, 4, 21)), comp="presentation", weight=0.10, file=f,
           text="Week 14 (04/14) In-class Presentations - Team 3; Week 15 (04/21) Teams 1, 2, 4",
           notes="The date depends on the student's team (Apr 14 for Team 3, Apr 21 for Teams 1, 2, 4). "
                 "The grading text also says 'due at the end of the year as a recorded presentation'."),
    ],
    "source_file": "syllabi/heldout/CAS352_OrganizationalCommunication_SP26.docx",
    "flags": ["Typo in the meeting time: 'Tuesday 9:05PM-10:20AM' (should be AM).",
              "Section 002 at the top, but the email rule says 'CAS 352-001'.",
              "Online quizzes with a Fri 8am - Sun 11:59pm window, not in class: the quiz 'date' is the Sunday deadline.",
              "Quiz coverage is stated outright, a direct test for coverage prediction (Quiz 2 overlaps Quiz 1 at unit 4).",
              "Precis papers (20%) are short written assignments: kept as homework here - a judgment call.",
              "Presentation date depends on team assignment, which the syllabus doesn't know for a given student.",
              "Hybrid course: one in-person meeting a week plus online work."],
})

# ---------------------------------------------------------------- CMPSC 472, Spring 2026
cid, f = "CMPSC472-SP26", "CMPSC 472 syllabus (Spring 2026)"
t472 = ["Introduction and Orientation", "Learning the C programming language", "Operating Systems Introduction",
        "OS Structures", "Processes", "Threads", "Process Synchronization", "Process Scheduling", "Memory Management",
        "Virtual Memory", "Mass Storage Structure", "File Storage Structure", "File System Implementation",
        "I/O Systems", "Protection", "Security"]
courses.append({
    "id": cid, "code": "CMPSC 472", "section": "001", "semester": "Spring 2026",
    "title": "Operating Systems", "instructor": "Frank Ganther", "department": "Computer Science",
    "course_type": "mixed",
    "meetings": [meet(["MO", "WE", "FR"], "11:15", "12:05", "Woodland room 342")],
    "grading": [g("labs", "Labs", 0.40, False), g("assignment", "Assignment", 0.30, False),
                g("midterm", "Midterm Exam", 0.10, True), g("final_project", "Final Exam - Project", 0.20, True)],
    "recurring": [],
    "schedule": [{"date": None, "week": None, "topic": t} for t in t472],
    "events": [
        ev(cid, "midterm", "exam", "Midterm Exam", precision="unknown", window=(wk(SP26, 7), wk(SP26, 8) + timedelta(days=4)),
           comp="midterm", weight=0.10, file=f, text="Midterm Exam 10%",
           notes="No date anywhere in the syllabus; window is a guess (weeks 7-8, before spring break)."),
        ev(cid, "final-project", "project_deliverable", "Final Exam - Project", precision="unknown",
           window=(date(2026, 5, 4), date(2026, 5, 8)), comp="final_project", weight=0.20, file=f,
           text="Final Exam - Project 20%",
           notes="Ambiguous: a project that replaces the final exam. Window assumed to be finals week."),
    ],
    "source_file": "syllabi/heldout/CMPSC472_OperatingSystems_SP26.pdf",
    "flags": ["No dates at all: topics are a two-column list without weeks, and the order 'is subject to change'.",
              "'Final Exam - Project' is ambiguous (exam or project?); classified as project_deliverable.",
              "Says 'while we are learning remotely' although meetings are in person.",
              "Two-column topic list in the PDF: reading it line by line mixes the columns.",
              "Office hours (4 rows of days and times) must not be read as class meetings."],
})

# ---------------------------------------------------------------- CMPSC 497-002, Spring 2026
cid, f = "CMPSC497-002-SP26", "CMPSC 497-002 syllabus (Spring 2026)"
t497 = ["Introduction to Software Testing", "Testing Techniques", "Test Management and Planning", "Unit Testing",
        "Integration Testing", "System Testing", "User Acceptance Testing", "Regression Testing",
        "Non-Functional Testing", "Non-Functional Testing Continues", "Test Metrics", "Test Automation using Selenium",
        "Test in Deployment Pipeline", "Test Data Management", "Miscellaneous"]
courses.append({
    "id": cid, "code": "CMPSC 497", "section": "002", "semester": "Spring 2026",
    "title": "Special Topics: Software Testing", "instructor": "Ishtiaque Hussain", "department": "Computer Science",
    "course_type": "mixed",
    "meetings": [meet(["TU", "TH"], "16:35", "17:50", "345 Woodland Building")],
    "grading": [g("homework", "Homework", 0.30, False), g("biweekly_quizzes", "Bi-weekly quizzes", 0.30, True),
                g("project_or_quizzes", "Project or Quizzes (student's choice)", 0.30, True),
                g("participation", "Class participation and attendance", 0.10, False)],
    "recurring": [{"type": "quiz", "grading_component": "biweekly_quizzes",
                   "rule": "Bi-weekly quiz 'on each alternating Monday, during class', 15-20 minutes, on the last two weeks of topics.",
                   "dates": None}],
    "schedule": [{"date": None, "week": i + 1, "topic": t} for i, t in enumerate(t497)],
    "events": [
        ev(cid, "project", "project_deliverable", "Industry testing project (if chosen)", precision="unknown",
           comp="project_or_quizzes", weight=0.30, file=f,
           text="Project (Recommended): You would work on a real-world testing project instead of taking the Quiz.",
           notes="Option A. Only one of 'project' and 'long quizzes' applies, depending on the student's choice."),
        ev(cid, "long-quizzes", "quiz", "In-class quizzes (if project not chosen, at least 3)", precision="unknown",
           comp="project_or_quizzes", weight=0.30, file=f,
           text="You can opt-out of project and take in-class Quizzes ... At least three quizzes in the whole semester.",
           notes="Option B. Full-class quizzes with a coding part; dates not given."),
    ],
    "source_file": "syllabi/heldout/CMPSC497-002_SoftwareTesting_SP26.pdf",
    "flags": ["Contradiction: bi-weekly quizzes are 'on each alternating Monday, during class', but the class meets Tue/Thu.",
              "Bi-weekly quiz count and first date not given: estimates need a rule plus a starting week.",
              "Student chooses project OR quizzes for 30%: the app must ask, not guess.",
              "'No Final exam' stated outright, but the policies still mention a missed final exam (boilerplate).",
              "Course code 'CMPSC 497' collides with the Fall 2025 CMPSC 497 (different special topic).",
              "Prerequisite course codes (CMPSC 131, 132, 221, 462, 463) appear in the text: not this student's courses."],
})

# ================================================================ Fall 2026 (other students' courses)
FA26 = date(2026, 8, 24)
fa26_wk = lambda n: wk(FA26, n, skip_after=13)        # project convention: Thanksgiving week not counted
fa26_cal = lambda n: wk(FA26, n)                       # calendar weeks (Thanksgiving counted)
OTHER = "another student's course (shared with permission) - not in Anatoly's calendar"

# ---------------------------------------------------------------- AMST 106 / COMM 100
cid, f = "AMST106-FA26", "AMST 106 / COMM 100 syllabus"
amst = {1: "Intro/Theory (Biagi Ch 1)", 2: "Books (Ch 2)", 3: "Newspapers (Ch 3); Screening: Digital Nation",
        4: "Radio; Recordings (Ch 5); Ad/PR differences, definitions", 5: "Test 1; Ad/PR; Screening: Consuming Images",
        6: "Ad/PR: Is Advertising Ethical?; Advertising & PR (Ch 10, 11); Screening: Leading Questions",
        7: "Ad/PR; Screening: The Persuaders", 8: "News", 9: "News; News and Information (Ch 12)",
        10: "Test 2; Television (Ch 8)", 11: "Television; Screening: The Merchants of Cool; Movies (Ch 7)",
        12: "Movies; Social and Political issues (Ch 13); Screening: Killing Us Softly",
        13: "Theories of Communication / Global Media (Ch 16)", 14: "Ethics / Laws and Regulations (Ch 15)",
        15: "Screening: TED: Connected but Alone", 16: "Final Exams"}


def tt_week(n):
    m = fa26_wk(n)
    return (m + timedelta(days=1), m + timedelta(days=3))   # Tue..Thu


courses.append({
    "id": cid, "code": "AMST 106", "cross_listed": ["COMM 100"], "section": "001", "semester": "Fall 2026 (header says Spring 2026)",
    "title": "Mass Media & Society", "instructor": "Robert Hoffman", "department": "American Studies / Communications",
    "owner": OTHER, "course_type": "exam-based",
    "meetings": [meet(["TU", "TH"], None, None, "Zoom", "online")],
    "grading": [g("tests", "3-4 Tests, not cumulative", 0.75, True), g("forums", "3-4 Discussion Forums", 0.25, False)],
    "recurring": [],
    "schedule": [{"date": None, "week": n, "topic": t} for n, t in amst.items()],
    "events": [
        ev(cid, "test-1", "exam", "Test 1", precision="week", window=tt_week(5), week=5, comp="tests", weight=0.25, derived=True,
           topics=[amst[n] for n in (1, 2, 3, 4)], file=f, text="Week 5 Test 1",
           notes="Day (Tue or Thu) not given. Weight assumes 3 tests (75% / 3). Tests are not cumulative."),
        ev(cid, "test-2", "exam", "Test 2", precision="week", window=tt_week(10), week=10, comp="tests", weight=0.25, derived=True,
           topics=[amst[n] for n in (5, 6, 7, 8, 9)], file=f, text="Week 10 Test 2"),
        ev(cid, "final", "final_exam", "Final Exam (Test 3)", precision="unknown", window=(fa26_wk(16), fa26_wk(16) + timedelta(days=4)),
           week=16, comp="tests", weight=0.25, derived=True, topics=[amst[n] for n in range(10, 16)], file=f,
           text="Week 16 Final Exams - Look on CANVAS in Modules for the Final Exam or Discussion Forum date/time",
           notes="'Final Exam or Discussion Forum' - which one isn't decided in the syllabus."),
    ],
    "source_file": "syllabi/heldout/AMST106_MassMedia_FA26.docx",
    "flags": ["Semester conflict: the file name says FA26 but the header says 'Spring 2026'. The extractor should report it, not pick silently.",
              "Cross-listed as COMM 100 / AMST 106: one course, two codes.",
              "Meeting days 'T, TH' with no times; 'Tuesday at 12:20pm' is office hours, not class.",
              "'3 - 4 Tests': the number of tests (and so each weight) is uncertain.",
              "Tests are explicitly NOT cumulative: a clean coverage-prediction test.",
              "Grade scale has a broken line ('D. 60F 0')."],
})

# ---------------------------------------------------------------- BA 243
cid, f = "BA243-FA26", "BA 243 syllabus"
ba_modules = ["The Legal System", "Constitutional Law and Business", "Constitutional Law Research", "The Courts",
              "Case Understanding", "Contract Law & Ethics I", "Contract Law & Ethics II", "Tort Law and Ethics",
              "Corporate Law & Business Organizations", "SEC & Securities Law", "Securities Law Research",
              "Competition and Antitrust Laws", "Employment Law I - Employee Rights & Ethics",
              "Employment Law II - Discrimination & Ethics", "Intellectual Property Law",
              "Environmental Law, Ethics, & Business", "Business Ethics and Corporate Social Responsibility"]
courses.append({
    "id": cid, "code": "BA 243", "section": None, "semester": "Fall 2026",
    "title": "Social, Legal, and Ethical Environment of Business", "instructor": "Salar Ghahramani", "department": "Business",
    "owner": OTHER, "course_type": "mixed",
    "meetings": [],
    "grading": [g("online_quizzes", "15 online assignments (lesson quizzes)", 600 / 800, True),
                g("essay", "Essay/Research Assignment (in class)", 100 / 800, True),
                g("participation", "Participation", 100 / 800, False)],
    "recurring": [{"type": "quiz", "grading_component": "online_quizzes",
                   "rule": "15 self-paced online lesson quizzes (lessons 1-15); all due by Dec 4, 2026 11:59 PM. Lessons 16-17: discussion only.",
                   "dates": None}],
    "schedule": [{"date": None, "week": None, "module": i + 1, "topic": t} for i, t in enumerate(ba_modules)],
    "events": [
        ev(cid, "online-quizzes", "quiz", "All 15 online lesson quizzes (self-paced)", date_=date(2026, 12, 4), time="23:59",
           comp="online_quizzes", weight=0.75, derived=True, topics=ba_modules[:15], file=f,
           text="All lessons must be completed by 11:59 PM on December 4, 2026.",
           notes="One hard deadline for 15 quizzes. The scheduler should spread them over the semester, not cram them."),
        ev(cid, "essay", "exam", "Essay/Research Assignment (in class)", precision="unknown", comp="essay", weight=0.125,
           derived=True, file=f, text="Essay/Research Assignment (in class) 100 points",
           notes="An in-class written assessment with no date - treated like an exam. Will be announced."),
    ],
    "source_file": "syllabi/heldout/BA243_LegalEnvironment_FA26.txt",
    "flags": ["No class meeting days, times or room anywhere ('hybrid course').",
              "No dates except one: all 15 quizzes due Dec 4. Modules are grouped into 4 'clusters' without weeks.",
              "Points (600/100/100 of 800), not percentages.",
              "'Make-up Policy & Late Assignments' paragraph appears twice (copy-paste).",
              "'In class' essay: type is ambiguous (exam vs project); classified as exam.",
              "Mentions 'readings on which you may be quizzed or tested' - pop quizzes possible but not graded separately."],
})

# ---------------------------------------------------------------- CRIMJ/SOC 459
cid, f = "CRIMJ459-FA26", "CRIM/SOC 459 syllabus"
crim = [("2026-08-25", "Introduction; What is Community? Sense of Community Index, Social Identity Wheel; Beyond Survival Pod Mapping"),
        ("2026-09-01", "What is Photovoice? Mini Photovoice Project; Culture & Community; Cultural Competence Self-Assessment"),
        ("2026-09-08", "Culture & Community; Guest Speakers"),
        ("2026-09-15", "Philadelphia Neighborhood Group Map Project; Place/Space Based Criminology Theories; Social Disorganization Theory"),
        ("2026-09-22", "Place/Space Based Criminology Theories; Bleeding Out chapters"),
        ("2026-09-29", "Person/People Based Criminology Theories & Legal Cynicism; Bleeding Out: Cooling Hot Spots"),
        ("2026-10-06", "Person/People Based Criminology Theories; Communities/Neighborhoods in Philadelphia"),
        ("2026-10-13", "Engaging with Community"),
        ("2026-10-20", "Connecting the Dots - Training; Living in the Margins: Assessing Police Engagement"),
        ("2026-10-27", "Connecting the Dots; How Incarceration and Reentry Impacts Communities; The Tale of Three Cities"),
        ("2026-11-03", "Charmed City"),
        ("2026-11-10", "Philadelphia & Violence Group Work Assignments Part A & B"),
        ("2026-11-17", "Philadelphia & Violence Group Work Assignments Part C, D, & E"),
        ("2026-12-01", "Photovoice Presentation Group 1 and Group 2"),
        ("2026-12-08", "Photovoice Presentation Group 3 & Reflections")]
courses.append({
    "id": cid, "code": "CRIMJ 459", "cross_listed": ["SOC 459"], "section": "001", "semester": "Fall 2026",
    "title": "Communities and Crime", "instructor": "Sue Robinson", "department": "Criminal Justice / Sociology",
    "owner": OTHER, "course_type": "project-based",
    "meetings": [meet(["TU", "TH"], "09:05", "10:20", None)],
    "grading": [g("student_assignments", "Student Assignments (Readings, Discussion Question, Simulations, Posts)", 0.45, False),
                g("group", "Group Assignments", 0.20, True), g("neighborhood", "Philadelphia Neighborhood Assignments", 0.25, True),
                g("reflection", "Reflection Paper", 0.10, True)],
    "recurring": [],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in crim],
    "events": [
        ev(cid, "map-project", "project_deliverable", "Philadelphia Neighborhood Group Map Project", precision="unknown",
           comp="neighborhood", weight=0.25, file=f, text="Sept. 15 - 17 Philadelphia Neighborhood Group Map Project",
           notes="Starts the week of Sep 15; due date not given."),
        ev(cid, "violence-ab", "project_deliverable", "Philadelphia & Violence Group Work Part A & B", precision="week",
           window=(date(2026, 11, 10), date(2026, 11, 12)), comp="group", file=f,
           text="Nov. 10 -12 Philadelphia & Violence Group Work Assignments Part A & B",
           notes="In-class group work; could also be treated as homework."),
        ev(cid, "violence-cde", "project_deliverable", "Philadelphia & Violence Group Work Part C, D & E", precision="week",
           window=(date(2026, 11, 17), date(2026, 11, 19)), comp="group", file=f,
           text="Nov. 17 - 19 Philadelphia & Violence Group Work Assignments Part C, D, & E"),
        ev(cid, "photovoice", "presentation", "Photovoice Presentation (group)", precision="window",
           window=(date(2026, 12, 1), date(2026, 12, 10)), comp="group", file=f,
           text="Dec. 1 - 3 Photovoice Presentation Group 1 and Group 2; Dec. 8 - 10 Group 3 & Reflections",
           notes="Date depends on the student's group."),
        ev(cid, "reflection", "project_deliverable", "Reflection Paper (Photovoice)", precision="unknown",
           window=(date(2026, 12, 8), date(2026, 12, 17)), comp="reflection", weight=0.10, file=f,
           text="Assessment: Reflection of Photovoice Projects. Students will write a final summary ...",
           notes="Final paper; no due date given."),
    ],
    "source_file": "syllabi/heldout/CRIMJ459_CommunitiesCrime_FA26.docx",
    "flags": ["No classroom given.",
              "Cross-listed CRIM/SOC 459 (header says 'CRIM/SOC'; file name says CRIMJ).",
              "Schedule rows are Tue-Thu date ranges with inconsistent dashes ('Nov. 10 -12', 'Sept. 15 - 17').",
              "'PLEASE VOTE NOV. 3' is a reminder, not an event.",
              "Many hotline phone numbers (800-..., 888-...) that must not be read as times or dates.",
              "Due dates for the big projects aren't given at all - only when they start."],
})

# ---------------------------------------------------------------- INART 115
cid, f = "INART115-FA26", "INART 115 syllabus"
inart = {1: "The 1920's; The Charleston; Radio & TV Developments; Big Bands; Tin Pan Alley",
         2: "Electric Guitar History; Multi-Track Recording; Nashville; Early Country",
         3: "Victor Talking Machine Company; Grand Ole Opry; The Singing Cowboy; Robert Johnson",
         4: "Gospel Influenced Blues; Leadbelly; Chess Records; A Cappella and Doo-Wop",
         5: "First Rock and Roll Song; Important Films; Alan Freed", 6: "R&R Crossover Pioneers; Elvis Presley",
         7: "Sun's Other Artists; Early R&R Songwriters", 8: "The Day the Music Died; Payola; Aldon Music",
         9: "Teen Idols; Bandstand; The Twist; Folk Revival", 10: "60's Girl Groups; Rise of the Producer; The Wrecking Crew",
         11: "Surf Music; The Beach Boys", 12: "The Beatles", 13: "The Beatles Continued",
         14: "No Class - Thanksgiving holiday", 15: "Second wave of the British Invasion; The Rolling Stones",
         16: "The Rolling Stones continued"}


def inart_quiz(n, title, thu, weeks, text, notes=""):
    return ev(cid, f"quiz-{n}", "quiz", title, date_=thu, time="09:00", window=(thu, thu + timedelta(days=1)),
              comp=f"quiz{n}", weight=0.20, topics=[inart[w] for w in weeks], file=f, text=text,
              notes="Canvas: Thursday 9:00 AM - midnight, 50 minutes once started; OR in person Friday in class. " + notes)


courses.append({
    "id": cid, "code": "INART 115", "section": "001", "semester": "Fall 2026",
    "title": "Popular Music - The History of Rock Part I", "instructor": "John Pachence", "department": "Integrative Arts",
    "owner": OTHER, "course_type": "exam-based",
    "meetings": [meet(["MO", "WE", "FR"], "10:10", "11:00", "Academic Building 305")],
    "grading": [g("quiz1", "Quiz I", 0.20, True), g("quiz2", "Midterm Quiz II", 0.20, True), g("quiz3", "Quiz III", 0.20, True),
                g("quiz4", "Final Quiz IV", 0.20, True), g("attendance", "Attendance & Engagement", 0.20, False)],
    "recurring": [],
    "schedule": [{"date": iso(fa26_cal(n)), "week": n, "topic": t} for n, t in inart.items()],
    "events": [
        inart_quiz(1, "Quiz 1", date(2026, 9, 24), range(1, 6),
                   "Quiz 1: Thursday, September 24th, 2026 (via Canvas) OR Friday, September 25th (in person)"),
        inart_quiz(2, "Midterm Quiz 2", date(2026, 10, 22), range(6, 10),
                   "Quiz 2: Thursday, October 22nd, 2026 (via Canvas) OR Friday, October 23rd (in-person)",
                   "Called 'MIDTERM QUIZ II' in grading - still a quiz."),
        inart_quiz(3, "Quiz 3", date(2026, 11, 19), range(10, 14),
                   "Quiz 3: Thursday, November 19th, 2026 (via Canvas) OR Friday, November 20th (in person)"),
        ev(cid, "quiz-4", "final_exam", "Final Quiz 4", date_=date(2026, 12, 14), time="09:00",
           window=(date(2026, 12, 14), date(2026, 12, 14)), comp="quiz4", weight=0.20, topics=[inart[w] for w in (15, 16)],
           file=f, text="Final Quiz: Monday, December 14th, 2026 (via Canvas) - available from 9:00 AM to midnight EST",
           notes="Named a quiz but held in finals week as the final assessment; same weight as the others."),
    ],
    "source_file": "syllabi/heldout/INART115_HistoryOfRock_FA26.pdf",
    "flags": ["Week numbers COUNT Thanksgiving (week 14 = Nov 23-27, week 16 = Dec 7-11) - unlike the project convention. Dates are written out, so use them over week numbers.",
              "Each quiz has two possible dates: Thursday on Canvas or Friday in person; the mode is announced before each quiz.",
              "Thanksgiving printed as 11/23/26 - 11/27/26 (Mon-Fri); our calendar uses Nov 22-28.",
              "'Midterm Quiz II' and 'Final Quiz IV': quiz names that look like exam types.",
              "Unannounced in-class engagement checks count toward attendance (not tracked).",
              "Coverage is not stated; topics per quiz assume each quiz covers the weeks since the previous one."],
})

# ---------------------------------------------------------------- CMPSC 445, Fall 2026 (same template as CMPSC 463)
cid, f = "CMPSC445-FA26", "CMPSC 445 syllabus"
def mwf_week(n):
    m = fa26_wk(n)
    return (m, m + timedelta(days=4))
courses.append({
    "id": cid, "code": "CMPSC 445", "section": None, "semester": "Fall 2026",
    "title": "Applied Machine Learning in Data Science", "instructor": "Janghoon Yang", "department": "Computer Science",
    "owner": OTHER, "course_type": "mixed",
    "meetings": [meet(["MO", "WE", "FR"], "13:25", "14:15", "Academic Building 309")],
    "grading": [g("assignments", "Assignments", 0.20, False), g("quiz_participation", "Quiz & Participation", 0.20, True),
                g("midterm", "Midterm Exam (7th week)", 0.15, True), g("project1", "Project-1 (Individual)", 0.15, True),
                g("project2", "Project-2 (Group)", 0.15, True), g("early_final", "Early Final Exam (13th week)", 0.15, True)],
    "recurring": [{"type": "quiz", "grading_component": "quiz_participation",
                   "rule": "There can be Quiz every 2 weeks on Wednesday (subject to change)", "dates": None,
                   "notes": "Starting week not stated."}],
    "schedule": [],
    "events": [
        ev(cid, "midterm", "exam", "Midterm Exam", precision="week", window=mwf_week(7), week=7, comp="midterm", weight=0.15,
           file=f, text="Mid-term will be on the 7th week (Exact date will be announced by the instructor, subject to change)"),
        ev(cid, "early-final", "final_exam", "Early Final Exam", precision="week", window=mwf_week(13), week=13,
           comp="early_final", weight=0.15, file=f,
           text="Early final exam will be on the 13th week (Exact date will be announced by the instructor, subject to change)",
           notes="A 'final' held in week 13, not in finals week."),
        ev(cid, "project-1", "project_deliverable", "Project-1 (Individual)", precision="unknown", comp="project1", weight=0.15,
           file=f, text="Assignment and project due dates will be announced when the work is assigned."),
        ev(cid, "project-2", "project_deliverable", "Project-2 (Group)", precision="unknown", comp="project2", weight=0.15,
           file=f, text="1 individual project and 1 group project"),
    ],
    "source_file": "syllabi/heldout/CMPSC445_AppliedML_FA26.txt",
    "flags": ["Same instructor and template as CMPSC 463 (a dev course): the best test of whether rules tuned on 463 generalize.",
              "No topic schedule at all - coverage prediction has nothing to work with.",
              "'Early Final Exam (13th week)': a final_exam outside finals week.",
              "Quizzes and participation share one 20% weight.",
              "Office hours (Tu 11-2, MoWe 4-5) and a Zoom link appear next to the real class time.",
              "'Monday of Week 15, the final week of the course' - week numbering defined by the course."],
})

# ---------------------------------------------------------------- CMPSC 446, Fall 2026 - Canvas-page copy (no schedule)
cid, f = "CMPSC446-FA26-canvas", "CMPSC 446 syllabus (Canvas page copy)"
courses.append({
    "id": cid, "code": "CMPSC 446", "section": None, "semester": "Fall 2026",
    "title": "Data Mining", "instructor": "Iqra Ameer", "department": "Computer Science",
    "owner": "same course as Alex's CMPSC 446 (answer_key_extra.json) - shorter copy without the schedule",
    "course_type": "mixed",
    "meetings": [meet(["TU", "TH"], "10:35", "11:50", "Woodland Building 345")],
    "grading": [g("assignments_participation", "Assignments, Case Studies & Participation", 0.20, False),
                g("quizzes", "Quizzes", 0.15, True), g("midterm_exam", "Midterm Exam", 0.15, True),
                g("individual_project", "Individual Project", 0.10, True), g("final_group_project", "Final Group Project", 0.15, True),
                g("final_exam", "Final Exam", 0.25, True)],
    "recurring": [],
    "schedule": [],
    "events": [
        ev(cid, "midterm", "exam", "Midterm Exam", precision="unknown", comp="midterm_exam", weight=0.15, file=f,
           text="Midterm Exam 15%"),
        ev(cid, "individual-project", "project_deliverable", "Individual Project", precision="unknown",
           comp="individual_project", weight=0.10, file=f, text="Total Projects: 2 (1 individual project and 1 group project)"),
        ev(cid, "final-project", "project_deliverable", "Final Group Project", precision="unknown",
           comp="final_group_project", weight=0.15, file=f, text="Final Project Deliverables due dates: will be announced by the Instructor."),
        ev(cid, "final-presentation", "presentation", "Final Project presentation", precision="unknown",
           comp="final_group_project", file=f, text="Students need to perform a formal presentation for the final project."),
        ev(cid, "final-exam", "final_exam", "Final Exam", precision="window", window=(date(2026, 12, 14), date(2026, 12, 18)),
           comp="final_exam", weight=0.25, file=f, text="Final Exam 25% ... a comprehensive final examination",
           notes="Finals week; exact slot not given."),
    ],
    "source_file": "syllabi/heldout/CMPSC446_DataMining_FA26_canvas.txt",
    "flags": ["Same course and semester as Alex's CMPSC 446 file, but this copy has no schedule table: no quiz dates, no exam date.",
              "Consistency test: everything extracted here should agree with the CMPSC446 key in answer_key_extra.json (same times, room, weights).",
              "Quiz count not stated here (the full syllabus has 6).",
              "'Links to an external site.' text pasted from Canvas inside sentences."],
})

# ---------------------------------------------------------------- CMPSC 487W, Fall 2026 (same course as the Spring 2026 copy)
cid, f = "CMPSC487W-FA26", "CMPSC 487W syllabus (Fall 2026)"
s487f = [("2026-08-25", "Syllabus; Overview of Software Engineering; Project team Formation"),
         ("2026-09-01", "Software Process: Waterfall model, Prototyping, Agile software development; Projects assignment to teams"),
         ("2026-09-08", "Requirement Analysis: Functional and Non-functional requirements"),
         ("2026-09-15", "Use Case for Requirement Analysis; Project Management; Trello"),
         ("2026-09-22", "Class Presentation: project proposal"), ("2026-09-29", "Design and Modeling"),
         ("2026-10-06", "Design Patterns; Version Control: Git, GitHub; Software Testing"),
         ("2026-10-13", "Class Presentation: project updates (20% implementation)"),
         ("2026-10-20", "Sit-with-the-team: code review"), ("2026-10-27", "Sit-with-the-team: code review"),
         ("2026-11-03", "Class Presentation: project updates (70% implementation)"),
         ("2026-11-10", "Sit-with-the-team: code review"), ("2026-11-17", "Sit-with-the-team: code review"),
         ("2026-12-01", "Final Project Presentation"), ("2026-12-08", "Final Project Submission")]
courses.append({
    "id": cid, "code": "CMPSC 487W", "section": "001", "semester": "Fall 2026",
    "title": "Software Engineering and Design", "instructor": "Md Hossain", "department": "Computer Science",
    "owner": OTHER, "course_type": "project-based",
    "meetings": [meet(["TU", "TH"], "12:05", "13:20", "Online (Zoom inside Canvas)", "online")],
    "grading": [g("continuous", "Continuous evaluation (attendance, code review, class presentations)", 0.20, False),
                g("proposal", "Project proposal", 0.10, True), g("report1", "Progress report I", 0.10, True),
                g("report2", "Progress report II", 0.10, True), g("final_presentation", "Final project presentation", 0.25, True),
                g("final_report", "Final project report and codes", 0.25, True)],
    "recurring": [],
    "schedule": [{"date": d, "week": None, "topic": t} for d, t in s487f],
    "events": [
        ev(cid, "proposal-presentation", "presentation", "Class Presentation: project proposal", precision="week",
           window=tt(date(2026, 9, 22)), comp="continuous", file=f, text="Sep 22, 24 | Class Presentation: project proposal"),
        ev(cid, "proposal", "project_deliverable", "Project proposal submission", precision="week", window=tt(date(2026, 9, 22)),
           comp="proposal", weight=0.10, file=f, text="Project proposal (including requirement analysis and timeline) submission"),
        ev(cid, "update1-presentation", "presentation", "Class Presentation: project updates (20%)", precision="week",
           window=tt(date(2026, 10, 13)), comp="continuous", file=f, text="Oct 13, 15 | Class Presentation: project updates"),
        ev(cid, "report1", "project_deliverable", "Project progress report I", precision="week", window=tt(date(2026, 10, 13)),
           comp="report1", weight=0.10, file=f, text="Project progress report I (including design specification) submission"),
        ev(cid, "update2-presentation", "presentation", "Class Presentation: project updates (70%)", precision="week",
           window=tt(date(2026, 11, 3)), comp="continuous", file=f, text="Nov 3, 5 | Class Presentation: project updates"),
        ev(cid, "report2", "project_deliverable", "Project progress report II", precision="week", window=tt(date(2026, 11, 3)),
           comp="report2", weight=0.10, file=f, text="Project progress report II (including test strategy specification) submission"),
        ev(cid, "final-presentation", "presentation", "Final Project Presentation", precision="week", window=tt(date(2026, 12, 1)),
           comp="final_presentation", weight=0.25, file=f, text="Dec 1, 3 | Final Project Presentation"),
        ev(cid, "final-submission", "project_deliverable", "Final Project Submission (report, slides, client letter, code)",
           precision="week", window=tt(date(2026, 12, 8)), comp="final_report", weight=0.25, file=f,
           text="Dec 8, 10 | Final Project Submission which includes: ..."),
    ],
    "source_file": "syllabi/heldout/CMPSC487W_SoftwareEngineering_FA26.docx",
    "flags": ["Same course and template as CMPSC487W-SP26: only dates, time and one topic ('Design Patterns') differ. Should extract identically apart from those.",
              "Thanksgiving row 'Nov 24, 26' (Nov 26 is Thanksgiving Day).",
              "Online course: Zoom inside Canvas."],
})

# ---------------------------------------------------------------- CMPSC 472, Fall 2026 (same course as the Spring 2026 copy)
cid, f = "CMPSC472-FA26", "CMPSC 472 syllabus (Fall 2026)"
courses.append({
    "id": cid, "code": "CMPSC 472", "section": "001", "semester": "Fall 2026",
    "title": "Operating Systems", "instructor": "Frank Ganther", "department": "Computer Science",
    "owner": OTHER, "course_type": "mixed",
    "meetings": [meet(["MO", "WE", "FR"], "10:10", "11:00", "Woodland room 342")],
    "grading": [g("labs", "Labs", 0.40, False), g("assignment", "Assignment", 0.30, False),
                g("midterm", "Midterm Exam", 0.10, True), g("final_project", "Final Exam - Project", 0.20, True)],
    "recurring": [],
    "schedule": [{"date": None, "week": None, "topic": t} for t in t472],
    "events": [
        ev(cid, "midterm", "exam", "Midterm Exam", precision="unknown", window=(fa26_wk(7), fa26_wk(8) + timedelta(days=4)),
           comp="midterm", weight=0.10, file=f, text="Midterm Exam 10%",
           notes="No date anywhere; window is a guess (weeks 7-8)."),
        ev(cid, "final-project", "project_deliverable", "Final Exam - Project", precision="unknown",
           window=(date(2026, 12, 14), date(2026, 12, 18)), comp="final_project", weight=0.20, file=f,
           text="Final Exam - Project 20%", notes="Ambiguous: a project in place of the final exam. Finals week assumed."),
    ],
    "source_file": "syllabi/heldout/CMPSC472_OperatingSystems_FA26.pdf",
    "flags": ["Same course and template as CMPSC472-SP26: only the meeting time and office hours changed.",
              "Office hours include 'Th 7:30 - 9:30p' (a lone 'p'): must not become a class meeting.",
              "Same issues as the Spring copy: no dates, ambiguous 'Final Exam - Project', two-column topic list."],
})

out = {
    "note": ("Held-out answer keys: Anatoly's past-semester syllabi plus other students' Fall 2026 syllabi (shared with permission), used only to TEST the syllabus "
             "extractor - never to build or tune it, and never added to anyone's calendar. Same format as "
             "answer_key_extra.json plus 'semester', 'department' and a 'tracked' flag per grading component. "
             "Drafted with AI assistance from the syllabus text: verify by hand. Dates are as printed (2025/2026)."),
    "semesters": {
        "Fall 2025": {"classes_begin": "2025-08-25", "breaks": [{"name": "Thanksgiving", "start": "2025-11-23", "end": "2025-11-29"}],
                      "classes_end": "2025-12-12", "finals": ["2025-12-15", "2025-12-18"],
                      "source": "printed in the CMPSC 412/462/497 syllabi"},
        "Fall 2026": {"classes_begin": "2026-08-24", "breaks": [{"name": "Labor Day", "start": "2026-09-07", "end": "2026-09-07"},
                      {"name": "Thanksgiving", "start": "2026-11-22", "end": "2026-11-28"}], "classes_end": "2026-12-11",
                      "finals": ["2026-12-14", "2026-12-18"], "source": "same as syllaplan_fall2026.json"},
        "Spring 2026": {"classes_begin": "2026-01-12", "breaks": [{"name": "Spring Break", "start": "2026-03-09", "end": "2026-03-15"}],
                        "classes_end": "2026-05-01", "finals": ["2026-05-04", "2026-05-08"],
                        "source": "begin/end from CMPSC 497-002; break from CAS 352/CMPSC 430; finals dates assumed - verify"},
    },
    "rules": {"tracked_types": ["quiz", "exam", "final_exam", "presentation", "project_deliverable"],
              "untracked": "Homework, labs, discussion boards, article responses and short papers stay out of the calendar."},
    "flags": [
        "Course codes are not unique: two different 'CMPSC 497' special topics. IDs include the semester (and section).",
        "Departments outside CS: English, Communication, American Studies, Business, Criminal Justice/Sociology, Integrative Arts. BA 243 has no meeting times; CMPSC 472 has no dates; AMST 106 has days but no times.",
        "Fall 2026 courses from other students (AMST 106, BA 243, CRIMJ 459, INART 115) overlap Anatoly's current semester: they stay out of his calendar.",
        "Week-number conventions differ: INART 115 counts Thanksgiving week, AMST 106 and ENGL 202C skip it.",
        "Same course in two copies: CMPSC 487W and 472 (Spring 2026 vs Fall 2026), CMPSC 446 (Alex's file vs a Canvas-page copy). Extraction should agree on everything that didn't change.",
        "CMPSC 445 shares a template with CMPSC 463 (same instructor), so it tests whether 463-tuned rules generalize.",
        "CMPSC 412 Fall 2025 vs Ergi's Fall 2026 copy: same course, different year, room and dates.",
        "CMPSC 430 and 487W share a template (same instructor); CMPSC 412, 462 and 497 (Fall 2025) share another.",
    ],
    "courses": courses,
}
for c in out["courses"]:
    for gr in c["grading"]:
        gr["weight"] = round(gr["weight"], 4)
    total = sum(gr["weight"] for gr in c["grading"])
    assert abs(total - 1) < 0.01, (c["id"], total)
json.dump(out, open("answer_key_heldout.json", "w"), indent=1, ensure_ascii=False)
print(len(courses), "courses,", sum(len(c["events"]) for c in courses), "events")
for c in courses:
    print(c["id"], c["course_type"], len(c["events"]), [e["date"] or (e["window"] or {}).get("start") for e in c["events"]])
