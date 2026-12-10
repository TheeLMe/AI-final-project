from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import queue
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


# tkinter is only needed for the GUI; --cli works without it
try:
    import tkinter as tk
    from tkinter import ttk
except ImportError: 
    tk = None
    ttk = None


@dataclass(frozen=True)
class Exam:
    name: str
    students: frozenset[str]


@dataclass(frozen=True)
class Room:
    name: str
    capacity: int


@dataclass(frozen=True)
class Instance:
    exams: tuple[Exam, ...]
    slots: tuple[str, ...]
    rooms: tuple[Room, ...]

    @property
    def domains(self) -> dict[str, tuple[tuple[str, str], ...]]:
        return {exam.name: tuple((slot, room.name) for slot in self.slots for room in self.rooms if room.capacity >= len(exam.students)) for exam in self.exams}

    def conflicts(self, first: str, second: str) -> bool:
        a = next(exam for exam in self.exams if exam.name == first)
        b = next(exam for exam in self.exams if exam.name == second)
        return bool(a.students & b.students)


@dataclass
class SolveResult:
    assignment: dict[str, tuple[str, str]] | None
    nodes: int
    elapsed: float
    reason: str = ""
    timed_out: bool = False  # True if a time or node limit stopped the search


SOLVERS = {"backtracking": "Fixed-order backtracking", "mrv": "MRV","forward": "MRV + forward checking"}
GUI_TIME_LIMIT = 30  # seconds; stops the GUI freezing on very hard instances


def make_slots(count: int) -> tuple[str, ...]:
    #make 'count' exam slots, three per day (09:00, 13:00 and 16:00)
    periods = ("09:00", "13:00", "16:00")
    return tuple(f"Day {index // 3 + 1} {periods[index % 3]}" for index in range(count))


def parse_rooms(text: str) -> tuple[int, ...]:
    # Turn a text such as "16,32,70" into the room capacities (16, 32, 70)
    try:
        capacities = tuple(int(part) for part in text.split(",") if part.strip())
    except ValueError:
        raise ValueError("--rooms must be whole numbers separated by commas, for example 16,32,70") from None
    
    if not capacities or any(capacity <= 0 for capacity in capacities):
        raise ValueError("--rooms needs at least one room, and every capacity must be above 0")
    
    return capacities

# A small, deterministic example designed to show clashes and capacity
def sample_instance() -> Instance:
    rows = {"CS101": {"Ava", "Ben", "Cara", "Dev"}, "CS201": {"Ava", "Eli", "Fay"},
        "MA101": {"Ben", "Eli", "Gus"},
        "PH101": {"Cara", "Fay", "Hana"},
        "AI301": {"Ava", "Gus", "Hana"},
        "SE210": {"Ben", "Fay", "Ira"},
        "ST120": {"Dev", "Eli", "Ira"}}
    
    return Instance(tuple(Exam(name, frozenset(students)) for name, students in rows.items()),
        ("Mon 09:00", "Mon 13:00", "Tue 09:00", "Tue 13:00", "Wed 09:00"),
        (Room("Lab (4)", 4), Room("Hall (8)", 8)))


