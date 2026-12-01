"""``Game.tokenize``: SAN text in, ``TokenMove`` (or ``None``) out.

The tokenizer only checks the *shape* of the notation.  Whether the move is
legal is ``parse_move``'s job, so nothing here needs a real position.
"""

import unittest

from tests.helpers import ChessTestCase, standard_game

EMPTY_FIELDS = {
    "piece": None,
    "destination": None,
    "origin_file": None,
    "origin_rank": None,
    "capture": None,
    "castle": None,
    "promotion": None,
    "check": None,
}


class TokenizeTest(ChessTestCase):
    def setUp(self):
        self.game = standard_game()

    def assertTokens(self, notation, **expected):
        token = self.game.tokenize(notation)
        self.assertIsNotNone(token, f"{notation!r} was not tokenized")
        self.assertEqual(vars(token), {**EMPTY_FIELDS, **expected}, notation)

    def assertNotTokenized(self, notation):
        self.assertIsNone(self.game.tokenize(notation), f"{notation!r} should not tokenize")


class PieceMoveTokenTest(TokenizeTest):
    def test_pawn_move_has_no_piece_letter(self):
        self.assertTokens("e4", destination="e4")

    def test_piece_letter_is_kept(self):
        for letter in "KQRBN":
            self.assertTokens(f"{letter}d4", piece=letter, destination="d4")

    def test_corner_squares(self):
        self.assertTokens("a1", destination="a1")
        self.assertTokens("Qh8", piece="Q", destination="h8")


class CaptureTokenTest(TokenizeTest):
    def test_pawn_capture_records_the_origin_file(self):
        self.assertTokens("exd5", destination="d5", origin_file="e", capture="x")

    def test_piece_capture(self):
        self.assertTokens("Nxe5", piece="N", destination="e5", capture="x")


class DisambiguationTokenTest(TokenizeTest):
    def test_origin_file(self):
        self.assertTokens("Ngf3", piece="N", destination="f3", origin_file="g")

    def test_origin_rank_is_kept_as_text(self):
        self.assertTokens("N1f3", piece="N", destination="f3", origin_rank="1")

    def test_full_origin_square(self):
        self.assertTokens("Qd1d4", piece="Q", destination="d4", origin_file="d", origin_rank="1")

    def test_long_algebraic_pawn_move(self):
        self.assertTokens("e2e4", destination="e4", origin_file="e", origin_rank="2")

    def test_disambiguated_capture(self):
        self.assertTokens(
            "Rd1xd8", piece="R", destination="d8", origin_file="d", origin_rank="1", capture="x"
        )


class SuffixTokenTest(TokenizeTest):
    def test_promotion_piece(self):
        for letter in "NRBQ":
            self.assertTokens(f"e8={letter}", destination="e8", promotion=letter)

    def test_capture_with_promotion_and_check(self):
        self.assertTokens(
            "dxe8=Q+", destination="e8", origin_file="d", capture="x", promotion="Q", check="+"
        )

    def test_check_and_mate_marks(self):
        self.assertTokens("Qh4#", piece="Q", destination="h4", check="#")
        self.assertTokens("e4+", destination="e4", check="+")


class CastlingTokenTest(TokenizeTest):
    def test_kingside_with_letter_o_or_zero(self):
        for notation in ("O-O", "0-0"):
            self.assertTokens(notation, piece="K", castle="kingside")

    def test_queenside_with_letter_o_or_zero(self):
        for notation in ("O-O-O", "0-0-0"):
            self.assertTokens(notation, piece="K", castle="queenside")

    def test_castling_has_no_destination_square(self):
        self.assertIsNone(self.game.tokenize("O-O").destination)

    def test_malformed_castling_is_rejected(self):
        for notation in ("o-o", "OO", "00", "O-O-O-O", "O-0", "O--O", "O-", "0-0-"):
            self.assertNotTokenized(notation)

    def test_castling_with_a_check_mark(self):
        """The mark is accepted; like every other check mark it is not verified."""
        for suffix in "+#":
            self.assertTokens(f"O-O{suffix}", piece="K", castle="kingside")
            self.assertTokens(f"0-0-0{suffix}", piece="K", castle="queenside")

    def test_castling_with_a_doubled_or_misplaced_mark_is_rejected(self):
        for notation in ("O-O++", "O-O+#", "+O-O", "O-+O"):
            self.assertNotTokenized(notation)


class RejectedNotationTest(TokenizeTest):
    def test_off_board_squares(self):
        for notation in ("e9", "e0", "i4", "Nz3"):
            self.assertNotTokenized(notation)

    def test_explicit_pawn_letter_is_not_san(self):
        self.assertNotTokenized("Pe4")

    def test_lowercase_piece_letter(self):
        self.assertNotTokenized("nf3")

    def test_piece_letter_without_a_square(self):
        self.assertNotTokenized("B")
        self.assertNotTokenized("Nf")

    def test_empty_and_whitespace_input(self):
        for notation in ("", " ", "e4 ", " e4"):
            self.assertNotTokenized(notation)

    def test_invalid_promotion_targets(self):
        self.assertNotTokenized("e8=K")
        self.assertNotTokenized("e8=P")
        self.assertNotTokenized("e8Q")

    def test_garbage(self):
        for notation in ("hello", "e4e5e6", "x", "++", "=Q"):
            self.assertNotTokenized(notation)


if __name__ == "__main__":
    unittest.main()
