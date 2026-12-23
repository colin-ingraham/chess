"""The random move bot: what ``RandomMoveBot.choose_move`` returns, and how
``game_loop`` hands it the turn.

Three layers, tested separately:

* ``choose_move`` on its own - it must pick from ``generate_legal_moves`` for
  its own colour, leave the position untouched, and actually be random.
* ``choose_move`` + ``apply_move`` - whatever it picks must apply cleanly,
  including checks, pins and promotions where only a few moves are legal.
* ``game_loop`` - a bot takes its turn without ``input()``, alternates with a
  human, and bot-vs-bot games run to a finish.
"""

import random
import unittest
from unittest import mock

import game as game_module
from bot import Bot, RandomMoveBot
from move import CASTLE
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    mark_moved,
    piece_at,
    position,
    set_turn,
    square_name,
    standard_game,
)

SEEDS = range(20)
GAME_SEEDS = range(3)
MAX_GAME_PLIES = 2000  # far above what the 50-move rule allows a random game to reach
GAME_END_MESSAGES = ("Checkmate!", "Stalemate draw!", "Draw!")


def state(game):
    """Everything about the position that choosing a move must leave untouched."""
    return {
        "squares": board_snapshot(game),
        "pieces": list(game.pieces),
        "graveyard": list(game.graveyard),
        "history": {piece: list(piece.past_tiles) for piece in game.pieces},
        "moves": list(game.moves),
        "move_count": game.move_count,
    }


def keys(moves):
    return {m.key() for m in moves}


def with_bots(game, white_bot=True, black_bot=True):
    """Swap either or both players of a headless game for a RandomMoveBot."""
    if white_bot:
        game.player1 = RandomMoveBot("WhiteBot", WHITE)
    if black_bot:
        game.player2 = RandomMoveBot("BlackBot", BLACK)
    game.current_player = game.player1
    return game


class ScriptExhausted(Exception):
    """Raised when ``game_loop`` asks a human for a move after the script ran out."""


class PlyLimit(Exception):
    """Raised when a bot game runs past ``MAX_GAME_PLIES``."""


