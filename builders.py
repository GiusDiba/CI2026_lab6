from wumpus_world import Map
from entities import Wumpus, Gold, Adventurer, Pit

def standardWorld() -> Map:
    brd = Map(4, 4)
    brd.addExit(3, 0)
    brd.addPit(0, 3)
    brd.addWumpus(1, 0)
    brd.addGold(1 ,1)
    brd.addPit(1, 2)
    brd.addAdventurer(3, 0)
    brd.addPit(3,2)
    print(brd)
    return brd

# Standard World
# . . . O 
# W G O . 
# . . . . 
# ^ . O . 

def mustShoot() -> Map:
    brd = Map(4, 4)
    brd.addExit(3, 0)
    brd.addWumpus(2, 1)
    brd.addGold(1 ,2)
    brd.addAdventurer(3, 0, 5)
    print(brd)
    return brd

# The adventurer is forced to shoot
# . . . . 
# . . G . 
# . W . . 
# ^ . . . 

def guardingTheBridge() -> Map:
    brd = Map(4, 4)
    brd.addExit(3, 0)
    brd.addWumpus(1, 2)
    brd.addGold(0, 3)
    brd.addPit(1, 0)
    brd.addPit(1, 1)
    brd.addPit(1, 3)
    brd.addAdventurer(3, 0, 5)
    print(brd)
    return brd

# There is a row containing only pits and a Wumpus
# . . . G 
# O O W O 
# . . . . 
# ^ . . . 