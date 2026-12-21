"""En passant: move generation, the capture itself, undo, notation and legality.

The rule: a pawn that has just made a double step from its home rank may be
captured by an enemy pawn standing beside it on the 5th rank (White) or 4th rank
(Black), as if it had moved only one square.  The capturing pawn lands on the
square that was skipped; the captured pawn is removed from the square *beside*
the capturer, not from the destination.  The right lapses if not used at once.

Tests are layered so a failure points at the right place:

* generation tests call ``possible_moves`` directly (no legality search);
* apply/undo tests call ``apply_move`` / ``undo_move`` on the en passant record;
* notation and legality tests go through ``process_move`` /
  ``generate_legal_moves``.

Double steps are made with ``move()`` (raw ``apply_move``) so the pushed pawn's
``past_tiles`` history is exactly what a real game would leave behind.
"""

import unittest

from move import EN_PASSANT, QUIET, Move
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    mark_moved,
    move,
    moves_from,
    piece_at,
    play,
    position,
    set_turn,
    square_name,
    square_tile,
    standard_game,
)


def state(game):
    """Everything an en passant capture touches, for before/after comparisons."""
    return {
        "squares": board_snapshot(game),
        "pieces": list(game.pieces),
        "graveyard": list(game.graveyard),
        "tiles": {piece: piece.tile for piece in game.pieces},
        "history": {piece: list(piece.past_tiles) for piece in game.pieces},
    }


def white_ready(capturer="e5", pusher_from="d7", pusher_to="d5", extra_white="", extra_black=""):
    """White pawn on the 5th rank (already moved), Black has just double-pushed beside it."""
    game = position(f"Ke1 {capturer} {extra_white}", f"Ke8 {pusher_from} {extra_black}")
    mark_moved(piece_at(game, capturer))
    move(game, pusher_from, pusher_to)
    set_turn(game, WHITE)
    return game


def black_ready(capturer="e4", pusher_from="d2", pusher_to="d4", extra_white="", extra_black=""):
    """Black pawn on the 4th rank (already moved), White has just double-pushed beside it."""
    game = position(f"Ke1 {pusher_from} {extra_white}", f"Ke8 {capturer} {extra_black}")
    mark_moved(piece_at(game, capturer))
    move(game, pusher_from, pusher_to)
    set_turn(game, BLACK)
    return game


def en_passant_moves(game, square):
    return [m for m in piece_at(game, square).possible_moves(game.board) if m.kind == EN_PASSANT]


# --------------------------------------------------------------------------- #
#  Generation (pseudo-legal, Pawn.possible_moves only)
# --------------------------------------------------------------------------- #

