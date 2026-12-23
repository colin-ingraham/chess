"""Draw conditions: insufficient material, the 50-move rule and threefold repetition.

Four layers, tested separately so a failure points at the right place:

* ``make_state`` - the position key.  Two positions are "the same" when piece
  placement, side to move, castling rights and the en passant possibility all
  match (FIDE 9.2.2).  Move counters, history and the graveyard are not part
  of it.
* ``move_count`` - the half-move clock behind the 50-move rule.  It resets on
  every capture or pawn move (promotions and en passant included) and must be
  restored by ``undo_move``.
* ``is_in_draw`` - insufficient material, the clock and the repetition count.
* ``game_loop`` - counting each position once per real move, and actually
  ending the game.  The loop is driven by feeding ``input()`` a script.
"""

import unittest
from unittest import mock

import game as game_module
from move import EN_PASSANT
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    mark_moved,
    move,
    piece_at,
    play,
    position,
    set_turn,
    standard_game,
)

KNIGHT_SHUFFLE = ("Nf3", "Nf6", "Ng1", "Ng8")


def state(game):
    """Everything about the position that the draw code must leave untouched."""
    return {
        "squares": board_snapshot(game),
        "pieces": list(game.pieces),
        "graveyard": list(game.graveyard),
        "history": {piece: list(piece.past_tiles) for piece in game.pieces},
        "moves": list(game.moves),
        "move_count": game.move_count,
        "turn": game.current_player.color,
    }


def is_draw(game):
    is_draw, _reason = game.is_in_draw(game.make_state())
    return is_draw


class ScriptExhausted(Exception):
    """Raised when ``game_loop`` asks for a move after the script ran out."""


