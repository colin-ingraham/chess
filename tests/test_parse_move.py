"""``Game.parse_move`` and ``Game.process_move``.

``parse_move(token)`` resolves a ``TokenMove`` against the legal moves for the
side to play and returns exactly one ``Move`` - or ``None`` when there are
zero matches (illegal) or several (ambiguous).  Castling tokens come back as
the string ``"kingside"`` / ``"queenside"``.  It never touches the board.

``process_move(notation)`` is the full pipeline the game loop calls: tokenize,
parse, then apply (or castle).  It returns ``True`` only when a move was made.
Castling itself is covered in ``test_castling.py``.
"""

import unittest

from move import CAPTURE, Move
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
    standard_game,
)


def parse(game, notation):
    token = game.tokenize(notation)
    assert token is not None, f"{notation!r} did not tokenize"
    return game.parse_move(token)


class ParseMoveTest(ChessTestCase):
    """``parse_move`` picks the move; it does not make it."""

    def assertParsesTo(self, game, notation, origin, destination):
        result = parse(game, notation)
        self.assertIsInstance(result, Move, f"{notation} did not resolve to a move")
        self.assertEqual(
            (square_name(result.origin), square_name(result.destination)),
            (origin, destination),
        )
        return result

    def test_pawn_moves_resolve_to_the_pawn_on_that_file(self):
        game = standard_game()
        self.assertParsesTo(game, "e4", "e2", "e4")
        self.assertParsesTo(game, "e3", "e2", "e3")

    def test_each_knight_is_chosen_for_its_own_square(self):
        game = standard_game()
        self.assertParsesTo(game, "Nf3", "g1", "f3")
        self.assertParsesTo(game, "Nc3", "b1", "c3")

    def test_parsing_leaves_the_board_and_turn_alone(self):
        game = standard_game()
        before = board_snapshot(game)
        parse(game, "e4")
        self.assertEqual(board_snapshot(game), before)
        self.assertEqual(game.current_player.color, WHITE)

    def test_black_pieces_are_matched_when_black_is_to_play(self):
        game = standard_game()
        set_turn(game, BLACK)
        self.assertParsesTo(game, "e5", "e7", "e5")
        self.assertParsesTo(game, "Nf6", "g8", "f6")

    def test_the_opponents_pieces_are_never_matched(self):
        """White to move: e5 is only reachable by Black's e7 pawn."""
        self.assertIsNone(parse(standard_game(), "e5"))

    def test_unreachable_squares_give_none(self):
        game = standard_game()
        for notation in ("Nd5", "Bc4", "Qd4", "Ra3", "Ke2", "e5", "Kf8"):
            self.assertIsNone(parse(game, notation), notation)

    def test_the_wrong_piece_letter_gives_none(self):
        """f3 is reachable by a knight and a pawn, but not by a bishop."""
        self.assertIsNone(parse(standard_game(), "Bf3"))

    def test_castling_tokens_pass_straight_through(self):
        game = standard_game()
        self.assertEqual(parse(game, "O-O"), "kingside")
        self.assertEqual(parse(game, "O-O-O"), "queenside")

    def test_castling_is_not_validated_by_the_parser(self):
        """Legality of a castle is ``Game.castle``'s job, not the parser's."""
        self.assertEqual(parse(position("Ke1", "Ke8"), "O-O"), "kingside")

    def test_a_token_without_a_destination_or_castle_gives_none(self):
        from move import TokenMove

        game = standard_game()
        self.assertIsNone(game.parse_move(TokenMove(piece="N", destination=None)))

    def test_promotion_letter_selects_the_matching_move(self):
        game = position("Ke1 e7", "Ka8")
        mark_moved(piece_at(game, "e7"))
        for letter, name in (("Q", "Queen"), ("R", "Rook"), ("B", "Bishop"), ("N", "Knight")):
            result = self.assertParsesTo(game, f"e8={letter}", "e7", "e8")
            self.assertEqual(result.promotion_type, name)


