from entities import Entity, Wumpus, FreeCell, Pit, Adventurer, Gold, EnvironmentMessage, MovesEffects, Exit

class Cell():
    effects: dict
    entities: list[Entity]
    symbol: str

    def __init__(self, entity: Entity):
        self.entities = [entity]
        self.effects = {}
        if entity.getSideEffect() is not None:
            self.effects[entity.getSideEffect()] = 1
        self.symbol = entity.symbol

    def addEffect(self, effect: str) -> None:
        if effect in self.effects.keys():
            self.effects[effect] += 1
        else:
            self.effects[effect] = 1

    def removeEffect(self, effect: str, amt: int = 1) -> None:
        if effect in self.effects.keys():
            self.effects[effect] -= amt

    def deleteEffect(self, effect: EnvironmentMessage) -> None:
        if effect in self.effects.keys():
            self.effects[effect] = 0

    def addEntity(self, entity: Entity) -> None:
        self.entities.append(entity)
        self.symbol = entity.symbol
        if entity.getSideEffect() is not None:
            self.addEffect(entity.getSideEffect())

    def removeEntities(self, entity_type: type, max_ent: int = 1) -> list[Entity]:
        idx = []
        removed = []
        for i, e in enumerate(self.entities):
            if isinstance(e, entity_type):
                idx.append(i)
        if len(idx) != 0:
            count = 0
            for i in idx:
                while count < max_ent:
                    popped = self.entities.pop(i)
                    removed.append(popped)
                    count += 1
                    if count == len(idx):
                        self.removeEffect(popped.getSideEffect())
                        break

        self.symbol = self.entities[-1].symbol
        return removed

    def updateCellSymbol(self):
        self.symbol = self.entities[-1].symbol
        


