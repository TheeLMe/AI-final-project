import argparse
import csv
import statistics
from pathlib import Path

import timetable

DATA_FILE = Path(__file__).parent / "data" / "university_students.csv"
SOLVER_NAMES = ("backtracking", "mrv", "forward")


def build_cases():
    # list of test cases, each case is (group, name, kind, settings)
    cases = []

    # A small hand made example
    cases.append(("sample", "sample-7-exams", "sample", ()))

    # synthetic university dataset -> easy with many slots, tight at 23 slots
    cases.append(("csv-dataset", "csv-48-slots", "csv", (48,)))
    cases.append(("csv-dataset", "csv-23-slots", "csv", (23,)))

    # Random instances - (exams, slots, seed); Same seeds give the same instance
    for exams, slots in ((18, 10), (24, 10), (30, 10)):
        group = "random-" + str(exams) + "-exams-" + str(slots) + "-slots"
        for seed in range(1, 6):
            name = "random-" + str(exams) + "x" + str(slots) + "-seed" + str(seed)
            cases.append((group, name, "random", (exams, slots, seed)))

    # tighter instances -> some have a timetable and some may not
    for seed in range(1, 4):
        name = "random-24x8-seed" + str(seed)
        cases.append(("random-24-exams-8-slots", name, "random", (24, 8, seed)))

    # Instances with no valid timetable (a group of exams sharing students that is larger than the number of slots)
    cases.append(("unsolvable", "clique-3-slots", "clique", (8, 3)))
    cases.append(("unsolvable", "clique-4-slots", "clique", (8, 4)))
    return cases


def make_instance(kind, settings):
    if kind == "sample":
        return timetable.sample_instance()
    
    if kind == "csv":
        return timetable.load_student_csv(DATA_FILE, settings[0])
    
    if kind == "random":
        exams, slots, seed = settings
        return timetable.generate_instance(exams, seed, slot_count = slots)
    
    if kind == "clique":
        exams, slots = settings
        return timetable.generate_instance(exams, 1, True, slots)
    
    raise ValueError("Unknown case kind: " + kind)


def outcome(result):
    # word describing how a run ended
    if result.timed_out:
        return "timeout"
    if result.assignment is None:
        return "unsolvable"
    return "solved"


def run_all(time_limit):
    rows = []
    for group, name, kind, settings in build_cases():
        instance = make_instance(kind, settings)
        for solver in SOLVER_NAMES:
            result = timetable.solve(instance, solver, time_limit=time_limit)
            rows.append({"group": group,
                "case": name,
                "exams": len(instance.exams),
                "slots": len(instance.slots),
                "rooms": len(instance.rooms),
                "solver": solver,
                "outcome": outcome(result),
                "nodes": result.nodes,
                "seconds": round(result.elapsed, 4)
            })

            print(name.ljust(26), solver.ljust(13), outcome(result).ljust(11), str(result.nodes).rjust(10), "nodes", flush=True)
    return rows


def save_rows(rows, path):
    fields = ("group", "case", "exams", "slots", "rooms", "solver", "outcome", "nodes", "seconds")
    with open(path, "w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def print_summary(rows, time_limit):
    print()
    print("Summary (time limit " + str(time_limit) + " s per run). Median nodes use only runs that finished.")
    print("group".ljust(28), "solver".ljust(13), "solved", "unsolv", "timeout", "median nodes")
    print("-" * 78)
    groups = []
    for row in rows:
        if row["group"] not in groups:
            groups.append(row["group"])
    for group in groups:
        for solver in SOLVER_NAMES:
            mine = [r for r in rows if r["group"] == group and r["solver"] == solver]
            solved = len([r for r in mine if r["outcome"] == "solved"])
            unsolvable = len([r for r in mine if r["outcome"] == "unsolvable"])
            timeouts = len([r for r in mine if r["outcome"] == "timeout"])
            finished = [r["nodes"] for r in mine if r["outcome"] != "timeout"]
            if len(finished) > 0:
                median = str(int(statistics.median(finished)))
            else:
                median = "-"
            print(group.ljust(28), solver.ljust(13), str(solved).rjust(6), str(unsolvable).rjust(6),
                  str(timeouts).rjust(7), median.rjust(12))
        print()


def main():
    parser = argparse.ArgumentParser(description = "Compare the Slotify solvers on a fixed set of cases")
    parser.add_argument("--time-limit", type = float, default = 10, help = "seconds allowed per run (default 10)")
    parser.add_argument("--output", default = "results.csv", help = "where to save every run (default results.csv)")
    args = parser.parse_args()

    rows = run_all(args.time_limit)
    save_rows(rows, args.output)
    print_summary(rows, args.time_limit)
    print("All runs saved to " + args.output)


if __name__ == "__main__":
    main()