class EnPassantGenerationTest(ChessTestCase):
    def test_white_captures_to_the_left(self):
        game = white_ready(capturer="e5", pusher_from="d7", pusher_to="d5")
        self.assertIn("d6", moves_from(game, "e5"))

    def test_white_captures_to_the_right(self):
        game = white_ready(capturer="e5", pusher_from="f7", pusher_to="f5")
        self.assertIn("f6", moves_from(game, "e5"))

    def test_black_captures_to_the_left(self):
        """'Left' from White's view: Black on e4 takes a pawn that arrived on d4."""
        game = black_ready(capturer="e4", pusher_from="d2", pusher_to="d4")
        self.assertIn("d3", moves_from(game, "e4"))

    def test_black_captures_to_the_right(self):
        game = black_ready(capturer="e4", pusher_from="f2", pusher_to="f4")
        self.assertIn("f3", moves_from(game, "e4"))

    def test_the_move_record_names_the_victim_and_its_square(self):
        game = white_ready(capturer="e5", pusher_from="f7", pusher_to="f5")
        victim = piece_at(game, "f5")
        ep = en_passant_moves(game, "e5")
        self.assertEqual(len(ep), 1, f"expected exactly one en passant move, got {ep}")
        self.assertEqual(square_name(ep[0].destination), "f6")
        self.assertIs(ep[0].captured, victim)
        self.assertIs(ep[0].captured_tile, square_tile(game, "f5"))

    def test_pawn_that_arrived_in_two_single_steps_cannot_be_taken(self):
        game = position("Ke1 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d6")
        move(game, "d6", "d5")
        self.assertEqual(en_passant_moves(game, "e5"), [])

    def test_right_lapses_if_not_used_immediately(self):
        game = white_ready(capturer="e5", pusher_from="d7", pusher_to="d5",
                           extra_white="Nb1", extra_black="Nb8")
        move(game, "b1", "c3")  # White plays something else...
        move(game, "b8", "c6")  # ...Black replies...
        legal = game.generate_legal_moves(WHITE)
        self.assertFalse(any(m.kind == EN_PASSANT for m in legal), "en passant still legal a move later")

    def test_double_push_must_be_the_last_move_played(self):
        """Black double-pushes, then makes a different move: the d5 pawn is no longer fresh."""
        game = position("Ke1 e5 Nb1", "Ke8 d7 Nb8")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        move(game, "b1", "c3")
        move(game, "b8", "c6")
        legal = game.generate_legal_moves(WHITE)
        self.assertFalse(any(m.kind == EN_PASSANT for m in legal))

    def test_cannot_capture_own_pawn(self):
        game = position("Ke1 e5 d5", "Ke8")
        mark_moved(piece_at(game, "e5"))
        self.assertEqual(en_passant_moves(game, "e5"), [], "offered en passant against own pawn")

    def test_never_moved_pawn_beside_is_not_capturable(self):
        """A pawn that never moved has not double-pushed (artificial position)."""
        game = position("Ke1 e5", "Ke8 d5")
        mark_moved(piece_at(game, "e5"))
        self.assertEqual(en_passant_moves(game, "e5"), [])

    def test_non_pawn_beside_is_not_capturable(self):
        game = position("Ke1 e5", "Ke8 Nd5")
        mark_moved(piece_at(game, "e5"))
        self.assertEqual(en_passant_moves(game, "e5"), [])

    def test_wrong_rank_offers_nothing(self):
        game = position("Ke1 e4", "Ke8 d6")
        mark_moved(piece_at(game, "e4"))
        move(game, "d6", "d4")  # fake arrival beside it
        self.assertEqual(en_passant_moves(game, "e4"), [])

    def test_edge_file_pawns_do_not_crash(self):
        for color, square in ((WHITE, "a5"), (WHITE, "h5"), (BLACK, "a4"), (BLACK, "h4")):
            with self.subTest(color=color, square=square):
                if color == WHITE:
                    game = position(f"Ke1 {square}", "Ke8")
                else:
                    game = position("Ke1", f"Ke8 {square}")
                mark_moved(piece_at(game, square))
                piece_at(game, square).possible_moves(game.board)  # must not raise

    def test_edge_file_pawn_can_still_capture_inwards(self):
        game = white_ready(capturer="a5", pusher_from="b7", pusher_to="b5")
        self.assertIn("b6", moves_from(game, "a5"))


# --------------------------------------------------------------------------- #
#  Applying and undoing the capture
# --------------------------------------------------------------------------- #

class EnPassantApplyTest(ChessTestCase):
    def ep(self, game, capturer, destination):
        for m in en_passant_moves(game, capturer):
            if square_name(m.destination) == destination:
                return m
        self.fail(f"no en passant move from {capturer} to {destination}")

    def test_capture_moves_pawn_and_removes_victim(self):
        game = white_ready(capturer="e5", pusher_from="d7", pusher_to="d5")
        victim = piece_at(game, "d5")
        game.apply_move(self.ep(game, "e5", "d6"))
        self.assertOccupied(game, "d6", "Pawn", WHITE)
        self.assertEmpty(game, "e5")
        self.assertEmpty(game, "d5")
        self.assertIn(victim, game.graveyard)
        self.assertNotIn(victim, game.pieces)
        self.assertIsNone(victim.tile)

    def test_black_capture_moves_pawn_and_removes_victim(self):
        game = black_ready(capturer="e4", pusher_from="d2", pusher_to="d4")
        victim = piece_at(game, "d4")
        game.apply_move(self.ep(game, "e4", "d3"))
        self.assertOccupied(game, "d3", "Pawn", BLACK)
        self.assertEmpty(game, "e4")
        self.assertEmpty(game, "d4")
        self.assertEqual(game.graveyard, [victim])

    def test_move_kind_stays_en_passant(self):
        game = white_ready()
        record = game.apply_move(self.ep(game, "e5", "d6"))
        self.assertEqual(record.kind, EN_PASSANT)

    def test_undo_restores_everything(self):
        game = white_ready(capturer="e5", pusher_from="d7", pusher_to="d5", extra_white="a2")
        before = state(game)
        m = self.ep(game, "e5", "d6")
        game.undo_move(game.apply_move(m))
        self.assertEqual(state(game), before)

    def test_undo_clears_the_destination_square(self):
        game = white_ready()
        m = self.ep(game, "e5", "d6")
        game.undo_move(game.apply_move(m))
        self.assertEmpty(game, "d6")

    def test_apply_undo_repeatedly(self):
        game = white_ready()
        before = state(game)
        m = self.ep(game, "e5", "d6")
        for _ in range(3):
            game.undo_move(game.apply_move(m))
        self.assertEqual(state(game), before)


