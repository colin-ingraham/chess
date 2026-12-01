# Test suite

Plain `unittest` — no dependencies to install. Run everything from the repo root:

```
python -m unittest discover          # or: venv/Scripts/python.exe -m unittest discover
python -m unittest discover -v       # per-test names
python -m unittest tests.test_checkmate               # one module
python -m unittest tests.test_checkmate.StalemateTest # one class
```

## Layout

| File | Covers |
| --- | --- |
| `helpers.py` | Headless `Game` construction, position building, custom assertions |
| `test_setup.py` | The starting position: placement, counts, board/piece consistency |
| `test_board.py` | Board geometry, tiles, graveyard scoring, printing |
| `test_pieces.py` | `possible_moves` for each piece, and the `Move` records they return |
| `test_check.py` | `is_attacked` / `is_in_check` per piece type |
| `test_checkmate.py` | Checkmate, stalemate, escapes from check, `generate_legal_moves` |
| `test_moves.py` | `apply_move` / `undo_move` / `destroy_piece` state handling |
| `test_tokenize.py` | `tokenize`: SAN text to `TokenMove`, accepted and rejected forms |
| `test_parse_move.py` | `parse_move` resolution and disambiguation; `process_move` end to end |
| `test_castling.py` | `O-O` / `O-O-O` for both colours: every legality rule and `Castle` undo |

## Writing a new test

`Game.__init__` sets up a board and is followed by an interactive loop, so tests
never call it. `helpers.position()` builds a game directly from placement strings:

```python
game = position("Kg1 Ra8 f2 g2 h2", "Kg8 f7 g7 h7", turn=BLACK)
self.assertCheckmate(game, BLACK)
```

White pieces first, then Black. A token is a piece letter plus a square
(`Qd1`, `Nf3`); a bare square is a pawn (`e2`). Include both kings whenever the
test touches check detection, because `is_in_check` looks the king up unconditionally.

To make moves, use `play(game, "e4", "e5", ...)`. It sends each move through
`process_move` and switches sides like the game loop does. `move(game, "a1", "a5")`
skips notation and legality and calls `apply_move` directly.

`ChessTestCase` adds `assertCheckmate`, `assertStalemate`, `assertPlayable`,
`assertMovesEqual`, `assertOccupied` and `assertEmpty`. They all report
square names rather than object reprs.

## Deliberately not covered

These features aren't implemented yet, so they are out of scope: en passant,
promotion (only the tokenizing of `=Q` is tested), draw conditions, FEN and clocks.

## Known bugs

There are no `@unittest.expectedFailure` tests at the moment. When you find a bug
that won't be fixed straight away, write the test for the correct behaviour and
mark it `@unittest.expectedFailure` with a docstring that starts "KNOWN BUG:". A
green run reports these as "expected failures". Once the bug is fixed, the run
reports an "unexpected success"; remove the decorator then.
