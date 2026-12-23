"""Shared test helpers for building headless games and positions.

``Game.__init__`` sets up a full board, prints it, and then enters an
interactive ``game_loop`` that blocks on ``input()``.  None of that is usable
from a test, so the helpers here build a ``Game`` instance without running the
constructor and populate only the state the rules code actually reads:
``board``, ``pieces``, ``graveyard``, the two players and ``current_player``.

Moves enter the game in three layers, and the helpers mirror them:

* ``tokenize(notation)`` turns SAN text into a ``TokenMove`` (or ``None``);
* ``parse_move(token)`` resolves a token to one legal ``Move`` - or to the
  string ``"kingside"`` / ``"queenside"`` for castling - without touching the
  board;
* ``apply_move(move)`` applies a ``Move`` (castling included: ``parse_move``
  hands back a ``Castle`` record built by ``Game.castle``).

``submit(game, notation)`` runs all three the way the game loop does; ``play()``
drives ``submit``; ``move()`` goes straight to ``apply_move``.
"""

import os
import sys
import unittest
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from board import Board
from game import Game
from move import DOUBLE_PAWN_PUSH, QUIET, Move
from piece import Bishop, King, Knight, Pawn, Queen, Rook
from player import Player

# Piece letters follow standard algebraic notation; a bare square means a pawn.
PIECE_TYPES = {
    "K": King,
    "Q": Queen,
    "R": Rook,
    "B": Bishop,
    "N": Knight,
    "P": Pawn,
}

WHITE = "White"
BLACK = "Black"


def bare_game():
    """A ``Game`` with an empty board and no pieces, bypassing ``__init__``."""
    game = Game.__new__(Game)
    game.player1 = Player("WhitePlayer", WHITE)
    game.player2 = Player("BlackPlayer", BLACK)
    game.current_player = game.player1
    game.game_over = False
    game.show_board = False
    game.board = Board()
    game.pieces = []
    game.whites = []
    game.blacks = []
    game.graveyard = []
    game.moves = []
    game.move_count = 0
    game.prev_count = 0
    game.state_freq = defaultdict(int)
    return game


def standard_game():
    """A ``Game`` in the normal starting position, with no game loop running."""
    game = bare_game()
    game.setup_pieces()
    return game


def parse_placement(token):
    """Split a placement token such as ``"Qd1"`` or ``"e2"`` into (letter, square)."""
    if len(token) == 3:
        letter, square = token[0], token[1:]
    elif len(token) == 2:
        letter, square = "P", token
    else:
        raise ValueError(f"Malformed placement token: {token!r}")
    if letter not in PIECE_TYPES:
        raise ValueError(f"Unknown piece letter {letter!r} in {token!r}")
    return letter, square


def place(game, color, token):
    """Create one piece from a placement token and put it on the board."""
    letter, square = parse_placement(token)
    tile = square_tile(game, square)
    if tile is None:
        raise ValueError(f"Placement token {token!r} names a square off the board")
    if tile.piece is not None:
        raise ValueError(f"Two pieces placed on {square}")
    piece = PIECE_TYPES[letter](color, tile)
    tile.add_piece(piece)
    game.pieces.append(piece)
    return piece


def position(white, black, turn=WHITE):
    """Build a game from two space-separated placement strings.

    ``position("Ke1 Qd1 e2", "Ke8 Ra8")`` gives White a king, queen and pawn and
    Black a king and rook.  Both kings must be present: ``is_in_check`` looks the
    king up unconditionally and would raise without one.
    """
    game = bare_game()
    for token in white.split():
        place(game, WHITE, token)
    for token in black.split():
        place(game, BLACK, token)
    set_turn(game, turn)
    return game


def set_turn(game, color):
    game.current_player = game.player1 if game.player1.color == color else game.player2
    return game.current_player


def square_tile(game, square):
    """Look a tile up by name, e.g. ``"e4"``."""
    return game.board.get_tile(square[0], int(square[1:]))


def piece_at(game, square):
    tile = square_tile(game, square)
    return None if tile is None else tile.piece


def square_name(tile):
    return f"{tile.file}{tile.rank}"


