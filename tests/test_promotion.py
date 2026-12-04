"""Pawn promotion: move generation, ``e8=Q`` notation, the piece swap and undo.

A pawn reaching the last rank is replaced by a new Queen, Rook, Bishop or
Knight of the same colour.  The swap keeps the pawn's slot in ``Game.pieces``
(so ``captured_index`` values stay valid) and never sends the pawn to the
graveyard - it was not captured.
"""

import unittest

from move import Move
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    mark_moved,
    piece_at,
    play,
    position,
    set_turn,
    square_name,
    square_tile,
)

PROMOTIONS = (("Q", "Queen"), ("R", "Rook"), ("B", "Bishop"), ("N", "Knight"))


def ready(white, black, turn=WHITE, pawn="e7"):
    """A position with a pawn one step from promotion (already off its home rank)."""
    game = position(white, black, turn=turn)
    mark_moved(piece_at(game, pawn))
    return game


def state(game):
    """Everything a promotion touches, for before/after comparisons."""
    return {
        "squares": board_snapshot(game),
        "pieces": list(game.pieces),
        "graveyard": list(game.graveyard),
        "tiles": {piece: piece.tile for piece in game.pieces},
        "history": {piece: list(piece.past_tiles) for piece in game.pieces},
    }


class PromotionMoveGenerationTest(ChessTestCase):
    def promotions(self, game, square):
        return {
            (square_name(m.destination), m.promotion_type)
            for m in piece_at(game, square).possible_moves(game.board)
        }

    def test_a_push_to_the_last_rank_offers_all_four_pieces(self):
        game = ready("Ke1 e7", "Ka8")
        self.assertEqual(
            self.promotions(game, "e7"),
            {("e8", "Queen"), ("e8", "Rook"), ("e8", "Bishop"), ("e8", "Knight")},
        )

    def test_there_is_no_plain_move_to_the_last_rank(self):
        game = ready("Ke1 e7", "Ka8")
        for m in piece_at(game, "e7").possible_moves(game.board):
            self.assertIsNotNone(m.promotion_type, f"{m!r} reaches e8 without promoting")

    def test_each_capture_onto_the_last_rank_offers_all_four_pieces(self):
        game = ready("Ke1 e7", "Ka8 Rd8 Nf8 Be8")  # push blocked; both diagonals hold victims
        self.assertEqual(
            self.promotions(game, "e7"),
            {(sq, name) for sq in ("d8", "f8") for _, name in PROMOTIONS},
        )

    def test_a_blocked_pawn_cannot_promote(self):
        game = ready("Ke1 e7", "Ka8 Ne8")
        self.assertEqual(piece_at(game, "e7").possible_moves(game.board), [])

    def test_black_promotes_on_the_first_rank(self):
        game = ready("Kh8", "Ka8 d2", turn=BLACK, pawn="d2")
        self.assertEqual(
            self.promotions(game, "d2"),
            {("d1", name) for _, name in PROMOTIONS},
        )

    def test_promotion_moves_are_distinct(self):
        """``Move.key`` includes the promotion type, so the four moves never collapse."""
        game = ready("Ke1 e7", "Ka8")
        self.assertEqual(len(set(piece_at(game, "e7").possible_moves(game.board))), 4)

    def test_pawns_further_back_do_not_promote(self):
        game = ready("Ke1 e6", "Ka8", pawn="e6")
        for m in piece_at(game, "e6").possible_moves(game.board):
            self.assertIsNone(m.promotion_type)


class PromotionThroughNotationTest(ChessTestCase):
    def test_each_piece_can_be_chosen(self):
        for letter, name in PROMOTIONS:
            with self.subTest(piece=name):
                game = ready("Ke1 e7", "Ka8")
                self.assertTrue(game.process_move(f"e8={letter}"))
                self.assertOccupied(game, "e8", name, WHITE)
                self.assertEmpty(game, "e7")

    def test_black_promotes_too(self):
        game = ready("Kh8", "Ka8 d2", turn=BLACK, pawn="d2")
        self.assertTrue(game.process_move("d1=Q"))
        self.assertOccupied(game, "d1", "Queen", BLACK)

    def test_capture_and_promote(self):
        game = ready("Ke1 e7", "Kh8 Rd8 Ne8")
        rook = piece_at(game, "d8")
        self.assertTrue(game.process_move("exd8=N"))
        self.assertOccupied(game, "d8", "Knight", WHITE)
        self.assertEqual(game.graveyard, [rook])
        self.assertNotIn(rook, game.pieces)

    def test_a_push_without_a_piece_letter_is_rejected(self):
        game = ready("Ke1 e7", "Ka8")
        before = state(game)
        self.assertFalse(game.process_move("e8"))
        self.assertEqual(state(game), before)

    def test_a_capture_without_a_piece_letter_is_rejected(self):
        game = ready("Ke1 e7", "Kh8 Rd8 Ne8")
        self.assertFalse(game.process_move("exd8"))
        self.assertOccupied(game, "d8", "Rook", BLACK)

    def test_a_promotion_letter_on_an_ordinary_move_is_rejected(self):
        game = ready("Ke1 e6", "Ka8", pawn="e6")
        self.assertFalse(game.process_move("e7=Q"))
        self.assertOccupied(game, "e6", "Pawn", WHITE)

    def test_promotion_with_a_check_mark(self):
        game = ready("Ke1 e7", "Ka8")
        self.assertTrue(game.process_move("e8=Q+"))
        self.assertTrue(game.is_in_check(BLACK))

    def test_a_pinned_pawn_cannot_promote(self):
        """The rook on h7 pins the pawn to the king on a7 along the rank."""
        game = ready("Ka7 e7", "Kh1 Rh7 Rd8")
        self.assertFalse(game.process_move("e8=Q"))
        self.assertFalse(game.process_move("exd8=Q"))
        self.assertOccupied(game, "e7", "Pawn", WHITE)


