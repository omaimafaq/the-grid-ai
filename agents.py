"""
agents.py
---------
EscapeAgent and HunterAgent classes.

Escape Agent (per-turn decision logic):
    1. CSP validates legal moves (forward checking)
    2. DFS  — fog-of-war tile exploration
    3. BFS  — nearest Safe Zone (unweighted)
    4. UCS  — cheapest route on weighted terrain
    5. A*   — optimal escape route when under direct threat  ← NEW (sir's feedback)

Hunter Agent:
    Easy    → Greedy Best-First Search
    Hard    → A* + Minimax with Alpha-Beta Pruning
    Expert  → A* + Expectimax                               ← NEW (sir's feedback)
"""

from grid import SAFE_ZONE, TRAP, POWER_UP, get_neighbors, get_cost
from algorithms import (astar, greedy_bfs, ucs, bfs_nearest_safe,
                         dfs_explore, manhattan)
from minimax import (best_hunter_move_minimax,
                     best_hunter_move_expectimax)


# ── ESCAPE AGENT ─────────────────────────────────────────────────────────────
class EscapeAgent:
    def __init__(self, start_pos):
        self.pos              = start_pos
        self.power_up_turns   = 0    # remaining turns with vision boost
        self.slowed_turns     = 0    # remaining turns slowed by trap
        self.on_safe_zone     = False
        self.known_tiles      = set()

        # ── stats ──
        self.bfs_calls        = 0
        self.dfs_calls        = 0
        self.ucs_calls        = 0
        self.astar_calls      = 0    # NEW
        self.total_path_cost  = 0
        self.nodes_explored   = 0

        # ── last explored order (for visualiser) ──
        self.last_explored    = []
        self.last_path        = []
        self.last_algo        = ""

    def explore_fog(self, grid, obstacle_positions):
        """Use DFS to reveal tiles around current position."""
        depth = 9 if self.power_up_turns > 0 else 6
        revealed, order = dfs_explore(grid, self.pos,
                                       max_depth=depth,
                                       obstacle_positions=obstacle_positions)
        self.known_tiles.update(revealed)
        self.last_explored = order
        self.dfs_calls    += 1
        self.nodes_explored += len(order)

    def choose_move(self, grid, hunter_pos,
                    csp_domain, obstacle_positions):
        """
        Decide next move using the following priority chain:
          1. If on Safe Zone → stay.
          2. If Hunter is very close (≤3 tiles) → A* to furthest safe tile.
          3. If Safe Zone reachable → BFS target, UCS route.
          4. Fallback → UCS to tile that maximises distance from Hunter.

        Only moves in csp_domain are considered (CSP guarantee).
        """
        r, c = self.pos
        self.on_safe_zone = (grid[r][c] == SAFE_ZONE)

        # Refresh fog
        self.explore_fog(grid, obstacle_positions)

        if self.on_safe_zone:
            self.last_algo = "Safe Zone — staying"
            self.last_path = [self.pos]
            return self.pos

        dist_to_hunter = manhattan(self.pos, hunter_pos)

        # ── A* escape when Hunter is very close ──────────────────────────────
        if dist_to_hunter <= 4:
            # Find the tile in domain that is farthest from hunter
            best_tile = max(csp_domain,
                            key=lambda t: manhattan(t, hunter_pos),
                            default=self.pos)
            if best_tile != self.pos:
                path, cost, explored, n = astar(
                    grid, self.pos, best_tile, obstacle_positions)
                self.astar_calls  += 1
                self.nodes_explored += n
                self.last_explored = explored
                if path and len(path) > 1 and path[1] in csp_domain:
                    self.total_path_cost += get_cost(grid, path[1])
                    self.last_path = path
                    self.last_algo = f"A* — emergency escape ({n} nodes)"
                    return path[1]

        # ── BFS to nearest Safe Zone, then UCS to navigate there ─────────────
        safe_path, explored_bfs = bfs_nearest_safe(
            grid, self.pos, obstacle_positions)
        self.bfs_calls      += 1
        self.nodes_explored += len(explored_bfs)
        self.last_explored   = explored_bfs

        if safe_path and len(safe_path) > 1:
            target = safe_path[-1]
            path, cost, explored_ucs, n = ucs(
                grid, self.pos, target, obstacle_positions)
            self.ucs_calls      += 1
            self.nodes_explored += n

            if path and len(path) > 1 and path[1] in csp_domain:
                self.total_path_cost += get_cost(grid, path[1])
                self.last_path = path
                self.last_algo = f"UCS→Safe Zone ({n} nodes)"
                return path[1]

        # ── Fallback: UCS toward tile farthest from Hunter ───────────────────
        best_tile = max(csp_domain,
                        key=lambda t: manhattan(t, hunter_pos),
                        default=self.pos)
        path, cost, explored_ucs, n = ucs(
            grid, self.pos, best_tile, obstacle_positions)
        self.ucs_calls      += 1
        self.nodes_explored += n

        if path and len(path) > 1 and path[1] in csp_domain:
            self.total_path_cost += get_cost(grid, path[1])
            self.last_path = path
            self.last_algo = f"UCS→flee ({n} nodes)"
            return path[1]

        self.last_algo = "stuck (null move)"
        self.last_path = [self.pos]
        return self.pos

    def apply_tile_effect(self, grid):
        """Apply trap/power-up effects after moving."""
        r, c = self.pos
        tile = grid[r][c]
        msg  = ""

        if tile == TRAP:
            self.slowed_turns += 2
            msg = "Hit TRAP — slowed 2 turns"
        elif tile == POWER_UP:
            self.power_up_turns += 4
            grid[r][c] = 0   # consume power-up
            msg = "Grabbed POWER-UP — vision +4 turns"

        if self.slowed_turns > 0:
            self.slowed_turns -= 1

        return msg


