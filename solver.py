from entities import EnvironmentMessage, MovesEffects, Directions, OppositeDirections, Adventurer
from wumpus_world import Map
from random import choice, sample
import z3

class wumpusSolver:
    solver: z3.Solver
    felt_stench: dict
    felt_breeze: dict
    walls: set
    visited: set
    all_w: list
    wumpus_is_dead: bool

    def __init__(self, wrld: Map):
        self.solver = z3.Solver()
        self.felt_stench = dict()
        self.felt_breeze = dict()
        self.walls = set()
        self.visited = set()
        self.wumpus_is_dead = False

        ### THE FOLLOWING CONDITION SHOULDN'T BE ADDED IF THE ADVENTURER DOESN'T KNOW HOW MANY WUMPUSES ARE IN THE DUNGEON ###
        h, w = wrld.shape
        self.all_w = [z3.Bool(f"w_{x}_{y}") for x in range(w) for y in range(h)]
        self.solver.add(z3.AtMost(*self.all_w, len(wrld.wumpus_list)))
        

    def logPosition(self, wrld: Map, sensations: set) -> None:
        adventurer = wrld.adventurer
        self.visited.add(adventurer.position)
        adjacent = adventurer.getAdjacent()
        
        if not self.wumpus_is_dead:
            cur_pos = z3.Not(z3.Bool(f"w_{adventurer.position[0]}_{adventurer.position[1]}"))
            self.solver.add(cur_pos)
        cur_pos = z3.Not(z3.Bool(f"p_{adventurer.position[0]}_{adventurer.position[1]}"))
        self.solver.add(cur_pos)

        viable_neighbors = []
        for k, pos in adjacent.items():
            viable_neighbors.append(pos)

        if not self.wumpus_is_dead:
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
            # There can't be pits or wumpuses in a wall
            self.solver.add(z3.Not(z3.Bool(f"w_{forward[0]}_{forward[1]}")))
            self.solver.add(z3.Not(z3.Bool(f"p_{forward[0]}_{forward[1]}")))
        
        self.solver.add(z3.Not(z3.Bool(no_wall_key)))

        if self.solver.check() != z3.sat :
            constraints = self.solver.assertions()

            tmp = z3.Solver()
            for i, con in enumerate(constraints):
                tmp.assert_and_track(con, z3.Bool(f"{i}"))
            tmp.check()

            for c in tmp.unsat_core():
                print(c, ":", constraints[int(str(c))])
            raise AssertionError(tmp.unsat_core())

    def noWumpus(self, position: tuple[int, int]) -> bool:
        if self.wumpus_is_dead:
            return True
        safe = True
        self.solver.push()
        wumpus = z3.Bool(f"w_{position[0]}_{position[1]}")
        self.solver.add(wumpus)
        if self.solver.check() == z3.sat:
            print(f"SOLVER: There could be a Wumpus in {position}")
            safe = False
            self.solver.pop()
        else:
            print(f"SOLVER: The Wumpus cannot be in {position}")
            self.solver.pop()
            #self.solver.add(z3.Not(wumpus)) 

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
        assert self.solver.check() == z3.sat
        return safe

    def isWumpusCertain(self, position: tuple[int, int]) -> bool:
        wumpus = z3.Bool(f"w_{position[0]}_{position[1]}")
        not_wumpus = z3.Not(wumpus)
        self.solver.push()
        self.solver.add(not_wumpus)
        if self.solver.check() == z3.unsat:
            print(f"SOLVER: It's proven for the wumpus to be in {position}")
            self.solver.pop()
            #self.solver.add(wumpus)
            assert self.solver.check() == z3.sat
            return True
        else:
            self.solver.pop()
            assert self.solver.check() == z3.sat
            return False

    def noPit(self, position: tuple[int, int]) -> bool:
        safe = True
        self.solver.push()
        pit = z3.Bool(f"p_{position[0]}_{position[1]}")
        self.solver.add(pit)
        if self.solver.check() == z3.sat:
            print(f"SOLVER: There could be a pit in {position}")
            safe = False
            self.solver.pop()
        else:
            print(f"SOLVER: The pit cannot be in {position}")
            self.solver.pop()
            #self.solver.add(z3.Not(pit))     

        if not safe:
            not_pit = z3.Not(pit)
            self.solver.push()
            self.solver.add(not_pit)
            if self.solver.check() == z3.unsat:
                print(f"SOLVER: It's proven for the pit to be in {position}")
                self.solver.pop()
                #self.solver.add(pit)
            else:
                self.solver.pop()
        assert self.solver.check() == z3.sat
        return safe

    def noWall(self, position: tuple[int, int]) -> bool:
        no_wall = True
        self.solver.push()
        wall = z3.Bool(f"#_{position[0]}_{position[1]}")
        self.solver.add(wall)
        if self.solver.check() != z3.sat:
            self.solver.pop()
            #self.solver.add(z3.Not(wall))
            print(f"SOLVER: There can't be a wall in {position}")
        else:
            self.solver.pop()

        not_wall = z3.Not(wall)
        self.solver.push()
        self.solver.add(not_wall)
        if self.solver.check() == z3.unsat:
            print(f"SOLVER: It's proven for the wall to be in {position}")
            self.solver.pop()
            #self.solver.add(wall)
            no_wall = False
        else:
            self.solver.pop()
        assert self.solver.check() == z3.sat
        return no_wall
        

    def isSafe(self, position: tuple[int, int]) -> bool:
        no_wumpus =  self.noWumpus(position)
        no_pit = self.noPit(position)
        assert self.solver.check() == z3.sat
        return no_wumpus and no_pit

    def setUnfeasibleWumpus(self, position: tuple[int, int]) -> None:
        self.solver.add(z3.Not(z3.Bool(f"w_{position[0]}_{position[1]}")))
        assert self.solver.check() == z3.sat


    def slayWumpus(self) -> None:
        self.wumpus_is_dead = True

        


