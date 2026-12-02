from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import tempfile
import unittest

from puzzle_replay import fingerprint, validate_puzzle, verify

HERE = Path(__file__).resolve().parent
DEMO = json.loads((HERE/"demo.json").read_text(encoding="utf-8"))
HASH = "b9ceb2b408fd15b2ca71f7681092bdd438367939093281858b279b48e666de0c"


class ReplayTests(unittest.TestCase):
    def step(self, moves):
        return verify(dict(DEMO,replay=dict(DEMO["replay"],moves=moves)))

    def test_known_digest_and_canonical_encoding(self):
        p = DEMO["puzzle"]
        self.assertEqual(fingerprint(p), HASH)
        self.assertEqual(sha256(b'puzzle-grid/v1\x00{"goal":[2,3],"grid":["...#","##..","...."],"start":[0,0]}').hexdigest(),HASH)
        self.assertEqual(fingerprint(dict(reversed(list(p.items())))),HASH)

    def test_example(self):
        r = self.step("RRDRD")
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["position"],[2,3])
        self.assertEqual(r["accepted_steps"],5)

    def test_out_of_bounds_and_wall(self):
        for moves, reason, step, previous in [
            ("U","MOVE_OUT_OF_BOUNDS",1,[0,0]),
            ("D","MOVE_INTO_WALL",1,[0,0]),
            ("RRR","MOVE_INTO_WALL",3,[0,2]),
        ]:
            with self.subTest(moves=moves):
                r = self.step(moves)
                self.assertEqual((r["reason"],r["step"],r["position"],r["accepted_steps"]),
                                 (reason,step,previous,step-1))

    def test_incomplete_and_trailing(self):
        self.assertEqual(self.step("")["reason"],"GOAL_NOT_REACHED")
        self.assertEqual(self.step("RRDR")["reason"],"GOAL_NOT_REACHED")
        r = self.step("RRDRDL")
        self.assertEqual((r["reason"],r["step"]),( "TRAILING_MOVES",6))

    def test_same_start_goal_and_no_movement(self):
        p = {"grid":["."],"start":[0,0],"goal":[0,0]}
        d = {"version":1,"puzzle":p,"replay":{"puzzle_sha256":fingerprint(p),"moves":""}}
        self.assertEqual(verify(d)["status"],"PASS")
        d["replay"]["moves"] = "L"
        self.assertEqual(verify(d)["reason"],"TRAILING_MOVES")

    def test_stale_even_with_same_legal_route(self):
        d = deepcopy(DEMO)
        d["puzzle"]["grid"][-1] = "#..."
        r = verify(d)
        self.assertEqual((r["reason"],r["accepted_steps"]),("STALE_PUZZLE",0))
        self.assertNotIn("position",r)
        # A route-only baseline skips comparison and accepts these same moves.
        d["replay"]["puzzle_sha256"] = fingerprint(d["puzzle"])
        self.assertEqual(verify(d)["status"],"PASS")

    def test_non_shortest_legal_route(self):
        self.assertEqual(self.step("RLRRDRD")["status"],"PASS")

    def test_malformed_puzzle(self):
        for change in [dict(grid=[]),dict(grid=[".",".."]),dict(grid=["x"]),dict(grid=["."*257]),
                       dict(start=[0,False]),dict(start=[1,1]),dict(goal=[-1,2]),dict(goal=[1,99]),
                       dict(extra=1)]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate_puzzle(dict(DEMO["puzzle"],**change))

    def test_malformed_replay(self):
        for value in ["rrdrd","RR DRD","Ｒ","R"*100001,["R"]]:
            with self.subTest(type=type(value)),self.assertRaises(ValueError):
                self.step(value)
        for change in [dict(puzzle_sha256=HASH.upper()),dict(puzzle_sha256=None),dict(extra=0)]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                verify(dict(DEMO,replay=dict(DEMO["replay"],**change)))

    def test_seeded_single_row_oracle(self):
        rng = Random(987)
        for _ in range(120):
            width = rng.randint(2,30)
            start,goal = sorted(rng.sample(range(width),2))
            wall = rng.randrange(width)
            grid = "".join("#" if i==wall and i not in (start,goal) else "." for i in range(width))
            p = {"grid":[grid],"start":[0,start],"goal":[0,goal]}
            case = {"version":1,"puzzle":p,"replay":{"puzzle_sha256":fingerprint(p),"moves":"R"*(goal-start)}}
            self.assertEqual(verify(case)["reason"],
                             "MOVE_INTO_WALL" if start < wall < goal else "GOAL_REACHED")

    def test_cli_fingerprint_pass_block_and_malformed(self):
        cmd = [sys.executable,str(HERE/"puzzle_replay.py")]
        passed = subprocess.run(cmd+["verify",str(HERE/"demo.json")],capture_output=True,check=True)
        self.assertEqual(json.loads(passed.stdout),verify(DEMO))
        with tempfile.TemporaryDirectory() as temp:
            f = Path(temp)/"case.json"
            f.write_text(json.dumps(DEMO["puzzle"]),encoding="utf-8")
            pinned = subprocess.run(cmd+["fingerprint",str(f)],capture_output=True,check=True)
            self.assertEqual(json.loads(pinned.stdout)["puzzle_sha256"],HASH)
            f.write_text(json.dumps(dict(DEMO,replay=dict(DEMO["replay"],moves="D"))),encoding="utf-8")
            block = subprocess.run(cmd+["verify",str(f)],capture_output=True)
            self.assertEqual(block.returncode,1)
            self.assertEqual(json.loads(block.stdout)["reason"],"MOVE_INTO_WALL")
            f.write_text('{"version":1,"version":1}',encoding="utf-8")
            malformed = subprocess.run(cmd+["verify",str(f)],capture_output=True)
            self.assertEqual(malformed.returncode,2)
            self.assertEqual(malformed.stdout,b"")


if __name__=="__main__":
    unittest.main()
