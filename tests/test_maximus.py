"""Maximus: the minimax search, its alpha-beta pruning, and what it can see.

Pruning must never change the answer, only the work.  ``FullMinimax`` runs the
same search with the window held wide open, so nothing is ever cut; it is the
reference that the pruned search is compared against.  ``CountingMaximus``
counts how many positions a search visits.

The positions are small endgames so a full-width search stays quick.
"""

import random
import unittest
from unittest import mock

from bot import Maximus
from piece import Queen
from tests.helpers import (
    BLACK,
    WHITE,
    ChessTestCase,
    board_snapshot,
    position,
    square_name,
    standard_game,
)

INF = 10_000_000
MATE = 99999

# A spread of small positions: material to win, material to lose, quiet play.
POSITIONS = {
    "hanging queen": (("Ke1 Rd1 a2", "Ke8 Qd5 h7"), WHITE),
    "defended rook": (("Kg1 Qa4 f2 g2", "Kg8 Rd7 Rd8 g7"), WHITE),
    "knight fork": (("Ke1 Nc3 a2 b2", "Ke8 Qd8 Ra8 h7"), WHITE),
    "pawn race": (("Kb1 a4 h4", "Kg8 c5 g6"), BLACK),
    "rook endgame": (("Kc2 Rd1 a3 f3", "Kf7 Re8 b5 g6"), WHITE),
}


class FullMinimax(Maximus):
    """Maximus with pruning switched off: every node gets an infinite window."""

    def minimax(self, topcolor, color, game, depth, alpha, beta):
        return super().minimax(topcolor, color, game, depth, -INF, INF)


class CountingMixin:
    nodes = 0

    def minimax(self, *args):
        self.nodes += 1
        return super().minimax(*args)


class CountingMaximus(CountingMixin, Maximus):
    pass


class CountingFullMinimax(CountingMixin, FullMinimax):
    pass


def build(name):
    (white, black), turn = POSITIONS[name]
    return position(white, black, turn=turn), turn


def search(bot, game):
    """Run the bot's root search; returns (score, move)."""
    with mock.patch("builtins.print"):
        return bot.minimax(bot.color, bot.color, game, 0, -INF, INF)


def true_values(game, color, depth):
    """Exact minimax value of every root move, from the unpruned search."""
    ref = FullMinimax("Ref", color, depth=depth)
    values = {}
    for m in game.generate_legal_moves(color):
        game.apply_move(m)
        values[m.key()] = ref.minimax(color, game.enemy_color(color), game, 1, -INF, INF)[0]
        game.undo_move(m)
    return values


def snapshot(game):
    return (
        board_snapshot(game),
        list(game.pieces),
        list(game.graveyard),
        list(game.moves),
        game.move_count,
        [(p, p.tile, list(p.past_tiles)) for p in game.pieces],
    )


def squares_of(m):
    return square_name(m.origin), square_name(m.destination)


# --------------------------------------------------------------------------- #
#  Pruning must not change the result
# --------------------------------------------------------------------------- #