class Navigator:
    solver: wumpusSolver
    wrld: Map

    moves_stack: list
    moves_counter: int
    is_solved: bool
    not_visited_safe_cells: set

    # I have to find out when I get stuck:
    # Whenever I end up in a cell, I log all visited cells up to that point
    # If the set of visited cells doesn't change, it means I'm not exploring, therefore I'm stuck.
    # If I'm stuck and I feel stench, I turn towards a direction where I know the wupus could be and shoot.
    # If I feel a scream, I've succesfully killed the wumpus, and I don't have to worry.
    # Otherwise, I can mark the facing cell as a "no wumpus" cell
    memory_log: dict
    is_stuck: bool

    def __init__(self, solver: wumpusSolver, wrld: Map):
        self.solver = solver
        self.wrld = wrld

        self.solver.logPosition(self.wrld, self.wrld.adventurer.sensations)
        self.moves_stack = []
        self.moves_counter = 0
        self.is_solved = False
        self.memory_log = dict()
        self.is_stuck = False
        self.not_visited_safe_cells = set()

    def unrollMovesStack(self) -> None:
        clean_path = []
        for move in self.moves_stack:
            if len(clean_path) != 0 and move == clean_path[-1]:
                clean_path.pop()
            else:
                clean_path.append(OppositeDirections[move].value)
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
        
    def shoot(self, adjacent: dict) -> None:
        # Do I know if the wumpus is certainly in an adjacent cell?
        direction = ""
        found = False
        for k, v in adjacent.items():
            if self.solver.isWumpusCertain(v):
                direction = k
                found = True
                break

        # ... If not, pick a cell in which the wumpus could be
        if not found:
            for k, v in adjacent.items():
                if not self.solver.noWumpus(v):
                    direction = k
                    break

        # once the direction is known, turn towards it and shoot
        adv = self.wrld.adventurer
        while adv.getFacingDirection() != direction:
            if adv.facing[1][0] != direction:
                turning_direction = "left"
            else:
                turning_direction = "right"
            self.wrld.rotate(turning_direction)
            self.moves_counter += 1
            print(f"NAVIGATOR: Rotated {direction}:\t\tTotal moves: {self.moves_counter}")

        print(f"NAVIGATOR: Shooting!")
        self.wrld.shoot()
        self.moves_counter += 1

        if EnvironmentMessage.scream.value in adv.sensations:
            self.solver.slayWumpus()
        else:
            self.solver.setUnfeasibleWumpus(adjacent[direction])

        self.is_stuck = False
        self.solver.logPosition(self.wrld, adv.sensations)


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
        not_visited = []
        for k, v in adjacent.items():
            no_wall = self.solver.noWall(v)
            is_safe = self.solver.isSafe(v)
            if no_wall and is_safe:
                viable_directions.append(k)
                if v not in adv.memory.keys():
                    not_visited.append(k)
                    self.not_visited_safe_cells.add(v)
                else:
                    self.not_visited_safe_cells.discard(v)
            else:
                self.not_visited_safe_cells.discard(v)

        print(f"NAVIGATOR: Viable directions are: {viable_directions}, among those {not_visited} are not visited")
        print(f"NAVIGATOR: Possible cells yet to visit: {self.not_visited_safe_cells}")

        # I should consider shooting as a "last resort": shoot only if stuck, feeling stench and having visited all possible "safe cells"
        if self.is_stuck and EnvironmentMessage.wumpus.value in adv.sensations and len(self.not_visited_safe_cells) == 0:
            self.shoot(adjacent)
            return
        assert len(viable_directions) != 0

        # I should prefer going in an unexplored cell, rather than an already visited one:        
        direction = sample(not_visited, 1)[0] if len(not_visited) != 0 else sample(viable_directions, 1)[0] # This way I'm chosing a viable direction at random
        print(f"NAVIGATOR: I want to advance {direction}")
        rot_counter = 0
        while adv.getFacingDirection() != direction:
            if adv.facing[1][0] != direction:
                turning_direction = "left"
            else:
                turning_direction = "right"
            self.wrld.rotate(turning_direction)
            self.moves_counter += 1
            rot_counter += 1
            print(f"NAVIGATOR: Rotated {turning_direction}:\t\tTotal moves: {self.moves_counter}")
            assert rot_counter <= 4

        self.wrld.advance()
        self.moves_counter += 1
        print(f"NAVIGATOR: Advanced {direction}:\t\tTotal moves: {self.moves_counter}")

        assert(EnvironmentMessage.death.value not in adv.sensations)

        if adv.position in self.memory_log.keys() and self.memory_log[adv.position] == adv.memory.keys():
            self.is_stuck = True
        else:
            self.memory_log[adv.position] = adv.memory.keys()
            self.is_stuck = False

        self.solver.logPosition(self.wrld, adv.sensations)
        if EnvironmentMessage.gold.value in adv.sensations:
            self.wrld.takeGold(adv.position[0], adv.position[1])
            print("Adventurer has taken the gold!")
        if EnvironmentMessage.wall.value not in adv.sensations:
            self.moves_stack.append(adv.getFacingDirection())

    def navigateDungeon(self) -> None:
        while not self.is_solved:
            self.takeOneStep() 

