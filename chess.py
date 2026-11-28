from game import Game
from player import Player

print("Welcome to pyChess v0.1!")
player1 = Player("Player1", "White")
player2 = Player("Player2", "Black")
game = Game(player1, player2)
game.tokenize("0-0-0")
#game.start_game()