class UndoRegressionTest(ChessTestCase):
    """``undo_move`` now restores ``move.captured`` onto ``move.captured_tile``."""

    def test_undo_of_a_quiet_move_restores_the_board(self):
        game = position("Ke1 Nb1", "Ke8")
        before = state(game)
        origin = square_tile(game, "b1")
        m = Move(origin.piece, origin, square_tile(game, "c3"), QUIET)
        game.undo_move(game.apply_move(m))
        self.assertEqual(state(game), before)

    def test_undo_of_an_ordinary_capture_restores_the_victim(self):
        game = position("Ke1 Nb1", "Ke8 c3")
        before = state(game)
        origin = square_tile(game, "b1")
        m = Move(origin.piece, origin, square_tile(game, "c3"), QUIET)
        game.undo_move(game.apply_move(m))
        self.assertEqual(state(game), before)


# --------------------------------------------------------------------------- #
#  Notation, legality and full games
# --------------------------------------------------------------------------- #

class EnPassantThroughNotationTest(ChessTestCase):
    def test_white_en_passant_in_a_real_game(self):
        game = standard_game()
        play(game, "e4", "a6", "e5", "d5")
        victim = piece_at(game, "d5")
        self.assertTrue(game.process_move("exd6"))
        self.assertOccupied(game, "d6", "Pawn", WHITE)
        self.assertEmpty(game, "d5")
        self.assertIn(victim, game.graveyard)

    def test_black_en_passant_in_a_real_game(self):
        game = standard_game()
        play(game, "a3", "e5", "a4", "e4", "d4")
        self.assertTrue(game.process_move("exd3"))
        self.assertOccupied(game, "d3", "Pawn", BLACK)
        self.assertEmpty(game, "d4")

    def test_en_passant_to_the_right_through_notation(self):
        game = white_ready(capturer="e5", pusher_from="f7", pusher_to="f5")
        self.assertTrue(game.process_move("exf6"))
        self.assertOccupied(game, "f6", "Pawn", WHITE)
        self.assertEmpty(game, "f5")

    def test_en_passant_is_not_available_a_move_late(self):
        game = standard_game()
        play(game, "e4", "a6", "e5", "d5", "Nf3", "a5")
        self.assertFalse(game.process_move("exd6"))

    def test_a_double_push_by_a_different_pawn_does_not_revive_the_right(self):
        """...d7-d5, Ke2, ...b7-b5: the last move was a double push, but not by the d5 pawn."""
        game = white_ready(capturer="e5", pusher_from="d7", pusher_to="d5", extra_black="b7")
        move(game, "e1", "e2")
        move(game, "b7", "b5")
        set_turn(game, WHITE)
        self.assertFalse(game.process_move("exd6"))
        self.assertOccupied(game, "d5", "Pawn", BLACK)

    def test_legal_move_search_leaves_the_position_untouched(self):
        game = white_ready()
        before = state(game)
        game.generate_legal_moves(WHITE)
        self.assertEqual(state(game), before)

    def test_en_passant_is_among_the_legal_moves(self):
        game = white_ready()
        legal = game.generate_legal_moves(WHITE)
        self.assertTrue(any(m.kind == EN_PASSANT for m in legal))

    def test_en_passant_that_exposes_the_king_is_illegal(self):
        """Ka5 b5 vs ...c7-c5 with a rook on h5: bxc6 empties the rank and exposes the king."""
        game = position("Ka5 b5", "Ke8 c7 Rh5")
        mark_moved(piece_at(game, "b5"))
        move(game, "c7", "c5")
        set_turn(game, WHITE)
        legal = game.generate_legal_moves(WHITE)
        self.assertFalse(any(m.kind == EN_PASSANT for m in legal))

    def test_en_passant_can_capture_a_checking_pawn(self):
        """...d7-d5+ checks the king on e4; exd6 removes the checker."""
        game = position("Ke4 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        set_turn(game, WHITE)
        self.assertTrue(game.is_in_check(WHITE))
        self.assertTrue(game.process_move("exd6"))
        self.assertFalse(game.is_in_check(WHITE))


if __name__ == "__main__":
    unittest.main()