def run_loop(game, *human_moves, ply_limit=MAX_GAME_PLIES):
    """Run ``start_game`` silently until the game ends, a human runs out of moves,
    or ``ply_limit`` moves have been applied.  Returns the printed text."""
    script = iter(human_moves)
    printed = []
    real_apply = game.apply_move

    def fake_input(prompt=""):
        try:
            return next(script)
        except StopIteration:
            raise ScriptExhausted from None

    def counting_apply(move):
        if len(game.moves) >= ply_limit:
            raise PlyLimit
        return real_apply(move)

    with mock.patch("builtins.input", fake_input), \
         mock.patch("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a)))), \
         mock.patch.object(game_module.time, "sleep", lambda s: None), \
         mock.patch.object(game.board, "print_board", lambda *a, **k: None), \
         mock.patch.object(game, "apply_move", counting_apply):
        try:
            game.start_game()
        except (ScriptExhausted, PlyLimit):
            pass
    return "\n".join(printed)


# --------------------------------------------------------------------------- #
#  Construction
# --------------------------------------------------------------------------- #

class BotConstructionTest(unittest.TestCase):
    def test_keeps_name_and_color(self):
        bot = RandomMoveBot("Robo", BLACK)
        self.assertEqual((bot.name, bot.color), ("Robo", BLACK))

    def test_is_a_bot(self):
        # game_loop recognises bots with isinstance(..., Bot)
        self.assertIsInstance(RandomMoveBot("Robo", WHITE), Bot)
        self.assertIs(game_module.Bot, Bot)


# --------------------------------------------------------------------------- #
#  choose_move on its own
# --------------------------------------------------------------------------- #

class ChooseMoveTest(ChessTestCase):
    def test_opening_choice_is_legal_for_white(self):
        game = standard_game()
        bot = RandomMoveBot("Bot", WHITE)
        legal = keys(game.generate_legal_moves(WHITE))
        for seed in SEEDS:
            random.seed(seed)
            self.assertIn(bot.choose_move(game).key(), legal)

    def test_opening_choice_is_legal_for_black(self):
        game = standard_game()
        set_turn(game, BLACK)
        bot = RandomMoveBot("Bot", BLACK)
        legal = keys(game.generate_legal_moves(BLACK))
        for seed in SEEDS:
            random.seed(seed)
            self.assertIn(bot.choose_move(game).key(), legal)

    def test_moves_only_its_own_pieces(self):
        game = standard_game()
        for color in (WHITE, BLACK):
            bot = RandomMoveBot("Bot", color)
            for seed in SEEDS:
                random.seed(seed)
                self.assertEqual(bot.choose_move(game).piece.color, color)

    def test_uses_its_own_color_not_the_side_to_move(self):
        game = standard_game()  # White to move
        bot = RandomMoveBot("Bot", BLACK)
        random.seed(0)
        self.assertIn(bot.choose_move(game).key(), keys(game.generate_legal_moves(BLACK)))

    def test_picks_with_random_choice_over_all_legal_moves(self):
        game = standard_game()
        bot = RandomMoveBot("Bot", WHITE)
        with mock.patch("bot.random.choice", side_effect=lambda seq: seq[-1]) as choice:
            picked = bot.choose_move(game)
        choice.assert_called_once()
        offered = choice.call_args.args[0]
        self.assertEqual(keys(offered), keys(game.generate_legal_moves(WHITE)))
        self.assertEqual(len(offered), 20)
        self.assertIs(picked, offered[-1])

    def test_choices_vary(self):
        game = standard_game()
        bot = RandomMoveBot("Bot", WHITE)
        picks = set()
        for seed in SEEDS:
            random.seed(seed)
            picks.add(bot.choose_move(game).key())
        self.assertGreater(len(picks), 5)

    def test_same_seed_gives_same_choice(self):
        game = standard_game()
        bot = RandomMoveBot("Bot", WHITE)
        random.seed(42)
        first = bot.choose_move(game).key()
        random.seed(42)
        self.assertEqual(bot.choose_move(game).key(), first)

    def test_choosing_leaves_the_position_untouched(self):
        game = standard_game()
        before = state(game)
        bot = RandomMoveBot("Bot", WHITE)
        for seed in SEEDS:
            random.seed(seed)
            bot.choose_move(game)
        self.assertEqual(state(game), before)


# --------------------------------------------------------------------------- #
#  Restricted positions: the choice must still be legal and must apply
# --------------------------------------------------------------------------- #

class RestrictedChoiceTest(ChessTestCase):
    def choices(self, game, color):
        bot = RandomMoveBot("Bot", color)
        picked = set()
        for seed in SEEDS:
            random.seed(seed)
            m = bot.choose_move(game)
            picked.add((square_name(m.origin), square_name(m.destination), m.promotion_type))
        return picked

    def test_only_legal_move_is_always_chosen(self):
        # Black king in the corner, attacked by the rook on a8: only Kh7 escapes.
        game = position("Kg1 Ra8 Qe6", "Kh8 g7", turn=BLACK)
        self.assertEqual(len(game.generate_legal_moves(BLACK)), 1)
        self.assertEqual(self.choices(game, BLACK), {("h8", "h7", None)})

    def test_escapes_check(self):
        game = position("Ke1 Re2", "Ke8 Nb8 Ra8", turn=BLACK)
        self.assertTrue(game.is_in_check(BLACK))
        bot = RandomMoveBot("Bot", BLACK)
        for seed in SEEDS:
            random.seed(seed)
            m = bot.choose_move(game)
            self.assertTrue(game.apply_move(m))
            self.assertFalse(game.is_in_check(BLACK), f"{m!r} left Black in check")
            game.undo_move(m)

    def test_never_moves_a_pinned_piece_off_the_pin(self):
        # The knight on e2 is pinned to the king by the rook on e8.
        game = position("Ke1 Ne2 a2", "Ke8 Re7", turn=WHITE)
        picks = self.choices(game, WHITE)
        self.assertFalse(any(origin == "e2" for origin, _, _ in picks), picks)

    def test_promotion_choice_applies(self):
        # Every move the pawn on e7 can make is a promotion.
        game = position("Ka1 e7", "Kh8", turn=WHITE)
        mark_moved(piece_at(game, "e7"))
        bot = RandomMoveBot("Bot", WHITE)
        promoted = set()
        for seed in range(40):
            random.seed(seed)
            m = bot.choose_move(game)
            if m.piece.name != "Pawn":
                continue
            self.assertIsNotNone(m.promotion_type)
            self.assertTrue(game.apply_move(m))
            promoted.add(piece_at(game, "e8").name)
            game.undo_move(m)
            self.assertOccupied(game, "e7", "Pawn", WHITE)
        self.assertTrue(promoted, "the bot never chose the promotion")

    def test_chosen_moves_apply_through_apply_move(self):
        game = standard_game()
        bot = RandomMoveBot("Bot", WHITE)
        for seed in SEEDS:
            random.seed(seed)
            m = bot.choose_move(game)
            self.assertTrue(game.apply_move(m), f"apply_move rejected {m!r}")
            game.undo_move(m)

    def test_castling_is_among_the_choices(self):
        for color, white, black in (
            (WHITE, "Ke1 Rh1 Ra1 a2", "Ke8 a7"),
            (BLACK, "Ke1 a2", "Ke8 Rh8 Ra8 a7"),
        ):
            with self.subTest(color=color):
                game = position(white, black, turn=WHITE)  # Black asks out of turn
                bot = RandomMoveBot("Bot", color)
                with mock.patch("bot.random.choice", side_effect=lambda seq: seq[0]) as choice:
                    bot.choose_move(game)
                castles = {square_name(m.destination)
                           for m in choice.call_args.args[0] if m.kind == CASTLE}
                rank = "1" if color == WHITE else "8"
                self.assertEqual(castles, {"g" + rank, "c" + rank})

    def test_chosen_castle_applies_and_undoes(self):
        game = position("Ke1 Rh1 a2", "Ke8 a7")
        before = state(game)
        bot = RandomMoveBot("Bot", WHITE)
        with mock.patch("bot.random.choice",
                        side_effect=lambda seq: next(m for m in seq if m.kind == CASTLE)):
            m = bot.choose_move(game)
        self.assertTrue(game.apply_move(m))
        self.assertOccupied(game, "g1", "King", WHITE)
        self.assertOccupied(game, "f1", "Rook", WHITE)
        game.undo_move(m)
        self.assertEqual(state(game), before)


# --------------------------------------------------------------------------- #
#  game_loop with bots
# --------------------------------------------------------------------------- #

class BotInGameLoopTest(ChessTestCase):
    def test_bot_does_not_ask_for_input(self):
        game = with_bots(standard_game())
        random.seed(0)
        with mock.patch("builtins.input", side_effect=AssertionError("bot asked for input")):
            run_loop(game, ply_limit=10)
        self.assertEqual(len(game.moves), 10)

    def test_bot_replies_to_a_human(self):
        game = with_bots(standard_game(), white_bot=False)
        random.seed(0)
        run_loop(game, "e4")
        self.assertEqual(len(game.moves), 2)
        self.assertEqual(game.moves[0].piece.color, WHITE)
        self.assertEqual(game.moves[1].piece.color, BLACK)
        self.assertIs(game.current_player, game.player1)

    def test_bot_opens_against_a_human(self):
        game = with_bots(standard_game(), black_bot=False)
        random.seed(0)
        run_loop(game, "e5")
        # bot opens, human replies, bot moves again before input is asked for
        self.assertEqual([m.piece.color for m in game.moves], [WHITE, BLACK, WHITE])
        self.assertEqual(square_name(game.moves[1].destination), "e5")

    def test_turns_alternate_between_bots(self):
        game = with_bots(standard_game())
        random.seed(1)
        run_loop(game, ply_limit=30)
        colors = [m.piece.color for m in game.moves]
        self.assertEqual(colors, [WHITE, BLACK] * 15)

    def test_mated_bot_ends_the_game_without_choosing(self):
        game = with_bots(position("Kg1 Ra8 f2 g2 h2", "Kg8 f7 g7 h7", turn=BLACK))
        set_turn(game, BLACK)
        with mock.patch.object(RandomMoveBot, "choose_move", side_effect=AssertionError):
            printed = run_loop(game)
        self.assertTrue(game.game_over)
        self.assertIn("Checkmate! White wins!", printed)

    def test_bot_games_finish(self):
        for seed in GAME_SEEDS:
            with self.subTest(seed=seed):
                game = with_bots(standard_game())
                random.seed(seed)
                printed = run_loop(game)
                self.assertTrue(game.game_over, f"no result after {len(game.moves)} plies")
                self.assertTrue(any(msg in printed for msg in GAME_END_MESSAGES), printed[-200:])
                self.assertNotIn("Move not available", printed)


if __name__ == "__main__":
    unittest.main()
