from game import Game
from player import Player
from bot import *
import random
print("Welcome to pyChess v1.0!")

q = input("Choose your opponent!\n(1) 2-Player Mode \n(2) Random Move Bot (B) \n(3) Maximus (MiniMax Bot) \nInput :: ")
if q == "2":
    player = random.choice([1, 2])
    if player == 1:
        white = Player("Player1", "White")
        black = RandomMoveBot("Player2", "Black")
    else:
        black = Player("Player1", "Black")
        white = RandomMoveBot("Player2", "White")
elif q == "3":
    player = random.choice([1, 2])
    if player == 1:
        white = Player("Player1", "White")
        black = Maximus("Player2", "Black", 3)
    else:
        black = Player("Player1", "Black")
        white = Maximus("Player2", "White", 3)
else:
    white = Player("Player1", "White")
    black = Player("Player2", "Black")
game = Game(white, black)
game.start_game()