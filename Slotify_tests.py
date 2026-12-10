import contextlib
import io
import os
import tempfile
from pathlib import Path

import timetable
from timetable import Exam, Instance, Room

DATA_FILE = Path(__file__).parent / "data" / "university_students.csv"
SOLVERS = ("backtracking", "mrv", "forward")


def tiny_instance():
    # E1 and E2 share student a. E2 and E3 share student b.
    exams = (Exam("E1", frozenset({"a", "x"})), Exam("E2", frozenset({"a", "b"})), Exam("E3", frozenset({"b", "y"})))
    return Instance(exams, ("s0", "s1", "s2"), (Room("R1", 2),))


# save text to a temporary CSV file and return its path
def write_csv(text):
    handle, path = tempfile.mkstemp(suffix=".csv")
    os.close(handle)
    with open(path, "w") as out:
        out.write(text)
    return path


# model
def test_make_slots():
    slots = timetable.make_slots(5)
    assert len(slots) == 5
    assert slots[0] == "Day 1 09:00"
    assert slots[3] == "Day 2 09:00"
    assert timetable.make_slots(48)[-1] == "Day 16 16:00"


def test_parse_rooms():
    assert timetable.parse_rooms("16,32,70") == (16, 32, 70)
    for bad in ("abc", "", "0,5", "-3"):
        try:
            timetable.parse_rooms(bad)
            assert False, "should have failed for " + bad
        except ValueError:
            pass


def test_conflicts_and_domains():
    inst = tiny_instance()
    assert inst.conflicts("E1", "E2")
    assert not inst.conflicts("E1", "E3")


    # Only a room that is big enough can be used
    exams = (Exam("Big", frozenset({"a", "b", "c"})),)
    inst2 = Instance(exams, ("s0", "s1"), (Room("Small", 2), Room("Large", 5)))
    assert inst2.domains["Big"] == (("s0", "Large"), ("s1", "Large"))


# the independent checker

def test_checker_accepts_good_and_rejects_bad():
    inst = tiny_instance()
    good = {"E1": ("s0", "R1"), "E2": ("s1", "R1"), "E3": ("s2", "R1")}
    assert timetable.check_solution(inst, good)[0]

    same_slot_clash = {"E1": ("s0", "R1"), "E2": ("s0", "R1"), "E3": ("s2", "R1")}
    assert not timetable.check_solution(inst, same_slot_clash)[0]

    student_clash = {"E1": ("s0", "R1"), "E2": ("s1", "R1"), "E3": ("s1", "R1")}
    assert not timetable.check_solution(inst, student_clash)[0]

    missing_exam = {"E1": ("s0", "R1"), "E2": ("s1", "R1")}
    assert not timetable.check_solution(inst, missing_exam)[0]

    bad_slot = {"E1": ("s9", "R1"), "E2": ("s1", "R1"), "E3": ("s2", "R1")}
    assert not timetable.check_solution(inst, bad_slot)[0]

    exams = (Exam("Big", frozenset({"a", "b", "c"})),)
    inst2 = Instance(exams, ("s0",), (Room("Small", 2),))
    too_big = {"Big": ("s0", "Small")}
    assert not timetable.check_solution(inst2, too_big)[0]


# the solvers 
def test_every_solver_solves_the_sample():
    inst = timetable.sample_instance()
    for solver in SOLVERS:
        result = timetable.solve(inst, solver)
        assert result.assignment is not None, solver
        assert timetable.check_solution(inst, result.assignment)[0], solver
        assert not result.timed_out


def test_every_solver_solves_random_instances():
    for seed in (1, 2, 3):
        inst = timetable.generate_instance(12, seed, slot_count=10)
        for solver in SOLVERS:
            result = timetable.solve(inst, solver, time_limit=20)
            assert result.assignment is not None, (solver, seed)
            assert timetable.check_solution(inst, result.assignment)[0]


