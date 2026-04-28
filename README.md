# The Grid — Hunter vs Escape AI
### CS 2005: Artificial Intelligence | Final Project (v2 — Revised)

---

## Setup & Run
```bash
pip install pygame        # Python 3.12 / 3.13
# OR on Python 3.14:
pip install pygame-ce

python game.py
```

---

## Game Modes (select from menu on launch)

| Mode | Description | Controls |
|------|-------------|----------|
| **AI vs AI** | Watch both agents play automatically | SPACE = step, A = auto |
| **Human vs AI** | YOU are the Escapee, AI hunts you | W A S D or Arrow keys to move |
| **Human vs Human** | P1 = Escapee, P2 = Hunter, same keyboard | P1: WASD  P2: IJKL  ENTER = confirm |

---

## All Controls

| Key | Action |
|-----|--------|
| SPACE | Step one turn (AI vs AI) |
| A | Toggle auto-play (AI vs AI) |
| W A S D | Escapee moves (Human vs AI / HvH) |
| I J K L | Hunter moves (Human vs Human) |
| ENTER | Execute turn (Human vs Human — after both players move) |
| D | Cycle AI difficulty: Easy → Hard → Expert |
| R | Reset same map |
| N | New random map |
| M | Back to menu |
| ESC | Quit |

---

## Algorithms

| Algorithm | Agent | Purpose |
|-----------|-------|---------|
| DFS | Escapee | Fog-of-war tile exploration |
| BFS | Escapee | Find nearest Safe Zone |
| UCS | Escapee | Weighted terrain (swamps cost=3) |
| A* | Escapee + Hunter | Emergency escape + optimal pursuit |
| Greedy BFS | Hunter (Easy) | Fast suboptimal pursuit |
| Minimax + α-β | Hunter (Hard) | Adversarial strategic lookahead |
| Expectimax | Hunter (Expert) | Probabilistic opponent modelling |
| CSP + Forward Checking | Both | Move validation & domain pruning |

---

## Project Structure

```
hunter_escape_game_v2/
├── game.py        ← Main game loop + 3 mode support + pygame UI
├── menu.py        ← Animated mode selection screen
├── grid.py        ← Map, tile types, dynamic obstacles
├── algorithms.py  ← BFS, DFS, UCS, Greedy BFS, A*
├── minimax.py     ← Minimax + Alpha-Beta, Expectimax
├── csp.py         ← CSP with Forward Checking
├── agents.py      ← EscapeAgent + HunterAgent classes
├── stats.py       ← Performance metric tracking (for graphs)
└── requirements.txt
```

---

## Tile Legend

| Symbol | Meaning | Effect |
|--------|---------|--------|
| . | Open | Normal (cost=1) |
| # | Wall | Impassable |
| ~ | Swamp | Slow terrain (cost=3) |
| S | Safe Zone | Escapee immune to capture here |
| T | Trap | Slows Escapee 2 turns |
| P | Power-Up | Boosts DFS vision range 4 turns |
| O | Dynamic Obstacle | Moves every turn, blocks paths |
| E | Escapee | Blue agent |
| H | Hunter | Red agent |

---

## Sir's Feedback — All Changes Made

| Feedback | Implementation |
|----------|----------------|
| Partial observability | Fog-of-war on all unseen tiles |
| Dynamic elements | 4 moving obstacles per map |
| A* for Escape agent | Used in emergency (Hunter ≤4 tiles away) |
| Expectimax | Expert difficulty mode |
| Better evaluation function | 6-component scoring |
| Performance graphs | Live graphs at bottom of screen |
| Clearer node visualisation | Fading dots show explored nodes each turn |
| Advanced CSP (forward checking) | Full FC with pruning log in panel |