def load_student_csv(path: str | Path, slot_count: int = 48, room_capacities: tuple[int, ...] | None = None) -> Instance:
   # build one exam per course from student enrolments, with configurable time slots and room capacities
    if slot_count < 1:
        raise ValueError("There must be at least one time slot.")
    enrolments: dict[str, set[str]] = {}
    seen_students: set[str] = set()

    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        required = {"student_id", "department", *(f"course_{i}" for i in range(1, 6))}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("CSV must include student_id, department, and course_1 through course_5 columns.")
        
        for line, row in enumerate(reader, start=2):
            student_id = (row.get("student_id") or "").strip()
            department = (row.get("department") or "").strip()
            courses = [(row.get(f"course_{i}") or "").strip() for i in range(1, 6)]

            if not student_id or not department or any(not course for course in courses):
                raise ValueError(f"Line {line}: student ID, department, and all five courses are required.")
            
            if student_id in seen_students:
                raise ValueError(f"Line {line}: duplicate student ID {student_id!r}.")
            
            if len(set(courses)) != 5:
                raise ValueError(f"Line {line}: a student cannot take the same course twice.")
            seen_students.add(student_id)
            for course in courses:
                enrolments.setdefault(course, set()).add(student_id)

    if not enrolments:
        raise ValueError("CSV contains no student enrolments.")
    exams = tuple(Exam(course, frozenset(students)) for course, students in sorted(enrolments.items()))

    if room_capacities is None:
        rooms = (Room("Seminar Room (16)", 16), Room("Lecture Room (32)", 32), Room("Lecture Hall (70)", 70))
    else:
        rooms = tuple(Room(f"Room {index + 1} ({capacity} seats)", capacity) for index, capacity in enumerate(room_capacities))
    return Instance(exams, make_slots(slot_count), rooms)


