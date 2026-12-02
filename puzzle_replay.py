"""Verify a submitted move sequence against the exact puzzle it names."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

DIGEST = re.compile(r"[a-f0-9]{64}")
MOVES = {"U":(-1,0),"D":(1,0),"L":(0,-1),"R":(0,1)}
MAX_SIDE = 256
MAX_STEPS = 100_000
MAX_BYTES = 2_000_000


def _shape(value, fields, at):
    if type(value) is not dict or set(value) != set(fields.split()):
        raise ValueError(f"{at}: missing or unexpected fields")


def validate_puzzle(puzzle):
    """Check version-independent v1 puzzle geometry without testing solvability."""
    _shape(puzzle,"grid start goal","puzzle")
    grid = puzzle["grid"]
    if type(grid) is not list or not 1 <= len(grid) <= MAX_SIDE:
        raise ValueError("grid: expected 1–256 rows")
    if type(grid[0]) is not str or not 1 <= len(grid[0]) <= MAX_SIDE:
        raise ValueError("grid: expected row width 1–256")
    width = len(grid[0])
    for index,row in enumerate(grid):
        if type(row) is not str or len(row) != width or any(cell not in "#." for cell in row):
            raise ValueError(f"grid[{index}]: expected equal-width strings of # and .")
    for name in ("start","goal"):
        point = puzzle[name]
        if type(point) is not list or len(point) != 2 or any(type(n) is not int for n in point):
            raise ValueError(f"{name}: expected zero-based [row,column] integers")
        r,c = point
        if not (0 <= r < len(grid) and 0 <= c < width) or grid[r][c] != ".":
            raise ValueError(f"{name}: expected an open cell inside grid")


def fingerprint(puzzle):
    """Return SHA-256 of the domain-tagged canonical v1 puzzle."""
    validate_puzzle(puzzle)
    body = json.dumps(puzzle,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")
    return sha256(b"puzzle-grid/v1\0"+body).hexdigest()


def verify(case):
    _shape(case,"version puzzle replay","case")
    if type(case["version"]) is not int or case["version"] != 1:
        raise ValueError("case: expected integer version 1")
    puzzle, replay = case["puzzle"], case["replay"]
    expected = fingerprint(puzzle)
    _shape(replay,"puzzle_sha256 moves","replay")
    declared, moves = replay["puzzle_sha256"], replay["moves"]
    if type(declared) is not str or not DIGEST.fullmatch(declared):
        raise ValueError("replay.puzzle_sha256: expected lowercase hex SHA-256")
    if type(moves) is not str or len(moves) > MAX_STEPS or any(step not in MOVES for step in moves):
        raise ValueError("replay.moves: expected up to 100,000 uppercase U/D/L/R tokens")
    result = {"version":1,"puzzle_sha256":expected,"accepted_steps":0}
    if expected != declared:
        return dict(result,status="BLOCK",reason="STALE_PUZZLE")
    grid = puzzle["grid"]
    row,col = puzzle["start"]
    goal = tuple(puzzle["goal"])
    for step,token in enumerate(moves,1):
        result["position"] = [row,col]
        if (row,col) == goal:
            return dict(result,status="BLOCK",reason="TRAILING_MOVES",step=step)
        dr,dc = MOVES[token]
        dest = row+dr,col+dc
        if not (0 <= dest[0] < len(grid) and 0 <= dest[1] < len(grid[0])):
            return dict(result,status="BLOCK",reason="MOVE_OUT_OF_BOUNDS",step=step)
        if grid[dest[0]][dest[1]] == "#":
            return dict(result,status="BLOCK",reason="MOVE_INTO_WALL",step=step)
        row,col = dest
        result["accepted_steps"] = step
    result["position"] = [row,col]
    if (row,col) != goal:
        return dict(result,status="BLOCK",reason="GOAL_NOT_REACHED")
    return dict(result,status="PASS",reason="GOAL_REACHED")


def _pairs(rows):
    out = {}
    for key,value in rows:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def _constant(value):
    raise ValueError("non-JSON numeric constant")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command",required=True)
    subs.add_parser("fingerprint").add_argument("input")
    subs.add_parser("verify").add_argument("input")
    args = parser.parse_args(argv)
    try:
        with Path(args.input).open("rb") as source:
            raw = source.read(MAX_BYTES+1)
        if len(raw) > MAX_BYTES:
            raise ValueError("input exceeds 2,000,000 bytes")
        data = json.loads(raw.decode("utf-8"),object_pairs_hook=_pairs,parse_constant=_constant)
        result = {"version":1,"puzzle_sha256":fingerprint(data)} if args.command == "fingerprint" else verify(data)
    except (OSError,ValueError,RecursionError) as error:
        print(f"puzzle-replay-check: {error}",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1 if result.get("status") == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())
