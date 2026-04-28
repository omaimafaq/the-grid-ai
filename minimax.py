"""
minimax.py
----------
Adversarial search algorithms for the Hunter agent.

Includes:
    Minimax with Alpha-Beta Pruning  — deterministic optimal play
    Expectimax                       — probabilistic opponent modelling
                                       (models Escapee as a stochastic agent,
                                        better when Escapee behaviour is uncertain)

The Hunter uses Minimax on Hard difficulty and Expectimax on Expert difficulty.
Both share the same evaluation function.
"""

from grid import get_neighbors, TRAP, SAFE_ZONE, POWER_UP
from algorithms import manhattan

# Global counter reset each call — read by agents.py for stats panel
nodes_evaluated = 0


# ── EVALUATION FUNCTION ───────────────────────────────────────────────────────
def evaluate(grid, hunter, escapee, obstacle_positions=None):
    """
    Score a game state from the Hunter's perspective.
    Higher score = better for Hunter.

    Components:
        distance        — primary driver (closer = better for Hunter)
        safe zone       — Escapee on Safe Zone heavily penalises Hunter
        trap bonus      — Escapee on Trap is slowed (advantage for Hunter)
        escape routes   — fewer open moves for Escapee = better for Hunter
        obstacle bonus  — if obstacle near Escapee, Hunter benefits
    """
    dist = manhattan(hunter, escapee)

    er, ec = escapee
    tile   = grid[er][ec]

    safe_penalty  = -8  if tile == SAFE_ZONE else 0
    trap_bonus    =  4  if tile == TRAP      else 0
    powerup_pen   = -3  if tile == POWER_UP  else 0

    # Count open escape routes for Escapee
    escape_routes = len(get_neighbors(grid, escapee, obstacle_positions))
    route_score   = -escape_routes   # fewer routes = better for Hunter

    # Obstacle proximity to Escapee
    obs_bonus = 0
    if obstacle_positions:
        for op in obstacle_positions:
            if manhattan(op, escapee) <= 2:
                obs_bonus += 2

    return (-dist
            + safe_penalty
            + trap_bonus
            + powerup_pen
            + route_score
            + obs_bonus)


# ── MINIMAX WITH ALPHA-BETA PRUNING ──────────────────────────────────────────
def minimax(grid, hunter, escapee, depth, alpha, beta,
            is_hunter_turn, obstacle_positions=None):
    """
    Minimax with Alpha-Beta Pruning.
    Hunter = MAX player.  Escapee = MIN player.

    alpha : best score Hunter can guarantee so far
    beta  : best score Escapee can guarantee so far
    Prune when beta <= alpha.
    """
    global nodes_evaluated
    nodes_evaluated += 1

    if hunter == escapee:
        return 1000        # Hunter wins
    if depth == 0:
        return evaluate(grid, hunter, escapee, obstacle_positions)

    moves = get_neighbors(grid, hunter if is_hunter_turn else escapee,
                          obstacle_positions)
    if not moves:
        return evaluate(grid, hunter, escapee, obstacle_positions)

    if is_hunter_turn:
        best = -float('inf')
        for move in moves:
            score = minimax(grid, move, escapee, depth-1,
                            alpha, beta, False, obstacle_positions)
            best  = max(best, score)
            alpha = max(alpha, best)
            if beta <= alpha:
                break   # Alpha-Beta prune
        return best

    else:
        best = float('inf')
        for move in moves:
            score = minimax(grid, hunter, move, depth-1,
                            alpha, beta, True, obstacle_positions)
            best = min(best, score)
            beta = min(beta, best)
            if beta <= alpha:
                break   # Alpha-Beta prune
        return best


def best_hunter_move_minimax(grid, hunter, escapee,
                              depth=3, obstacle_positions=None):
    """
    Return the best move for the Hunter using Minimax + Alpha-Beta.
    Returns: (best_move, nodes_evaluated)
    """
    global nodes_evaluated
    nodes_evaluated = 0

    best_score = -float('inf')
    best_move  = hunter
    alpha      = -float('inf')
    beta       =  float('inf')

    for move in get_neighbors(grid, hunter, obstacle_positions):
        score = minimax(grid, move, escapee, depth-1,
                        alpha, beta, False, obstacle_positions)
        if score > best_score:
            best_score = score
            best_move  = move
        alpha = max(alpha, best_score)

    return best_move, nodes_evaluated


# ── EXPECTIMAX ────────────────────────────────────────────────────────────────
def expectimax(grid, hunter, escapee, depth,
               is_hunter_turn, obstacle_positions=None):
    """
    Expectimax — models the Escapee as a stochastic (chance) node
    rather than a perfectly rational minimiser.

    Hunter  node : MAX  — chooses best move
    Escapee node : CHANCE — takes the average (expected value) of all moves
                   (weighted uniformly; could be weighted by policy in future)

    This is more realistic when the Escapee uses heuristic rather than
    perfectly optimal decisions.
    """
    global nodes_evaluated
    nodes_evaluated += 1

    if hunter == escapee:
        return 1000
    if depth == 0:
        return evaluate(grid, hunter, escapee, obstacle_positions)

    moves = get_neighbors(grid, hunter if is_hunter_turn else escapee,
                          obstacle_positions)
    if not moves:
        return evaluate(grid, hunter, escapee, obstacle_positions)

    if is_hunter_turn:
        # MAX node
        return max(
            expectimax(grid, move, escapee, depth-1,
                       False, obstacle_positions)
            for move in moves
        )
    else:
        # CHANCE node — expected value over all Escapee moves
        scores = [
            expectimax(grid, hunter, move, depth-1,
                       True, obstacle_positions)
            for move in moves
        ]
        return sum(scores) / len(scores)


def best_hunter_move_expectimax(grid, hunter, escapee,
                                 depth=3, obstacle_positions=None):
    """
    Return the best move for the Hunter using Expectimax.
    Returns: (best_move, nodes_evaluated)
    """
    global nodes_evaluated
    nodes_evaluated = 0

    best_score = -float('inf')
    best_move  = hunter

    for move in get_neighbors(grid, hunter, obstacle_positions):
        score = expectimax(grid, move, escapee, depth-1,
                           False, obstacle_positions)
        if score > best_score:
            best_score = score
            best_move  = move

    return best_move, nodes_evaluated
