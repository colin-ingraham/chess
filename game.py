from board import Board
from piece import *
from move import *
import time
import re

class Game:
    def __init__(self, player1, player2):
        self.player1 = player1
        self.player2 = player2
        self.current_player = self.player1
        self.game_over = False
        self.board = Board()
        self.pieces = []
        self.whites = []
        self.blacks = []
        self.graveyard = []
        self.setup_pieces()


    def start_game(self):
        self.board.print_board(self.graveyard, self.player1, self.player2)
        self.game_loop()

    def game_loop(self):
        while not self.game_over:
            check_symbol = ""
            in_check = self.is_in_check(self.current_player.color)
            legal_moves = self.generate_legal_moves(self.current_player.color)
            if in_check and len(legal_moves) > 0: # Player is in check
                check_symbol = "!X!"
            elif in_check and len(legal_moves) == 0: # Player is in checkmate
                self.game_over = True
                print(f"Checkmate! {self.enemy_color(self.current_player.color)} wins!")
                break
            elif not in_check and len(legal_moves) == 0: # Player is in stalemate
                self.game_over = True
                print("Stalemate draw! Game over.")
                break
            
            notation = input(f"\nNext Move ({self.current_player.color}) {check_symbol} :: ")
            if self.process_move(notation):
                time.sleep(0.25)
                self.board.print_board(self.graveyard, self.player1, self.player2)
                self.current_player = self.player1 if self.player1 != self.current_player else self.player2
            else:
                print("Move not available. Please try again.")

    def process_move(self, notation):
        # Tokenizes, parses, and applies the move
        token_move = self.tokenize(notation)
        if token_move:
            move = self.parse_move(token_move)
            if move == "kingside":
                return self.castle("kingside")
            elif move == "queenside":
                return self.castle("queenside")
            elif move:
                if self.apply_move(move):
                    return True
        return False

    def tokenize(self, notation): 
        # Takes a SAN notation and returns TokenMove object found in move.py
        castling = r"((?P<queenside>0-0-0|O-O-O)|(?P<kingside>0-0|O-O))(?P<check>[+#])?"
        move = r"(?P<piece>[KNRBQ])?(?P<origin_file>[a-h])?(?P<origin_rank>[1-8])?(?P<capture>x)?(?P<tile>[a-h][1-8])(?:=(?P<promotion>[NRBQ]))?(?P<check>[+#])?"
        c = re.fullmatch(castling, notation)
        if c:
            c_dict = c.groupdict()
            if c_dict["queenside"]:
                return TokenMove(piece="K", destination=None, castle="queenside")
            elif c_dict["kingside"]:
                return TokenMove(piece="K", destination=None, castle="kingside")
        else:
            m = re.fullmatch(move, notation)
            if m:
                m_dict = m.groupdict()
                return TokenMove(piece=m_dict["piece"], destination=m_dict["tile"], 
                                 origin_file = m_dict["origin_file"], origin_rank = m_dict["origin_rank"],
                                 capture = m_dict["capture"], promotion= m_dict["promotion"], check = m_dict["check"])
            else:
                return None

    def parse_move(self, tm):
        names = {"N": "Knight", "Q": "Queen", "K": "King", "B": "Bishop", "R": "Rook", "P": "Pawn"} 
        destination = tm.destination
        if tm.piece is None: # Pawn movement
            tm.piece = "P"
        piece = names[tm.piece]
        if destination is None: # Invalid or Castle Movement
            if tm.castle != None:
                return tm.castle
            else:
                return None
        target = self.board.get_tile(destination[0], int(destination[1]))
        legal_moves = self.generate_legal_moves(self.current_player.color)
        matches = [m for m in legal_moves if m.piece.name == piece and m.destination is target 
                   and (tm.origin_file == None or m.origin.file == tm.origin_file) 
                   and (tm.origin_rank == None or m.origin.rank == int(tm.origin_rank))
                   and (tm.promotion == None or m.promotion_type == names[tm.promotion])]
        if len(matches) != 1:
            return None # 0 = illegal, >1 = ambigious notation
        return matches[0]
       
    def move_piece(self, standing_tile, target_tile): # A deprecated function for moving a piece
        #print(f"Moving from {standing_tile.file}{standing_tile.rank} to {target_tile.file}{target_tile.rank}")
        if target_tile.piece:
            move = Move(standing_tile.piece, standing_tile, target_tile, "CAPTURE", target_tile.piece, self.pieces.index(target_tile.piece), target_tile)
        else:
            move = Move(standing_tile.piece, standing_tile, target_tile, "QUIET")

        move.origin.remove_piece()
        if move.kind == "CAPTURE":
            self.destroy_piece(move.destination.piece)
        move.destination.add_piece(move.piece)
        move.piece.update_position(move.destination)
        return move

    def apply_move(self, move): # The preferred method for moving a piece.
        target = move.destination.piece
        if target is not None and move.kind != EN_PASSANT:
            move.captured = target
            move.captured_index = self.pieces.index(target)
            move.captured_tile = move.destination
            move.kind = CAPTURE
        if move.kind == EN_PASSANT:
            move.captured_index = self.pieces.index(move.captured)
        move.origin.remove_piece()
        if move.captured is not None:
            self.destroy_piece(move.captured)
        move.destination.add_piece(move.piece)
        move.piece.update_position(move.destination)
        if move.kind == CASTLE:
            move.rook_origin.remove_piece()
            move.rook_destination.add_piece(move.rook_piece)
            move.rook_piece.update_position(move.rook_destination)
        if move.promotion_type:
            self.promote(move) 

        return move

    def castle(self, side): # Called whenever user Castles. Returns true when it succeeds
        # Must check no pieces between and that King & Rook has no previous moves And that King does not move to a threatened square

        if self.current_player.color == "Black":
            rank = 8
        else:
            rank = 1

        king_tile = self.board.get_tile("e", rank)
        if side == "kingside":
            king_destination = self.board.get_tile("g", rank)
            rook_tile = self.board.get_tile("h", rank)
            rook_destination = self.board.get_tile("f", rank)
            between = [king_destination, rook_destination]
        else:
            king_destination = self.board.get_tile("c", rank)
            rook_tile = self.board.get_tile("a", rank)
            rook_destination = self.board.get_tile("d", rank)
            between = [king_destination, rook_destination, self.board.get_tile("b", rank)]
        passthrough = [king_tile, king_destination, rook_destination]

        
        # Check 0 - King and Rook are proper pieces
        if king_tile.piece is None or king_tile.piece.name != "King" or king_tile.piece.color != self.current_player.color or rook_tile.piece is None or rook_tile.piece.name != "Rook" or rook_tile.piece.color != self.current_player.color:
            return False
        
        # Check 1 - King has not previously moved
        if len(king_tile.piece.past_tiles) != 1:
            return False

        # Check 2 - Rook has not previously moved
        if len(rook_tile.piece.past_tiles) != 1:
            return False

        # Check 3 - No Pieces between King & Rook
        for b in between:
            if b.piece != None:
                return False

        # Check 4 - King is not threatened
        for t in passthrough:
            if self.is_attacked(t, self.enemy_color(self.current_player.color)):
                return False

        # Apply move
        castle = Castle(king_tile.piece, king_tile, king_destination, CASTLE, rook_tile, rook_destination, rook_tile.piece)
        if self.apply_move(castle):
            return True
        else:
            return False

    def promote(self, move):
        # Replace Pawn with Promotion_Type piece
        pawn = move.piece
        p = move.promotion_type
        if p == "Queen":
            new_piece = Queen(pawn.color, move.destination)
        if p == "Rook":
            new_piece = Rook(pawn.color, move.destination)
        if p == "Bishop":
            new_piece = Bishop(pawn.color, move.destination)
        if p == "Knight":
            new_piece = Knight(pawn.color, move.destination)
        move.piece = new_piece
        move.promoted_piece = pawn
        move.destination.piece = move.piece

        for i in range(len(self.pieces)):
            if self.pieces[i] == pawn:
                self.pieces[i] = new_piece

            
    def undo_move(self, move):
        """ This function reverts the movement previously made with the apply_move function"""
        if move.promoted_piece:
            for i in range(len(self.pieces)):
                if self.pieces[i] == move.piece:
                    self.pieces[i] = move.promoted_piece
            move.piece = move.promoted_piece

        move.origin.add_piece(move.piece)
        move.piece.tile = move.origin
        move.piece.past_tiles.pop()
        move.captured_tile.add_piece(move.captured)
        if move.captured != None: 
            move.captured.tile = move.captured_tile
            self.pieces.insert(move.captured_index, move.captured)
            self.graveyard.remove(move.captured)
        if move.kind == CASTLE:
            move.rook_origin.add_piece(move.rook_piece)
            move.rook_piece.tile = move.rook_origin
            move.rook_piece.past_tiles.pop()
            move.rook_destination.add_piece(None)

    
    def destroy_piece(self, piece):
        self.pieces.remove(piece)
        piece.tile = None
        self.graveyard.append(piece)

    # --- Checkmate Helper Functions --- #

    def is_attacked(self, tile, by_color):
        """ This function determines if a given tile is being attacked by a specific color."""
        for piece in self.pieces:
            if piece.color == by_color:
                if any(t is tile for t in piece.attacked_tiles(self.board)):
                    return True
        return False

    def is_in_check(self, color):
        """ This function determines if a given color is in check."""
        king = None
        for piece in self.pieces:
            if piece.name == "King" and piece.color == color:
                king = piece
        return self.is_attacked(king.tile, self.enemy_color(color))

    def generate_legal_moves(self, color):
        """ This function returns the moves that doesn't leave color king in check. Determines checkmate"""
        legal_moves = []
        for piece in list(self.pieces):
            if piece.color != color:
                continue
            for candidate in piece.possible_moves(self.board):
                self.apply_move(candidate)
                king_is_safe = not self.is_in_check(color)
                self.undo_move(candidate)
                if king_is_safe:
                    legal_moves.append(candidate)
        return legal_moves


    # --- Board Setup --- #
                                
    def setup_pieces(self):
        
        # Setup Opponent Pawns:
        for i in range(8):
            self.pieces.append(self.board.board[1][i].add_piece(Pawn("Black", self.board.get_tile(chr(ord('a') + i), 7))))
        # Setup Player Pawns:
        for i in range(8):
            self.pieces.append(self.board.board[6][i].add_piece(Pawn("White", self.board.get_tile(chr(ord('a') + i), 2))))
        # Setup Opponent Back Row:
        self.pieces.append(self.board.board[0][0].add_piece(Rook("Black", self.board.get_tile('a', 8))))
        self.pieces.append(self.board.board[0][7].add_piece(Rook("Black", self.board.get_tile('h', 8))))
        self.pieces.append(self.board.board[0][1].add_piece(Knight("Black", self.board.get_tile('b', 8))))
        self.pieces.append(self.board.board[0][6].add_piece(Knight("Black", self.board.get_tile('g', 8))))
        self.pieces.append(self.board.board[0][2].add_piece(Bishop("Black", self.board.get_tile('c', 8))))
        self.pieces.append(self.board.board[0][5].add_piece(Bishop("Black", self.board.get_tile('f', 8))))
        self.pieces.append(self.board.board[0][3].add_piece(Queen("Black", self.board.get_tile('d', 8))))
        self.pieces.append(self.board.board[0][4].add_piece(King("Black", self.board.get_tile('e', 8))))
        # Setup Player Back Row:
        self.pieces.append(self.board.board[7][0].add_piece(Rook("White", self.board.get_tile('a', 1))))
        self.pieces.append(self.board.board[7][7].add_piece(Rook("White", self.board.get_tile('h', 1))))
        self.pieces.append(self.board.board[7][1].add_piece(Knight("White", self.board.get_tile('b', 1))))
        self.pieces.append(self.board.board[7][6].add_piece(Knight("White", self.board.get_tile('g', 1))))
        self.pieces.append(self.board.board[7][2].add_piece(Bishop("White", self.board.get_tile('c', 1))))
        self.pieces.append(self.board.board[7][5].add_piece(Bishop("White", self.board.get_tile('f', 1))))
        self.pieces.append(self.board.board[7][3].add_piece(Queen("White", self.board.get_tile('d', 1))))
        self.pieces.append(self.board.board[7][4].add_piece(King("White", self.board.get_tile('e', 1))))

    def enemy_color(self, color): 
        if color == "White":
            return "Black"
        else:
            return "White"