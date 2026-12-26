import random
class Bot:
    def __init__(self, name, color):
        self.name = name
        self.color = color

    def choose_move(self, game):
        pass

class RandomMoveBot(Bot):
    def __init__(self, name, color):
        super().__init__(name, color)

    def choose_move(self, game):
        legal_moves = game.generate_legal_moves(self.color)
        choice = random.choice(legal_moves)
        return choice

class Maximus(Bot): # MiniMax algorithm bot, rendition 1. 
    def __init__(self, name, color, depth=3):
        super().__init__(name, color)
        self.depth = depth

    def choose_move(self, game):
        score, move = self.minimax(self.color, self.color, game, 0, -10000000, 10000000)
        print(f"(Maximus): Choosing move {move} with score {score}")
        return move

    def minimax(self, topcolor, color, game, depth, alpha, beta): 
        if depth == self.depth:
            if game.is_in_check(color) and not game.generate_legal_moves(color):
                self.mate_score(color, topcolor, depth)
            return self.calculate_score(game, topcolor), None
        
        moves = game.generate_legal_moves(color)
        if not moves:
            if game.is_in_check(color):
                return self.mate_score(color, topcolor, depth), None
            return 0, None # Stalemate
        if depth == 0:
            random.shuffle(moves)
        moves = self.prioritize_captures(game, moves)
        if topcolor == color:
            best_score = -100000
        else:
            best_score = 100000
        best_move = None
        for m in moves:
            game.apply_move(m)
            score, move = self.minimax(topcolor, game.enemy_color(color), game, depth + 1, alpha, beta)
            game.undo_move(m)
            if topcolor == color:
                if score > best_score:
                    best_score = score
                    best_move = m
                alpha = max(alpha, score)
                if beta <= alpha:
                    break
            else:
                if score < best_score:
                    best_score = score
                    best_move = m
                beta = min(beta, score)
                if beta <= alpha:
                    break
        
        return best_score, best_move

    def mate_score(self, mated_color, topcolor, depth):
        if mated_color == topcolor:
            return -99999 + depth
        return 99999 - depth

    def calculate_score(self, game, topcolor):
        return self.piece_value(game, topcolor)

    def piece_value(self, game, topcolor):
        scores = {"Pawn": 100, "Knight": 320, "Bishop": 330, "Rook": 500, "Queen": 900}
        w_score = 0
        b_score = 0
        for piece in game.graveyard:
            if piece.color == "White":
                w_score += scores[piece.name]
            else:
                b_score += scores[piece.name]
        if topcolor == "White":
            return b_score - w_score
        else:
            return w_score - b_score

    def prioritize_captures(self, game, moves):
        ret = []
        quiets = []
        for m in moves:
            if m.destination.piece is not None or m.kind == "EN_PASSANT":
                ret.append(m)
            else:
                quiets.append(m)
        return ret + quiets
                
