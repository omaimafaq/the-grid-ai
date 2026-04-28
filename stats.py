"""
stats.py
--------
Tracks per-turn performance metrics for both agents.
Used by game.py to draw live performance graphs (sir's feedback).

Tracked metrics:
    - Hunter nodes explored per turn
    - Escapee nodes explored per turn
    - Manhattan distance between agents per turn
    - CSP domain sizes per turn
    - Algorithm used per turn (for labelling)
"""


class GameStats:
    def __init__(self):
        self.turns              = []    # [1, 2, 3, ...]
        self.hunter_nodes       = []    # nodes explored by Hunter each turn
        self.escapee_nodes      = []    # nodes explored by Escapee each turn
        self.distances          = []    # manhattan dist between agents
        self.hunter_domain_size = []    # CSP domain size for Hunter
        self.escapee_domain_size= []    # CSP domain size for Escapee
        self.csp_violations     = []    # number of constraints fired
        self.hunter_algos       = []    # algo label string
        self.escapee_algos      = []    # algo label string

    def record(self, turn, hunter_nodes, escapee_nodes,
               distance, h_domain, e_domain,
               n_violations, h_algo, e_algo):
        self.turns.append(turn)
        self.hunter_nodes.append(hunter_nodes)
        self.escapee_nodes.append(escapee_nodes)
        self.distances.append(distance)
        self.hunter_domain_size.append(len(h_domain))
        self.escapee_domain_size.append(len(e_domain))
        self.csp_violations.append(n_violations)
        self.hunter_algos.append(h_algo)
        self.escapee_algos.append(e_algo)

    def summary(self):
        if not self.turns:
            return {}
        return {
            "total_turns":         len(self.turns),
            "avg_hunter_nodes":    sum(self.hunter_nodes) / len(self.hunter_nodes),
            "avg_escapee_nodes":   sum(self.escapee_nodes) / len(self.escapee_nodes),
            "avg_distance":        sum(self.distances) / len(self.distances),
            "total_csp_violations":sum(self.csp_violations),
            "min_distance":        min(self.distances),
            "max_distance":        max(self.distances),
        }
