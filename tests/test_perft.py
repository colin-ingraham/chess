"""Perft: count every legal move sequence to a fixed depth and compare with published totals.

Perft ("performance test") is the standard check for a chess move generator.  A
single missing, extra or illegal move anywhere in the tree changes the total, so
matching the reference counts verifies move generation, ``apply_move`` and
``undo_move`` together across hundreds of thousands of positions.

Reference counts are from the Chess Programming Wiki "Perft Results" tables
(https://www.chessprogramming.org/Perft_Results); the promotion position is from
its promotion test set.  Each position lists more depths than are run, so deeper
checks only need a different depth setting.

Castling is not part of ``generate_legal_moves`` - it goes through
``Game.castle`` - so at every node the walk also tries ``castle("kingside")`` and
``castle("queenside")`` and takes the applied record back with ``undo_move``.

By default the fast depths run (a few seconds in total).  Set the environment
variable ``CHESS_PERFT_DEEP=1`` to also run the deep depths (about a minute):

    CHESS_PERFT_DEEP=1 python -m unittest tests.test_perft -v
"""

import os
import unittest

from tests.helpers import (
    BLACK,
    WHITE,
    board_snapshot,
    bare_game,
    mark_moved,
    place,
    set_turn,
)

RUN_DEEP = os.environ.get("CHESS_PERFT_DEEP") == "1"

# name: (FEN, published counts for depth 1, 2, 3, ..., fast depth, deep depth)
POSITIONS = {
    "start": (
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        [20, 400, 8902, 197281, 4865609],
        3, 4,
    ),
    "kiwipete": (
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        [48, 2039, 97862, 4085603],
        2, 3,
    ),
    "position 3": (
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        [14, 191, 2812, 43238, 674624],
        3, 4,
    ),
    "position 4": (
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        [6, 264, 9467, 422333],
        3, 3,
    ),
    "position 5": (
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        [44, 1486, 62379, 2103487],
        2, 3,
    ),
    "promotions": (
        "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
        [24, 496, 9483, 182838],
        3, 4,
    ),
}

CASTLING_SQUARES = {
    "K": ("e1", "h1"),
    "Q": ("e1", "a1"),
    "k": ("e8", "h8"),
    "q": ("e8", "a8"),
}


def from_fen(fen):
    """Build a game from the first three FEN fields (placement, side to move, castling).

    The game has no FEN support, so history is faked the way the rules code reads
    it: a piece "has moved" when ``len(past_tiles) > 1``.  Pawns off their home
    rank are marked moved (no double step), and so is every king and rook that
    has lost its castling right.  The en passant field must be ``-``.
    """
    placement, side, castling, en_passant = fen.split()[:4]
    if en_passant != "-":
        raise ValueError("from_fen does not support an en passant square")
    keeps_rights = {sq for flag in castling if flag in CASTLING_SQUARES for sq in CASTLING_SQUARES[flag]}

    game = bare_game()
    for row_index, row in enumerate(placement.split("/")):
        rank = 8 - row_index
        file_index = 0
        for ch in row:
            if ch.isdigit():
                file_index += int(ch)
                continue
            square = f"{'abcdefgh'[file_index]}{rank}"
            color = WHITE if ch.isupper() else BLACK
            letter = ch.upper()
            piece = place(game, color, square if letter == "P" else letter + square)
            if letter == "P":
                home_rank = 2 if color == WHITE else 7
                if rank != home_rank:
                    mark_moved(piece)
            elif not (letter in "KR" and square in keeps_rights):
                mark_moved(piece)
            file_index += 1

    set_turn(game, WHITE if side == "w" else BLACK)
    return game


def other(color):
    return BLACK if color == WHITE else WHITE


def legal_moves(game, color):
    """Every legal move for ``color``: ``generate_legal_moves`` plus any castling."""
    moves = list(game.generate_legal_moves(color))
    set_turn(game, color)  # castle() reads the side to move from current_player
    for side in ("kingside", "queenside"):
        if game.castle(side):
            record = game.moves[-1]
            game.undo_move(record)
            moves.append(record)
    return moves


def perft(game, color, depth):
    moves = legal_moves(game, color)
    if depth == 1:
        return len(moves)
    total = 0
    for move in moves:
        game.apply_move(move)
        total += perft(game, other(color), depth - 1)
        game.undo_move(move)
    return total


def divide(game, color, depth):
    """Per-root-move counts, for tracking down a mismatch."""
    result = {}
    for move in legal_moves(game, color):
        label = f"{move.origin.file}{move.origin.rank}{move.destination.file}{move.destination.rank}"
        if move.promotion_type:
            label += move.promotion_type[0] if move.promotion_type != "Knight" else "N"
        game.apply_move(move)
        result[label] = 1 if depth == 1 else perft(game, other(color), depth - 1)
        game.undo_move(move)
    return result


class PerftTest(unittest.TestCase):
    maxDiff = None

    def check(self, name, max_depth):
        fen, counts, _, _ = POSITIONS[name]
        for depth in range(1, max_depth + 1):
            with self.subTest(position=name, depth=depth):
                game = from_fen(fen)
                color = game.current_player.color
                board_before = board_snapshot(game)
                got = perft(game, color, depth)
                if got != counts[depth - 1]:
                    breakdown = divide(from_fen(fen), color, depth)
                    lines = "\n".join(f"  {k}: {v}" for k, v in sorted(breakdown.items()))
                    self.fail(
                        f"{name} depth {depth}: got {got}, published {counts[depth - 1]}\n"
                        f"Per-move breakdown (compare with a reference engine's 'divide'):\n{lines}"
                    )
                self.assertEqual(board_snapshot(game), board_before, "perft left the board changed")

    def test_fast_depths(self):
        for name, (_, _, fast, _) in POSITIONS.items():
            self.check(name, fast)

    @unittest.skipUnless(RUN_DEEP, "set CHESS_PERFT_DEEP=1 to run the deep perft depths")
    def test_deep_depths(self):
        for name, (_, _, fast, deep) in POSITIONS.items():
            if deep > fast:
                self.check(name, deep)


class FenLoaderTest(unittest.TestCase):
    """The perft numbers are only meaningful if the positions are loaded correctly."""

    def test_start_position_matches_setup_pieces(self):
        from tests.helpers import standard_game

        loaded = {sq: (p.color, p.name) if p else None for sq, p in board_snapshot(from_fen(POSITIONS["start"][0])).items()}
        real = {sq: (p.color, p.name) if p else None for sq, p in board_snapshot(standard_game()).items()}
        self.assertEqual(loaded, real)

    def test_castling_rights_follow_the_fen(self):
        self.assertEqual(from_fen(POSITIONS["kiwipete"][0]).castling_rights(), (True, True, True, True))
        self.assertEqual(from_fen(POSITIONS["position 5"][0]).castling_rights(), (True, True, False, False))
        self.assertEqual(from_fen(POSITIONS["position 4"][0]).castling_rights(), (False, False, True, True))

    def test_side_to_move_follows_the_fen(self):
        self.assertEqual(from_fen(POSITIONS["promotions"][0]).current_player.color, BLACK)
        self.assertEqual(from_fen(POSITIONS["start"][0]).current_player.color, WHITE)


if __name__ == "__main__":
    unittest.main()
