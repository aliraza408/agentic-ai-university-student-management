"""Load simulated university data. Safe to run again: existing rows are kept.

Run from backend/:  python -m scripts.seed_database
"""

import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.grading import grade_for
from app.core.security import hash_password
from app.db import models as m
from app.db.models.user import ROLE_NAMES
from app.db.session import get_session_factory

EMAIL_DOMAIN = "university.test"

DEPARTMENTS = (("CS", "Computer Science"), ("SE", "Software Engineering"), ("IT", "Information Technology"))

# Two courses per level; each course at level 2 or 3 requires the one above it.
COURSES = {
    "CS": (("CS101", "Programming Fundamentals"), ("CS102", "Discrete Structures"),
           ("CS201", "Object Oriented Programming"), ("CS202", "Digital Logic Design"),
           ("CS301", "Data Structures and Algorithms"), ("CS302", "Computer Organisation")),
    "SE": (("SE101", "Introduction to Software Engineering"), ("SE102", "Technical Writing"),
           ("SE201", "Software Requirements Engineering"), ("SE202", "Human Computer Interaction"),
           ("SE301", "Software Design and Architecture"), ("SE302", "Web Engineering")),
    "IT": (("IT101", "Information Technology Fundamentals"), ("IT102", "Business Communication"),
           ("IT201", "Computer Networks"), ("IT202", "Database Fundamentals"),
           ("IT301", "Network Administration"), ("IT302", "Database Administration")),
}

SEMESTERS = (  # level, name, academic year, start, end
    (1, "Fall 2025", "2025-2026", date(2025, 9, 1), date(2026, 1, 16)),
    (2, "Spring 2026", "2025-2026", date(2026, 2, 2), date(2026, 6, 12)),
    (3, "Fall 2026", "2026-2027", date(2026, 8, 31), date(2027, 1, 15)),
)

TEACHERS = (("Ayesha Khan", "CS"), ("Bilal Ahmed", "CS"), ("Sana Malik", "SE"),
            ("Usman Tariq", "SE"), ("Hira Siddiqui", "IT"))

FIRST_NAMES = ("Ahmed", "Fatima", "Hamza", "Zainab", "Omar", "Maryam", "Saad", "Noor", "Danish", "Iqra",
               "Farhan", "Amna", "Junaid", "Laiba", "Kashif", "Mahnoor", "Talha", "Rabia", "Adnan", "Hina",
               "Waleed", "Sidra", "Shayan", "Anum", "Haris", "Eman", "Moiz", "Aiman", "Rayyan", "Komal")
LAST_NAMES = ("Raza", "Sheikh", "Qureshi", "Iqbal", "Hussain", "Butt")

# Positions within a department (0-9) that the demo scenarios rely on.
FAILS_PREREQUISITE = {3}        # fails the first level-2 course
LOW_ATTENDANCE = {1, 6}         # below the threshold in the first current course
UNPAID, PARTLY_PAID = {2, 7}, {4, 8}

FEE = Decimal("85000.00")


def get_or_create(db: Session, model, keys: dict, **values):
    row = db.scalars(select(model).filter_by(**keys)).first()
    if row is None:
        row = model(**keys, **values)
        db.add(row)
        db.flush()
    return row


def class_dates(start: date, count: int) -> list[date]:
    """Two classes a week (Monday and Wednesday)."""
    days, day = [], start
    while len(days) < count:
        if day.weekday() in (0, 2):
            days.append(day)
        day += timedelta(days=1)
    return days


