from entities import EnvironmentMessage, MovesEffects, Directions, OppositeDirections, Adventurer
from wumpus_world import Map
from random import choice
import z3
# TODO: Add condition to shoot the wumpus
class wumpusSolver:
    solver: z3.Solver
    felt_stench: dict
    felt_breeze: dict
    walls: set
    visited: set

    def __init__(self, wrld: Map):
        self.solver = z3.Solver()
        self.felt_stench = dict()
        self.felt_breeze = dict()
        self.walls = set()
        self.visited = set()

        ### THE FOLLOWING CONDITION SHOULDN'T BE ADDED IF THE ADVENTURER DOESN'T KNOW HOW MANY WUMPUSES ARE IN THE DUNGEON ###
        h, w = wrld.shape
        all_w = [z3.Bool(f"w_{x}_{y}") for x in range(w) for y in range(h)]
        self.solver.add(z3.AtMost(*all_w, len(wrld.wumpus_list)))
        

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
        #if EnvironmentMessage.wall.value in sensations:
        #    wall_pos = adjacent[adventurer.getFacingDirection()]
        #    self.walls.add(wall_pos)

        viable_neighbors = []
        for k, pos in adjacent.items():
            #if (pos[0] >= 0) and (pos[1] >= 0) and (pos[0] < wrld.shape[1]) and (pos[1] < wrld.shape[0]):
            viable_neighbors.append(pos)

        stench_key = f"s_{adventurer.position[0]}_{adventurer.position[1]}"
        self.solver.add(z3.Bool(stench_key) == z3.Or([z3.Bool(f"w_{p[0]}_{p[1]}") for p in viable_neighbors]))
        if EnvironmentMessage.wumpus.value in sensations:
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

        # If I hit a wall, i have to mark the facing cell as a wall
        # otherwise, I have to mark the current cell as "not being a wall" 
        forward = adjacent[adventurer.getFacingDirection()]
        wall_key = f"#_{forward[0]}_{forward[1]}"
        no_wall_key = f"#_{adventurer.position[0]}_{adventurer.position[1]}"
        if EnvironmentMessage.wall.value in sensations:
            self.walls.add(forward)
            self.solver.add(z3.Bool(wall_key))
        else:
            self.solver.add(z3.Not(z3.Bool(no_wall_key)))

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

    def noWall(self, position: tuple[int, int]) -> bool:
        no_wall = True
        self.solver.push()
        wall = z3.Bool(f"#_{position[0]}_{position[1]}")
        self.solver.add(wall)
        if self.solver.check() != z3.sat:
            self.solver.pop()
            self.solver.add(z3.Not(wall))
            print(f"SOLVER: There can't be a wall in {position}")
        else:
            self.solver.pop()

        not_wall = z3.Not(wall)
        self.solver.push()
        self.solver.add(not_wall)
        if self.solver.check() == z3.unsat:
            print(f"SOLVER: It's proven for the wall to be in {position}")
            self.solver.pop()
            self.solver.add(wall)
            no_wall = False
        else:
            self.solver.pop()

        return no_wall
        

    def isSafe(self, position: tuple[int]) -> bool:
        is_wumpus =  self.noWumpus(position)
        is_pit = self.noPit(position)
        return is_wumpus and is_pit

class Navigator:
    solver: wumpusSolver
    wrld: Map

    moves_stack: list
    moves_counter: int
    is_solved: bool

    def __init__(self, solver: wumpusSolver, wrld: Map):
        self.solver = solver
        self.wrld = wrld

        self.solver.logPosition(self.wrld, self.wrld.adventurer.sensations)
        self.moves_stack = []
        self.moves_counter = 0
        self.is_solved = False

    #def checkInFront(self, adv: Adventurer) -> bool:
    #    adjacent = adv.getAdjacent()
    #    next_pos = adjacent[adv.getFacingDirection()]
    #    no_wall = next_pos not in self.solver.walls
    #    is_safe = self.solver.isSafe(next_pos)
    #    return (no_wall and is_safe)

    def unrollMovesStack(self) -> None:
        clean_path = []
        for move in self.moves_stack:
            clean_path.append(OppositeDirections[move].value)
            if len(clean_path) != 0 and move == clean_path[-1]:
                clean_path.pop()
        self.moves_stack = clean_path

    def backtrackToExit(self) -> None:
        # The solver isn't used since all visited cells are safe for sure
        adv = self.wrld.adventurer

        while EnvironmentMessage.exit_loc.value not in adv.sensations:
            next_move = self.moves_stack.pop()
            while adv.getFacingDirection() != next_move:
                if adv.facing[1][0] != next_move:
                    direction = "left"
                else:
                    direction = "right"
                self.wrld.rotate(direction)
                self.moves_counter += 1
                print(f"NAVIGATOR: Rotated {direction}:\t\tTotal moves: {self.moves_counter}")

            self.wrld.advance()
            self.moves_counter += 1
            print(f"NAVIGATOR: Advanced {adv.getFacingDirection()}:\t\tTotal moves: {self.moves_counter}")
            assert(EnvironmentMessage.death.value not in adv.sensations)
        print("Adventurer exited succesfully!")
        self.is_solved = True
        


    def takeOneStep(self) -> None:
        adv = self.wrld.adventurer
        if adv.hasGold():
            self.unrollMovesStack()
            self.backtrackToExit()
            return
            
        # if I know there is a wall, or if it could be dangerous, I have to change direction
        # Evaluate all adjacent cells and choose a viable one
        adjacent = adv.getAdjacent()
        viable_directions = []
        for k, v in adjacent.items():
            no_wall = self.solver.noWall(v)
            is_safe = self.solver.isSafe(v)
            if no_wall and is_safe:
                viable_directions.append(k)

        print(f"NAVIGATOR: Viable directions are: {viable_directions}")
        while adv.getFacingDirection() not in viable_directions:
            if adv.facing[1][0] not in viable_directions:
                direction = "left"
            else:
                direction = "right"
            self.wrld.rotate(direction)
            self.moves_counter += 1
            print(f"NAVIGATOR: Rotated {direction}:\t\tTotal moves: {self.moves_counter}")

        self.wrld.advance()
        self.moves_counter += 1
        print(f"NAVIGATOR: Advanced {adv.getFacingDirection()}:\t\tTotal moves: {self.moves_counter}")

        assert(EnvironmentMessage.death.value not in adv.sensations)

        self.solver.logPosition(self.wrld, adv.sensations)
        if EnvironmentMessage.gold.value in adv.sensations:
            self.wrld.takeGold(adv.position[0], adv.position[1])
            print("Adventurer has taken the gold!")
        self.moves_stack.append(adv.getFacingDirection())

    def navigateDungeon(self) -> None:
        while not self.is_solved:
            self.takeOneStep() 

