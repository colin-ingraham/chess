import random
class Bot:
    def __init__(self, name, color):
        self.name = name
        self.color = color

    def choose_move(self, game, color):
        pass

class RandomMoveBot(Bot):
    def __init__(self, name, color):
        super().__init__(name, color)

    def choose_move(self, game):
        legal_moves = game.generate_legal_moves(self.color)
        choice = random.choice(legal_moves)
        return choice