# ── HUNTER AGENT ─────────────────────────────────────────────────────────────
class HunterAgent:
    def __init__(self, start_pos, difficulty="hard"):
        self.pos        = start_pos
        self.difficulty = difficulty   # "easy" | "hard" | "expert"

        # ── stats ──
        self.nodes_explored   = 0
        self.astar_calls      = 0
        self.greedy_calls     = 0
        self.minimax_calls    = 0
        self.expectimax_calls = 0   # NEW

        # ── last explored order (for visualiser) ──
        self.last_explored    = []
        self.last_path        = []
        self.last_algo        = ""

    def choose_move(self, grid, escapee_pos,
                    csp_domain, obstacle_positions):
        """
        Easy   : Greedy Best-First (fast, suboptimal)
        Hard   : A* + Minimax + Alpha-Beta Pruning
        Expert : A* + Expectimax
        """
        obs_set = set(obstacle_positions) if obstacle_positions else set()

        if self.difficulty == "easy":
            return self._easy(grid, escapee_pos, csp_domain, obs_set)
        elif self.difficulty == "hard":
            return self._hard(grid, escapee_pos, csp_domain, obs_set)
        else:
            return self._expert(grid, escapee_pos, csp_domain, obs_set)

    def _easy(self, grid, escapee_pos, csp_domain, obs_set):
        path, explored, n = greedy_bfs(grid, self.pos, escapee_pos, obs_set)
        self.greedy_calls   += 1
        self.nodes_explored += n
        self.last_explored   = explored
        if path and len(path) > 1 and path[1] in csp_domain:
            self.last_path = path
            self.last_algo = f"Greedy BFS ({n} nodes)"
            return path[1]
        self.last_algo = "Greedy — stuck"
        return self.pos

    def _hard(self, grid, escapee_pos, csp_domain, obs_set):
        # Minimax picks strategic direction
        mm_move, mm_nodes = best_hunter_move_minimax(
            grid, self.pos, escapee_pos, depth=3,
            obstacle_positions=obs_set)
        self.minimax_calls  += 1
        self.nodes_explored += mm_nodes

        # A* navigates to Escapee (Minimax chose the strategic direction)
        path, cost, explored, n = astar(
            grid, self.pos, escapee_pos, obs_set)
        self.astar_calls    += 1
        self.nodes_explored += n
        self.last_explored   = explored

        if path and len(path) > 1 and path[1] in csp_domain:
            self.last_path = path
            self.last_algo = f"A*+Minimax (MM:{mm_nodes} A*:{n} nodes)"
            return path[1]

        # Fallback to Minimax move directly
        if mm_move in csp_domain:
            self.last_algo = f"Minimax direct ({mm_nodes} nodes)"
            return mm_move

        self.last_algo = "Hard — stuck"
        return self.pos

    def _expert(self, grid, escapee_pos, csp_domain, obs_set):
        # Expectimax picks strategic direction
        ex_move, ex_nodes = best_hunter_move_expectimax(
            grid, self.pos, escapee_pos, depth=3,
            obstacle_positions=obs_set)
        self.expectimax_calls += 1
        self.nodes_explored   += ex_nodes

        # A* navigates
        path, cost, explored, n = astar(
            grid, self.pos, escapee_pos, obs_set)
        self.astar_calls    += 1
        self.nodes_explored += n
        self.last_explored   = explored

        if path and len(path) > 1 and path[1] in csp_domain:
            self.last_path = path
            self.last_algo = f"A*+Expectimax (EX:{ex_nodes} A*:{n} nodes)"
            return path[1]

        if ex_move in csp_domain:
            self.last_algo = f"Expectimax direct ({ex_nodes} nodes)"
            return ex_move

        self.last_algo = "Expert — stuck"
        return self.pos
