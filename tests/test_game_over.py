"""``Game.is_game_over``: one place that decides whether the game has ended, and why.

``is_game_over(legal_moves, color)`` judges the position for ``color`` (the
side whose ``legal_moves`` are passed in) and returns ``(reason, winner)``:

* ``("Checkmate", <winning Player>)``
* ``("Stalemate", None)``
* ``("Insufficient Material" | "Fifty Moves" | "Threefold Repetition", None)``
* ``(None, None)`` while the game goes on.

Checkmate and stalemate come before the draw rules: a mate delivered on the
hundredth half-move is still mate (FIDE 9.3).  ``is_in_draw`` returns
``(is_draw, reason)``; the helpers behind it return the reason string or None.

``color`` is passed explicitly because ``Maximus`` asks about positions deep in
its search, where ``current_player`` is not the side to move.

The last two classes cover the callers: ``game_loop``'s end-of-game messages,
and ``Maximus``, which calls ``is_game_over`` inside its search.
"""

import unittest
from unittest import mock

from bot import Maximus
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    position,
    set_turn,
    square_name,
    standard_game,
)
from tests.test_draws import run_game

CHECKMATE = "Checkmate"
STALEMATE = "Stalemate"
MATERIAL = "Insufficient Material"
FIFTY = "Fifty Moves"
REPETITION = "Threefold Repetition"

# White to move after Black's Ra1#... and the mirror: Black to move after Ra8#.
BLACK_MATED = ("Kg1 Ra8 f2 g2 h2", "Kg8 f7 g7 h7")
WHITE_MATED = ("Kg1 f2 g2 h2", "Kg8 Ra1 f7 g7 h7")
BLACK_STALEMATED = ("Kb6 Qc7", "Ka8")


def verdict(game):
    """``is_game_over`` for the side to move, fed that side's real legal moves."""
    color = game.current_player.color
    return game.is_game_over(game.generate_legal_moves(color), color)


def state(game):
    return {
        "squares": board_snapshot(game),
        "pieces": list(game.pieces),
        "moves": list(game.moves),
        "move_count": game.move_count,
        # looking a position up in the defaultdict adds it at 0; only real counts matter
        "state_freq": {k: v for k, v in game.state_freq.items() if v},
        "turn": game.current_player,
        "game_over": game.game_over,
    }


# --------------------------------------------------------------------------- #
#  is_game_over: checkmate and stalemate
# --------------------------------------------------------------------------- #

class CheckmateTest(ChessTestCase):
    def test_black_is_mated(self):
        game = position(*BLACK_MATED, turn=BLACK)
        self.assertEqual(verdict(game), (CHECKMATE, game.player1))

    def test_white_is_mated(self):
        game = position(*WHITE_MATED, turn=WHITE)
        self.assertEqual(verdict(game), (CHECKMATE, game.player2))

    def test_winner_is_a_player_object(self):
        game = position(*BLACK_MATED, turn=BLACK)
        _, winner = verdict(game)
        self.assertIs(winner, game.player1)
        self.assertEqual(winner.color, WHITE)

    def test_check_with_an_escape_is_not_over(self):
        game = position("Kg1 Ra8", "Kg8 f7 g7", turn=BLACK)  # Kh7 escapes
        self.assertTrue(game.is_in_check(BLACK))
        self.assertEqual(verdict(game), (None, None))

    def test_mate_beats_the_fifty_move_rule(self):
        game = position(*BLACK_MATED, turn=BLACK)
        game.move_count = 100
        self.assertEqual(verdict(game), (CHECKMATE, game.player1))

    def test_mate_beats_a_threefold_repetition(self):
        game = position(*BLACK_MATED, turn=BLACK)
        game.state_freq[game.make_state()] = 3
        self.assertEqual(verdict(game), (CHECKMATE, game.player1))


class ColorArgumentTest(ChessTestCase):
    """The verdict follows ``color``, not ``current_player`` - as in a Maximus search."""

    def test_mate_is_seen_when_it_is_not_that_sides_turn(self):
        game = position(*BLACK_MATED, turn=WHITE)
        moves = game.generate_legal_moves(BLACK)
        self.assertEqual(game.is_game_over(moves, BLACK), (CHECKMATE, game.player1))

    def test_stalemate_is_seen_when_it_is_not_that_sides_turn(self):
        game = position(*BLACK_STALEMATED, turn=WHITE)
        moves = game.generate_legal_moves(BLACK)
        self.assertEqual(game.is_game_over(moves, BLACK), (STALEMATE, None))

    def test_the_other_side_is_judged_on_its_own_moves(self):
        game = position(*BLACK_MATED, turn=BLACK)
        moves = game.generate_legal_moves(WHITE)
        self.assertEqual(game.is_game_over(moves, WHITE), (None, None))


class StalemateTest(ChessTestCase):
    def test_black_is_stalemated(self):
        game = position(*BLACK_STALEMATED, turn=BLACK)
        self.assertEqual(verdict(game), (STALEMATE, None))

    def test_the_side_with_moves_is_not_stalemated(self):
        game = position(*BLACK_STALEMATED, turn=WHITE)
        self.assertEqual(verdict(game), (None, None))


# --------------------------------------------------------------------------- #
#  is_game_over: draw rules
# --------------------------------------------------------------------------- #

