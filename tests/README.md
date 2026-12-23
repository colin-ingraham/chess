# Test suite

Plain `unittest` — no dependencies to install. Run everything from the repo root:

```
python -m unittest discover          # or: venv/Scripts/python.exe -m unittest discover
python -m unittest discover -v       # per-test names
python -m unittest tests.test_checkmate               # one module
python -m unittest tests.test_checkmate.StalemateTest # one class
CHESS_PERFT_DEEP=1 python -m unittest tests.test_perft  # deeper perft, about a minute
```

`test_perft` runs shallow depths by default (a few seconds). The deep run goes one
or two plies further. If a count is wrong, the failure prints a per-move breakdown
(a "divide") that you can compare against a reference engine to find the bad move.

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
| `test_parse_move.py` | `parse_move` resolution and disambiguation; `submit` end to end |
| `test_castling.py` | `O-O` / `O-O-O` for both colours: every legality rule and `Castle` undo |
| `test_promotion.py` | Promotion: move generation, `e8=Q` notation, the piece swap and undo |
| `test_en_passant.py` | En passant: generation, the capture and undo, `exd6` notation, the one-move time limit, pins |
| `test_draws.py` | Draws: `make_state` keys, the half-move clock, insufficient material, 50-move rule, threefold repetition through `game_loop` |
| `test_bot.py` | `RandomMoveBot`: legal, random, non-mutating choices; checks, pins, promotion, castling; bots in `game_loop`, bot-vs-bot games to completion |
| `test_game_over.py` | `is_game_over`: checkmate (and its winner), stalemate, each draw reason, priority of mate over draws; `game_loop` end messages; `Maximus` seeing mate in its search |
| `test_perft.py` | Perft: total legal move sequences from six reference positions, compared with published counts |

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
`submit` (tokenize, `parse_move`, `apply_move`) and switches sides like the game
loop does. `submit(game, "O-O")` enters a single move and returns True/False. `move(game, "a1", "a5")`
skips notation and legality and calls `apply_move` directly. It labels a pawn's
two-square step as `DOUBLE_PAWN_PUSH` (like `Pawn.possible_moves` does), and each
call is recorded in `game.moves`, so it can set up an en passant position:

```python
game = position("Ke1 e5", "Ke8 d7")
mark_moved(piece_at(game, "e5"))   # a pawn placed off its home rank must look moved
move(game, "d7", "d5")             # Black's double step is now the last move
set_turn(game, WHITE)
self.assertTrue(submit(game, "exd6"))
```

`ChessTestCase` adds `assertCheckmate`, `assertStalemate`, `assertPlayable`,
`assertMovesEqual`, `assertOccupied` and `assertEmpty`. They all report
square names rather than object reprs.

`game_loop` blocks on `input()`. `test_draws.run_game(game, "e4", "e5", ...)` runs
`start_game` with those moves typed in, silences the board printout, and returns
`(game_over, printed_text)` once the game ends or the moves run out.

## Deliberately not covered

These features aren't implemented yet, so they are out of scope: FEN and clocks.

## Known bugs

There are no `@unittest.expectedFailure` tests at the moment. When you find a bug
that won't be fixed straight away, write the test for the correct behaviour and
mark it `@unittest.expectedFailure` with a docstring that starts "KNOWN BUG:". A
green run reports these as "expected failures". Once the bug is fixed, the run
reports an "unexpected success"; remove the decorator then.