class DisambiguationTest(ChessTestCase):
    def test_two_pieces_reaching_one_square_is_ambiguous(self):
        game = position("Ke1 Nb1 Nf1", "Ke8")
        self.assertIsNone(parse(game, "Nd2"))

    def test_origin_file_resolves_the_ambiguity(self):
        game = position("Ke1 Nb1 Nf1", "Ke8")
        self.assertEqual(square_name(parse(game, "Nbd2").origin), "b1")
        self.assertEqual(square_name(parse(game, "Nfd2").origin), "f1")

    def test_an_origin_file_with_no_matching_piece_gives_none(self):
        game = position("Ke1 Nb1 Nf1", "Ke8")
        self.assertIsNone(parse(game, "Ncd2"))

    def test_two_pawns_able_to_capture_need_the_file(self):
        game = position("Ke1 c4 e4", "Ke8 d5")
        mark_moved(piece_at(game, "c4"))
        mark_moved(piece_at(game, "e4"))
        self.assertIsNone(parse(game, "d5"))
        self.assertEqual(square_name(parse(game, "exd5").origin), "e4")
        self.assertEqual(square_name(parse(game, "cxd5").origin), "c4")

    def test_an_unneeded_origin_file_is_still_accepted(self):
        self.assertEqual(square_name(parse(standard_game(), "Ngf3").origin), "g1")

    def test_origin_rank_resolves_the_ambiguity(self):
        game = position("Ke1 Na1 Na5", "Ke8")
        self.assertEqual(square_name(parse(game, "N1b3").origin), "a1")
        self.assertEqual(square_name(parse(game, "N5b3").origin), "a5")

    def test_an_origin_rank_with_no_matching_piece_gives_none(self):
        game = position("Ke1 Na1 Na5", "Ke8")
        self.assertIsNone(parse(game, "N3b3"))

    def test_full_origin_square_resolves_the_ambiguity(self):
        """Three queens reach e5: neither the file nor the rank alone is enough."""
        game = position("Ke1 Qd4 Qd6 Qf4", "Ka8")
        self.assertIsNone(parse(game, "Qde5"))
        self.assertIsNone(parse(game, "Q4e5"))
        self.assertEqual(square_name(parse(game, "Qd4e5").origin), "d4")

    def test_long_algebraic_pawn_move(self):
        self.assertEqual(square_name(parse(standard_game(), "e2e4").origin), "e2")
        self.assertIsNone(parse(standard_game(), "e3e4"))


