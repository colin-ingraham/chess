"""Timing report for Maximus.  Not part of the unit test run (no ``test_`` prefix).

    python -m tests.bench_maximus            # depths 1-3, plus a game against RandomMoveBot
    python -m tests.bench_maximus --deep     # adds depth 4 (several minutes)
    python -m tests.bench_maximus --profile  # adds a cProfile breakdown of one depth-3 search
"""

import argparse
import cProfile
import io
import pstats
import random
import statistics
import time
from unittest import mock

from bot import Maximus, RandomMoveBot
from tests.helpers import WHITE, BLACK, play, position, standard_game
from tests.test_maximus import CountingFullMinimax, CountingMaximus, INF

ITALIAN = ("e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "O-O", "Nf6", "d3", "d6")
MAX_GAME_PLIES = 200


def opening():
    return standard_game()


def middlegame():
    return play(standard_game(), *ITALIAN)


def endgame():
    return position("Kc2 Rd1 a3 f3 g2", "Kf7 Re8 b5 g6 h7")


POSITIONS = {"opening": opening, "middlegame": middlegame, "endgame": endgame}


def timed_search(cls, game, color, depth):
    bot = cls("Bench", color, depth=depth)
    start = time.perf_counter()
    with mock.patch("builtins.print"):
        bot.minimax(color, color, game, 0, -INF, INF)
    return time.perf_counter() - start, bot.nodes


def depth_table(depths, with_full):
    print("\n== Search time per move ==")
    head = f"{'position':<11} {'depth':>5} {'moves':>5} {'time (s)':>9} {'nodes':>8} {'nodes/s':>8}"
    if with_full:
        head += f" {'no-prune s':>10} {'no-prune n':>10} {'nodes cut':>9} {'speedup':>7}"
    print(head)
    for name, make in POSITIONS.items():
        game = make()
        color = game.current_player.color
        n_moves = len(game.generate_legal_moves(color))
        for depth in depths:
            secs, nodes = timed_search(CountingMaximus, game, color, depth)
            row = f"{name:<11} {depth:>5} {n_moves:>5} {secs:>9.3f} {nodes:>8} {nodes / secs:>8.0f}"
            if with_full and depth <= 3:
                fsecs, fnodes = timed_search(CountingFullMinimax, game, color, depth)
                row += (f" {fsecs:>10.3f} {fnodes:>10} {1 - nodes / fnodes:>8.0%}"
                        f" {fsecs / secs:>6.1f}x")
            print(row, flush=True)


def play_game(depth, seed):
    random.seed(seed)
    game = standard_game()
    bots = {WHITE: Maximus("Max", WHITE, depth=depth), BLACK: RandomMoveBot("Rand", BLACK)}
    game.player1, game.player2 = bots[WHITE], bots[BLACK]
    game.current_player = game.player1
    game.state_freq[game.make_state()] += 1
    think = []
    reason = winner = None
    for _ in range(MAX_GAME_PLIES):
        color = game.current_player.color
        reason, winner = game.is_game_over(game.generate_legal_moves(color), color)
        if reason:
            break
        start = time.perf_counter()
        with mock.patch("builtins.print"):
            m = game.current_player.choose_move(game)
        if color == WHITE:
            think.append(time.perf_counter() - start)
        game.apply_move(m)
        game.current_player = game.player2 if game.current_player is game.player1 else game.player1
        game.state_freq[game.make_state()] += 1
    result = f"{reason}, {winner.color} wins" if winner else (reason or f"unfinished after {MAX_GAME_PLIES} plies")
    return result, len(game.moves), think


def game_report(depth, games):
    print(f"\n== Maximus (depth {depth}, White) vs RandomMoveBot: {games} games ==")
    all_think = []
    for seed in range(games):
        start = time.perf_counter()
        result, plies, think = play_game(depth, seed)
        all_think += think
        print(f"seed {seed}: {result:<32} {plies:>3} plies  {time.perf_counter() - start:6.1f}s total"
              f"  per move avg {statistics.mean(think):.3f}s  max {max(think):.3f}s", flush=True)
    all_think.sort()
    p95 = all_think[int(0.95 * (len(all_think) - 1))]
    print(f"all Maximus moves: n={len(all_think)} median {statistics.median(all_think):.3f}s"
          f"  p95 {p95:.3f}s  max {all_think[-1]:.3f}s")


def profile_report():
    print("\n== cProfile: one depth-3 search from the middlegame (top 12 by cumulative time) ==")
    game = middlegame()
    bot = Maximus("Prof", game.current_player.color, depth=3)
    prof = cProfile.Profile()
    with mock.patch("builtins.print"):
        prof.runcall(bot.minimax, bot.color, bot.color, game, 0, -INF, INF)
    out = io.StringIO()
    pstats.Stats(prof, stream=out).sort_stats("cumulative").print_stats(12)
    print("\n".join(line for line in out.getvalue().splitlines() if line.strip())[-2500:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deep", action="store_true", help="include depth 4")
    parser.add_argument("--profile", action="store_true", help="include a cProfile breakdown")
    parser.add_argument("--games", type=int, default=3)
    parser.add_argument("--game-depth", type=int, default=3)
    args = parser.parse_args()

    depth_table([1, 2, 3] + ([4] if args.deep else []), with_full=True)
    if args.profile:
        profile_report()
    if args.games:
        game_report(args.game_depth, args.games)


if __name__ == "__main__":
    main()