class DrawReasonTest(ChessTestCase):
    def test_starting_position_is_not_over(self):
        self.assertEqual(verdict(standard_game()), (None, None))

    def test_bare_kings(self):
        self.assertEqual(verdict(position("Ke1", "Ke8")), (MATERIAL, None))

    def test_king_and_knight_against_king(self):
        self.assertEqual(verdict(position("Ke1 Nb1", "Ke8")), (MATERIAL, None))

    def test_king_and_rook_is_enough(self):
        self.assertEqual(verdict(position("Ke1 Ra1", "Ke8")), (None, None))

    def test_fifty_moves(self):
        game = standard_game()
        game.move_count = 100
        self.assertEqual(verdict(game), (FIFTY, None))

    def test_ninety_nine_half_moves_is_not_enough(self):
        game = standard_game()
        game.move_count = 99
        self.assertEqual(verdict(game), (None, None))

    def test_threefold_repetition(self):
        game = standard_game()
        game.state_freq[game.make_state()] = 3
        self.assertEqual(verdict(game), (REPETITION, None))

    def test_twofold_is_not_enough(self):
        game = standard_game()
        game.state_freq[game.make_state()] = 2
        self.assertEqual(verdict(game), (None, None))

    def test_asking_does_not_change_the_game(self):
        for game in (standard_game(), position(*BLACK_MATED, turn=BLACK), position("Ke1", "Ke8")):
            before = state(game)
            verdict(game)
            self.assertEqual(state(game), before)


class IsInDrawReasonTest(ChessTestCase):
    """``is_in_draw`` returns ``(is_draw, reason)``."""

    def test_no_draw(self):
        game = standard_game()
        self.assertEqual(game.is_in_draw(game.make_state()), (False, None))

    def test_each_reason(self):
        material = position("Ke1", "Ke8")
        fifty = standard_game()
        fifty.move_count = 100
        repeated = standard_game()
        repeated.state_freq[repeated.make_state()] = 3
        for game, reason in ((material, MATERIAL), (fifty, FIFTY), (repeated, REPETITION)):
            with self.subTest(reason=reason):
                self.assertEqual(game.is_in_draw(game.make_state()), (True, reason))


# --------------------------------------------------------------------------- #
#  game_loop: ending the game and announcing why
# --------------------------------------------------------------------------- #

class GameLoopEndingTest(ChessTestCase):
    def test_mate_ends_the_game(self):
        game = position("Kg1 Ra1 f2 g2 h2", "Kg8 f7 g7 h7")
        over, printed = run_game(game, "Ra8#")
        self.assertTrue(over)
        self.assertIn("Checkmate! White wins!", printed)

    def test_mated_side_to_move_ends_immediately(self):
        game = position(*WHITE_MATED, turn=WHITE)
        over, printed = run_game(game)
        self.assertTrue(over)
        self.assertIn("Checkmate! Black wins!", printed)

    def test_stalemate_ends_the_game(self):
        game = position("Kb6 Qc6", "Ka8")
        over, printed = run_game(game, "Qc7")
        self.assertTrue(over)
        self.assertIn("Stalemate Draw! Game over.", printed)

    def test_draws_name_their_reason(self):
        material = position("Ke1", "Ke8")
        fifty = position("Ke1 Ra1", "Ke8 Rh8")
        fifty.move_count = 100
        for game, reason in ((material, MATERIAL), (fifty, FIFTY)):
            with self.subTest(reason=reason):
                over, printed = run_game(game)
                self.assertTrue(over)
                self.assertIn(f"{reason} Draw! Game over.", printed)

    def test_game_continues_otherwise(self):
        over, printed = run_game(standard_game(), "e4", "e5")
        self.assertFalse(over)
        self.assertNotIn("Game over", printed)
        self.assertNotIn("Checkmate", printed)


# --------------------------------------------------------------------------- #
#  Maximus: is_game_over inside the search
# --------------------------------------------------------------------------- #

class MaximusGameOverTest(ChessTestCase):
    def choose(self, game, color, depth=2):
        bot = Maximus("Max", color, depth=depth)
        with mock.patch("builtins.print"):
            return bot.choose_move(game)

    def test_chooses_a_legal_move(self):
        game = standard_game()
        m = self.choose(game, WHITE, depth=1)
        self.assertIn(m.key(), {x.key() for x in game.generate_legal_moves(WHITE)})

    def test_finds_mate_in_one_for_white(self):
        game = position("Kg1 Ra1 f2 g2 h2", "Kg8 f7 g7 h7")
        m = self.choose(game, WHITE)
        self.assertEqual((square_name(m.origin), square_name(m.destination)), ("a1", "a8"))

    def test_finds_mate_in_one_for_black(self):
        game = position("Kg1 f2 g2 h2", "Kg8 Ra8 f7 g7 h7", turn=BLACK)
        m = self.choose(game, BLACK)
        self.assertEqual((square_name(m.origin), square_name(m.destination)), ("a8", "a1"))

    def test_prefers_mate_to_winning_material(self):
        # Rxb3 wins a knight; Ra8 is mate.
        game = position("Kg1 Ra1 Rb1 f2 g2 h2", "Kg8 Nb3 f7 g7 h7")
        m = self.choose(game, WHITE)
        self.assertEqual((square_name(m.origin), square_name(m.destination)), ("a1", "a8"),
                         f"chose {m!r} instead of mating")

    def test_search_leaves_the_game_untouched(self):
        game = position("Kg1 Ra1 f2 g2 h2", "Kg8 f7 g7 h7")
        before = state(game)
        self.choose(game, WHITE)
        self.assertEqual(state(game), before)


if __name__ == "__main__":
    unittest.main()
