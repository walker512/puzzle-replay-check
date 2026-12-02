# Puzzle Replay Check

Verify an offline maze replay against the **exact maze it names**. A sequence can still reach the goal after an unrelated wall moves, but that does not make it a replay of the new puzzle.

```sh
python puzzle_replay.py verify demo.json
python -m unittest -v
```

Python 3.10+, standard library only. The included replay reaches row 2, column 3 in 5 moves on a fictional grid. There are no accounts, ads, tracking fields, external resources, or performance claims.

## Contract

A standalone puzzle has exactly `grid`, `start`, and `goal`:

- `grid` is a rectangular list of 1–256 strings of 1–256 columns, using only `.` (open) and `#` (wall).
- `start` and `goal` are zero-based `[row,column]` integer pairs on open cells. The same open cell may be both start and goal.
- `python puzzle_replay.py fingerprint puzzle.json` emits the puzzle SHA-256. This pins the declared geometry; it does not establish solvability.

A replay case contains exactly `version` (integer 1), `puzzle` (the standalone object), and `replay`. The replay has exactly `puzzle_sha256` (lowercase hex SHA-256) and `moves` (a string of 0–100,000 uppercase `U/D/L/R` with no separators). Use `verify(case)` or `fingerprint(puzzle)` from Python, or the CLI. The CLI accepts UTF-8 JSON up to 2 MB; duplicate JSON keys, unexpected fields, invalid dimensions, and wrong types are rejected.

The cross-tool digest format is SHA-256 over ASCII `puzzle-grid/v1`, one NUL byte, and compact ASCII JSON of the puzzle (sorted object keys, comma and colon separators without added spaces, `ensure_ascii=True`, original array order). Whitespace around the JSON data and object member order do not affect identity.

## Results

| Reason | Outcome |
|---|---|
| `GOAL_REACHED` | PASS. Every move legal; sequence ends when it first reaches the goal. |
| `STALE_PUZZLE` | Replay digest does not match the geometry. No moves simulated. |
| `MOVE_OUT_OF_BOUNDS`, `MOVE_INTO_WALL` | BLOCK at the first illegal move. |
| `TRAILING_MOVES` | BLOCK when an extra move appears after first reaching the goal. |
| `GOAL_NOT_REACHED` | BLOCK when all moves are legal but not sufficient. |

Output includes accepted steps, expected puzzle hash, and last legal position when evaluated. For illegal/trailing moves, `step` is the one-based first rejected move. Exit 0 = valid fingerprint or passed replay, 1 = valid replay case but blocked, 2 = malformed or unreadable input (stderr only).

## Reproduce the difference

In the sample puzzle, replace the last grid row `....` with `#...` without changing the replay. The move path still finishes, but verification returns `STALE_PUZZLE`. A path-only baseline that ignores the fingerprint misses the change. This is a synthetic regression, not a competitor comparison.

A hash is not a signature. This verifier does not establish where a replay came from, how long a player spent, whether a person actually played, fairness, shortest-route optimality, or reward entitlement. A caller must use its own trusted puzzle and retain runtime evidence separately. MIT · walker512 · independent project, not a contest entry.
