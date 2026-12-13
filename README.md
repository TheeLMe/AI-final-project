# Slotify: Exam Timetable Solver

Slotify assigns each exam a time slot and a room. It models timetabling as a constraint satisfaction problem (CSP): exams are variables, `(time slot, room)` pairs are domains, and student clashes, room capacity, and one exam per room per slot are constraints.

The project compares three search strategies on the same problem:

1. **Fixed-order backtracking** — baseline.
2. **Minimum remaining values (MRV)** — choose the unassigned exam with the smallest current domain; ties go to the exam that conflicts with the most remaining exams.
3. **MRV + forward checking** — after each assignment, remove incompatible choices from the remaining domains.

The returned schedule is checked independently for completeness, student conflicts, room capacity, and double bookings. The demo reports search nodes and elapsed time. The supplied seven-exam example is deterministic and small enough to inspect during a presentation.

## Run it

Requires Python 3.10 or newer. There are no third-party packages to install. On Windows, install Python from [python.org](https://www.python.org/downloads/) and enable **Add python.exe to PATH** during setup. Close and reopen PowerShell afterward, then confirm that `py -3 --version` prints a version. The `python` command may open the Microsoft Store if its app-execution alias is enabled, so the Windows commands below use `py -3`. Tkinter is included with most standard Python installers; use terminal mode if your installation has no Tk support.

1. Clone or download this repository.
2. Open a terminal in the repository folder.
3. Run `py -3 timetable.py` on Windows (or `python3 timetable.py` on macOS/Linux) to open the interactive GUI.

For the terminal version, run `py -3 timetable.py --cli` on Windows (or `python3 timetable.py --cli` on macOS/Linux). Choose an algorithm with `--solver backtracking`, `--solver mrv`, or `--solver forward`. Use `--exams 20 --seed 7` to create a reproducible synthetic instance, or add `--impossible` to demonstrate an unsatisfiable case. For example:

```text
py -3 timetable.py --cli --solver forward --exams 20 --seed 7
py -3 timetable.py --cli --solver mrv --impossible
```

The GUI and terminal mode share the same solver and built-in example. In the GUI, use the strategy dropdown and **Solve timetable** button. The table shows the room and time assigned to each exam; the status reports whether the independent checker passed.

## Synthetic university dataset

`data/university_students.csv` contains 200 fictional student records for one synthetic university: 50 students each in Computer Science, Business, Medical Training, and Teaching. Each student takes five distinct courses: exactly three from their home department and two from other departments. The accompanying `data/course_catalog.csv` maps the 48 course codes to fitting titles and departments. Student IDs contain no real names or personal data. This is not enrolment data from a real university.

Each CSV row is one student, with `student_id`, `department`, and `course_1` through `course_5`. The generator uses a fixed seed so both files can be recreated:

```text
py -3 generate_dataset.py
```

Load those enrolments and generate a timetable in the GUI or terminal:

```text
py -3 timetable.py --csv data/university_students.csv
py -3 timetable.py --cli --solver forward --csv data/university_students.csv
```

The CSV loader treats each distinct course code as an exam and derives its enrolled students from the rows. It provides 48 candidate time slots and three room sizes for this larger example. Change the CSV path to use a different set of student enrolments.

## Evaluation

Run the reproducible evaluation with:

```text
py -3 evaluate.py --time-limit 10 --output results.csv
```

This runs all three solvers on 23 cases (69 solver runs): the sample instance, the 48-course CSV dataset with 48 and 23 slots, random instances with 18, 24, and 30 exams over five seeds, tighter 24-exam/eight-slot instances over three seeds, and two deliberately unsolvable cliques. The command prints a grouped summary and writes each run's outcome, node count, and elapsed seconds to `results.csv`. A timeout means the limit was reached before the solver established that a solution exists or that the instance is unsolvable.

The following results were measured once with a 10-second limit per run. Median node counts exclude timed-out runs; the outcomes show how many cases each solver solved, proved unsolvable, or timed out.

| Case group | Fixed-order backtracking | MRV | MRV + forward checking |
|---|---:|---:|---:|
| Seven-exam sample (1 case) | 1 solved; 39 nodes | 1 solved; 39 nodes | 1 solved; 7 nodes |
| CSV dataset, 48 and 23 slots (2 cases) | 2 solved; 1,071 nodes | 2 solved; 1,152 nodes | 2 solved; 48 nodes |
| 18 exams, 10 slots (5 seeds) | 5 solved; 177 nodes | 5 solved; 192 nodes | 5 solved; 18 nodes |
| 24 exams, 10 slots (5 seeds) | 5 solved; 267 nodes | 5 solved; 270 nodes | 5 solved; 24 nodes |
| 30 exams, 10 slots (5 seeds) | 2 solved, 3 timeouts; 241,305 nodes | 4 solved, 1 timeout; 412 nodes | 4 solved, 1 timeout; 30 nodes |
| 24 exams, 8 slots (3 seeds) | 3 timeouts; no completed-run median | 1 solved, 2 timeouts; 270 nodes | 1 solved, 2 timeouts; 24 nodes |
| Unsolvable cliques (2 cases) | 2 proved unsolvable; 17,295 nodes | 2 proved unsolvable; 17,295 nodes | 2 proved unsolvable; 1,468 nodes |

The median is calculated over completed runs in each group, including solved and proved-unsolvable outcomes; timed-out runs are excluded. In the 24-exam/eight-slot group, the MRV and forward-checking medians each come from one completed run. Results and elapsed times depend on the computer used, so rerun the command to produce measurements for another machine.

## Constraints and scope

- An exam must use a listed time slot and a room with enough seats.
- Exams sharing at least one student cannot use the same time slot.
- A room can host at most one exam in a time slot.
- The demo does not model exam duration, student accessibility needs, instructor availability, or preferences.

## Contributions

The proposal assigns Melissa Knight (500000537) the CSP model, checker, instance generator, plain backtracking, and problem/method sections. It assigns Jaheim Dazzell (500002050) MRV, forward checking, evaluation, CLI/GUI, and evaluation/limitations sections. Both members are responsible for reviewing the work and preparing the README and report. Update this section to reflect actual contributions before submission.

## AI-use statement

OpenAI Codex was used as a coding assistant to draft parts of the solver, GUI, and documentation in this repository. The project team must review, understand, and verify all submitted code and update this statement with who used the tool and how before submission. The CSP algorithms are implemented in this repository; no hosted AI service or pretrained model is part of the timetable solver. Python standard-library modules are used; no external source code has been copied into the project.

## Project materials

The proposal and course brief describe the project requirements and intended evaluation. The evaluation script compares all three strategies across increasing instance sizes, repeats generated cases over multiple seeds, and includes unsolvable instances. The table above reports one measured run; use the generated `results.csv` when preparing or updating the technical report.