def generate_instance(exam_count: int = 18, seed: int = 7, impossible: bool = False, slot_count: int = 5, room_capacities: tuple[int, ...] = (6, 10, 14), student_count: int | None = None) -> Instance:
   # Generate a reproducible synthetic enrolment instance with 3 – 10 random students per exam, never exceeding half the student pool
    rng = random.Random(seed)
    if student_count is None:
        student_count = max(8, exam_count * 2)
    exams = []
    for index in range(exam_count):
        size = rng.randint(3, min(10, max(3, student_count // 2)))
        students = frozenset(rng.sample(range(student_count), size))
        exams.append(Exam(f"EX{index + 1:02}", students))
    slots = make_slots(slot_count)
    rooms = tuple(Room(f"Room {chr(65 + index) if index < 26 else index + 1}", capacity) for index, capacity in enumerate(room_capacities))
    if impossible:
        # The clique has one more exam than there are slots, so no schedule exists.
        clique_size = len(slots) + 1
        if exam_count < clique_size:
            raise ValueError(f"An impossible instance needs at least {clique_size} exams.")
        common = frozenset({"shared-1", "shared-2"})
        exams[:clique_size] = [Exam(f"CLIQUE{index + 1}", common) for index in range(clique_size)]
    return Instance(tuple(exams), slots, rooms)


def check_solution(instance: Instance, assignment: dict[str, tuple[str, str]]) -> tuple[bool, str]:
    # independently validate completeness, capacity, clashes, and room bookings
    expected = {exam.name for exam in instance.exams}
    if set(assignment) != expected:
        return False, "The assignment does not include each exam exactly once."
    exam_by_name = {exam.name: exam for exam in instance.exams}
    occupied: set[tuple[str, str]] = set()
    for name, (slot, room_name) in assignment.items():
        if slot not in instance.slots:
            return False, f"{name} uses an unavailable slot."
        room = next((room for room in instance.rooms if room.name == room_name), None)
        if room is None:
            return False, f"{name} uses an unavailable room."
        if len(exam_by_name[name].students) > room.capacity:
            return False, f"{name} exceeds {room.name}'s capacity."
        if (slot, room_name) in occupied:
            return False, f"{room_name} is double-booked at {slot}."
        occupied.add((slot, room_name))
    for i, first in enumerate(instance.exams):
        for second in instance.exams[i + 1:]:
            if instance.conflicts(first.name, second.name) and assignment[first.name][0] == assignment[second.name][0]:
                return False, f"{first.name} and {second.name} share students and a time slot."
    return True, "All constraints satisfied."


class SearchLimit(Exception):
    """Raised inside the search when the time limit or node limit is reached."""


def solve(instance: Instance, strategy: str = "forward", on_step: Callable[[int], None] | None = None, time_limit: float | None = None, node_limit: int | None = None) -> SolveResult:
    # Solve the CSP using fixed order, MRV, or MRV with forward checking, with optional time and node limits
    if strategy not in SOLVERS:
        raise ValueError(f"Unknown solver: {strategy}")
    started = time.perf_counter()
    domains = instance.domains
    if any(not domain for domain in domains.values()):
        empty_exam = next(name for name, domain in domains.items() if not domain)
        return SolveResult(None, 0, time.perf_counter() - started, f"{empty_exam} has no room with enough capacity.")

    # Work out once which exams share students. Looking this up with instance.conflicts() inside the search was very slow
    clashes: dict[str, set[str]] = {exam.name: set() for exam in instance.exams}
    for i, first in enumerate(instance.exams):
        for second in instance.exams[i + 1:]:
            if first.students & second.students:
                clashes[first.name].add(second.name)
                clashes[second.name].add(first.name)

    assignment: dict[str, tuple[str, str]] = {}
    nodes = 0
    fixed_order = tuple(exam.name for exam in instance.exams)

    def consistent(name: str, value: tuple[str, str]) -> bool:
        slot = value[0]
        for other, other_value in assignment.items():
            if other_value == value:
                return False
            if other_value[0] == slot and other in clashes[name]:
                return False
        return True

    def legal_count(name: str, current_domains: dict[str, tuple[tuple[str, str], ...]]) -> int:
        # How many values this exam could still take (the 'minimum remaining values' count)
        if strategy == "forward":
            return len(current_domains[name])  # forward checking has already removed illegal values
        return sum(1 for value in current_domains[name] if consistent(name, value))

    def search(current_domains: dict[str, tuple[tuple[str, str], ...]]) -> bool:
        nonlocal nodes
        if len(assignment) == len(instance.exams):
            return True
        remaining = [name for name in fixed_order if name not in assignment]

        if strategy == "backtracking":
            name = remaining[0]
        else:
            # MRV: pick the exam with the fewest legal values left. Break ties by choosing the exam that clashes with the most unassigned exams.
            remaining_set = set(remaining)
            name = min(remaining, key=lambda item: (legal_count(item, current_domains), -len(clashes[item] & remaining_set), item))

        clashing = clashes[name]
        for value in current_domains[name]:
            nodes += 1
            if on_step is not None:
                on_step(nodes)
            if node_limit is not None and nodes >= node_limit:
                raise SearchLimit("node limit")
            if time_limit is not None and time.perf_counter() - started >= time_limit:
                raise SearchLimit("time limit")
            if not consistent(name, value):
                continue
            assignment[name] = value
            next_domains = current_domains
            if strategy == "forward":
                pruned = dict(current_domains)
                failed = False
                for other in remaining:
                    if other == name:
                        continue
                    shares_students = other in clashing
                    filtered = tuple(candidate for candidate in current_domains[other] if candidate != value and not (shares_students and candidate[0] == value[0]))
                    
                    if not filtered:
                        failed = True
                        break
                    pruned[other] = filtered
                if failed:
                    del assignment[name]
                    continue
                next_domains = pruned
            if search(next_domains):
                return True
            del assignment[name]
        return False

    try:
        found = search(domains)
    except SearchLimit as limit:
        elapsed = time.perf_counter() - started
        return SolveResult(None, nodes, elapsed, f"Stopped: the {limit} was reached before the search finished.", True)
    elapsed = time.perf_counter() - started

    if found:
        valid, message = check_solution(instance, assignment)
        if not valid:
            raise AssertionError(f"Solver returned an invalid schedule: {message}")
        return SolveResult(dict(assignment), nodes, elapsed)
    return SolveResult(None, nodes, elapsed, "No valid timetable exists for this instance.")


def format_schedule(instance: Instance, result: SolveResult) -> str:

    if result.assignment is None:
        return f"No solution. {result.reason}"
    lines = [f"{'Time slot':<14}  {'Room':<12}  Exam   Students", "-" * 55]

    for slot in instance.slots:
        for room in instance.rooms:
            booked = next((name for name, value in result.assignment.items() if value == (slot, room.name)), None)
            if booked:
                exam = next(exam for exam in instance.exams if exam.name == booked)
                lines.append(f"{slot:<14}  {room.name:<12}  {booked:<6} {len(exam.students)}")
    return "\n".join(lines)


class TimetableApp:
    def __init__(self, root: tk.Tk, instance: Instance | None = None, time_limit: float = GUI_TIME_LIMIT) -> None:
        self.root = root
        root.title("Slotify | Exam Timetable Solver")
        root.geometry("1040x740")
        root.minsize(820, 560)
        self.instance = instance or sample_instance()
        self.time_limit = time_limit
        self.strategy = tk.StringVar(value="forward")
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.node_updates: queue.SimpleQueue[int] = queue.SimpleQueue()
        self.pending_result = None
        self.status = tk.StringVar(value=f"Ready to schedule {len(self.instance.exams)} exams")
        self.nodes_text = tk.StringVar(value="0")
        self.time_text = tk.StringVar(value="—")
        self._build()
        self._render_exam_cards()
        self._render_empty_grid()

    def _build(self) -> None:
        root = self.root
        root.configure(bg="#f4f6fb")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", padding=8, font=("Segoe UI", 10))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=30, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10), padding=8)

        header = tk.Frame(root, bg="#11182c", padx=24, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="SLOTIFY", fg="#78e0c4", bg="#11182c", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(header, text="Exam timetable solver", fg="white", bg="#11182c", font=("Segoe UI Semibold", 22)).pack(anchor="w", pady=(3, 0))
        tk.Label(header, text="Constraint satisfaction · Backtracking · MRV · Forward checking", fg="#bac3d6", bg="#11182c", font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 0))

        controls = tk.Frame(root, bg="#f4f6fb", padx=24, pady=16)
        controls.pack(fill="x")
        tk.Label(controls, text="SEARCH STRATEGY", bg="#f4f6fb", fg="#65708a", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.combo = ttk.Combobox(controls, state="readonly", width=34, textvariable=self.strategy, values=tuple(SOLVERS))
        self.combo.pack(side="left", padx=(12, 16))
        self.combo.bind("<<ComboboxSelected>>", self._strategy_changed)
        self.solve_button = tk.Button(controls, text="▶  Solve timetable", command=self._solve, bg="#176a5e", fg="white", activebackground="#12584e", activeforeground="white", relief="flat", padx=18, pady=10, font=("Segoe UI Semibold", 10), cursor="hand2")
        self.solve_button.pack(side="left")
        self.status_label = tk.Label(controls, textvariable=self.status, bg="#f4f6fb", fg="#526079", font=("Segoe UI", 10))
        self.status_label.pack(side="right")

        metrics = tk.Frame(root, bg="#f4f6fb", padx=24)
        metrics.pack(fill="x", pady=(0, 14))
        self._metric(metrics, "EXAMS", str(len(self.instance.exams)), "#176a5e")
        self._metric(metrics, "SEARCH NODES", self.nodes_text, "#365caa")
        self._metric(metrics, "SOLVE TIME", self.time_text, "#b16a1d")

        content = tk.Frame(root, bg="#f4f6fb", padx=24)
        content.pack(fill="both", expand=True, pady=(0, 20))
        left = tk.Frame(content, bg="#f4f6fb", width=265)
        left.pack(side="left", fill="y", padx=(0, 18))
        left.pack_propagate(False)
        tk.Label(left, text="EXAM ENROLMENTS", bg="#f4f6fb", fg="#65708a", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 10))
        card_area = tk.Frame(left, bg="#f4f6fb")
        card_area.pack(fill="both", expand=True)
        card_canvas = tk.Canvas(card_area, bg="#f4f6fb", highlightthickness=0)
        card_scrollbar = ttk.Scrollbar(card_area, orient="vertical", command=card_canvas.yview)
        card_canvas.configure(yscrollcommand=card_scrollbar.set)
        card_scrollbar.pack(side="right", fill="y")
        card_canvas.pack(side="left", fill="both", expand=True)
        self.cards = tk.Frame(card_canvas, bg="#f4f6fb")
        card_window = card_canvas.create_window((0, 0), window=self.cards, anchor="nw")
        # keep the scrollable area the same size as the list of cards
        self.cards.bind("<Configure>", lambda event: card_canvas.configure(scrollregion=card_canvas.bbox("all")))
        card_canvas.bind("<Configure>", lambda event: card_canvas.itemconfigure(card_window, width=event.width))

        right = tk.Frame(content, bg="white", padx=16, pady=14, highlightbackground="#e0e5ef", highlightthickness=1)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="GENERATED TIMETABLE", bg="white", fg="#202941", font=("Segoe UI Semibold", 11)).pack(anchor="w")
        tk.Label(right, text="Each exam is assigned one time slot and one room.", bg="white", fg="#79839a", font=("Segoe UI", 9)).pack(anchor="w", pady=(3, 10))
        columns = ("slot", "room", "exam", "students")
        self.hint = tk.Label(right, text="Run a solver to see its schedule.", bg="white", fg="#758098", font=("Segoe UI", 9), pady=10)
        self.hint.pack(side="bottom", anchor="w")
        table_area = tk.Frame(right, bg="white")
        table_area.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table_area, columns=columns, show="headings", height=8)
        table_scrollbar = ttk.Scrollbar(table_area, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=table_scrollbar.set)
        table_scrollbar.pack(side="right", fill="y")
        for column, title, width in (("slot", "TIME SLOT", 130), ("room", "ROOM", 125), ("exam", "EXAM", 90), ("students", "ENROLMENT", 105)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width, anchor="w" if column != "students" else "center")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.tag_configure("a", background="#f3faf8")
        self.table.tag_configure("b", background="white")

    def _metric(self, parent: tk.Frame, title: str, value: str | tk.StringVar, color: str) -> None:
        card = tk.Frame(parent, bg="white", padx=18, pady=12, highlightbackground="#e0e5ef", highlightthickness=1)
        card.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(card, text=title, bg="white", fg="#7a849a", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(card, textvariable=value if isinstance(value, tk.StringVar) else None, text=value if isinstance(value, str) else None, bg="white", fg=color, font=("Segoe UI Semibold", 19)).pack(anchor="w", pady=(3, 0))

    def _render_exam_cards(self) -> None:
        for widget in self.cards.winfo_children():
            widget.destroy()
        palette = ("#176a5e", "#365caa", "#9a5caa", "#b16a1d")
        max_cards = 200
        for index, exam in enumerate(self.instance.exams[:max_cards]):
            card = tk.Frame(self.cards, bg="white", padx=12, pady=9, highlightbackground="#e0e5ef", highlightthickness=1)
            card.pack(fill="x", pady=(0, 6))
            tk.Label(card, text=exam.name, bg="white", fg=palette[index % len(palette)], font=("Segoe UI Semibold", 10)).pack(anchor="w")
            tk.Label(card, text=f"{len(exam.students)} students · capacity checked", bg="white", fg="#778198", font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 0))
        hidden = len(self.instance.exams) - max_cards
        if hidden > 0:
            tk.Label(self.cards, text=f"+ {hidden} more exams", bg="#f4f6fb", fg="#778198", font=("Segoe UI", 9)).pack(anchor="w")

    def _render_empty_grid(self) -> None:
        for child in self.table.get_children():
            self.table.delete(child)
        for slot in self.instance.slots:
            self.table.insert("", "end", values=(slot, "—", "—", "—"), tags=("b",))

    def _strategy_changed(self, _event: object = None) -> None:
        self.status.set(f"Selected: {SOLVERS[self.strategy.get()]}")

    def _solve(self) -> None:
        self.solve_button.configure(state="disabled", text="Solving…")
        self.status.set("Searching for a valid timetable…")
        self.status_label.configure(fg="#526079")
        self.nodes_text.set("0")
        strategy = self.strategy.get()
        self.pending_result = self.executor.submit(solve, self.instance, strategy, lambda count: self.node_updates.put(count) if count % 25 == 0 else None, self.time_limit)
        self.root.after(40, self._poll_solver)

    def _poll_solver(self) -> None:
        latest = None
        while not self.node_updates.empty():
            latest = self.node_updates.get()
        if latest is not None:
            self.nodes_text.set(f"{latest:,}")
        if self.pending_result is not None and not self.pending_result.done():
            self.root.after(40, self._poll_solver)
            return
        if self.pending_result is None:
            return
        result = self.pending_result.result()
        self.pending_result = None
        self.nodes_text.set(f"{result.nodes:,}")
        self.time_text.set(f"{result.elapsed * 1000:.2f} ms")
        for child in self.table.get_children():
            self.table.delete(child)
        if result.assignment is None and result.timed_out:
            self.status.set("Stopped: limit reached")
            self.status_label.configure(fg="#b16a1d")
            self.hint.configure(text=result.reason)
        elif result.assignment is None:
            self.status.set("No valid timetable found")
            self.status_label.configure(fg="#a33838")
            self.hint.configure(text=result.reason)
        else:
            self.status.set("Valid timetable found ✓")
            self.status_label.configure(fg="#176a5e")
            for index, slot in enumerate(self.instance.slots):
                for room in self.instance.rooms:
                    booked = next((name for name, value in result.assignment.items() if value == (slot, room.name)), None)
                    if booked:
                        exam = next(exam for exam in self.instance.exams if exam.name == booked)
                        self.table.insert("", "end", values=(slot, room.name, booked, len(exam.students)), tags=("a" if index % 2 == 0 else "b",))
            self.hint.configure(text="Independent checker passed: no student clashes, over-capacity rooms, or double bookings.")
        self.solve_button.configure(state="normal", text="▶  Solve timetable")


def run_cli(instance: Instance, strategy: str, time_limit: float | None) -> None:
    result = solve(instance, strategy, time_limit=time_limit)
    print(f"Solver: {SOLVERS[strategy]}")
    print(f"Exams: {len(instance.exams)} | Slots: {len(instance.slots)} | Rooms: {len(instance.rooms)} | "
          f"Search nodes: {result.nodes:,} | Time: {result.elapsed * 1000:.2f} ms")
    if result.assignment is not None:
        print(f"Checker: {check_solution(instance, result.assignment)[1]}")
    print(format_schedule(instance, result))


def main() -> None:
    parser = argparse.ArgumentParser(description="Slotify exam timetable CSP demo")
    parser.add_argument("--cli", action="store_true", help="run in the terminal instead of opening the GUI")
    parser.add_argument("--solver", choices=SOLVERS, default="forward")
    parser.add_argument("--exams", type=int, default=0, help="synthetic exam count; 0 uses the curated 7-exam demo")
    parser.add_argument("--seed", type=int, default=7, help="random seed for generated instances")
    parser.add_argument("--impossible", action="store_true", help="replace exams with a deliberately unsatisfiable clique")
    parser.add_argument("--csv", type=Path, help="load student enrolments from a CSV and schedule its courses")
    parser.add_argument("--slots", type=int, help="number of time slots (default 48 for --csv, 5 for generated instances)")
    parser.add_argument("--rooms", help="room capacities, comma separated, for example 16,32,70")
    parser.add_argument("--time-limit", type=float, default=60, help="stop the search after this many seconds (default 60)")
    args = parser.parse_args()
    try:
        room_capacities = parse_rooms(args.rooms) if args.rooms else None
        if args.csv:
            instance = load_student_csv(args.csv, args.slots or 48, room_capacities)
        elif args.exams or args.impossible:
            instance = generate_instance(args.exams or 7, args.seed, args.impossible,
                                         args.slots or 5, room_capacities or (6, 10, 14))
        else:
            instance = sample_instance()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.cli:
        run_cli(instance, args.solver, args.time_limit)
    else:
        if tk is None:
            parser.error("tkinter is not installed, so the GUI cannot open. Use --cli instead.")
        root = tk.Tk()
        TimetableApp(root, instance, args.time_limit)
        root.mainloop()


if __name__ == "__main__":
    main()