class PruningCorrectnessTest(ChessTestCase):
    def test_root_score_matches_unpruned_search(self):
        for name in POSITIONS:
            for depth in (1, 2, 3):
                with self.subTest(position=name, depth=depth):
                    game, turn = build(name)
                    pruned, _ = search(Maximus("Max", turn, depth=depth), game)
                    full, _ = search(FullMinimax("Ref", turn, depth=depth), game)
                    self.assertEqual(pruned, full)

    def test_root_score_matches_from_the_opening(self):
        for depth in (1, 2, 3):
            with self.subTest(depth=depth):
                pruned, _ = search(Maximus("Max", WHITE, depth=depth), standard_game())
                full, _ = search(FullMinimax("Ref", WHITE, depth=depth), standard_game())
                self.assertEqual(pruned, full)

    @unittest.expectedFailure
    def test_takes_the_free_queen_at_depth_three(self):
        """KNOWN BUG: pruned moves join the random tie-break (see the next test).

        Rxd5 is searched first and sets alpha to 9.  For a3, Black's first
        reply scores 9, so the search cuts off and reports 9: a bound, not a3's
        real value of 0.  That ties Rxd5, a3 joins ``best_moves``, and
        ``random.choice`` sometimes plays it.
        """
        game, turn = build("hanging queen")
        for seed in range(15):
            random.seed(seed)
            score, m = search(Maximus("Max", turn, depth=3), game)
            self.assertEqual(squares_of(m), ("d1", "d5"), f"seed {seed}: played {m!r}")

    @unittest.expectedFailure
    def test_chosen_move_really_has_the_reported_score(self):
        """KNOWN BUG: the move picked must be one of the truly best moves.

        With pruning, a move that is cut off returns a bound, not its value.
        If that bound ties the best score so far, the move must not join the
        list of best moves that the bot picks from at random.  Fix: add a move
        to ``best_moves`` on a tie only while the window is still open
        (``score < beta`` at a max node, ``score > alpha`` at a min node, using
        the window the node started with), or drop the random tie-break.
        """
        for name in POSITIONS:
            for depth in (2, 3):
                game, turn = build(name)
                values = true_values(game, turn, depth)
                best = max(values.values())
                for seed in range(6):
                    with self.subTest(position=name, depth=depth, seed=seed):
                        random.seed(seed)
                        score, m = search(Maximus("Max", turn, depth=depth), game)
                        self.assertEqual(score, best)
                        self.assertEqual(
                            values[m.key()], best,
                            f"picked {m!r} worth {values[m.key()]}, best is {best}",
                        )


# --------------------------------------------------------------------------- #
#  Pruning must actually cut work
# --------------------------------------------------------------------------- #

class PruningEfficiencyTest(ChessTestCase):
    def nodes(self, cls, game, color, depth):
        bot = cls("Bot", color, depth=depth)
        search(bot, game)
        return bot.nodes

    def test_pruning_visits_fewer_nodes_at_depth_three(self):
        for name in POSITIONS:
            with self.subTest(position=name):
                game, turn = build(name)
                pruned = self.nodes(CountingMaximus, game, turn, 3)
                full = self.nodes(CountingFullMinimax, game, turn, 3)
                self.assertLess(pruned, full)

    def test_depth_one_has_nothing_to_prune(self):
        game, turn = build("rook endgame")
        self.assertEqual(
            self.nodes(CountingMaximus, game, turn, 1),
            self.nodes(CountingFullMinimax, game, turn, 1),
        )

    def test_depth_one_visits_root_plus_one_node_per_move(self):
        game, turn = build("rook endgame")
        n_moves = len(game.generate_legal_moves(turn))
        self.assertEqual(self.nodes(CountingMaximus, game, turn, 1), n_moves + 1)


# --------------------------------------------------------------------------- #
#  Tactics within the horizon
# --------------------------------------------------------------------------- #

