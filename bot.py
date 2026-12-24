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
        # Glance at legal moves for color
        if depth == self.depth:
            return self.calculate_score(game, topcolor), None
        
        moves = game.generate_legal_moves(color)
        reason, winner = game.is_game_over(moves, color)
        if reason == "Checkmate":
            if winner.color == topcolor:
                return 99999 - depth, None
            else:
                return -99999 + depth, None
        if reason and not winner: # Draw
            return 0, None

        if topcolor == color:
            best_score = -100000
        else:
            best_score = 100000
        best_moves = []
        for m in moves:
            game.apply_move(m)
            score, move = self.minimax(topcolor, game.enemy_color(color), game, depth + 1, alpha, beta)
            game.undo_move(m)
            if topcolor == color:
                if score > best_score:
                    best_score = score
                    best_moves = [m]
                elif score == best_score:
                    best_moves.append(m)
                alpha = max(alpha, score)
                if beta <= alpha:
                    break
            else:
                if score < best_score:
                    best_score = score
                    best_moves = [m]
                elif score == best_score:
                    best_moves.append(m)
                beta = min(beta, score)
                if beta <= alpha:
                    break
        
        return best_score, random.choice(best_moves)

    def calculate_score(self, game, topcolor):
        return self.piece_value(game, topcolor)

    def piece_value(self, game, topcolor):
        scores = {"Pawn": 1, "Knight": 3, "Bishop": 3, "Rook": 5, "Queen": 9}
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
        
