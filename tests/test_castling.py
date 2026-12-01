"""Castling: ``O-O`` / ``O-O-O`` through ``process_move`` and ``Game.castle``.

A castle is legal only when all of these hold:

* the king and the chosen rook are on their home squares and belong to the
  side to move;
* neither has ever moved (``len(past_tiles) == 1``), even if it came back;
* every square between them is empty;
* the king is not in check, and neither the square it crosses nor the one it
  lands on is attacked.

The rook itself, and b1/b8 on the queenside, may be attacked.
"""

import unittest

from move import CASTLE, Castle
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    piece_at,
    play,
    position,
    set_turn,
    square_tile,
    standard_game,
)

# Both sides with only kings and rooks: every castle is available.
WHITE_HOME = "Ke1 Ra1 Rh1"
BLACK_HOME = "Ke8 Ra8 Rh8"

# (king, rook origin, king destination, rook destination) per colour and side.
LANDING = {
    (WHITE, "O-O"): ("e1", "h1", "g1", "f1"),
    (WHITE, "O-O-O"): ("e1", "a1", "c1", "d1"),
    (BLACK, "O-O"): ("e8", "h8", "g8", "f8"),
    (BLACK, "O-O-O"): ("e8", "a8", "c8", "d8"),
}


def home(turn=WHITE, white=WHITE_HOME, black=BLACK_HOME):
    return position(white, black, turn=turn)


class CastlingTestCase(ChessTestCase):
    def assertCastles(self, game, notation):
        color = game.current_player.color
        king_from, rook_from, king_to, rook_to = LANDING[(color, notation)]
        king = piece_at(game, king_from)
        rook = piece_at(game, rook_from)

        self.assertTrue(game.process_move(notation), f"{color} {notation} was refused")

        self.assertIs(piece_at(game, king_to), king)
        self.assertIs(piece_at(game, rook_to), rook)
        self.assertIs(king.tile, square_tile(game, king_to))
        self.assertIs(rook.tile, square_tile(game, rook_to))
        self.assertEmpty(game, king_from)
        self.assertEmpty(game, rook_from)

    def assertCannotCastle(self, game, notation):
        before = board_snapshot(game)
        history = {piece: list(piece.past_tiles) for piece in game.pieces}

        self.assertFalse(game.process_move(notation), f"{notation} should be refused")

        self.assertEqual(board_snapshot(game), before, f"refused {notation} moved pieces")
        for piece, tiles in history.items():
            self.assertEqual(piece.past_tiles, tiles, f"refused {notation} changed history")


