"""
algorithms.py
-------------
All search algorithms used by both agents.
Every function returns the path AND a list of nodes explored in order
so the visualiser can replay the search step-by-step.

Algorithms included:
    BFS           — Breadth-First Search        (uninformed, optimal hops)
    DFS           — Depth-First Search          (uninformed, exploration)
    UCS           — Uniform Cost Search         (optimal, weighted terrain)
    Greedy BFS    — Greedy Best-First Search    (informed, fast but suboptimal)
    A*            — A-Star Search               (informed, optimal)
"""

from collections import deque
import heapq
from grid import is_valid, get_neighbors, get_cost, SAFE_ZONE


# ── HEURISTIC ─────────────────────────────────────────────────────────────────
def manhattan(a, b):
    """Manhattan distance heuristic (admissible on a grid)."""
    return abs(a[0]-b[0]) + abs(a[1]-b[1])


# ── BFS ───────────────────────────────────────────────────────────────────────
def bfs(grid, start, goal, obstacle_positions=None):
    """
    Breadth-First Search — guarantees shortest path (fewest hops).
    Used by: Escape agent to find nearest Safe Zone.

    Returns:
        path            : list of positions from start→goal, or None
        explored_order  : list of positions in the order they were expanded
        nodes_count     : total nodes explored
    """
    queue    = deque([(start, [start])])
    visited  = {start}
    explored = []

    while queue:
        current, path = queue.popleft()
        explored.append(current)

        if current == goal:
            return path, explored, len(explored)

        for nb in get_neighbors(grid, current, obstacle_positions):
            if nb not in visited:
                visited.add(nb)
                queue.append((nb, path + [nb]))

    return None, explored, len(explored)


def bfs_nearest_safe(grid, start, obstacle_positions=None):
    """BFS to the nearest SAFE_ZONE tile (no fixed goal needed)."""
    queue    = deque([(start, [start])])
    visited  = {start}
    explored = []

    while queue:
        current, path = queue.popleft()
        explored.append(current)
        r, c = current
        if grid[r][c] == SAFE_ZONE:
            return path, explored

        for nb in get_neighbors(grid, current, obstacle_positions):
            if nb not in visited:
                visited.add(nb)
                queue.append((nb, path + [nb]))

    return None, explored


# ── DFS ───────────────────────────────────────────────────────────────────────
def dfs_explore(grid, start, max_depth=6, obstacle_positions=None):
    """
    Depth-First Search — explores tiles up to max_depth away.
    Used by: Escape agent for fog-of-war discovery.

    Returns:
        visited_set     : set of all tiles reached
        explored_order  : list in DFS expansion order
    """
    stack    = [(start, 0)]
    visited  = set()
    explored = []

    while stack:
        current, depth = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        explored.append(current)

        if depth < max_depth:
            for nb in get_neighbors(grid, current, obstacle_positions):
                if nb not in visited:
                    stack.append((nb, depth + 1))

    return visited, explored


# ── UCS ───────────────────────────────────────────────────────────────────────
def ucs(grid, start, goal, obstacle_positions=None):
    """
    Uniform Cost Search — optimal path on weighted terrain.
    Used by: Escape agent when navigating swamps (cost=3) vs open (cost=1).
    Equivalent to A* with h=0.

    Returns:
        path, total_cost, explored_order, nodes_count
    """
    # (cumulative_cost, position, path)
    pq       = [(0, start, [start])]
    visited  = {}
    explored = []

    while pq:
        cost, current, path = heapq.heappop(pq)

        if current in visited and visited[current] <= cost:
            continue
        visited[current] = cost
        explored.append(current)

        if current == goal:
            return path, cost, explored, len(explored)

        for nb in get_neighbors(grid, current, obstacle_positions):
            tile_cost = get_cost(grid, nb)
            new_cost  = cost + tile_cost
            if nb not in visited or visited[nb] > new_cost:
                heapq.heappush(pq, (new_cost, nb, path + [nb]))

    return None, float('inf'), explored, len(explored)


# ── GREEDY BEST-FIRST ─────────────────────────────────────────────────────────
def greedy_bfs(grid, start, goal, obstacle_positions=None):
    """
    Greedy Best-First Search — expands node closest to goal by heuristic only.
    Fast but NOT guaranteed optimal (ignores path cost).
    Used by: Hunter on Easy difficulty to show contrast with A*.

    Returns:
        path, explored_order, nodes_count
    """
    pq       = [(manhattan(start, goal), start, [start])]
    visited  = set()
    explored = []

    while pq:
        _, current, path = heapq.heappop(pq)
        if current in visited:
            continue
        visited.add(current)
        explored.append(current)

        if current == goal:
            return path, explored, len(explored)

        for nb in get_neighbors(grid, current, obstacle_positions):
            if nb not in visited:
                heapq.heappush(pq, (manhattan(nb, goal), nb, path + [nb]))

    return None, explored, len(explored)


# ── A* ────────────────────────────────────────────────────────────────────────
def astar(grid, start, goal, obstacle_positions=None):
    """
    A* Search — f(n) = g(n) + h(n).
    Optimal and complete with admissible Manhattan heuristic.
    Used by: Hunter (Hard) AND Escape agent (Hard) for optimal navigation.

    Returns:
        path, total_cost, explored_order, nodes_count
    """
    # (f, g, position, path)
    pq       = [(manhattan(start, goal), 0, start, [start])]
    visited  = {}
    explored = []

    while pq:
        f, g, current, path = heapq.heappop(pq)

        if current in visited and visited[current] <= g:
            continue
        visited[current] = g
        explored.append(current)

        if current == goal:
            return path, g, explored, len(explored)

        for nb in get_neighbors(grid, current, obstacle_positions):
            tile_cost = get_cost(grid, nb)
            new_g     = g + tile_cost
            new_f     = new_g + manhattan(nb, goal)
            if nb not in visited or visited[nb] > new_g:
                heapq.heappush(pq, (new_f, new_g, nb, path + [nb]))

    return None, float('inf'), explored, len(explored)