def seed(db: Session, password: str) -> None:
    """Add any missing sample rows. The caller commits."""
    rng = random.Random(2026)
    password_hash = hash_password(password)
    roles = {name: get_or_create(db, m.Role, {"name": name}) for name in ROLE_NAMES}

    def user(full_name: str, login: str, role: str):
        return get_or_create(db, m.User, {"email": f"{login}@{EMAIL_DOMAIN}"}, full_name=full_name,
                             password_hash=password_hash, role_id=roles[role].id)

    departments = {code: get_or_create(db, m.Department, {"code": code}, name=name)
                   for code, name in DEPARTMENTS}

    hod = user("Imran Yousaf", "hod.cs", "hod")
    departments["CS"].hod_user_id = departments["CS"].hod_user_id or hod.id
    finance = user("Nadia Farooq", "finance", "finance_officer")
    user("System Administrator", "admin", "admin")

    teachers: dict[str, list] = {code: [] for code, _ in DEPARTMENTS}
    for number, (name, code) in enumerate(TEACHERS, start=1):
        account = user(name, f"teacher{number}", "teacher")
        profile = get_or_create(db, m.Teacher, {"user_id": account.id},
                                department_id=departments[code].id, designation="Lecturer")
        teachers[code].append((profile, account))

    semesters = {level: get_or_create(db, m.Semester, {"name": name}, academic_year=year,
                                      start_date=start, end_date=end)
                 for level, name, year, start, end in SEMESTERS}

    courses: dict[str, list] = {}
    course_teacher = {}
    for code, entries in COURSES.items():
        courses[code] = []
        for index, (course_code, title) in enumerate(entries):
            level = index // 2 + 1
            prerequisites = [courses[code][index - 2].id] if level > 1 else []
            course = get_or_create(db, m.Course, {"course_code": course_code}, course_name=title,
                                   department_id=departments[code].id, credit_hours=3,
                                   semester_number=level, prerequisite_course_ids=prerequisites)
            courses[code].append(course)
            teacher, account = teachers[code][index % len(teachers[code])]
            course_teacher[course.id] = account
            get_or_create(db, m.TeacherCourse, {"teacher_id": teacher.id, "course_id": course.id,
                                                "semester_id": semesters[level].id})

    students: dict[str, list] = {code: [] for code, _ in DEPARTMENTS}
    attendance_rows = {}
    for number in range(30):
        code = DEPARTMENTS[number // 10][0]
        position = number % 10
        name = f"{FIRST_NAMES[number]} {LAST_NAMES[number % len(LAST_NAMES)]}"
        account = user(name, f"student{number + 1:02d}", "student")
        student = get_or_create(db, m.Student, {"user_id": account.id},
                                registration_number=f"FA25-{code}-{position + 1:03d}",
                                department_id=departments[code].id, admission_year=2025,
                                current_semester=3)
        students[code].append(student)

        failed: set[int] = set()
        for index, course in enumerate(courses[code]):
            level = index // 2 + 1
            marks = rng.randint(55, 95)  # drawn for every course, so reruns give the same data
            if failed.intersection(course.prerequisite_course_ids):
                continue
            current = level == 3
            enrollment = get_or_create(
                db, m.Enrollment,
                {"student_id": student.id, "course_id": course.id, "semester_id": semesters[level].id},
                status="registered" if current else "completed")
            if current:
                continue
            if position in FAILS_PREREQUISITE and index == 2:
                marks = 38
                failed.add(course.id)
            grade, points = grade_for(marks)
            get_or_create(db, m.Result, {"enrollment_id": enrollment.id}, total_marks=Decimal(100),
                          obtained_marks=Decimal(marks), grade=grade, grade_points=points,
                          result_status="fail" if grade == "F" else "pass")

        current_courses = [c for c in courses[code][4:]
                           if not failed.intersection(c.prerequisite_course_ids)]
        for slot, course in enumerate(current_courses):
            dates = class_dates(semesters[3].start_date, 24)
            absences = 9 if position in LOW_ATTENDANCE and slot == 0 else rng.randint(0, 4)
            absent_days = set(rng.sample(dates, absences))
            for day in dates:
                attendance_rows[student.id, course.id, day] = get_or_create(
                    db, m.Attendance,
                    {"student_id": student.id, "course_id": course.id, "attendance_date": day},
                    semester_id=semesters[3].id, status="absent" if day in absent_days else "present",
                    marked_by=course_teacher[course.id].id)

        for level, semester in semesters.items():
            paid = FEE
            if level == 3 and position in UNPAID:
                paid = Decimal(0)
            elif level == 3 and position in PARTLY_PAID:
                paid = Decimal("40000.00")
            voucher = get_or_create(
                db, m.FeeVoucher, {"voucher_number": f"FV-{level}-{number + 1:03d}"},
                student_id=student.id, semester_id=semester.id, total_amount=FEE,
                due_date=date(2027, 1, 10) if level == 3 else semester.start_date + timedelta(days=14),
                status="paid" if paid == FEE else "partially_paid" if paid else "unpaid")
            if paid:
                get_or_create(db, m.Payment, {"reference_number": f"PAY-{level}-{number + 1:03d}"},
                              voucher_id=voucher.id, amount=paid, payment_method="bank_deposit",
                              payment_date=semester.start_date + timedelta(days=7))

    _seed_requests(db, students, courses, course_teacher, attendance_rows, finance)


def _seed_requests(db, students, courses, course_teacher, attendance_rows, finance) -> None:
    # A pending attendance correction is not seeded: it needs a paused approval graph.
    def request(student, request_type, description, **values):
        return get_or_create(db, m.Request, {"student_id": student.id, "request_type": request_type,
                                             "description": description}, **values)

    def decide(row, reviewer, decision, comments):
        reviewed = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
        get_or_create(db, m.Approval, {"request_id": row.id}, reviewer_id=reviewer.id,
                      decision=decision, comments=comments, reviewed_at=reviewed)
        get_or_create(db, m.AuditLog, {"actor_id": reviewer.id, "action": f"request_{decision}",
                                       "entity_type": "requests", "entity_id": row.id},
                      old_values={"status": "pending"}, new_values={"status": decision})

    # Past attendance correction that was rejected, so the record still says absent.
    student = students["SE"][1]
    course = courses["SE"][4]
    absent = next(row for (sid, cid, _), row in attendance_rows.items()
                  if sid == student.id and cid == course.id and row.status == "absent")
    rejected = request(student, "attendance_correction", "I was present but marked absent.",
                       attendance_id=absent.id, course_id=course.id, status="rejected",
                       request_data={"requested_status": "present"})
    decide(rejected, course_teacher[course.id], "rejected", "Not on the signed attendance sheet.")

    def voucher_for(student):
        return db.scalars(select(m.FeeVoucher).filter_by(student_id=student.id)
                          .order_by(m.FeeVoucher.due_date.desc())).first()

    plan = [{"amount": "42500.00", "due_date": "2027-01-10"}, {"amount": "42500.00", "due_date": "2027-02-10"}]
    request(students["CS"][2], "fee_installment", "Please allow me to pay in two installments.",
            voucher_id=voucher_for(students["CS"][2]).id, request_data={"installments": plan})

    approved = request(students["IT"][4], "fee_installment", "Requesting installments for the balance.",
                       voucher_id=voucher_for(students["IT"][4]).id, status="approved",
                       request_data={"installments": [{"amount": "22500.00", "due_date": "2027-01-10"},
                                                      {"amount": "22500.00", "due_date": "2027-02-10"}]})
    decide(approved, finance, "approved", "Two installments approved.")

    failed_course, next_course = courses["CS"][2], courses["CS"][4]
    request(students["CS"][3], "prerequisite_exception",
            "I want to take the course while repeating its prerequisite.",
            course_id=next_course.id, request_data={"missing_prerequisite_id": failed_course.id})


def main() -> None:
    settings = get_settings()
    if settings.app_env != "development":
        raise SystemExit("Sample data is only for APP_ENV=development.")
    if not settings.seed_user_password or settings.seed_user_password == "change_me":
        raise SystemExit("Set SEED_USER_PASSWORD in .env first.")
    with get_session_factory().begin() as db:
        seed(db, settings.seed_user_password)
    print("Sample data is in place.")


if __name__ == "__main__":
    main()
