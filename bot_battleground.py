from game import Game
from bot import *
print("Welcome to Bot Battleground!")

bots = {"1": RandomMoveBot, "2": Maximus}
bot1 = input("Choose your first bot!\n(1) Random Move Bot\n(2) Maximus (MiniMax Bot)\nInput :: ")
bot2 = input("Choose your second bot!\n(1) Random Move Bot\n(2) Maximus (MiniMax Bot)\nInput :: ")

colors = ["Black", "White"]
bot1 = bots[bot1]("Bot1", colors.pop(random.randrange(len(colors))))
bot2= bots[bot2]("Bot2", colors[0])

game = Game(bot1, bot2, show_board=False)
game.start_game()