def run_game(game, *moves):
    """Run ``start_game`` with ``moves`` typed in, until the game ends or the moves run out.

    Returns ``(game_over, printed_text)``.  ``print_board`` and ``time.sleep``
    are silenced; everything else ``game_loop`` prints is captured.
    """
    script = iter(moves)
    printed = []

    def fake_input(prompt=""):
        try:
            return next(script)
        except StopIteration:
            raise ScriptExhausted from None

    with mock.patch("builtins.input", fake_input), \
         mock.patch("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a)))), \
         mock.patch.object(game_module.time, "sleep", lambda s: None), \
         mock.patch.object(game.board, "print_board", lambda *a, **k: None):
        try:
            game.start_game()
        except ScriptExhausted:
            pass
    return game.game_over, "\n".join(printed)


# --------------------------------------------------------------------------- #
#  make_state: the position key
# --------------------------------------------------------------------------- #

class MakeStateTest(ChessTestCase):
    def test_key_is_hashable(self):
        game = standard_game()
        hash(game.make_state())

    def test_same_game_gives_same_key(self):
        self.assertEqual(standard_game().make_state(), standard_game().make_state())

    def test_transpositions_give_the_same_key(self):
        a = play(standard_game(), "Nf3", "Nf6", "Nc3", "Nc6")
        b = play(standard_game(), "Nc3", "Nc6", "Nf3", "Nf6")
        self.assertEqual(a.make_state(), b.make_state())

    def test_returning_to_the_start_gives_the_start_key(self):
        game = standard_game()
        start = game.make_state()
        play(game, *KNIGHT_SHUFFLE)
        self.assertEqual(game.make_state(), start)

    def test_any_move_changes_the_key(self):
        game = standard_game()
        start = game.make_state()
        play(game, "Nf3")
        self.assertNotEqual(game.make_state(), start)

    def test_side_to_move_is_part_of_the_key(self):
        game = position("Ke1 Nb1", "Ke8")
        white = game.make_state()
        set_turn(game, BLACK)
        self.assertNotEqual(game.make_state(), white)

    def test_losing_castling_rights_changes_the_key(self):
        """Rook out and back: same board, but White can no longer castle kingside."""
        game = play(standard_game(), "Nf3", "Nf6")
        before = game.make_state()
        play(game, "Rg1", "Rg8", "Rh1", "Rh8")
        self.assertEqual(board_snapshot(game)["h1"].name, "Rook")
        self.assertNotEqual(game.make_state(), before)

    def test_king_walk_loses_both_castling_rights(self):
        game = play(standard_game(), "e4", "e5")
        self.assertEqual(game.castling_rights(), (True, True, True, True))
        play(game, "Ke2", "Ke7", "Ke1", "Ke8")
        self.assertEqual(game.castling_rights(), (False, False, False, False))

    def test_castling_rights_are_per_side(self):
        game = play(standard_game(), "Nf3", "Nf6", "Rg1")
        # (White kingside, White queenside, Black kingside, Black queenside)
        self.assertEqual(game.castling_rights(), (False, True, True, True))

    def test_en_passant_square_when_capture_is_available(self):
        game = position("Ke1 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        set_turn(game, WHITE)
        self.assertEqual(game.en_passant_square(), "d6")

    def test_no_en_passant_square_after_a_double_push_with_no_capturer(self):
        """FIDE: the e.p. right only matters if a capture is actually possible."""
        game = play(standard_game(), "e4")
        self.assertIsNone(game.en_passant_square())

    def test_no_en_passant_square_when_the_capture_is_pinned(self):
        game = position("Ka5 b5", "Ke8 c7 Rh5")
        mark_moved(piece_at(game, "b5"))
        move(game, "c7", "c5")
        set_turn(game, WHITE)
        self.assertIsNone(game.en_passant_square())

    def test_en_passant_availability_changes_the_key(self):
        """Same placement and side to move, but only the first time can White take e.p."""
        game = position("Ke1 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        set_turn(game, WHITE)
        with_ep = game.make_state()
        play(game, "Ke2", "Ke7", "Ke1", "Ke8")
        self.assertNotEqual(game.make_state(), with_ep)

    def test_make_state_leaves_the_position_untouched(self):
        game = position("Ke1 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        set_turn(game, WHITE)
        before = state(game)
        game.make_state()
        self.assertEqual(state(game), before)


# --------------------------------------------------------------------------- #
#  move_count: the half-move clock
# --------------------------------------------------------------------------- #

class HalfMoveClockTest(ChessTestCase):
    def test_starts_at_zero(self):
        self.assertEqual(standard_game().move_count, 0)

    def test_piece_moves_count_up(self):
        game = play(standard_game(), *KNIGHT_SHUFFLE)
        self.assertEqual(game.move_count, 4)

    def test_pawn_move_resets(self):
        game = play(standard_game(), "Nf3", "Nf6", "e4")
        self.assertEqual(game.move_count, 0)

    def test_capture_resets(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        game.move_count = 40
        play(game, "Rxa8+")
        self.assertEqual(game.move_count, 0)

    def test_en_passant_resets(self):
        game = position("Ke1 e5", "Ke8 d7")
        mark_moved(piece_at(game, "e5"))
        move(game, "d7", "d5")
        set_turn(game, WHITE)
        game.move_count = 40
        play(game, "exd6")
        self.assertEqual(game.move_count, 0)

    def test_promotion_resets(self):
        """A promotion is a pawn move, even though ``move.piece`` is a queen afterwards."""
        game = position("Ke1 e7", "Ka8")
        mark_moved(piece_at(game, "e7"))
        game.move_count = 40
        play(game, "e8=Q")
        self.assertEqual(game.move_count, 0)

    def test_capture_promotion_resets(self):
        game = position("Ke1 e7", "Kh8 Rd8 Ne8")
        mark_moved(piece_at(game, "e7"))
        game.move_count = 40
        play(game, "exd8=Q")
        self.assertEqual(game.move_count, 0)

    def test_castling_counts_up(self):
        game = position("Ke1 Rh1", "Ke8")
        game.move_count = 10
        play(game, "O-O")
        self.assertEqual(game.move_count, 11)

    def test_undo_restores_the_clock(self):
        game = position("Ke1 Ra1", "Ke8 Ra8")
        game.move_count = 40
        for target in ("a5", "a8"):  # quiet move, then capture
            with self.subTest(target=target):
                record = move(game, "a1", target)
                game.undo_move(record)
                self.assertEqual(game.move_count, 40)

    def test_legal_move_search_leaves_the_clock_alone(self):
        game = play(standard_game(), *KNIGHT_SHUFFLE)
        game.generate_legal_moves(WHITE)
        game.generate_legal_moves(BLACK)
        self.assertEqual(game.move_count, 4)


# --------------------------------------------------------------------------- #
#  is_in_draw
# --------------------------------------------------------------------------- #

class InsufficientMaterialTest(ChessTestCase):
    DRAWN = {
        "king vs king": ("Ke1", "Ke8"),
        "king + bishop vs king": ("Ke1 Bc1", "Ke8"),
        "king vs king + bishop": ("Ke1", "Ke8 Bf8"),
        "king + knight vs king": ("Ke1 Nb1", "Ke8"),
        "king vs king + knight": ("Ke1", "Ke8 Ng8"),
        "bishops on the same colour": ("Ke1 Bc1", "Ke8 Bf8"),  # c1 and f8 are both dark
    }
    NOT_DRAWN = {
        "king + pawn vs king": ("Ke1 e2", "Ke8"),
        "king + rook vs king": ("Ke1 Ra1", "Ke8"),
        "king + queen vs king": ("Ke1 Qd1", "Ke8"),
        "king + two knights vs king": ("Ke1 Nb1 Ng1", "Ke8"),
        "king + two bishops vs king": ("Ke1 Bc1 Bf1", "Ke8"),
        "bishop + knight vs king": ("Ke1 Bc1 Nb1", "Ke8"),
        "bishops on opposite colours": ("Ke1 Bc1", "Ke8 Bc8"),  # c1 dark, c8 light
        "bishop vs knight": ("Ke1 Bc1", "Ke8 Ng8"),
        "knight vs knight": ("Ke1 Nb1", "Ke8 Ng8"),
        "starting position": None,
    }

    def test_drawn_material(self):
        for label, (white, black) in self.DRAWN.items():
            with self.subTest(label):
                self.assertTrue(is_draw(position(white, black)))

    def test_material_that_can_still_mate(self):
        for label, setup in self.NOT_DRAWN.items():
            with self.subTest(label):
                game = standard_game() if setup is None else position(*setup)
                self.assertFalse(is_draw(game))

    def test_answer_does_not_change_when_asked_twice(self):
        """``game_loop`` calls ``is_in_draw`` every turn, so it must not accumulate state."""
        for label, (white, black) in self.DRAWN.items():
            with self.subTest(label):
                game = position(white, black)
                is_draw(game)
                self.assertTrue(is_draw(game), "second call gave a different answer")

    def test_material_is_re_counted_after_a_capture(self):
        game = position("Kc1", "Kh8 Rd2")
        self.assertFalse(is_draw(game))
        play(game, "Kxd2")
        self.assertTrue(is_draw(game))

    def test_bishop_colour_is_the_square_it_stands_on(self):
        """A promoted bishop gets its square colour from where it was promoted."""
        game = position("Ka1 b7", "Kh8 Bh3")  # h3 is light; b8 is dark
        mark_moved(piece_at(game, "b7"))
        play(game, "b8=B")
        self.assertFalse(is_draw(game), "opposite-coloured bishops treated as a dead draw")


class FiftyMoveRuleTest(ChessTestCase):
    def material(self):
        game = position("Ke1 Ra1", "Ke8 Rh8")
        return game

    def test_ninety_nine_half_moves_is_not_a_draw(self):
        game = self.material()
        game.move_count = 99
        self.assertFalse(is_draw(game))

    def test_one_hundred_half_moves_is_a_draw(self):
        game = self.material()
        game.move_count = 100
        self.assertTrue(is_draw(game))

    def test_the_hundredth_quiet_move_triggers_it(self):
        game = self.material()
        game.move_count = 99
        play(game, "Ra2")
        self.assertTrue(is_draw(game))

    def test_a_capture_on_the_hundredth_move_prevents_it(self):
        game = position("Ke1 Ra1", "Ke8 Ra8 Rh8")
        game.move_count = 99
        play(game, "Rxa8+")
        self.assertFalse(is_draw(game))


class RepetitionCountTest(ChessTestCase):
    def test_two_occurrences_is_not_a_draw(self):
        game = position("Ke1 Ra1", "Ke8 Rh8")
        s = game.make_state()
        game.state_freq[s] = 2
        self.assertFalse(game.is_in_draw(s)[0])

    def test_three_occurrences_is_a_draw(self):
        game = position("Ke1 Ra1", "Ke8 Rh8")
        s = game.make_state()
        game.state_freq[s] = 3
        self.assertTrue(game.is_in_draw(s)[0])

    def test_is_in_draw_does_not_count_positions_itself(self):
        game = position("Ke1 Ra1", "Ke8 Rh8")
        s = game.make_state()
        game.is_in_draw(s)
        game.is_in_draw(s)
        self.assertEqual(game.state_freq[s], 0)

    def test_legal_move_search_does_not_count_positions(self):
        game = standard_game()
        game.generate_legal_moves(WHITE)
        self.assertEqual(sum(game.state_freq.values()), 0)


# --------------------------------------------------------------------------- #
#  game_loop: counting real positions and ending the game
# --------------------------------------------------------------------------- #

class ThreefoldRepetitionGameTest(ChessTestCase):
    def test_starting_position_three_times_ends_the_game(self):
        over, out = run_game(standard_game(), *KNIGHT_SHUFFLE, *KNIGHT_SHUFFLE)
        self.assertTrue(over, "game did not end after the start position occurred 3 times")
        self.assertIn("draw", out.lower())

    def test_starting_position_twice_does_not(self):
        over, _ = run_game(standard_game(), *KNIGHT_SHUFFLE)
        self.assertFalse(over)

    def test_game_continues_one_move_short_of_the_third_repetition(self):
        over, _ = run_game(standard_game(), *KNIGHT_SHUFFLE, *KNIGHT_SHUFFLE[:3])
        self.assertFalse(over)

    def test_a_later_position_three_times_ends_the_game(self):
        """The position after 1.e4 e5 occurs after moves 2, 6 and 10."""
        over, out = run_game(standard_game(), "e4", "e5", *KNIGHT_SHUFFLE, *KNIGHT_SHUFFLE)
        self.assertTrue(over, "the third occurrence of the position after 1.e4 e5 was missed")
        self.assertIn("draw", out.lower())

    def test_each_position_is_counted_once_per_occurrence(self):
        game = standard_game()
        run_game(game, "e4", "e5", *KNIGHT_SHUFFLE)
        after_e5 = play(standard_game(), "e4", "e5").make_state()
        self.assertEqual(game.state_freq[after_e5], 2)
        self.assertEqual(game.state_freq[standard_game().make_state()], 1)

    def test_rejected_input_does_not_count_as_a_repetition(self):
        over, _ = run_game(standard_game(), "Ke2", "xyz", "Qh5", "Nf3", "Nf6")
        self.assertFalse(over)

    def test_lost_castling_rights_make_it_a_new_position(self):
        """After the king walk the board matches the one after 1.e4 e5, but rights differ."""
        moves = ("e4", "e5", "Ke2", "Ke7", "Ke1", "Ke8", "Ke2", "Ke7", "Ke1", "Ke8")
        over, _ = run_game(standard_game(), *moves)
        self.assertFalse(over)

    def test_perpetual_check_is_a_draw(self):
        """Qe5+ Kg8 Qd5+ Kh8, repeated from Qd4: the first position to occur a third
        time is the one after Qe5+ (moves 1, 5, 9), with Black in check."""
        game = position("Ka1 Qd4", "Kh8 h7")
        moves = ("Qe5+", "Kg8", "Qd5+", "Kh8") * 2 + ("Qe5+",)
        over, out = run_game(game, *moves)
        self.assertTrue(over, "threefold repetition while in check was not declared a draw")
        self.assertIn("draw", out.lower())

    def test_a_repeated_position_with_the_side_to_move_in_check_is_a_draw(self):
        """Isolates the game_loop branch order from the counting: the count is seeded."""
        game = position("Ka1 Qe5", "Kh8 h7", turn=BLACK)
        self.assertTrue(game.is_in_check(BLACK))
        game.state_freq[game.make_state()] = 2  # start_game adds the third
        over, out = run_game(game)
        self.assertTrue(over, "the 'in check' branch hid the repetition draw")
        self.assertIn("draw", out.lower())


class OtherDrawsInTheGameLoopTest(ChessTestCase):
    def test_bare_kings_end_the_game_immediately(self):
        over, out = run_game(position("Ke1", "Ke8"))
        self.assertTrue(over)
        self.assertIn("draw", out.lower())

    def test_capturing_down_to_bare_kings_ends_the_game(self):
        over, out = run_game(position("Kc1", "Kh8 Rd2"), "Kxd2")
        self.assertTrue(over, "K vs K after a capture was not detected")
        self.assertIn("draw", out.lower())

    def test_fifty_move_rule_ends_the_game(self):
        game = position("Ke1 Ra1", "Ke8 Rh8")
        game.move_count = 99
        over, out = run_game(game, "Ra2")
        self.assertTrue(over)
        self.assertIn("draw", out.lower())

    def test_checkmate_on_the_hundredth_half_move_is_still_mate(self):
        game = position("Kg1 Ra1", "Kg8 f7 g7 h7")
        for square in ("f7", "g7", "h7"):
            mark_moved(piece_at(game, square))
        game.move_count = 99
        over, out = run_game(game, "Ra8#")
        self.assertTrue(over)
        self.assertIn("checkmate", out.lower())
        self.assertNotIn("draw", out.lower())

    def test_a_normal_game_is_not_a_draw(self):
        over, _ = run_game(standard_game(), "e4", "e5", "Nf3", "Nc6", "Bb5", "a6")
        self.assertFalse(over)


if __name__ == "__main__":
    unittest.main()