class TacticsTest(ChessTestCase):
    def choose(self, game, color, depth):
        bot = Maximus("Max", color, depth=depth)
        with mock.patch("builtins.print"):
            return bot.choose_move(game)

    def test_takes_a_hanging_queen(self):
        game, turn = build("hanging queen")
        self.assertEqual(squares_of(self.choose(game, turn, 1)), ("d1", "d5"))

    def test_black_takes_a_hanging_queen(self):
        game = position("Ke1 Qd4 a2", "Ke8 Rd8 h7", turn=BLACK)
        self.assertEqual(squares_of(self.choose(game, BLACK, 1)), ("d8", "d4"))

    def test_depth_one_grabs_a_defended_rook(self):
        game, turn = build("defended rook")
        self.assertEqual(squares_of(self.choose(game, turn, 1)), ("a4", "d7"))

    def test_depth_two_sees_the_recapture(self):
        game, turn = build("defended rook")
        for depth in (2, 3):
            with self.subTest(depth=depth):
                self.assertNotEqual(squares_of(self.choose(game, turn, depth)), ("a4", "d7"))

    def test_moves_an_attacked_queen_to_safety(self):
        # Rd8 attacks Qd4; Qxd8+ is free, and anything else must leave the d-file.
        game = position("Kg1 Qd4 g2", "Kg8 Rd8 g7")
        score, _ = search(Maximus("Max", WHITE, depth=2), game)
        self.assertEqual(score, 5)

    def queen_up(self):
        """Kc7 Qd4 vs Ka8, with Black's queen in the graveyard.

        The score counts only the graveyard, so the lost queen has to be there
        for being ahead to show.  Qb6 is stalemate.
        """
        game = position("Kc7 Qd4", "Ka8")
        game.graveyard.append(Queen(BLACK, None))
        return game

    def assertAvoidsStalemate(self, depth):
        game = self.queen_up()
        for seed in range(10):
            random.seed(seed)
            m = self.choose(game, WHITE, depth)
            self.assertNotEqual(squares_of(m), ("d4", "b6"), f"seed {seed} stalemated")

    def test_avoids_stalemating_when_ahead(self):
        for depth in (2, 3):
            with self.subTest(depth=depth):
                self.assertAvoidsStalemate(depth)

    @unittest.expectedFailure
    def test_avoids_stalemating_when_ahead_at_depth_one(self):
        """KNOWN BUG: same root cause as ``test_sees_being_mated_on_the_last_ply``.

        A position on the last ply is scored on material without asking
        whether the game is over, so at depth 1 stalemate scores +9 too.
        """
        game = self.queen_up()
        stalemate = next(
            m for m in game.generate_legal_moves(WHITE) if squares_of(m) == ("d4", "b6")
        )
        self.assertEqual(true_values(game, WHITE, 1)[stalemate.key()], 0)

    def test_finds_mate_in_one_at_depth_three(self):
        game = position("Kg1 Ra1 f2 g2 h2", "Kg8 f7 g7 h7")
        score, m = search(Maximus("Max", WHITE, depth=3), game)
        self.assertEqual(score, MATE)

    @unittest.expectedFailure
    def test_sees_being_mated_on_the_last_ply(self):
        """KNOWN BUG: the horizon check runs before the game-over check.

        At ``depth == self.depth`` the search returns material without asking
        whether the side to move is mated.  At depth 2 the last ply is the
        opponent's reply, so a move that allows mate in one scores 0, not -MATE.
        """
        game = position("Kg1 f2 g2 h2 Nb1", "Kg8 Re8 f7 g7 h7")
        knight_move = next(
            m for m in game.generate_legal_moves(WHITE) if squares_of(m) == ("b1", "c3")
        )
        values = true_values(game, WHITE, 2)
        self.assertEqual(values[knight_move.key()], -MATE)

    @unittest.expectedFailure
    def test_prefers_the_faster_mate(self):
        """KNOWN BUG: every mate scores the same, whatever its distance.

        With a mate in one on the board, a depth-4 search also sees mates in
        two, all worth MATE, and picks among them at random.  Scoring a mate
        as ``MATE - depth`` would make the quickest one strictly best.
        """
        game = position("Kg1 Ra1 f2 g2 h2", "Kg8 f7 g7 h7")
        picks = set()
        for seed in range(6):
            random.seed(seed)
            picks.add(squares_of(self.choose(game, WHITE, 4)))
        self.assertEqual(picks, {("a1", "a8")})


# --------------------------------------------------------------------------- #
#  The search leaves the game as it found it
# --------------------------------------------------------------------------- #

class SearchIsolationTest(ChessTestCase):
    def test_search_restores_every_position(self):
        for name in POSITIONS:
            with self.subTest(position=name):
                game, turn = build(name)
                before = snapshot(game)
                search(Maximus("Max", turn, depth=3), game)
                self.assertEqual(snapshot(game), before)

    def test_search_restores_the_opening(self):
        game = standard_game()
        before = snapshot(game)
        search(Maximus("Max", WHITE, depth=3), game)
        self.assertEqual(snapshot(game), before)

    def test_score_is_from_the_bots_point_of_view(self):
        game, _ = build("hanging queen")
        white_score, _ = search(Maximus("W", WHITE, depth=1), game)
        self.assertEqual(white_score, 9)
        game = position("Ke1 Qd4 a2", "Ke8 Rd8 h7", turn=BLACK)
        black_score, _ = search(Maximus("B", BLACK, depth=1), game)
        self.assertEqual(black_score, 9)


if __name__ == "__main__":
    unittest.main()
