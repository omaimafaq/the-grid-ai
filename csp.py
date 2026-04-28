"""
csp.py
------
Constraint Satisfaction Problem (CSP) module with Forward Checking.

Formal definition per turn:
    Variables   : next_pos_hunter, next_pos_escapee
    Domains     : {all valid adjacent tiles} for each agent
    Constraints : C1 – within grid bounds
                  C2 – not a Wall tile
                  C3 – not occupied by a dynamic obstacle
                  C4 – Hunter cannot move to Escapee tile if Escapee is on Safe Zone
                  C5 – Escapee cannot move to Hunter tile (if Hunter is adjacent)
                  C6 – consumed Power-Up tiles are removed from Escapee domain
                  C7 – Trap tiles are penalised but not removed (agent may still enter)

Forward Checking:
    After assigning a value to one variable, we immediately prune the
    domain of the other variable to remove values that would violate
    any binary constraint.  If any domain becomes empty after pruning,
    the assignment is rejected (backtrack / null move).
"""

from grid import is_valid, get_neighbors, WALL, SAFE_ZONE, POWER_UP


# ── CSP STATE (returned to visualiser each turn) ──────────────────────────────
class CSPState:
    """Snapshot of the CSP for display in the stats panel."""
    def __init__(self):
        self.hunter_domain    = []   # valid moves for Hunter before FC
        self.escapee_domain   = []   # valid moves for Escapee before FC
        self.hunter_pruned    = []   # moves removed by forward checking
        self.escapee_pruned   = []   # moves removed by forward checking
        self.violations       = []   # which constraints fired this turn
        self.backtrack        = False  # did any domain go empty?


# ── CONSTRAINT DEFINITIONS ────────────────────────────────────────────────────
def _c1_in_bounds(pos, grid):
    """C1: position must be inside grid."""
    r, c = pos
    return 0 <= r < len(grid) and 0 <= c < len(grid[0])

def _c2_not_wall(pos, grid):
    """C2: position must not be a Wall tile."""
    r, c = pos
    return grid[r][c] != WALL

def _c3_not_obstacle(pos, obstacle_positions):
    """C3: position must not be occupied by a dynamic obstacle."""
    return pos not in obstacle_positions

def _c4_hunter_safe_zone(hunter_move, escapee_pos, grid):
    """C4: Hunter cannot move onto (or stay on) Escapee tile when Escapee is on a Safe Zone."""
    er, ec = escapee_pos
    if grid[er][ec] == SAFE_ZONE and hunter_move == escapee_pos:
        return False
    # Also block: if the tile hunter wants to move TO is a Safe Zone that the escapee is on
    hr, hc = hunter_move
    if grid[hr][hc] == SAFE_ZONE and hunter_move == escapee_pos:
        return False
    return True

def _c5_escapee_into_hunter(escapee_move, hunter_pos):
    """C5: Escapee cannot walk directly into Hunter's current tile."""
    return escapee_move != hunter_pos

def _c6_consumed_powerup(pos, consumed_powerups):
    """C6: Power-up tile is invalid if already consumed."""
    return pos not in consumed_powerups


# ── DOMAIN BUILDER ────────────────────────────────────────────────────────────
def build_domain(grid, pos, obstacle_positions, consumed_powerups):
    """
    Build the initial domain for an agent: all adjacent tiles that
    satisfy unary constraints (C1, C2, C3, C6).
    Includes the current tile as a 'stay' option.
    """
    domain = []
    for nb in get_neighbors(grid, pos, obstacle_positions):
        if (_c1_in_bounds(nb, grid)
                and _c2_not_wall(nb, grid)
                and _c3_not_obstacle(nb, obstacle_positions)
                and _c6_consumed_powerup(nb, consumed_powerups)):
            domain.append(nb)
    # Add 'stay' option (null move)
    if _c3_not_obstacle(pos, obstacle_positions):
        if pos not in domain:
            domain.append(pos)
    return domain


# ── FORWARD CHECKING ──────────────────────────────────────────────────────────
def forward_check(hunter_domain, escapee_domain,
                  hunter_pos, escapee_pos, grid,
                  obstacle_positions, consumed_powerups):
    """
    Apply Forward Checking:
    1. Assign Hunter's best move (first in domain as a proxy — real
       assignment comes from Minimax/Expectimax in agents.py).
    2. Prune Escapee domain: remove values that violate C4, C5.
    3. Assign Escapee's best move (first in pruned domain).
    4. Prune Hunter domain: remove values that violate C4.

    Returns updated (hunter_domain, escapee_domain, pruned_h, pruned_e, violations)
    """
    pruned_h    = []
    pruned_e    = []
    violations  = []

    # Prune Hunter domain using C4
    new_h_domain = []
    for hm in hunter_domain:
        if _c4_hunter_safe_zone(hm, escapee_pos, grid):
            new_h_domain.append(hm)
        else:
            pruned_h.append(hm)
            if "C4" not in violations:
                violations.append("C4: Hunter blocked by Safe Zone immunity")

    # Prune Escapee domain using C5
    new_e_domain = []
    for em in escapee_domain:
        if _c5_escapee_into_hunter(em, hunter_pos):
            new_e_domain.append(em)
        else:
            pruned_e.append(em)
            if "C5" not in violations:
                violations.append("C5: Escapee blocked from Hunter tile")

    return new_h_domain, new_e_domain, pruned_h, pruned_e, violations


# ── MAIN ENTRY POINT ──────────────────────────────────────────────────────────
def validate_and_filter(grid, hunter_pos, escapee_pos,
                         obstacle_positions, consumed_powerups):
    """
    Full CSP pipeline for one turn:
      1. Build initial domains.
      2. Apply forward checking (prune binary constraint violations).
      3. Return CSPState for visualisation and filtered domains for agents.

    Returns:
        hunter_domain   : list of valid moves for Hunter
        escapee_domain  : list of valid moves for Escapee
        csp_state       : CSPState object for the visualiser
    """
    state = CSPState()

    # Build initial domains
    h_domain = build_domain(grid, hunter_pos,  obstacle_positions, consumed_powerups)
    e_domain = build_domain(grid, escapee_pos, obstacle_positions, consumed_powerups)

    state.hunter_domain  = list(h_domain)
    state.escapee_domain = list(e_domain)

    # Forward checking
    h_domain, e_domain, pruned_h, pruned_e, violations = forward_check(
        h_domain, e_domain,
        hunter_pos, escapee_pos,
        grid, obstacle_positions, consumed_powerups
    )

    state.hunter_pruned  = pruned_h
    state.escapee_pruned = pruned_e
    state.violations     = violations
    state.backtrack      = (len(h_domain) == 0 or len(e_domain) == 0)

    # Fallback: if domain is empty, allow staying in place
    if not h_domain:
        h_domain = [hunter_pos]
    if not e_domain:
        e_domain = [escapee_pos]

    return h_domain, e_domain, state
