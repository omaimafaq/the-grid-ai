"""
game.py
-------
Main game loop supporting three modes:

    ai_vs_ai        Both agents are AI-controlled. SPACE / A to step.
    human_vs_ai     Human plays Escapee (WASD / arrows). Hunter is AI.
    human_vs_human  P1 = Escapee (WASD), P2 = Hunter (arrows). ENTER confirms.

Human controls:
    Escapee (P1) : W=up  S=down  A=left  D=right   (or arrow keys)
    Hunter  (P2) : I=up  K=down  J=left  L=right   (or arrow keys)
    In human_vs_human, both players queue a move then ENTER executes the turn.

Other keys:
    SPACE   : step (AI vs AI)
    A       : toggle auto-play (AI vs AI)
    R       : reset same map/mode
    N       : new random map
    M       : return to mode selection menu
    ESC     : quit
"""

import pygame
import sys
import time
import random
from grid import (
    generate_grid, OPEN, WALL, SWAMP, SAFE_ZONE, TRAP, POWER_UP,
    spawn_obstacles, is_valid, get_neighbors
)
from agents    import EscapeAgent, HunterAgent
from csp       import validate_and_filter
from algorithms import manhattan, dfs_explore
from stats     import GameStats

# ─── LAYOUT ──────────────────────────────────────────────────────────────────
ROWS    = 16
COLS    = 16
TILE    = 34
GRID_W  = COLS * TILE
GRID_H  = ROWS * TILE
MARGIN  = 8
PANEL_W = 270
GRAPH_H = 130
WIN_W   = GRID_W + MARGIN*3 + PANEL_W
WIN_H   = GRID_H + MARGIN*2 + GRAPH_H + 30
FPS     = 60
AUTO_SPD= 0.5

# ─── PALETTE ─────────────────────────────────────────────────────────────────
BG        = (16, 17, 22)
PANEL_BG  = (24, 26, 34)
GRAPH_BG  = (20, 22, 30)
GRID_LINE = (35, 38, 50)
DIVIDER   = (45, 48, 62)
TXT_PRI   = (220, 222, 235)
TXT_SEC   = (120, 125, 150)
TXT_WARN  = (230, 140, 50)
TXT_GOOD  = (70,  200, 120)
TXT_BAD   = (220, 65,  65)
TXT_INFO  = (80,  160, 240)
HUNTER_C  = (220, 65,  65)
ESCAPE_C  = (65,  180, 235)
OBSTACLE_C= (210, 110, 30)
GRAPH_H_C = (220, 80,  80)
GRAPH_E_C = (60,  170, 230)
GRAPH_D_C = (180, 160, 60)
EXPLORE_H = (255, 100, 100)
EXPLORE_E = (80,  200, 255)

TILE_DRAW = {
    OPEN:      (40,  44,  52),
    WALL:      (65,  68,  80),
    SWAMP:     (28,  75,  38),
    SAFE_ZONE: (20,  85,  155),
    TRAP:      (140, 38,  38),
    POWER_UP:  (185, 145, 0),
}
TILE_LBL = {WALL:"#", SWAMP:"~", SAFE_ZONE:"S", TRAP:"T", POWER_UP:"P"}

# ── Human input direction maps ────────────────────────────────────────────────
# Escapee uses WASD
DIR_ESCAPE_KEYS = {
    pygame.K_w: (-1,0), pygame.K_s: (1,0),
    pygame.K_a: (0,-1), pygame.K_d: (0,1),
}
# Hunter uses IJKL
DIR_HUNTER_KEYS = {
    pygame.K_i: (-1,0), pygame.K_k: (1,0),
    pygame.K_j: (0,-1), pygame.K_l: (0,1),
}
# In human_vs_ai, escapee can ALSO use arrow keys
DIR_ARROWS = {
    pygame.K_UP:(-1,0), pygame.K_DOWN:(1,0),
    pygame.K_LEFT:(0,-1), pygame.K_RIGHT:(0,1),
}


