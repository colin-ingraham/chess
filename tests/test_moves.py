"""Applying and reverting moves: ``apply_move``, ``undo_move``, ``destroy_piece``.

``generate_legal_moves`` tries every candidate by making and unmaking it, so
undo has to restore the board *exactly* - including the order of
``Game.pieces``, which is what ``Move.captured_index`` is for.
"""

import unittest

from move import CAPTURE, QUIET
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    move,
    piece_at,
    position,
    square_tile,
    standard_game,
)


class ApplyMoveTest(ChessTestCase):
    def test_quiet_move_updates_both_tiles_and_the_piece(self):
        game = position("Ke1 Ra1", "Ke8")
        rook = piece_at(game, "a1")
        move(game, "a1", "a5")

        self.assertEmpty(game, "a1")
        self.assertIs(piece_at(game, "a5"), rook)
        self.assertIs(rook.tile, square_tile(game, "a5"))

    def test_quiet_move_records_the_previous_square(self):
        game = position("Ke1 Ra1", "Ke8")
        rook = piece_at(game, "a1")
        move(game, "a1", "a5")

        self.assertEqual(len(rook.past_tiles), 2)
        self.assertIs(rook.past_tiles[-1], square_tile(game, "a1"))

    def test_quiet_move_leaves_the_piece_list_untouched(self):
        game = position("Ke1 Ra1", "Ke8")
        before = list(game.pieces)
        move(game, "a1", "a5")

        self.assertEqual(game.pieces, before)
        self.assertEqual(game.graveyard, [])

    def test_capture_sends_the_victim_to_the_graveyard(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        victim = piece_at(game, "a8")
        capturer = piece_at(game, "a1")
        move(game, "a1", "a8")

        self.assertIs(piece_at(game, "a8"), capturer)
        self.assertNotIn(victim, game.pieces)
        self.assertEqual(game.graveyard, [victim])
        self.assertIsNone(victim.tile)
        self.assertEqual(len(game.pieces), 3)

    def test_move_record_describes_the_move(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        victim = piece_at(game, "a8")
        capturer = piece_at(game, "a1")
        victim_index = game.pieces.index(victim)
        record = move(game, "a1", "a8")

        self.assertIs(record.piece, capturer)
        self.assertIs(record.captured, victim)
        self.assertIs(record.origin, square_tile(game, "a1"))
        self.assertIs(record.destination, square_tile(game, "a8"))
        self.assertIs(record.captured_tile, square_tile(game, "a8"))
        self.assertEqual(record.captured_index, victim_index)

    def test_apply_move_upgrades_a_move_onto_an_enemy_to_a_capture(self):
        """``move()`` builds the record as QUIET; ``apply_move`` notices the victim."""
        game = position("Ke1 Ra1", "Ke8 Ra8")
        record = move(game, "a1", "a8")
        self.assertEqual(record.kind, CAPTURE)

    def test_quiet_move_record_has_no_victim(self):
        game = position("Ke1 Ra1", "Ke8")
        record = move(game, "a1", "a5")

        self.assertEqual(record.kind, QUIET)
        self.assertIsNone(record.captured)
        self.assertIsNone(record.captured_index)


class UndoMoveTest(ChessTestCase):
    def snapshot(self, game):
        return {
            "squares": board_snapshot(game),
            "pieces": list(game.pieces),
            "graveyard": list(game.graveyard),
            "tiles": {piece: piece.tile for piece in game.pieces},
            "history": {piece: list(piece.past_tiles) for piece in game.pieces},
        }

    def assertRestored(self, game, before):
        self.assertEqual(self.snapshot(game), before)

    def test_undoing_a_quiet_move_restores_everything(self):
        game = position("Ke1 Ra1 Nb1", "Ke8 Ra8")
        before = self.snapshot(game)
        game.undo_move(move(game, "a1", "a5"))
        self.assertRestored(game, before)

    def test_undoing_a_capture_restores_everything(self):
        game = position("Ke1 Ra1 Nb1", "Ke8 Ra8")
        before = self.snapshot(game)
        game.undo_move(move(game, "a1", "a8"))
        self.assertRestored(game, before)

    def test_undo_puts_the_captured_piece_back_at_its_old_index(self):
        """``captured_index`` exists so the piece list keeps a stable order."""
        game = position("Ke1 Ra1", "Ke8 Ra8 Nb8 Bc8")
        victim = piece_at(game, "b8")
        index_before = game.pieces.index(victim)

        game.undo_move(move(game, "a1", "b8"))

        self.assertEqual(game.pieces.index(victim), index_before)

    def test_undo_revives_the_captured_piece(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        victim = piece_at(game, "a8")
        game.undo_move(move(game, "a1", "a8"))

        self.assertIn(victim, game.pieces)
        self.assertNotIn(victim, game.graveyard)
        self.assertIs(victim.tile, square_tile(game, "a8"))
        self.assertIs(piece_at(game, "a8"), victim)

    def test_repeated_make_and_unmake_does_not_drift(self):
        game = standard_game()
        before = self.snapshot(game)
        for _ in range(5):
            game.undo_move(move(game, "g1", "f3"))
        self.assertRestored(game, before)

    def test_undo_restores_a_full_capture_sequence_in_reverse(self):
        game = position("Ke1 Ra1 Rh1", "Ke8 Ra8 Rh8")
        before = self.snapshot(game)
        first = move(game, "a1", "a8")
        second = move(game, "h1", "h8")

        game.undo_move(second)
        game.undo_move(first)

        self.assertRestored(game, before)


class MovePieceTest(ChessTestCase):
    """``move_piece`` is deprecated in favour of ``apply_move`` but still used by
    callers that move by tile, so it must keep producing an undoable record."""

    def test_move_piece_moves_and_captures(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        victim = piece_at(game, "a8")
        record = game.move_piece(square_tile(game, "a1"), square_tile(game, "a8"))

        self.assertEqual(record.kind, CAPTURE)
        self.assertIs(record.captured, victim)
        self.assertOccupied(game, "a8", "Rook", WHITE)
        self.assertEqual(game.graveyard, [victim])

    def test_move_piece_record_can_be_undone(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        before = board_snapshot(game)
        pieces_before = list(game.pieces)

        game.undo_move(game.move_piece(square_tile(game, "a1"), square_tile(game, "a8")))

        self.assertEqual(board_snapshot(game), before)
        self.assertEqual(game.pieces, pieces_before)
        self.assertEqual(game.graveyard, [])


class DestroyPieceTest(ChessTestCase):
    def test_destroyed_pieces_leave_the_roster_for_the_graveyard(self):
        game = position("Ke1 Ra1", "Ke8")
        rook = piece_at(game, "a1")
        game.destroy_piece(rook)

        self.assertNotIn(rook, game.pieces)
        self.assertIn(rook, game.graveyard)
        self.assertIsNone(rook.tile)

    def test_a_destroyed_piece_no_longer_attacks(self):
        game = position("Ke1 Ra1", "Ke8")
        game.destroy_piece(piece_at(game, "a1"))
        self.assertFalse(game.is_attacked(square_tile(game, "a5"), WHITE))


class EnemyColorTest(ChessTestCase):
    def test_colours_are_opposites(self):
        game = position("Ke1", "Ke8")
        self.assertEqual(game.enemy_color(WHITE), BLACK)
        self.assertEqual(game.enemy_color(BLACK), WHITE)


if __name__ == "__main__":
    unittest.main()