class PromotedPieceTest(ChessTestCase):
    """After the swap the new piece is a full citizen of the game."""

    def test_the_new_piece_belongs_to_the_promoting_side(self):
        game = ready("Ke1 e7", "Ka8")
        pawn = piece_at(game, "e7")
        game.process_move("e8=Q")
        queen = piece_at(game, "e8")
        self.assertIsNot(queen, pawn)
        self.assertEqual(queen.color, WHITE)
        self.assertEqual(queen.icon, "♛")
        self.assertIs(queen.tile, square_tile(game, "e8"))

    def test_the_pawn_is_replaced_in_place_in_the_piece_list(self):
        game = ready("Ke1 e7 a2", "Ka8")
        pawn = piece_at(game, "e7")
        index = game.pieces.index(pawn)
        count = len(game.pieces)

        game.process_move("e8=Q")

        self.assertNotIn(pawn, game.pieces)
        self.assertIs(game.pieces[index], piece_at(game, "e8"))
        self.assertEqual(len(game.pieces), count)

    def test_the_pawn_does_not_go_to_the_graveyard(self):
        """A promoted pawn was not captured: it must not count as lost material."""
        game = ready("Ke1 e7", "Ka8")
        game.process_move("e8=Q")
        self.assertEqual(game.graveyard, [])

    def test_the_new_piece_moves_like_its_type(self):
        game = ready("Kc1 e7", "Ka1")
        play(game, "e8=Q", "Ka2", "Qe2")
        self.assertOccupied(game, "e2", "Queen", WHITE)

    def test_the_new_piece_gives_check(self):
        game = ready("Ke1 e7", "Ka8")
        game.process_move("e8=Q")
        self.assertTrue(game.is_in_check(BLACK))

    def test_an_underpromoted_knight_gives_a_knight_check(self):
        game = ready("Ka1 g7", "Ke7", pawn="g7")
        game.process_move("g8=N")
        self.assertTrue(game.is_in_check(BLACK))

    def test_promotion_can_deliver_mate(self):
        game = ready("Ka1 e7", "Kh8 g7 h7")
        self.assertTrue(game.process_move("e8=Q#"))
        self.assertCheckmate(game, BLACK)

    def test_legal_move_generation_works_for_both_sides_afterwards(self):
        """Before promotion existed, a pawn on the last rank crashed move generation."""
        game = ready("Ke1 e7", "Ka8")
        game.process_move("e8=R")
        self.assertTrue(game.generate_legal_moves(WHITE))
        self.assertTrue(game.generate_legal_moves(BLACK))

    def test_the_promoted_piece_can_be_captured(self):
        game = ready("Ke1 e7", "Ka8 Rh8")
        play(game, "e8=Q")
        queen = piece_at(game, "e8")
        play(game, "Rxe8")
        self.assertIn(queen, game.graveyard)
        self.assertOccupied(game, "e8", "Rook", BLACK)


class PromotionUndoTest(ChessTestCase):
    """``generate_legal_moves`` tries every promotion and undoes it."""

    def promotion(self, game, destination, kind="Queen", pawn="e7"):
        return next(
            m
            for m in piece_at(game, pawn).possible_moves(game.board)
            if square_name(m.destination) == destination and m.promotion_type == kind
        )

    def test_undoing_a_promotion_restores_everything(self):
        for _, name in PROMOTIONS:
            with self.subTest(piece=name):
                game = ready("Ke1 e7 a2", "Ka8")
                before = state(game)
                game.undo_move(game.apply_move(self.promotion(game, "e8", name)))
                self.assertEqual(state(game), before)

    def test_undoing_a_capture_promotion_restores_the_victim(self):
        game = ready("Ke1 e7", "Kh8 Rd8 Ne8 Bb8")
        before = state(game)
        game.undo_move(game.apply_move(self.promotion(game, "d8", "Knight")))
        self.assertEqual(state(game), before)

    def test_the_same_move_can_be_applied_and_undone_repeatedly(self):
        game = ready("Ke1 e7", "Kh8 Rd8 Ne8")
        before = state(game)
        m = self.promotion(game, "d8")
        for _ in range(3):
            game.undo_move(game.apply_move(m))
        self.assertEqual(state(game), before)
        self.assertIs(m.piece, piece_at(game, "e7"), "the move record no longer points at the pawn")

    def test_legal_move_search_leaves_the_position_untouched(self):
        game = ready("Ke1 e7", "Kh8 Rd8 Ne8 Rf8")
        before = state(game)
        moves = game.generate_legal_moves(WHITE)
        self.assertEqual(state(game), before)
        self.assertEqual(sum(1 for m in moves if m.promotion_type), 8)

    def test_moves_returned_by_the_search_still_name_the_pawn(self):
        game = ready("Ke1 e7", "Ka8")
        pawn = piece_at(game, "e7")
        for m in game.generate_legal_moves(WHITE):
            if m.promotion_type:
                self.assertIs(m.piece, pawn)


if __name__ == "__main__":
    unittest.main()
