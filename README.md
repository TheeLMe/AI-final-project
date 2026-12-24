# Slotify: Exam Timetable Solver

Slotify assigns each exam a time slot and a room. It models timetabling as a constraint satisfaction problem (CSP): exams are variables, `(time slot, room)` pairs are domains, and student clashes, room capacity, and one exam per room per slot are constraints.

The project compares three search strategies on the same problem:

1. **Fixed-order backtracking** — baseline.
2. **Minimum remaining values (MRV)** — choose the unassigned exam with the smallest current domain; ties go to the exam that conflicts with the most remaining exams.
3. **MRV + forward checking** — after each assignment, remove incompatible choices from the remaining domains.

The returned schedule is checked independently for completeness, student conflicts, room capacity, and double bookings.

## Demo Video 
Dropbox Link: https://www.dropbox.com/scl/fi/xhjm3o0v60ecl5kaop6f7/Slot-Machines-Slotify-Demo_MK_JD.mp4?rlkey=rm3cha98l7k8e9s7mpixc5bo8&st=ncspnstf&dl=0

## Run it

Requires Python 3.10 or newer (tested on 3.13 and 3.14). There are no third-party packages to install. Tkinter is included with most Python installers; if your installation has no Tk support, use terminal mode (`--cli`).

On Windows, the commands below use `py -3`. If you have not installed Python, get it from [python.org](https://www.python.org/downloads/) and enable **Add python.exe to PATH**, then reopen PowerShell and check that `py -3 --version` prints a version. (`python` may open the Microsoft Store.) On macOS and Linux, use `python3` instead of `py -3`.

1. Clone or download this repository and open a terminal in its folder.
2. Check everything works: `py -3 Slotify_tests.py` (all 17 tests should pass).
3. Open the GUI: `py -3 timetable.py`. Choose a solver in the drop-down and press **Solve timetable**. The table shows the room and slot for each exam, the counters show search nodes and time, and the status says whether the independent checker passed.
4. Or use the terminal: `py -3 timetable.py --cli --solver forward` (solvers: `backtracking`, `mrv`, `forward`).
5. Run the full comparison: `py -3 evaluate.py` (takes a few minutes, results saved to `results.csv`).

**More demo options** (all work with or without `--cli`)

```text
py -3 timetable.py --cli --solver forward --exams 20 --seed 7 --slots 10
py -3 timetable.py --cli --solver mrv --impossible
py -3 timetable.py --csv data/university_students.csv --slots 30 --rooms 16,32,70
py -3 timetable.py --cli --time-limit 5
```

`--exams` and `--seed` make a reproducible generated problem, `--impossible` makes one with no valid timetable, `--csv` loads the synthetic student data, `--slots` and `--rooms` (room capacities, comma separated) set the slots and rooms, and `--time-limit` stops any search after that many seconds. A search that hits the limit is reported as stopped, never as "no timetable exists".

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

The proposal assigns Melissa Knight (500000537) the CSP model, checker, instance generator, plain backtracking, and problem/method sections. It assigns Jaheim Dazzell (500002050) MRV, forward checking, evaluation, CLI/GUI, and evaluation/limitations sections. Both members are responsible for reviewing the work and preparing the README and report.

## AI-use statement

Jaheim Dazzell used AI as a coding assistant to draft parts of the solver, GUI, and documentation in this repository. It also create the "university_students.csv" and "course_catalog.csv"

Melissa Knight used ChatGPT to identify and fix bugs found in the CSP and backtracking implementation, improve grammatical accuracy, review programming logic, identify inconsistencies, and suggest appropriate corrections.

## Project materials

The proposal and course brief describe the project requirements and intended evaluation. The evaluation script compares all three strategies across increasing instance sizes, repeats generated cases over multiple seeds, and includes unsolvable instances. The table above reports one measured run; use the generated `results.csv` when preparing or updating the technical report.