class Game:
    def __init__(self, mode="ai_vs_ai", difficulty="hard", seed=42):
        self.mode       = mode
        self.difficulty = difficulty
        self.seed       = seed
        self._setup()

    def _setup(self):
        self.grid        = generate_grid(ROWS, COLS, seed=self.seed)
        self.obstacles   = spawn_obstacles(self.grid, count=4, seed=self.seed+1)
        self.hunter      = HunterAgent((0,0), difficulty=self.difficulty)
        self.escapee     = EscapeAgent((ROWS-1, COLS-1))
        self.consumed_pu = set()

        self.turn        = 0
        self.max_turns   = 120
        self.game_over   = False
        self.winner      = None
        self.auto_play   = False
        self.last_auto   = time.time()

        # Fog
        self.fog_tiles   = {(r,c) for r in range(ROWS) for c in range(COLS)}
        revealed, _      = dfs_explore(self.grid, self.escapee.pos, max_depth=5)
        self.fog_tiles  -= revealed

        self.explorer_overlay = []   # [[pos, alpha, color], ...]
        self.csp_state        = None
        self.stats            = GameStats()
        self.messages         = [self._welcome()]
        self.turn_msg_h       = ""
        self.turn_msg_e       = ""

        # Human input queues
        self.pending_escape   = None   # tile chosen by human escapee this turn
        self.pending_hunter   = None   # tile chosen by human hunter this turn
        self.p1_ready         = False
        self.p2_ready         = False

    def _welcome(self):
        if self.mode == "ai_vs_ai":
            return "AI vs AI — SPACE to step  |  A = auto-play  |  M = menu"
        elif self.mode == "human_vs_ai":
            return "YOU are the Escapee — move with W A S D  |  Survive 120 turns!"
        else:
            return "P1 (Escapee) = WASD   P2 (Hunter) = IJKL   ENTER = confirm turn"

    # ── VALID HUMAN MOVE ─────────────────────────────────────────────────────
    def _try_move(self, pos, dr, dc):
        nr, nc  = pos[0]+dr, pos[1]+dc
        obs_pos = {o.pos for o in self.obstacles}
        if is_valid(self.grid, (nr,nc), obs_pos):
            return (nr, nc)
        return pos   # stay if blocked

    # ── KEY HANDLING ─────────────────────────────────────────────────────────
    def handle_key(self, key):
        if self.game_over:
            return

        # ── AI vs AI ─────────────────────────────────────────────────────────
        if self.mode == "ai_vs_ai":
            if key == pygame.K_SPACE:
                self._step_ai_vs_ai()
            elif key == pygame.K_a:
                self.auto_play = not self.auto_play
                self.messages.insert(0, "Auto-play " + ("ON" if self.auto_play else "OFF"))

        # ── Human (Escapee) vs AI (Hunter) ───────────────────────────────────
        elif self.mode == "human_vs_ai":
            moved = False
            if key in DIR_ESCAPE_KEYS:
                dr, dc = DIR_ESCAPE_KEYS[key]
                self.pending_escape = self._try_move(self.escapee.pos, dr, dc)
                moved = True
            elif key in DIR_ARROWS:
                dr, dc = DIR_ARROWS[key]
                self.pending_escape = self._try_move(self.escapee.pos, dr, dc)
                moved = True
            if moved:
                self._step_human_vs_ai()

        # ── Human vs Human ────────────────────────────────────────────────────
        elif self.mode == "human_vs_human":
            # P1 — Escapee — WASD
            if key in DIR_ESCAPE_KEYS and not self.p1_ready:
                dr, dc = DIR_ESCAPE_KEYS[key]
                self.pending_escape = self._try_move(self.escapee.pos, dr, dc)
                self.p1_ready = True
                self.messages.insert(0, "P1 move queued — waiting for P2 (IJKL)...")

            # P2 — Hunter — IJKL
            elif key in DIR_HUNTER_KEYS and not self.p2_ready:
                dr, dc = DIR_HUNTER_KEYS[key]
                self.pending_hunter = self._try_move(self.hunter.pos, dr, dc)
                self.p2_ready = True
                self.messages.insert(0, "P2 move queued — press ENTER to execute!")

            # ENTER — execute only when both ready
            elif key == pygame.K_RETURN:
                if self.p1_ready and self.p2_ready:
                    self._step_human_vs_human()
                elif not self.p1_ready:
                    self.messages.insert(0, "P1 hasn't moved yet! Use W A S D")
                else:
                    self.messages.insert(0, "P2 hasn't moved yet! Use I J K L")

    # ── STEP: AI vs AI ────────────────────────────────────────────────────────
    def _step_ai_vs_ai(self):
        if self.game_over: return
        self.turn += 1
        obs_pos = {o.pos for o in self.obstacles}

        h_dom, e_dom, self.csp_state = validate_and_filter(
            self.grid, self.hunter.pos, self.escapee.pos, obs_pos, self.consumed_pu)

        prev_e = self.escapee.nodes_explored
        prev_h = self.hunter.nodes_explored

        # Escapee AI move
        new_e = self.escapee.choose_move(
            self.grid, self.hunter.pos, e_dom, obs_pos)
        self.escapee.pos = new_e
        trap_msg = self.escapee.apply_tile_effect(self.grid)
        self._consume_powerup()
        self._update_fog()
        for p in self.escapee.last_explored[:30]:
            self.explorer_overlay.append([p, 180, EXPLORE_E])
        self.turn_msg_e = self.escapee.last_algo
        if trap_msg:
            self.messages.insert(0, f"E: {trap_msg}")

        # Hunter AI move
        new_h = self.hunter.choose_move(
            self.grid, self.escapee.pos, h_dom, obs_pos)
        self.hunter.pos = new_h
        for p in self.hunter.last_explored[:30]:
            self.explorer_overlay.append([p, 180, EXPLORE_H])
        self.turn_msg_h = self.hunter.last_algo

        self._move_obstacles()
        self._record_stats(prev_h, prev_e, h_dom, e_dom)
        self._tick()

    # ── STEP: Human Escapee vs AI Hunter ─────────────────────────────────────
    def _step_human_vs_ai(self):
        if self.game_over or self.pending_escape is None: return
        self.turn += 1
        obs_pos = {o.pos for o in self.obstacles}

        h_dom, e_dom, self.csp_state = validate_and_filter(
            self.grid, self.hunter.pos, self.escapee.pos, obs_pos, self.consumed_pu)

        prev_e = self.escapee.nodes_explored
        prev_h = self.hunter.nodes_explored

        # Human escapee move (CSP checked)
        if self.pending_escape in e_dom:
            self.escapee.pos = self.pending_escape
        self.pending_escape = None
        trap_msg = self.escapee.apply_tile_effect(self.grid)
        self._consume_powerup()
        self._update_fog()
        self.turn_msg_e = "Human (WASD)"
        if trap_msg:
            self.messages.insert(0, f"E: {trap_msg}")

        # AI hunter move
        new_h = self.hunter.choose_move(
            self.grid, self.escapee.pos, h_dom, obs_pos)
        self.hunter.pos = new_h
        for p in self.hunter.last_explored[:30]:
            self.explorer_overlay.append([p, 180, EXPLORE_H])
        self.turn_msg_h = self.hunter.last_algo

        self._move_obstacles()
        self._record_stats(prev_h, prev_e, h_dom, e_dom)
        self._tick()

    # ── STEP: Human vs Human ─────────────────────────────────────────────────
    def _step_human_vs_human(self):
        if self.game_over: return
        self.turn += 1
        obs_pos = {o.pos for o in self.obstacles}

        h_dom, e_dom, self.csp_state = validate_and_filter(
            self.grid, self.hunter.pos, self.escapee.pos, obs_pos, self.consumed_pu)

        prev_e = self.escapee.nodes_explored
        prev_h = self.hunter.nodes_explored

        # P1 Escapee move
        move_e = self.pending_escape or self.escapee.pos
        if move_e in e_dom:
            self.escapee.pos = move_e
        trap_msg = self.escapee.apply_tile_effect(self.grid)
        self._consume_powerup()
        self._update_fog()
        self.turn_msg_e = "Human P1 (WASD)"
        if trap_msg:
            self.messages.insert(0, f"E: {trap_msg}")

        # P2 Hunter move
        move_h = self.pending_hunter or self.hunter.pos
        if move_h in h_dom:
            self.hunter.pos = move_h
        self.turn_msg_h = "Human P2 (IJKL)"

        # Reset all pending state
        self.pending_escape = None
        self.pending_hunter = None
        self.p1_ready       = False
        self.p2_ready       = False

        self._move_obstacles()
        self._record_stats(prev_h, prev_e, h_dom, e_dom)
        self._tick()

    # ── SHARED HELPERS ────────────────────────────────────────────────────────
    def _consume_powerup(self):
        er, ec = self.escapee.pos
        if self.grid[er][ec] == POWER_UP:
            self.consumed_pu.add(self.escapee.pos)

    def _update_fog(self):
        revealed, _ = dfs_explore(self.grid, self.escapee.pos, max_depth=6)
        self.fog_tiles -= revealed

    def _move_obstacles(self):
        occupied = {self.hunter.pos, self.escapee.pos}
        for ob in self.obstacles:
            ob.move(self.grid, occupied)
            occupied.add(ob.pos)
            if ob.pos == self.escapee.pos and self.escapee.slowed_turns == 0:
                self.escapee.slowed_turns += 1

    def _record_stats(self, prev_h, prev_e, h_dom, e_dom):
        dist = manhattan(self.hunter.pos, self.escapee.pos)
        self.stats.record(
            self.turn,
            self.hunter.nodes_explored  - prev_h,
            self.escapee.nodes_explored - prev_e,
            dist, h_dom, e_dom,
            len(self.csp_state.violations) if self.csp_state else 0,
            self.hunter.last_algo, self.escapee.last_algo
        )

    def _tick(self):
        # Fade explored overlay
        self.explorer_overlay = [
            [p, a-22, c] for p, a, c in self.explorer_overlay if a > 22
        ]
        # Trim messages
        if len(self.messages) > 6:
            self.messages = self.messages[:6]
        # Win check — Safe Zone gives full immunity, hunter cannot capture there
        er, ec = self.escapee.pos
        escapee_is_safe = (self.grid[er][ec] == SAFE_ZONE)
        if self.hunter.pos == self.escapee.pos and not escapee_is_safe:
            self.game_over = True
            self.winner    = "HUNTER"
            who = "P2" if self.mode == "human_vs_human" else "Hunter"
            self.messages.insert(0, f"{who} captured the Escapee!")
        elif self.hunter.pos == self.escapee.pos and escapee_is_safe:
            self.messages.insert(0, "Hunter reached you — but you're on a Safe Zone! Protected!")
        elif self.turn >= self.max_turns:
            self.game_over = True
            self.winner    = "ESCAPEE"
            self.messages.insert(0, f"Escapee survived {self.max_turns} turns — YOU WIN!")

    # ── DRAW ──────────────────────────────────────────────────────────────────
    def draw(self, screen, fonts):
        screen.fill(BG)
        self._draw_grid(screen, fonts)
        self._draw_explorer_overlay(screen)
        self._draw_paths(screen)
        self._draw_fog(screen)
        self._draw_obstacles(screen, fonts)
        self._draw_pending(screen)
        self._draw_agents(screen, fonts)
        self._draw_panel(screen, fonts)
        self._draw_graphs(screen, fonts)
        self._draw_statusbar(screen, fonts)

    def _tx(self, c): return MARGIN + c * TILE
    def _ty(self, r): return MARGIN + r * TILE
    def _tr(self, r, c): return pygame.Rect(self._tx(c), self._ty(r), TILE, TILE)

    def _draw_grid(self, screen, fonts):
        for r in range(ROWS):
            for c in range(COLS):
                tile  = self.grid[r][c]
                color = TILE_DRAW.get(tile, (40,44,52))
                rect  = self._tr(r, c)
                pygame.draw.rect(screen, color, rect)
                pygame.draw.rect(screen, GRID_LINE, rect, 1)
                lbl = TILE_LBL.get(tile)
                if lbl:
                    s = fonts['sm'].render(lbl, True, (180,180,180))
                    screen.blit(s, (rect.x+3, rect.y+3))

    def _draw_explorer_overlay(self, screen):
        for (r,c), alpha, color in self.explorer_overlay:
            if (r,c) in self.fog_tiles: continue
            s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
            a = max(0, min(180, int(alpha)))
            pygame.draw.circle(s, (*color, a), (TILE//2, TILE//2), 6)
            screen.blit(s, (self._tx(c), self._ty(r)))

    def _draw_paths(self, screen):
        for pos in getattr(self.hunter, 'last_path', [])[1:]:
            r, c = pos
            if (r,c) in self.fog_tiles: continue
            s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
            s.fill((220,70,70,50))
            screen.blit(s, (self._tx(c), self._ty(r)))
        for pos in getattr(self.escapee, 'last_path', [])[1:]:
            r, c = pos
            s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
            s.fill((65,180,235,50))
            screen.blit(s, (self._tx(c), self._ty(r)))

    def _draw_fog(self, screen):
        for (r,c) in self.fog_tiles:
            s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
            s.fill((8,9,14,215))
            screen.blit(s, (self._tx(c), self._ty(r)))

    def _draw_obstacles(self, screen, fonts):
        for ob in self.obstacles:
            r, c = ob.pos
            if (r,c) in self.fog_tiles: continue
            rect = self._tr(r, c)
            s    = pygame.Surface((TILE,TILE), pygame.SRCALPHA)
            s.fill((*OBSTACLE_C, 200))
            screen.blit(s, (rect.x, rect.y))
            lbl = fonts['sm'].render("O", True, (255,255,255))
            screen.blit(lbl, (rect.x+TILE//2-lbl.get_width()//2,
                               rect.y+TILE//2-lbl.get_height()//2))

    def _draw_pending(self, screen):
        """Show where the human player WILL move before ENTER is pressed."""
        if self.pending_escape:
            r, c = self.pending_escape
            s = pygame.Surface((TILE,TILE), pygame.SRCALPHA)
            s.fill((*ESCAPE_C, 70))
            pygame.draw.rect(s, (*ESCAPE_C, 220), pygame.Rect(0,0,TILE,TILE), 3)
            screen.blit(s, (self._tx(c), self._ty(r)))

        if self.pending_hunter:
            r, c = self.pending_hunter
            s = pygame.Surface((TILE,TILE), pygame.SRCALPHA)
            s.fill((*HUNTER_C, 70))
            pygame.draw.rect(s, (*HUNTER_C, 220), pygame.Rect(0,0,TILE,TILE), 3)
            screen.blit(s, (self._tx(c), self._ty(r)))

    def _draw_agents(self, screen, fonts):
        for pos, color, lbl in [
            (self.escapee.pos, ESCAPE_C, "E"),
            (self.hunter.pos,  HUNTER_C, "H"),
        ]:
            r, c   = pos
            rect   = self._tr(r, c)
            cx, cy = rect.centerx, rect.centery
            pygame.draw.circle(screen, color, (cx,cy), TILE//2-4)
            pygame.draw.circle(screen, (255,255,255), (cx,cy), TILE//2-4, 2)
            s = fonts['md'].render(lbl, True, (10,10,20) if lbl=="E" else (255,255,255))
            screen.blit(s, (cx-s.get_width()//2, cy-s.get_height()//2))

    def _draw_panel(self, screen, fonts):
        px, py = GRID_W + MARGIN*2, MARGIN
        pw, ph = PANEL_W, GRID_H

        pygame.draw.rect(screen, PANEL_BG, pygame.Rect(px,py,pw,ph), border_radius=6)
        pygame.draw.rect(screen, DIVIDER,  pygame.Rect(px,py,pw,ph), 1, border_radius=6)

        y = py + 12
        x = px + 12

        def txt(text, color=TXT_PRI, font=None, dx=0):
            nonlocal y
            f = font or fonts['md']
            s = f.render(text, True, color)
            screen.blit(s, (x+dx, y))
            y += s.get_height() + 3

        def sep():
            nonlocal y
            pygame.draw.line(screen, DIVIDER, (x-4,y+2),(x+pw-20,y+2),1)
            y += 8

        # Mode badge
        mode_info = {
            "ai_vs_ai":       ("AI  vs  AI",     TXT_INFO),
            "human_vs_ai":    ("Human vs AI",    TXT_WARN),
            "human_vs_human": ("Human vs Human", TXT_GOOD),
        }
        ml, mc = mode_info[self.mode]
        txt(ml, mc, fonts['xl'])
        if self.mode != "human_vs_human":
            dc = TXT_BAD if self.difficulty=="expert" else (TXT_WARN if self.difficulty=="hard" else TXT_GOOD)
            txt(f"AI: {self.difficulty.upper()}", dc, fonts['lg'])
        sep()

        dist = manhattan(self.hunter.pos, self.escapee.pos)
        txt(f"Turn : {self.turn} / {self.max_turns}", TXT_SEC)
        dc = TXT_BAD if dist<=3 else (TXT_WARN if dist<=6 else TXT_GOOD)
        txt(f"Dist : {dist} tiles", dc)
        sep()

        # ── Escapee block ─────────────────────────────────────────────────────
        elbl = {"ai_vs_ai":"ESCAPEE [E]","human_vs_ai":"ESCAPEE [YOU]","human_vs_human":"ESCAPEE [P1]"}
        txt(elbl[self.mode], ESCAPE_C, fonts['lg'])
        txt(f"Pos    : {self.escapee.pos}", TXT_SEC)
        txt(f"Safe   : {'YES ✓' if self.escapee.on_safe_zone else 'no'}",
            TXT_GOOD if self.escapee.on_safe_zone else TXT_SEC)
        txt(f"Slowed : {self.escapee.slowed_turns}t",
            TXT_WARN if self.escapee.slowed_turns>0 else TXT_SEC)
        txt(f"PwrUp  : {self.escapee.power_up_turns}t",
            TXT_GOOD if self.escapee.power_up_turns>0 else TXT_SEC)
        if self.mode == "ai_vs_ai":
            txt(f"BFS:{self.escapee.bfs_calls} DFS:{self.escapee.dfs_calls}", TXT_SEC, dx=8)
            txt(f"UCS:{self.escapee.ucs_calls} A*:{self.escapee.astar_calls}", TXT_SEC, dx=8)
            txt(f"Nodes:{self.escapee.nodes_explored}", TXT_SEC, dx=8)
            txt(f"Algo: {(self.turn_msg_e or '—')[:26]}", ESCAPE_C, fonts['sm'])
        elif self.mode == "human_vs_ai":
            rc = TXT_GOOD if self.pending_escape else TXT_WARN
            rt = "Move queued!" if self.pending_escape else "Waiting for input..."
            txt(rt, rc, fonts['sm'])
        else:
            p1c = TXT_GOOD if self.p1_ready else TXT_WARN
            txt(f"P1 ready: {'YES' if self.p1_ready else 'no — press W/A/S/D'}", p1c, fonts['sm'])
        sep()

        # ── Hunter block ──────────────────────────────────────────────────────
        hlbl = {"ai_vs_ai":"HUNTER [AI]","human_vs_ai":"HUNTER [AI]","human_vs_human":"HUNTER [P2]"}
        txt(hlbl[self.mode], HUNTER_C, fonts['lg'])
        txt(f"Pos    : {self.hunter.pos}", TXT_SEC)
        if self.mode == "ai_vs_ai":
            txt(f"A*:{self.hunter.astar_calls} MM:{self.hunter.minimax_calls}", TXT_SEC, dx=8)
            txt(f"EX:{self.hunter.expectimax_calls} Nodes:{self.hunter.nodes_explored}", TXT_SEC, dx=8)
            txt(f"Algo: {(self.turn_msg_h or '—')[:26]}", HUNTER_C, fonts['sm'])
        elif self.mode == "human_vs_human":
            p2c = TXT_GOOD if self.p2_ready else TXT_WARN
            txt(f"P2 ready: {'YES' if self.p2_ready else 'no — press I/J/K/L'}", p2c, fonts['sm'])
            if self.p1_ready and self.p2_ready:
                txt(">> Press ENTER to execute! <<", TXT_GOOD)
        else:
            txt(f"Algo: {(self.turn_msg_h or '—')[:26]}", HUNTER_C, fonts['sm'])
        sep()

        # ── CSP block ─────────────────────────────────────────────────────────
        txt("CSP (Fwd Checking)", TXT_INFO, fonts['lg'])
        if self.csp_state:
            cs = self.csp_state
            txt(f"H domain : {len(cs.hunter_domain)} moves", TXT_SEC)
            txt(f"E domain : {len(cs.escapee_domain)} moves", TXT_SEC)
            txt(f"H pruned : {len(cs.hunter_pruned)}", TXT_WARN if cs.hunter_pruned else TXT_SEC)
            txt(f"E pruned : {len(cs.escapee_pruned)}", TXT_WARN if cs.escapee_pruned else TXT_SEC)
            txt(f"Backtrack: {'YES' if cs.backtrack else 'no'}",
                TXT_BAD if cs.backtrack else TXT_SEC)
        sep()

        # ── Controls block ────────────────────────────────────────────────────
        txt("Controls:", TXT_SEC)
        if self.mode == "ai_vs_ai":
            controls = ["SPACE step | A auto","R reset | N new map","M menu | ESC quit"]
        elif self.mode == "human_vs_ai":
            controls = ["W A S D / Arrows → move","R reset | N new map","M menu | ESC quit"]
        else:
            controls = ["P1: W A S D to move","P2: I J K L to move",
                        "ENTER → execute turn","R reset | M menu | ESC quit"]
        for c in controls:
            txt(c, TXT_SEC, fonts['sm'], dx=4)

        # ── Game over banner ──────────────────────────────────────────────────
        if self.game_over:
            bh = 60
            by = py + ph//2 - bh//2
            bc = (160,28,28) if self.winner=="HUNTER" else (28,90,170)
            pygame.draw.rect(screen, bc, pygame.Rect(px+8,by,pw-16,bh), border_radius=8)
            msg = "HUNTER WINS!" if self.winner=="HUNTER" else "ESCAPEE WINS!"
            s   = fonts['xl'].render(msg, True, (255,255,255))
            screen.blit(s, (px+pw//2-s.get_width()//2, by+8))
            s2  = fonts['sm'].render("M=menu  R=replay  N=new map", True, (200,200,200))
            screen.blit(s2, (px+pw//2-s2.get_width()//2, by+bh-18))

    def _draw_graphs(self, screen, fonts):
        gy = GRID_H + MARGIN*2 + 4
        gw = (WIN_W - MARGIN*3) // 2
        gh = GRAPH_H - 8

        for gx, label, series, cols_ in [
            (MARGIN,        "Nodes Explored / Turn",
             [self.stats.hunter_nodes, self.stats.escapee_nodes],
             [GRAPH_H_C, GRAPH_E_C]),
            (MARGIN*2+gw,   "Agent Distance Over Time",
             [self.stats.distances],
             [GRAPH_D_C]),
        ]:
            grect = pygame.Rect(gx, gy, gw, gh)
            pygame.draw.rect(screen, GRAPH_BG, grect, border_radius=4)
            pygame.draw.rect(screen, DIVIDER,  grect, 1, border_radius=4)
            ls = fonts['sm'].render(label, True, TXT_SEC)
            screen.blit(ls, (gx+6, gy+4))
            if len(self.stats.turns) >= 2:
                all_v = [v for s in series for v in s]
                mv    = max(all_v or [1], default=1)
                for s_, c_ in zip(series, cols_):
                    self._line_graph(screen, gx+8, gy+20, gw-16, gh-28, s_, mv, c_)

        # Legends
        legy = gy + gh - 14
        for gx, items in [
            (MARGIN, [(GRAPH_H_C,"Hunter"),(GRAPH_E_C,"Escapee")]),
            (MARGIN*2+gw, [(GRAPH_D_C,"Distance")]),
        ]:
            ox = gx + 8
            for clr, name in items:
                pygame.draw.line(screen, clr, (ox,legy+5),(ox+16,legy+5), 2)
                ls = fonts['sm'].render(name, True, clr)
                screen.blit(ls, (ox+18, legy))
                ox += ls.get_width() + 32

    def _line_graph(self, screen, x, y, w, h, data, max_val, color):
        if len(data) < 2 or max_val == 0: return
        n     = min(len(data), w//3)
        pts   = data[-n:]
        step  = w / max(len(pts)-1, 1)
        points= []
        for i, val in enumerate(pts):
            px_ = int(x + i*step)
            py_ = int(y + h - (val/max_val)*h)
            py_ = max(y, min(y+h, py_))
            points.append((px_, py_))
        if len(points) >= 2:
            pygame.draw.lines(screen, color, False, points, 2)

    def _draw_statusbar(self, screen, fonts):
        msg = self.messages[0] if self.messages else ""
        c   = TXT_WARN if any(w in msg.lower() for w in
              ["capture","surviv","trap","power","queued","waiting","p1","p2"]) else TXT_SEC
        s   = fonts['sm'].render(msg, True, c)
        screen.blit(s, (MARGIN+4, WIN_H-20))


# ── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("The Grid — Hunter vs Escape AI  |  CS 2005")
    clock  = pygame.time.Clock()

    fonts = {
        'xl': pygame.font.SysFont("monospace", 16, bold=True),
        'lg': pygame.font.SysFont("monospace", 13, bold=True),
        'md': pygame.font.SysFont("monospace", 11),
        'sm': pygame.font.SysFont("monospace", 10),
    }

    while True:
        # Show menu
        from menu import MenuScreen
        menu       = MenuScreen(screen)
        mode, diff = menu.run()

        # Create game
        game           = Game(mode=mode, difficulty=diff, seed=random.randint(0,9999))
        back_to_menu   = False

        while not back_to_menu:
            clock.tick(FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()

                if event.type == pygame.KEYDOWN:
                    k = event.key
                    if k == pygame.K_ESCAPE:
                        pygame.quit(); sys.exit()
                    elif k == pygame.K_m:
                        back_to_menu = True; break
                    elif k == pygame.K_r:
                        game = Game(mode=mode, difficulty=diff, seed=game.seed)
                    elif k == pygame.K_n:
                        game = Game(mode=mode, difficulty=diff,
                                    seed=random.randint(0,9999))
                    else:
                        game.handle_key(k)

            # Auto-play
            if (game.mode == "ai_vs_ai"
                    and game.auto_play
                    and not game.game_over):
                if time.time() - game.last_auto >= AUTO_SPD:
                    game._step_ai_vs_ai()
                    game.last_auto = time.time()

            game.draw(screen, fonts)
            pygame.display.flip()


if __name__ == "__main__":
    main()