class ProcessMoveTest(ChessTestCase):
    """The full notation-to-board pipeline."""

    def test_pawn_double_and_single_steps(self):
        game = standard_game()
        self.assertTrue(game.process_move("e4"))
        self.assertEmpty(game, "e2")
        self.assertOccupied(game, "e4", "Pawn", WHITE)
        self.assertTrue(game.process_move("d3"))
        self.assertOccupied(game, "d3", "Pawn", WHITE)

    def test_knight_development(self):
        game = standard_game()
        self.assertTrue(game.process_move("Nf3"))
        self.assertEmpty(game, "g1")
        self.assertOccupied(game, "f3", "Knight", WHITE)

    def test_process_move_does_not_change_whose_turn_it_is(self):
        """Turn order belongs to the game loop."""
        game = standard_game()
        game.process_move("e4")
        self.assertEqual(game.current_player.color, WHITE)

    def test_every_piece_letter_is_understood(self):
        game = position("Ke1 Qd4 Ra1 Bc1 Nb1", "Ke8")
        for notation in ("Qd7", "Ra5", "Bf4", "Nc3", "Ke2"):
            self.assertTrue(game.process_move(notation), notation)
        self.assertOccupied(game, "d7", "Queen", WHITE)
        self.assertOccupied(game, "a5", "Rook", WHITE)
        self.assertOccupied(game, "f4", "Bishop", WHITE)
        self.assertOccupied(game, "c3", "Knight", WHITE)
        self.assertOccupied(game, "e2", "King", WHITE)

    def test_pawn_capture_with_file_notation(self):
        game = play(standard_game(), "e4", "d5")
        victim = piece_at(game, "d5")
        self.assertTrue(game.process_move("exd5"))
        self.assertOccupied(game, "d5", "Pawn", WHITE)
        self.assertIn(victim, game.graveyard)
        self.assertNotIn(victim, game.pieces)

    def test_piece_capture_notation(self):
        game = play(standard_game(), "e4", "e5", "Nf3", "Nc6")
        victim = piece_at(game, "e5")
        self.assertTrue(game.process_move("Nxe5"))
        self.assertOccupied(game, "e5", "Knight", WHITE)
        self.assertEqual(game.graveyard, [victim])

    def test_a_processed_capture_is_recorded_as_a_capture(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        result = game.parse_move(game.tokenize("Rxa8"))
        game.apply_move(result)
        self.assertEqual(result.kind, CAPTURE)

    def test_check_and_mate_suffixes_are_accepted(self):
        game = play(standard_game(), "f3", "e5", "g4")
        self.assertTrue(game.process_move("Qh4#"))
        self.assertCheckmate(game, WHITE)

    def test_a_short_game_plays_through(self):
        game = standard_game()
        play(game, "e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "d3", "Nf6", "Nc3", "d6")
        self.assertOccupied(game, "c4", "Bishop", WHITE)
        self.assertOccupied(game, "c5", "Bishop", BLACK)
        self.assertEqual(len(game.pieces), 32)

    def test_notation_that_does_not_tokenize_is_rejected(self):
        game = standard_game()
        for notation in ("", "hello", "e9", "Pe4", "e4 "):
            self.assertFalse(game.process_move(notation), notation)


class RejectedMovesTest(ChessTestCase):
    def assertRejected(self, game, notation):
        before = board_snapshot(game)
        pieces = list(game.pieces)
        history = {piece: list(piece.past_tiles) for piece in game.pieces}

        self.assertFalse(game.process_move(notation), f"{notation} should be rejected")

        self.assertEqual(board_snapshot(game), before, f"{notation} disturbed the board")
        self.assertEqual(game.pieces, pieces)
        self.assertEqual(game.graveyard, [])
        for piece, tiles in history.items():
            self.assertEqual(piece.past_tiles, tiles, f"{notation} changed move history")

    def test_pawn_cannot_reach_a_distant_square(self):
        self.assertRejected(standard_game(), "e5")

    def test_blocked_back_rank_pieces_cannot_move_at_the_start(self):
        game = standard_game()
        for notation in ("Bc4", "Qd4", "Ra3", "Ke2"):
            self.assertRejected(game, notation)

    def test_ambiguous_notation_is_rejected(self):
        self.assertRejected(position("Ke1 Nb1 Nf1", "Ke8"), "Nd2")

    def test_a_move_that_leaves_the_king_in_check_is_rejected(self):
        """The knight on e2 is pinned to e1 by the rook on e8."""
        self.assertRejected(position("Ke1 Ne2", "Kh8 Re8"), "Nc3")

    def test_the_pinned_piece_may_still_move_along_the_pin(self):
        game = position("Ke1 Re2", "Kh8 Re8")
        self.assertTrue(game.process_move("Re5"))
        self.assertOccupied(game, "e5", "Rook", WHITE)

    def test_the_pinned_piece_may_capture_the_pinner(self):
        game = position("Ke1 Re2", "Kh8 Re8")
        self.assertTrue(game.process_move("Rxe8"))
        self.assertOccupied(game, "e8", "Rook", WHITE)

    def test_the_king_cannot_walk_into_check(self):
        game = position("Ke1", "Kh8 Rd8")
        self.assertRejected(game, "Kd1")
        self.assertRejected(game, "Kd2")

    def test_the_king_cannot_capture_a_defended_piece(self):
        game = position("Ke1", "Kh8 Qe2 Re8")
        self.assertRejected(game, "Kxe2")

    def test_the_king_cannot_stay_in_check_by_moving_something_else(self):
        game = position("Ke1 Ra1", "Kh8 Re8")
        self.assertTrue(game.is_in_check(WHITE))
        self.assertRejected(game, "Ra5")

    def test_a_rejected_move_leaves_the_piece_where_it_was(self):
        game = position("Ke1 Ne2", "Kh8 Re8")
        game.process_move("Nc3")
        self.assertIs(piece_at(game, "e2").tile, square_tile(game, "e2"))


class CheckEvasionThroughTheParserTest(ChessTestCase):
    """Getting out of check has to go through ``process_move`` like any other move."""

    def setUp(self):
        # Rook on e8 checks the White king down the open e-file.
        self.game = position("Ke1 Nd5 Rh1 Bb5", "Kh8 Re8")
        self.assertTrue(self.game.is_in_check(WHITE))

    def test_stepping_out_of_the_line_is_accepted(self):
        self.assertTrue(self.game.process_move("Kd1"))
        self.assertFalse(self.game.is_in_check(WHITE))

    def test_interposing_is_accepted(self):
        self.assertTrue(self.game.process_move("Ne3"))
        self.assertFalse(self.game.is_in_check(WHITE))

    def test_capturing_the_checker_is_accepted(self):
        self.assertTrue(self.game.process_move("Bxe8"))
        self.assertFalse(self.game.is_in_check(WHITE))

    def test_an_unrelated_move_is_rejected(self):
        self.assertFalse(self.game.process_move("Rh5"))
        self.assertTrue(self.game.is_in_check(WHITE))


if __name__ == "__main__":
    unittest.main()