class SuccessfulCastlingTest(CastlingTestCase):
    def test_white_kingside(self):
        self.assertCastles(home(), "O-O")

    def test_white_queenside(self):
        self.assertCastles(home(), "O-O-O")

    def test_black_kingside(self):
        self.assertCastles(home(turn=BLACK), "O-O")

    def test_black_queenside(self):
        self.assertCastles(home(turn=BLACK), "O-O-O")

    def test_zero_notation_castles_the_same_way(self):
        game = home()
        self.assertTrue(game.process_move("0-0"))
        self.assertOccupied(game, "g1", "King", WHITE)
        self.assertOccupied(game, "f1", "Rook", WHITE)

        game = home()
        self.assertTrue(game.process_move("0-0-0"))
        self.assertOccupied(game, "c1", "King", WHITE)
        self.assertOccupied(game, "d1", "Rook", WHITE)

    def test_the_other_rook_stays_put(self):
        game = home()
        far_rook = piece_at(game, "a1")
        game.process_move("O-O")
        self.assertIs(piece_at(game, "a1"), far_rook)
        self.assertEqual(len(far_rook.past_tiles), 1)

    def test_the_opponent_is_untouched(self):
        game = home()
        black = {sq: piece_at(game, sq) for sq in ("e8", "a8", "h8")}
        game.process_move("O-O")
        for square, piece in black.items():
            self.assertIs(piece_at(game, square), piece)

    def test_castling_records_one_move_for_king_and_rook(self):
        game = home()
        king, rook = piece_at(game, "e1"), piece_at(game, "h1")
        game.process_move("O-O")
        self.assertEqual(king.past_tiles, [square_tile(game, "e1"), square_tile(game, "e1")])
        self.assertEqual(rook.past_tiles, [square_tile(game, "h1"), square_tile(game, "h1")])

    def test_castling_captures_nothing(self):
        game = home()
        pieces = list(game.pieces)
        game.process_move("O-O-O")
        self.assertEqual(game.pieces, pieces)
        self.assertEqual(game.graveyard, [])

    def test_castling_does_not_change_whose_turn_it_is(self):
        game = home()
        game.process_move("O-O")
        self.assertEqual(game.current_player.color, WHITE)

    def test_castling_in_a_real_game(self):
        game = standard_game()
        play(game, "e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "O-O", "Nf6")
        self.assertOccupied(game, "g1", "King", WHITE)
        self.assertOccupied(game, "f1", "Rook", WHITE)
        play(game, "d3", "O-O")
        self.assertOccupied(game, "g8", "King", BLACK)
        self.assertOccupied(game, "f8", "Rook", BLACK)

    def test_both_sides_can_castle_opposite_wings(self):
        game = home()
        play(game, "O-O", "O-O-O")
        self.assertOccupied(game, "g1", "King", WHITE)
        self.assertOccupied(game, "c8", "King", BLACK)
        self.assertOccupied(game, "d8", "Rook", BLACK)

    def test_play_continues_normally_after_castling(self):
        game = home()
        play(game, "O-O", "Kd8", "Rf5")
        self.assertOccupied(game, "f5", "Rook", WHITE)
        self.assertPlayable(game, BLACK)

    def test_castling_can_give_check(self):
        """The rook lands on f1 and checks a king on the f-file."""
        game = position("Ke1 Rh1", "Kf8")
        self.assertTrue(game.process_move("O-O"))
        self.assertTrue(game.is_in_check(BLACK))


class CastlingBlockedByPiecesTest(CastlingTestCase):
    def test_starting_position_cannot_castle(self):
        game = standard_game()
        self.assertCannotCastle(game, "O-O")
        self.assertCannotCastle(game, "O-O-O")

    def test_each_kingside_square_blocks(self):
        for square in ("f1", "g1"):
            with self.subTest(square=square):
                self.assertCannotCastle(home(white=f"{WHITE_HOME} N{square}"), "O-O")

    def test_each_queenside_square_blocks(self):
        for square in ("b1", "c1", "d1"):
            with self.subTest(square=square):
                self.assertCannotCastle(home(white=f"{WHITE_HOME} N{square}"), "O-O-O")

    def test_an_enemy_piece_in_between_also_blocks(self):
        self.assertCannotCastle(home(black=f"{BLACK_HOME} Ng1"), "O-O")
        self.assertCannotCastle(home(black=f"{BLACK_HOME} Nb1"), "O-O-O")

    def test_black_is_blocked_on_its_own_rank(self):
        self.assertCannotCastle(home(turn=BLACK, black=f"{BLACK_HOME} Bf8"), "O-O")
        self.assertCannotCastle(home(turn=BLACK, black=f"{BLACK_HOME} Nb8"), "O-O-O")

    def test_a_blocker_on_one_wing_does_not_affect_the_other(self):
        game = home(white=f"{WHITE_HOME} Nb1")
        self.assertCannotCastle(game, "O-O-O")
        self.assertCastles(game, "O-O")

    def test_clearing_the_path_makes_castling_legal(self):
        game = standard_game()
        play(game, "e4", "e5", "Nf3", "Nc6", "Be2", "Nf6")
        self.assertCastles(game, "O-O")


class CastlingAfterMovingTest(CastlingTestCase):
    def test_king_that_moved_and_returned_cannot_castle(self):
        game = home()
        play(game, "Kf1", "Kf8", "Ke1", "Ke8")
        self.assertCannotCastle(game, "O-O")
        self.assertCannotCastle(game, "O-O-O")

    def test_kingside_rook_that_moved_and_returned_cannot_castle(self):
        game = home()
        play(game, "Rh2", "Rh7", "Rh1", "Rh8")
        self.assertCannotCastle(game, "O-O")

    def test_a_moved_rook_does_not_spoil_the_other_wing(self):
        game = home()
        play(game, "Rh2", "Rh7", "Rh1", "Rh8")
        self.assertCastles(game, "O-O-O")

    def test_queenside_rook_that_moved_and_returned_cannot_castle(self):
        game = home()
        play(game, "Ra2", "Ra7", "Ra1", "Ra8")
        self.assertCannotCastle(game, "O-O-O")
        self.assertCastles(game, "O-O")

    def test_black_rights_are_tracked_separately(self):
        """White's king wandering does not stop Black castling."""
        game = home()
        play(game, "Kf1", "Rh7", "Ke1", "Rh8")
        self.assertCannotCastle(game, "O-O")
        set_turn(game, BLACK)
        self.assertCastles(game, "O-O-O")

    def test_cannot_castle_twice(self):
        game = home(black="Ke8")
        play(game, "O-O", "Kd8", "Kh2", "Kc8", "Rh1", "Kd8", "Kg2", "Kc8", "Kf1", "Kd8", "Ke1", "Kc8")
        self.assertOccupied(game, "e1", "King", WHITE)
        self.assertOccupied(game, "h1", "Rook", WHITE)
        self.assertCannotCastle(game, "O-O")


class CastlingThroughCheckTest(CastlingTestCase):
    def test_cannot_castle_out_of_check(self):
        game = home(black="Kh8 Re8")
        self.assertTrue(game.is_in_check(WHITE))
        self.assertCannotCastle(game, "O-O")
        self.assertCannotCastle(game, "O-O-O")

    def test_cannot_castle_through_an_attacked_square(self):
        self.assertCannotCastle(home(black="Kh8 Rf8"), "O-O")   # f1
        self.assertCannotCastle(home(black="Ka8 Rd8"), "O-O-O")  # d1

    def test_cannot_castle_into_check(self):
        self.assertCannotCastle(home(black="Kh8 Rg8"), "O-O")   # g1
        self.assertCannotCastle(home(black="Ka8 Rc8"), "O-O-O")  # c1

    def test_each_attacker_type_is_respected(self):
        attackers = {
            "knight on h3 hits g1": "Kh8 Nh3",
            "bishop on a6 hits f1": "Kh8 Ba6",
            "queen on g4 hits g1": "Kh8 Qg4",
            "king on g2 hits f1 and g1": "Kg2",
        }
        for label, black in attackers.items():
            with self.subTest(label):
                self.assertCannotCastle(home(black=black), "O-O")

    def test_a_pawn_guarding_the_landing_square_prevents_castling(self):
        """Pawns attack their empty forward diagonals (``Pawn.attacked_tiles``)."""
        self.assertCannotCastle(home(black="Kh8 h2"), "O-O")    # g1
        self.assertCannotCastle(home(black="Kh8 e2"), "O-O")    # f1
        self.assertCannotCastle(home(black="Kh8 b2"), "O-O-O")  # c1

    def test_a_pawn_straight_ahead_does_not_stop_castling(self):
        """A pawn on g3 pushes to g2 but only attacks f2 and h2."""
        self.assertCastles(home(black="Kh8 g3"), "O-O")

    def test_a_pawn_attacking_only_b1_does_not_stop_queenside(self):
        self.assertCastles(home(black="Kh8 a2"), "O-O-O")

    def test_an_attack_on_one_wing_leaves_the_other_open(self):
        game = home(black="Kh8 Ba6")  # covers f1 only
        self.assertCannotCastle(game, "O-O")
        self.assertCastles(game, "O-O-O")

    def test_the_rook_may_be_attacked(self):
        self.assertCastles(home(black="Ka8 Rh7"), "O-O")   # h1 attacked down the h-file
        self.assertCastles(home(black="Kh8 Ra7"), "O-O-O")  # a1 attacked down the a-file

    def test_b1_may_be_attacked_on_the_queenside(self):
        """The rook crosses b1 but the king never does."""
        self.assertCastles(home(black="Kh8 Rb7"), "O-O-O")

    def test_a_blocked_attack_does_not_count(self):
        """The rook on f8 is screened by a pawn on f2, so f1 is safe."""
        self.assertCastles(home(white=f"{WHITE_HOME} f2", black="Kh8 Rf8"), "O-O")

    def test_own_pieces_never_count_as_attackers(self):
        self.assertCastles(home(white=f"{WHITE_HOME} Rf7"), "O-O")

    def test_black_cannot_castle_through_check_either(self):
        self.assertCannotCastle(home(turn=BLACK, white="Kh1 Rf1"), "O-O")
        self.assertCannotCastle(home(turn=BLACK, white="Ka1 Rd1"), "O-O-O")
        self.assertCannotCastle(home(turn=BLACK, white="Ka1 Re2"), "O-O")


class CastlingWithMissingPiecesTest(CastlingTestCase):
    def test_no_rook_in_the_corner(self):
        game = home(white="Ke1 Ra1")
        self.assertCannotCastle(game, "O-O")

    def test_no_king_on_the_home_square(self):
        game = home(white="Kd1 Ra1 Rh1")
        self.assertCannotCastle(game, "O-O")
        self.assertCannotCastle(game, "O-O-O")

    def test_a_captured_rook_cannot_castle(self):
        game = home(black="Ke8 Rh8 Ra8 Bc6")
        set_turn(game, BLACK)
        play(game, "Bxh1")
        self.assertCannotCastle(game, "O-O")
        self.assertCastles(game, "O-O-O")

    def test_the_wrong_piece_in_the_corner(self):
        for letter in "NBQ":
            with self.subTest(piece=letter):
                game = home(white=f"Ke1 {letter}h1")
                self.assertCannotCastle(game, "O-O")

    def test_the_wrong_piece_on_the_king_square(self):
        game = home(white="Kd2 Qe1 Rh1")
        self.assertCannotCastle(game, "O-O")

    def test_the_opponents_pieces_cannot_be_castled(self):
        """White to move: Black's king and rooks are all at home, but White's are not."""
        game = home(white="Kd2")
        self.assertCannotCastle(game, "O-O")
        self.assertCannotCastle(game, "O-O-O")


class CastleMoveRecordTest(CastlingTestCase):
    """``apply_move`` / ``undo_move`` on a ``Castle`` record, as a search would use them."""

    def castle_record(self, game):
        return Castle(
            piece_at(game, "e1"),
            square_tile(game, "e1"),
            square_tile(game, "g1"),
            CASTLE,
            square_tile(game, "h1"),
            square_tile(game, "f1"),
            piece_at(game, "h1"),
        )

    def test_apply_moves_both_pieces(self):
        game = home()
        game.apply_move(self.castle_record(game))
        self.assertOccupied(game, "g1", "King", WHITE)
        self.assertOccupied(game, "f1", "Rook", WHITE)
        self.assertEmpty(game, "e1")
        self.assertEmpty(game, "h1")

    def test_undo_restores_both_pieces_and_their_history(self):
        game = home()
        before = board_snapshot(game)
        history = {piece: list(piece.past_tiles) for piece in game.pieces}
        tiles = {piece: piece.tile for piece in game.pieces}

        game.undo_move(game.apply_move(self.castle_record(game)))

        self.assertEqual(board_snapshot(game), before)
        for piece in game.pieces:
            self.assertEqual(piece.past_tiles, history[piece])
            self.assertIs(piece.tile, tiles[piece])

    def test_castling_is_allowed_again_after_an_undo(self):
        game = home()
        game.undo_move(game.apply_move(self.castle_record(game)))
        self.assertCastles(game, "O-O")


if __name__ == "__main__":
    unittest.main()
