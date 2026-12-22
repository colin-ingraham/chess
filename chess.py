from game import Game
from player import Player
from bot import *
import random
print("Welcome to pyChess v1.0!")
q = input("Bot (B) or 2-Player Mode (2)? :: ")
if q == "B":
    player = random.choice([1, 2])
    if player == 1:
        white = Player("Player1", "White")
        black = RandomMoveBot("Player2", "Black")
    else:
        black = Player("Player1", "Black")
        white = RandomMoveBot("Player2", "White")
else:
    white = Player("Player1", "White")
    black = Player("Player2", "Black")
game = Game(white, black)
game.start_game()