class Map():

    shape: tuple[int]
    board: list[Cell]

    wumpus_list: list[Cell]
    pit_list: list[Cell]
    gold_list: list[Cell]
    adventurer: Adventurer
    is_slain = False
    

    # Initializes an empty board
    def __init__(self, width: int, height: int):
        self.shape = (width, height)
        self.board = [[ Cell(FreeCell(row, col)) for col in range(width)] for row in range(height)]
        self.wumpus_list = []
        self.pit_list = []
        self.gold_list = []

    def __str__(self) -> str:
        brd = ""
        for row in self.board:
            for item in row:
                brd += f"{item.symbol} "
            brd += "\n"

        return brd

    def insertEntity(self, entity: Entity) -> None:
        row, col = entity.position
        self.board[row][col].addEntity(entity)
        if isinstance(entity, Wumpus) or isinstance(entity, Pit):
            for idx in {-1, 1}:
                if row + idx >= 0 and row + idx < self.shape[1]:
                    self.board[row + idx][col].addEffect(entity.getSideEffect())
                if col + idx >= 0 and col + idx < self.shape[0]:
                    self.board[row][col + idx].addEffect(entity.getSideEffect())

    def removeEntities(self, entity: type, row: int, col: int, amt: int = 1) -> list[Entity]:
        removed = self.board[row][col].removeEntities(entity)
        amt_removed = len(removed)
        if amt_removed > 0:
            ent = removed[0]
            if isinstance(ent, Wumpus) or isinstance(ent, Pit):
                for idx in {-1, 1}:
                    if row + idx >= 0 and row + idx < self.shape[1]:
                        self.board[row + idx][col].removeEffect(ent.getSideEffect(), amt_removed)
                        self.board[row + idx][col].removeEffect(EnvironmentMessage.death.value, amt_removed)
                    if col + idx >= 0 and col + idx < self.shape[0]:
                        self.board[row][col + idx].removeEffect(ent.getSideEffect(), amt_removed)
                        self.board[row + idx][col].removeEffect(EnvironmentMessage.death.value, amt_removed)
        return removed

    def addExit(self, row: int, col: int):
        self.insertEntity(Exit(row, col))
        self.board[row][col].addEffect(EnvironmentMessage.exit_loc.value)

    def addAdventurer(self, row: int = 3, col: int = 0, arrows: int = 1, facing: str = "north"):
        adv = Adventurer(row, col, arrows, facing)
        self.insertEntity(adv)
        self.adventurer = adv
        self.sense()
    
    def addPit(self, row: int, col: int):
        pit = Pit(row, col)
        self.insertEntity(Pit(row, col))
        self.board[row][col].addEffect(EnvironmentMessage.death.value)
        self.pit_list.append(pit)

    def addWumpus(self, row: int, col: int):
        wum = Wumpus(row, col)
        self.insertEntity(wum)
        self.board[row][col].addEffect(EnvironmentMessage.death.value)
        self.wumpus_list.append(wum)

    def addGold(self, row: int, col: int):
        gld = Gold(row, col)
        self.insertEntity(gld)
        self.gold_list.append(gld)

    def takeGold(self, row: int, col: int):
        removed = self.removeEntities(Gold, row, col)
        self.board[row][col].removeEffect(EnvironmentMessage.gold.value, 1)
        for r in removed:
            self.gold_list.remove(r)
        self.adventurer.takeGold()
        self.sense()

    def shoot(self):
        eff = MovesEffects[self.adventurer.getFacingDirection()].value
        row = self.adventurer.position[0] + eff[0]
        col = self.adventurer.position[1] + eff[1]
        self.slayWumpus(row, col)

    def slayWumpus(self, row: int, col: int):
        wum = self.removeEntities(Wumpus, row, col)
        if len(wum) != 0:
            for w in wum:
                self.wumpus_list.remove(w)
                [[ cell.addEffect(EnvironmentMessage.scream.value) for cell in row] for row in self.board]
            self.sense()
            [[ cell.deleteEffect(EnvironmentMessage.scream.value) for cell in row] for row in self.board]

            # TODO: fix if other wumpuses are added
            for row in self.board:
                for cell in row:
                    cell.deleteEffect(EnvironmentMessage.wumpus.value)
                    cell.deleteEffect(EnvironmentMessage.death.value)

            # TODO in LCS
            #for _, prox in self.adventurer.memory.items():
            #        for _, v in prox.nearby_effects.items():
            #            v.discard(EnvironmentMessage.wumpus.value)

    def advance(self) -> None:
        old_pos = self.adventurer.position
        old_sen = self.adventurer.sensations
        self.adventurer.advance()
        new_pos = self.adventurer.position

        # If true => I've hit a wall
        if (new_pos[0] < 0) or (new_pos[0] >= self.shape[0]) or (new_pos[1] < 0) or (new_pos[1] >= self.shape[1]):
            self.adventurer.position = old_pos
            self.adventurer.addSensation(EnvironmentMessage.wall.value)
            # TODO in LCS
            #self.adventurer.memory[old_pos].discardLegalMove(self.adventurer.getFacingDirection())
            #self.adventurer.memorizeCloseSensations(old_pos, self.adventurer.getFacingDirection(), self.adventurer.sensations)

        # Else: i've advanced safely
        else:
            self.removeEntities(Adventurer, old_pos[0], old_pos[1])
            self.insertEntity(self.adventurer)
            self.sense()

            # Update adventurer's memory: TODO in LCS
            #self.adventurer.memorizeCloseSensations(old_pos, self.adventurer.getFacingDirection(), self.adventurer.sensations)
            #if self.adventurer.isNewMemory(new_pos):
            #    self.adventurer.addMemory(new_pos)
            #self.adventurer.updateCurrentCloseSensation(old_sen)
        
        print(self)
        print(f"ADVENTURER: I can feel {self.adventurer.sensations}")

    def rotate(self, direction: str) -> None:
        adv = self.adventurer
        adv.rotate(direction)
        self.board[adv.position[0]][adv.position[1]].updateCellSymbol()
        print(self)

    def sense(self) -> set:
        adv = self.adventurer

        to_add = set()
        for k, v in self.board[adv.position[0]][adv.position[1]].effects.items():
            if v > 0:
                to_add.add(k)
        adv.setSensations(to_add)
        return to_add