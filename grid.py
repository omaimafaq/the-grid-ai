"""
grid.py
-------
Defines the game map: tile types, terrain costs, procedural generation,
dynamic (moving) obstacles, and helper functions used by all other modules.
"""

import random

# ── TILE TYPE CONSTANTS ───────────────────────────────────────────────────────
OPEN      = 0   # Normal passable tile         (cost = 1)
WALL      = 1   # Impassable static wall
SWAMP     = 2   # Slow terrain                 (cost = 3)
SAFE_ZONE = 3   # Escapee is immune here
TRAP      = 4   # Slows Escapee for 2 turns
POWER_UP  = 5   # Boosts Escapee DFS vision for 4 turns

# ── MOVEMENT COST MAP ─────────────────────────────────────────────────────────
TILE_COST = {
    OPEN:      1,
    SWAMP:     3,
    SAFE_ZONE: 1,
    TRAP:      1,   # cost is normal; penalty applied on entry
    POWER_UP:  1,
}

# ── DISPLAY COLOURS (RGB) ─────────────────────────────────────────────────────
TILE_COLORS = {
    OPEN:      (40,  44,  52),
    WALL:      (70,  72,  82),
    SWAMP:     (28,  78,  38),
    SAFE_ZONE: (22,  88,  155),
    TRAP:      (145, 38,  38),
    POWER_UP:  (190, 150, 0),
}

TILE_LABELS = {
    OPEN:      ".",
    WALL:      "#",
    SWAMP:     "~",
    SAFE_ZONE: "S",
    TRAP:      "T",
    POWER_UP:  "P",
}


# ── GRID GENERATION ───────────────────────────────────────────────────────────
def generate_grid(rows=16, cols=16, seed=42):
    """
    Procedurally generate a grid with walls, swamps, safe zones,
    traps, and power-ups.  The corners (agent start positions) are
    always kept open.
    """
    random.seed(seed)
    grid = [[OPEN] * cols for _ in range(rows)]

    protected = {(0,0),(0,1),(1,0),(rows-1,cols-1),(rows-1,cols-2),(rows-2,cols-1)}

    # Walls (~13%)
    for _ in range(int(rows * cols * 0.13)):
        r, c = random.randint(0, rows-1), random.randint(0, cols-1)
        if (r,c) not in protected:
            grid[r][c] = WALL

    # Swamps (~8%)
    for _ in range(int(rows * cols * 0.08)):
        r, c = random.randint(0, rows-1), random.randint(0, cols-1)
        if grid[r][c] == OPEN:
            grid[r][c] = SWAMP

    # Safe zones (6 tiles)
    for _ in range(6):
        for _ in range(200):
            r, c = random.randint(0, rows-1), random.randint(0, cols-1)
            if grid[r][c] == OPEN and (r,c) not in protected:
                grid[r][c] = SAFE_ZONE
                break

    # Traps (7 tiles)
    for _ in range(7):
        for _ in range(200):
            r, c = random.randint(0, rows-1), random.randint(0, cols-1)
            if grid[r][c] == OPEN:
                grid[r][c] = TRAP
                break

    # Power-ups (4 tiles)
    for _ in range(4):
        for _ in range(200):
            r, c = random.randint(0, rows-1), random.randint(0, cols-1)
            if grid[r][c] == OPEN:
                grid[r][c] = POWER_UP
                break

    # Guarantee corners are open
    grid[0][0]             = OPEN
    grid[rows-1][cols-1]   = OPEN

    return grid


# ── DYNAMIC OBSTACLES ─────────────────────────────────────────────────────────
class DynamicObstacle:
    """
    A moving obstacle that wanders the grid each turn.
    Agents cannot pass through its current tile.
    Touching it slows the Escapee (same effect as a Trap).
    """
    def __init__(self, pos, grid_rows, grid_cols, seed=0):
        self.pos        = pos
        self.rows       = grid_rows
        self.cols       = grid_cols
        self._rng       = random.Random(seed)
        self.color      = (180, 90, 20)   # orange

    def move(self, grid, occupied):
        """
        Move one step in a random valid direction.
        `occupied` is a set of positions that must be avoided (agents).
        """
        r, c   = self.pos
        options = []
        for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
            nr, nc = r+dr, c+dc
            if (0 <= nr < self.rows and 0 <= nc < self.cols
                    and grid[nr][nc] != WALL
                    and (nr, nc) not in occupied):
                options.append((nr, nc))
        if options:
            self.pos = self._rng.choice(options)


def spawn_obstacles(grid, count=4, seed=77):
    """Spawn dynamic obstacles on open tiles away from the corners."""
    rng       = random.Random(seed)
    rows      = len(grid)
    cols      = len(grid[0])
    protected = {(0,0),(0,1),(1,0),(rows-1,cols-1),(rows-1,cols-2),(rows-2,cols-1)}
    obstacles = []
    attempts  = 0
    while len(obstacles) < count and attempts < 500:
        r, c = rng.randint(2, rows-3), rng.randint(2, cols-3)
        if grid[r][c] == OPEN and (r,c) not in protected:
            obstacles.append(DynamicObstacle((r,c), rows, cols, seed=seed+len(obstacles)))
        attempts += 1
    return obstacles


# ── HELPER FUNCTIONS ──────────────────────────────────────────────────────────
def is_valid(grid, pos, obstacle_positions=None):
    """True if pos is inside grid bounds and not a wall or dynamic obstacle."""
    rows, cols = len(grid), len(grid[0])
    r, c = pos
    if not (0 <= r < rows and 0 <= c < cols):
        return False
    if grid[r][c] == WALL:
        return False
    if obstacle_positions and pos in obstacle_positions:
        return False
    return True


def get_neighbors(grid, pos, obstacle_positions=None):
    """Return valid neighbouring tiles (4-directional)."""
    r, c = pos
    result = []
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        nb = (r+dr, c+dc)
        if is_valid(grid, nb, obstacle_positions):
            result.append(nb)
    return result


def get_cost(grid, pos):
    """Return movement cost of entering a tile."""
    r, c = pos
    return TILE_COST.get(grid[r][c], 1)


def find_all(grid, tile_type):
    """Return all positions of a given tile type."""
    return [(r, c)
            for r, row in enumerate(grid)
            for c, tile in enumerate(row)
            if tile == tile_type]