def squares(moves):
    """Normalise a list of ``Move`` objects into a set of destination names."""
    return {square_name(m.destination) for m in moves}


def moves_from(game, square):
    """Square names a piece claims it can move to (pseudo-legal: pins ignored)."""
    piece = piece_at(game, square)
    if piece is None:
        raise AssertionError(f"No piece on {square}")
    return squares(piece.possible_moves(game.board))


def legal_moves_from(game, square):
    """Square names the piece on ``square`` may legally move to (pins applied)."""
    piece = piece_at(game, square)
    if piece is None:
        raise AssertionError(f"No piece on {square}")
    return squares(m for m in game.generate_legal_moves(piece.color) if m.piece is piece)


def has_legal_move(game, color):
    return len(game.generate_legal_moves(color)) > 0


class ChessTestCase(unittest.TestCase):
    """Base class adding assertions that report squares rather than objects."""

    def assertMovesEqual(self, game, square, expected):
        expected = set(expected.split()) if isinstance(expected, str) else set(expected)
        self.assertEqual(moves_from(game, square), expected)

    def assertOccupied(self, game, square, name, color):
        piece = piece_at(game, square)
        self.assertIsNotNone(piece, f"expected a piece on {square}, found none")
        self.assertEqual((piece.name, piece.color), (name, color))

    def assertEmpty(self, game, square):
        self.assertIsNone(piece_at(game, square), f"expected {square} to be empty")

    def assertCheckmate(self, game, color):
        self.assertTrue(game.is_in_check(color), f"{color} is not in check")
        self.assertFalse(
            has_legal_move(game, color), f"{color} still has a legal move"
        )

    def assertStalemate(self, game, color):
        self.assertFalse(game.is_in_check(color), f"{color} is in check")
        self.assertFalse(
            has_legal_move(game, color), f"{color} still has a legal move"
        )

    def assertPlayable(self, game, color):
        """In check or not, the side to move can still make some legal move."""
        self.assertTrue(
            has_legal_move(game, color), f"{color} has no legal move available"
        )


def mark_moved(piece):
    """Make a piece look like it has already moved.

    ``Pawn.possible_moves`` infers "has not moved yet" from
    ``len(past_tiles) == 1`` rather than from a flag, so a pawn dropped onto a
    non-home square by ``position()`` would still offer a double step.  Tests
    that need a pawn away from its home rank call this to fake the history.
    """
    piece.past_tiles.append(piece.tile)
    return piece


def submit(game, notation):
    """Enter one SAN move as the game loop does: tokenize, parse, apply.

    Returns True if the move was applied, False if it was unreadable, illegal
    or ambiguous.  Does not switch the side to move.
    """
    token = game.tokenize(notation)
    if not token:
        return False
    parsed = game.parse_move(token)
    if not parsed:
        return False
    return bool(game.apply_move(parsed))


def play(game, *moves):
    """Apply a sequence of SAN moves through ``submit``, alternating players
    as the game loop does.

    Raises ``AssertionError`` if a move is rejected, so a test failure points at
    the move that broke rather than at a later assertion.
    """
    for notation in moves:
        if not submit(game, notation):
            raise AssertionError(
                f"submit({notation!r}) rejected the move for {game.current_player.color}"
            )
        game.current_player = (
            game.player1 if game.current_player is game.player2 else game.player2
        )
    return game


def move(game, origin, destination):
    """Apply a raw board move with ``apply_move``, bypassing notation and legality.

    ``apply_move`` works out for itself whether the move is a capture, so the
    ``Move`` is built as QUIET and the returned record says what really happened.
    """
    origin_tile = square_tile(game, origin)
    target_tile = square_tile(game, destination)
    kind = QUIET
    if origin_tile.piece.name == "Pawn" and abs(target_tile.rank - origin_tile.rank) == 2:
        kind = DOUBLE_PAWN_PUSH  # mirror what Pawn.possible_moves labels a double step
    record = Move(origin_tile.piece, origin_tile, target_tile, kind)
    return game.apply_move(record)


def board_snapshot(game):
    """Which piece stands on every square, keyed by square name."""
    return {square_name(tile): tile.piece for row in game.board.board for tile in row}
