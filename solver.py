from entities import EnvironmentMessage, MovesEffects, Directions, OppositeDirections
from wumpus_world import Map
import z3

class wumpusSolver:
    solver: z3.Solver
    felt_stench: dict
    felt_breeze: dict
    walls: set
    visited: set

    def __init__(self, wumpus_amt: int):
        self.solver = z3.Solver()
        self.felt_stench = dict()
        self.felt_breeze = dict()
        self.walls = set()
        self.visited = set()

        ### THE FOLLOWING CONDITION SHOULDN'T BE ADDED IF THE ADVENTURER DOESN'T KNOW HOW MANY WUMPUSES ARE IN THE DUNGEON ###
        h, w = wrld.shape
        all_w = [z3.Bool(f"w_{x}_{y}") for x in range(w) for y in range(h)]
        self.solver.add(z3.AtMost(*all_w, wumpus_amt))
        

    def logPosition(self, wrld: Map, sensations: set) -> None:
        adventurer = wrld.adventurer
        self.visited.add(adventurer.position)
        adjacent = adventurer.getAdjacent()
        
        cur_pos = z3.Not(z3.Bool(f"w_{adventurer.position[0]}_{adventurer.position[1]}"))
        self.solver.add(cur_pos)
        cur_pos = z3.Not(z3.Bool(f"p_{adventurer.position[0]}_{adventurer.position[1]}"))
        self.solver.add(cur_pos)

        h, w = wrld.shape
        all_w = [z3.Bool(f"w_{x}_{y}") for x in range(w) for y in range(h)]
        self.solver.add(z3.AtMost(*all_w, 1))

        # CURRENTLY USELESS
        if EnvironmentMessage.wall.value in sensations:
            wall_pos = adjacent[adventurer.getFacingDirection()]
            self.walls.add(wall_pos)

        viable_neighbors = []
        for k, pos in adjacent.items():
            if (pos[0] >= 0) and (pos[1] >= 0) and (pos[0] < wrld.shape[1]) and (pos[1] < wrld.shape[0]):
                viable_neighbors.append(pos)

        stench_key = f"s_{adventurer.position[0]}_{adventurer.position[1]}"
        self.solver.add(z3.Bool(stench_key) == z3.Or([z3.Bool(f"w_{p[0]}_{p[1]}") for p in viable_neighbors]))
        if EnvironmentMessage.stench.value in sensations:
            self.felt_stench[adventurer.position] = z3.Bool(stench_key)
            self.solver.add(z3.Bool(stench_key))
        else:
            self.solver.add(z3.Not(z3.Bool(stench_key)))

        breeze_key = f"b_{adventurer.position[0]}_{adventurer.position[1]}"
        self.solver.add(z3.Bool(breeze_key) == z3.Or([z3.Bool(f"p_{p[0]}_{p[1]}") for p in viable_neighbors]))
        if EnvironmentMessage.pit.value in sensations:
            self.felt_breeze[adventurer.position] = z3.Bool(breeze_key)
            self.solver.add(z3.Bool(breeze_key))
        else:
            self.solver.add(z3.Not(z3.Bool(breeze_key)))

    def noWumpus(self, position: tuple[int, int]) -> bool:
        safe = True
        self.solver.push()
        wumpus = z3.Bool(f"w_{position[0]}_{position[1]}")
        self.solver.add(wumpus)
        if self.solver.check() == z3.sat:
            print(f"SOLVER: There could be a Wumpus in {position}")
            safe = False
        else:
            print(f"SOLVER: The Wumpus cannot be in {position}")
        
        self.solver.pop()

        if not safe:
            not_wumpus = z3.Not(wumpus)
            self.solver.push()
            self.solver.add(not_wumpus)
            if self.solver.check() == z3.unsat:
                print(f"SOLVER: It's proven for the wumpus to be in {position}")
                self.solver.pop()
                self.solver.add(wumpus)
            else:
                self.solver.pop()

        return safe

    def noPit(self, position: tuple[int, int]) -> bool:
        safe = True
        self.solver.push()
        pit = z3.Bool(f"p_{position[0]}_{position[1]}")
        self.solver.add(pit)
        if self.solver.check() == z3.sat:
            print(f"SOLVER: There could be a pit in {position}")
            safe = False
        else:
            print(f"SOLVER: The pit cannot be in {position}")
        
        self.solver.pop()

        if not safe:
            not_pit = z3.Not(pit)
            self.solver.push()
            self.solver.add(not_pit)
            if self.solver.check() == z3.unsat:
                print(f"SOLVER: It's proven for the pit to be in {position}")
                self.solver.pop()
                self.solver.add(pit)
            else:
                self.solver.pop()

        return safe

    def isSafe(self, position: tuple[int]) -> bool:
        is_wumpus =  self.noWumpus(position)
        is_pit = self.noPit(position)
        return is_wumpus and is_pit