def test_every_solver_agrees_an_impossible_instance_has_no_timetable():
    inst = timetable.generate_instance(6, 1, True, 3)
    for solver in SOLVERS:
        result = timetable.solve(inst, solver)
        assert result.assignment is None, solver
        assert not result.timed_out, solver


# On this instance the plain solver needs hundreds of thousands of nodes.
def test_forward_checking_and_mrv_expand_fewer_nodes():
    inst = timetable.generate_instance(18, 3, slot_count=8)
    plain = timetable.solve(inst, "backtracking")
    mrv = timetable.solve(inst, "mrv")
    forward = timetable.solve(inst, "forward")
    assert plain.assignment and mrv.assignment and forward.assignment
    assert forward.nodes < mrv.nodes < plain.nodes


def test_room_too_small_gives_a_clear_message():
    exams = (Exam("Big", frozenset({"a", "b", "c"})),)
    inst = Instance(exams, ("s0",), (Room("Small", 1),))
    result = timetable.solve(inst, "forward")
    assert result.assignment is None
    assert "no room" in result.reason


def test_time_limit_stops_the_search():
    inst = timetable.load_student_csv(DATA_FILE, 22)   # impossible -> too few big rooms
    result = timetable.solve(inst, "backtracking", time_limit=0.3)
    assert result.timed_out
    assert result.assignment is None
    assert result.elapsed < 3


def test_node_limit_stops_the_search():
    inst = timetable.load_student_csv(DATA_FILE, 22)
    result = timetable.solve(inst, "mrv", node_limit=100)
    assert result.timed_out
    assert result.nodes == 100


# data loading and generating
def test_load_the_dataset():
    inst = timetable.load_student_csv(DATA_FILE)
    assert len(inst.exams) == 48
    assert len(inst.slots) == 48
    assert len(inst.rooms) == 3

    # 200 students * 5 courses each
    assert sum(len(exam.students) for exam in inst.exams) == 1000


def test_load_with_chosen_slots_and_rooms():
    inst = timetable.load_student_csv(DATA_FILE, 12, (32, 32, 32, 32))
    assert len(inst.slots) == 12
    assert [room.capacity for room in inst.rooms] == [32, 32, 32, 32]


def test_load_rejects_bad_files():
    header = "student_id,department,course_1,course_2,course_3,course_4,course_5\n"
    bad_files = {"missing column": "student_id,department,course_1\nS1,CS,A\n",
        "duplicate student": header + "S1,CS,A,B,C,D,E\nS1,CS,A,B,C,D,E\n",
        "same course twice": header + "S1,CS,A,A,C,D,E\n",
        "empty course": header + "S1,CS,A,B,C,D,\n",
        "no students": header}
    
    for label, text in bad_files.items():
        path = write_csv(text)
        try:
            timetable.load_student_csv(path)
            assert False, "should have rejected: " + label
        except ValueError:
            pass
        finally:
            os.remove(path)


def test_generator_is_repeatable():
    a = timetable.generate_instance(10, 5)
    b = timetable.generate_instance(10, 5)
    c = timetable.generate_instance(10, 6)
    assert a == b
    assert a != c


def test_generator_options():
    inst = timetable.generate_instance(10, 1, slot_count=7, room_capacities=(10, 12))
    assert len(inst.slots) == 7
    assert [room.capacity for room in inst.rooms] == [10, 12]
    try:
        timetable.generate_instance(3, 1, True, 5)   # needs at least 6 exams
        assert False, "should have failed"
    except ValueError:
        pass


def test_command_line_output():
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        timetable.run_cli(timetable.sample_instance(), "forward", 5)
    text = buffer.getvalue()
    assert "Checker: All constraints satisfied." in text
    assert "Search nodes" in text


def run_all():
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed: " + test.__name__)
    print("All " + str(len(tests)) + " tests passed.")


if __name__ == "__main__":
    run_all()
