"""Generate a reproducible synthetic university enrolment CSV."""

import argparse
import csv
import random
from pathlib import Path


DEPARTMENTS = {
    "Computer Science": tuple(f"CS{code}" for code in (101, 120, 150, 201, 220, 240, 250, 301, 320, 330, 350, 360)),
    "Business": tuple(f"BUS{code}" for code in (101, 120, 150, 201, 220, 240, 250, 301, 320, 330, 350, 360)),
    "Medical Training": tuple(f"MED{code}" for code in (101, 120, 150, 201, 220, 240, 250, 301, 320, 330, 350, 360)),
    "Teaching": tuple(f"EDU{code}" for code in (101, 120, 150, 201, 220, 240, 250, 301, 320, 330, 350, 360)),
}
COURSE_TITLES = {
    "Computer Science": ("Programming Fundamentals", "Discrete Mathematics", "Data Structures", "Computer Organization", "Database Systems", "Operating Systems", "Software Engineering", "Algorithm Design", "Computer Networks", "Artificial Intelligence", "Cybersecurity", "Capstone Project"),
    "Business": ("Introduction to Management", "Financial Accounting", "Microeconomics", "Marketing Principles", "Business Statistics", "Organizational Behaviour", "Entrepreneurship", "Corporate Finance", "Operations Management", "Business Law", "Project Management", "Strategic Management"),
    "Medical Training": ("Anatomy and Physiology", "Clinical Skills", "Pharmacology Basics", "Patient Care", "Medical Terminology", "Infection Prevention", "First Aid", "Human Biology", "Health Assessment", "Community Health", "Emergency Care", "Medical Ethics"),
    "Teaching": ("Foundations of Education", "Learning and Development", "Lesson Planning", "Classroom Management", "Literacy Instruction", "Educational Psychology", "Assessment Methods", "Inclusive Education", "Teaching Practicum", "Curriculum Design", "Instructional Technology", "Child Development"),
}


def generate(path: Path, seed: int = 3220) -> None:
    rng = random.Random(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ("student_id", "department", "course_1", "course_2", "course_3", "course_4", "course_5")
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for department, home_courses in DEPARTMENTS.items():
            foreign_departments = [name for name in DEPARTMENTS if name != department]
            for number in range(1, 51):
                # Four rotating core-course groups keep the example realistic,
                # repeatable, and schedulable without hand-picked exam clashes.
                group_start = ((number - 1) % 4) * 3
                courses = list(home_courses[group_start:group_start + 3])
                for foreign_department in rng.sample(foreign_departments, 2):
                    courses.extend(rng.sample(DEPARTMENTS[foreign_department], 1))
                rng.shuffle(courses)
                writer.writerow({
                    "student_id": f"UNI-{tuple(DEPARTMENTS).index(department) + 1}-{number:03d}",
                    "department": department,
                    **{f"course_{index}": course for index, course in enumerate(courses, 1)},
                })
    catalog_path = path.with_name("course_catalog.csv")
    with catalog_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=("course_code", "department", "course_title"))
        writer.writeheader()
        for department, course_codes in DEPARTMENTS.items():
            for code, title in zip(course_codes, COURSE_TITLES[department]):
                writer.writerow({"course_code": code, "department": department, "course_title": title})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "data" / "university_students.csv")
    parser.add_argument("--seed", type=int, default=3220)
    args = parser.parse_args()
    generate(args.output, args.seed)
    print(f"Wrote 200 synthetic students to {args.output}")
    print(f"Wrote 48 course titles to {args.output.with_name('course_catalog.csv')}")


if __name__ == "__main__":
    main()
