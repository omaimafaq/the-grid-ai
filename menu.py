"""
menu.py
-------
Mode selection screen shown before the game starts.

Three game modes:
    1. AI vs AI          — Both agents controlled by AI (original simulation)
    2. Human vs AI       — Human plays as Escapee (WASD), Hunter is AI
    3. Human vs Human    — Human 1 = Escapee (WASD), Human 2 = Hunter (Arrow keys)

Also lets player choose AI difficulty before starting.
"""

import pygame
import sys

# ── PALETTE ──────────────────────────────────────────────────────────────────
BG          = (16, 17, 22)
PANEL_BG    = (24, 26, 36)
ACCENT      = (46, 95, 163)
ACCENT_HOV  = (65, 130, 220)
ACCENT_SEL  = (30, 170, 130)
BORDER      = (50, 54, 72)
TXT_PRI     = (220, 222, 235)
TXT_SEC     = (120, 125, 155)
TXT_WARN    = (230, 140, 50)
TXT_GOOD    = (70, 200, 120)
TXT_BAD     = (220, 65, 65)
HUNTER_C    = (220, 65, 65)
ESCAPE_C    = (65, 180, 235)
CARD_BG     = (30, 33, 45)
CARD_HOV    = (38, 42, 58)
CARD_SEL    = (28, 58, 50)
CARD_BDR    = (55, 60, 80)
CARD_BDR_S  = (30, 170, 130)
DIVIDER     = (42, 46, 62)

MODES = [
    {
        "id":       "ai_vs_ai",
        "title":    "AI  vs  AI",
        "subtitle": "Watch two AIs battle it out",
        "icons":    ("🤖", "🤖"),
        "labels":   ("Hunter: AI", "Escapee: AI"),
        "colors":   (HUNTER_C, ESCAPE_C),
        "desc":     [
            "Full simulation — sit back and watch.",
            "Press SPACE to step, A for auto-play.",
            "Best for studying algorithm behaviour.",
        ],
        "keys":     [],
    },
    {
        "id":       "human_vs_ai",
        "title":    "Human  vs  AI",
        "subtitle": "You escape — AI hunts you",
        "icons":    ("🤖", "🧑"),
        "labels":   ("Hunter: AI", "Escapee: YOU"),
        "colors":   (HUNTER_C, ESCAPE_C),
        "desc":     [
            "You control the Escapee.",
            "Move with  W A S D  or Arrow keys.",
            "Reach a Safe Zone [S] to hide.",
            "Survive 120 turns to win!",
        ],
        "keys":     ["Escapee → W A S D  or  ↑ ↓ ← →"],
    },
    {
        "id":       "human_vs_human",
        "title":    "Human  vs  Human",
        "subtitle": "Two players on one keyboard",
        "icons":    ("🧑", "🧑"),
        "labels":   ("Hunter: P2", "Escapee: P1"),
        "colors":   (HUNTER_C, ESCAPE_C),
        "desc":     [
            "Player 1 controls the Escapee.",
            "Player 2 controls the Hunter.",
            "Both move simultaneously each turn.",
            "Press ENTER to confirm your moves.",
        ],
        "keys":     [
            "Escapee (P1) → W A S D",
            "Hunter  (P2) → ↑ ↓ ← →",
            "Confirm turn → ENTER",
        ],
    },
]

DIFFICULTIES = [
    {"id": "easy",   "label": "Easy",   "desc": "Hunter uses Greedy BFS",        "color": TXT_GOOD},
    {"id": "hard",   "label": "Hard",   "desc": "Hunter uses A* + Minimax",      "color": TXT_WARN},
    {"id": "expert", "label": "Expert", "desc": "Hunter uses A* + Expectimax",   "color": TXT_BAD},
]


class MenuScreen:
    def __init__(self, screen):
        self.screen     = screen
        self.W, self.H  = screen.get_size()
        self.clock      = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("monospace", 28, bold=True)
        self.font_xl    = pygame.font.SysFont("monospace", 18, bold=True)
        self.font_lg    = pygame.font.SysFont("monospace", 14, bold=True)
        self.font_md    = pygame.font.SysFont("monospace", 12)
        self.font_sm    = pygame.font.SysFont("monospace", 10)

        self.sel_mode   = 0   # index into MODES
        self.sel_diff   = 1   # index into DIFFICULTIES (default Hard)
        self.hover_mode = -1
        self.hover_diff = -1
        self.anim_tick  = 0

    def run(self):
        """Run the menu loop. Returns (mode_id, difficulty_id)."""
        while True:
            self.clock.tick(60)
            mx, my = pygame.mouse.get_pos()
            self.anim_tick += 1

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()

                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_LEFT, pygame.K_a):
                        self.sel_mode = (self.sel_mode - 1) % len(MODES)
                    if event.key in (pygame.K_RIGHT, pygame.K_d):
                        self.sel_mode = (self.sel_mode + 1) % len(MODES)
                    if event.key == pygame.K_1: self.sel_diff = 0
                    if event.key == pygame.K_2: self.sel_diff = 1
                    if event.key == pygame.K_3: self.sel_diff = 2
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        return MODES[self.sel_mode]["id"], DIFFICULTIES[self.sel_diff]["id"]

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # Check mode cards
                    for i, rect in enumerate(self._mode_rects()):
                        if rect.collidepoint(mx, my):
                            if self.sel_mode == i:
                                return MODES[i]["id"], DIFFICULTIES[self.sel_diff]["id"]
                            self.sel_mode = i
                    # Check difficulty buttons
                    for i, rect in enumerate(self._diff_rects()):
                        if rect.collidepoint(mx, my):
                            self.sel_diff = i

                if event.type == pygame.MOUSEMOTION:
                    self.hover_mode = -1
                    for i, rect in enumerate(self._mode_rects()):
                        if rect.collidepoint(mx, my):
                            self.hover_mode = i
                    self.hover_diff = -1
                    for i, rect in enumerate(self._diff_rects()):
                        if rect.collidepoint(mx, my):
                            self.hover_diff = i

            self._draw(mx, my)

    # ── LAYOUT HELPERS ────────────────────────────────────────────────────────
    def _mode_rects(self):
        card_w   = 240
        total_w  = len(MODES) * card_w + (len(MODES)-1) * 20
        start_x  = (self.W - total_w) // 2
        top_y    = 220
        card_h   = 260
        rects = []
        for i in range(len(MODES)):
            x = start_x + i * (card_w + 20)
            rects.append(pygame.Rect(x, top_y, card_w, card_h))
        return rects

    def _diff_rects(self):
        btn_w   = 160
        btn_h   = 48
        total_w = len(DIFFICULTIES) * btn_w + (len(DIFFICULTIES)-1) * 16
        start_x = (self.W - total_w) // 2
        top_y   = self.H - 130
        rects = []
        for i in range(len(DIFFICULTIES)):
            x = start_x + i * (btn_w + 16)
            rects.append(pygame.Rect(x, top_y, btn_w, btn_h))
        return rects

    # ── DRAW ──────────────────────────────────────────────────────────────────
    def _draw(self, mx, my):
        self.screen.fill(BG)

        # Subtle animated background dots
        import math
        for i in range(30):
            t   = self.anim_tick * 0.01 + i * 0.8
            x   = int(self.W * (0.1 + 0.8 * ((i * 137) % 100) / 100))
            y   = int(self.H * (0.1 + 0.8 * ((i * 97)  % 100) / 100))
            a   = int(18 + 10 * math.sin(t))
            s   = pygame.Surface((4, 4), pygame.SRCALPHA)
            pygame.draw.circle(s, (100, 120, 200, a), (2, 2), 2)
            self.screen.blit(s, (x, y))

        # ── Title ─────────────────────────────────────────────────────────────
        title = self.font_title.render("THE  GRID", True, (220, 222, 235))
        self.screen.blit(title, (self.W//2 - title.get_width()//2, 38))
        sub   = self.font_md.render("Hunter  vs  Escape  —  Adversarial AI Simulation", True, TXT_SEC)
        self.screen.blit(sub,   (self.W//2 - sub.get_width()//2,   84))

        # Divider
        pygame.draw.line(self.screen, DIVIDER,
                         (self.W//2 - 200, 108), (self.W//2 + 200, 108), 1)

        # ── "Select Mode" label ───────────────────────────────────────────────
        lbl = self.font_lg.render("SELECT GAME MODE", True, TXT_SEC)
        self.screen.blit(lbl, (self.W//2 - lbl.get_width()//2, 130))

        # Arrow hint
        hint = self.font_sm.render("← → keys to navigate   |   click to select   |   ENTER to start", True, TXT_SEC)
        self.screen.blit(hint, (self.W//2 - hint.get_width()//2, 158))

        # ── Mode cards ────────────────────────────────────────────────────────
        for i, (mode, rect) in enumerate(zip(MODES, self._mode_rects())):
            selected = (i == self.sel_mode)
            hovered  = (i == self.hover_mode)

            # Card background
            bg_c = CARD_SEL if selected else (CARD_HOV if hovered else CARD_BG)
            pygame.draw.rect(self.screen, bg_c,    rect, border_radius=12)
            bdr_c= CARD_BDR_S if selected else (ACCENT_HOV if hovered else CARD_BDR)
            bdr_w= 2 if selected else 1
            pygame.draw.rect(self.screen, bdr_c,   rect, bdr_w, border_radius=12)

            # Selected glow
            if selected:
                import math
                pulse = int(8 + 5 * math.sin(self.anim_tick * 0.08))
                glow  = pygame.Surface((rect.w + pulse*2, rect.h + pulse*2), pygame.SRCALPHA)
                pygame.draw.rect(glow, (30, 170, 130, 18),
                                 pygame.Rect(0,0,glow.get_width(),glow.get_height()),
                                 border_radius=14)
                self.screen.blit(glow, (rect.x - pulse, rect.y - pulse))

            y_inner = rect.y + 22

            # Mode number badge
            badge_c = ACCENT_SEL if selected else ACCENT
            badge   = pygame.Rect(rect.x + rect.w//2 - 16, y_inner, 32, 22)
            pygame.draw.rect(self.screen, badge_c, badge, border_radius=5)
            num_s = self.font_sm.render(str(i+1), True, (255,255,255))
            self.screen.blit(num_s, (badge.centerx - num_s.get_width()//2,
                                     badge.centery - num_s.get_height()//2))
            y_inner += 32

            # Title
            t_s = self.font_xl.render(mode["title"], True,
                                       TXT_PRI if selected else TXT_SEC)
            self.screen.blit(t_s, (rect.x + rect.w//2 - t_s.get_width()//2, y_inner))
            y_inner += t_s.get_height() + 4

            # Subtitle
            sub_s = self.font_sm.render(mode["subtitle"], True, TXT_SEC)
            self.screen.blit(sub_s, (rect.x + rect.w//2 - sub_s.get_width()//2, y_inner))
            y_inner += sub_s.get_height() + 14

            # Agent labels
            for j, (lbl_text, lbl_clr) in enumerate(zip(mode["labels"], mode["colors"])):
                ls = self.font_sm.render(lbl_text, True, lbl_clr)
                self.screen.blit(ls, (rect.x + rect.w//2 - ls.get_width()//2,
                                       y_inner + j * 18))
            y_inner += 44

            # Divider
            pygame.draw.line(self.screen, DIVIDER,
                             (rect.x+16, y_inner), (rect.right-16, y_inner), 1)
            y_inner += 10

            # Description lines
            for line in mode["desc"]:
                ds = self.font_sm.render(line, True, TXT_SEC if not selected else (180,185,210))
                self.screen.blit(ds, (rect.x + 14, y_inner))
                y_inner += ds.get_height() + 3

            y_inner += 6
            # Key controls
            for kline in mode["keys"]:
                ks = self.font_sm.render(kline, True, TXT_WARN)
                self.screen.blit(ks, (rect.x + 14, y_inner))
                y_inner += ks.get_height() + 3

        # ── Difficulty section ────────────────────────────────────────────────
        diff_label = self.font_lg.render("AI DIFFICULTY", True, TXT_SEC)
        self.screen.blit(diff_label,
                         (self.W//2 - diff_label.get_width()//2, self.H - 168))

        # Only show difficulty if AI is involved
        mode_id = MODES[self.sel_mode]["id"]
        if mode_id == "human_vs_human":
            na = self.font_md.render("(No AI — not applicable)", True, TXT_SEC)
            self.screen.blit(na, (self.W//2 - na.get_width()//2, self.H - 130))
        else:
            for i, (diff, rect) in enumerate(zip(DIFFICULTIES, self._diff_rects())):
                selected = (i == self.sel_diff)
                hovered  = (i == self.hover_diff)

                bg_c  = (28, 58, 50) if selected else (CARD_HOV if hovered else CARD_BG)
                bdr_c = CARD_BDR_S   if selected else (ACCENT_HOV if hovered else CARD_BDR)
                pygame.draw.rect(self.screen, bg_c,  rect, border_radius=8)
                pygame.draw.rect(self.screen, bdr_c, rect, 2 if selected else 1, border_radius=8)

                dl = self.font_lg.render(diff["label"], True,
                                          diff["color"] if selected else TXT_SEC)
                self.screen.blit(dl, (rect.centerx - dl.get_width()//2,
                                      rect.y + 6))
                ds = self.font_sm.render(diff["desc"], True, TXT_SEC)
                self.screen.blit(ds, (rect.centerx - ds.get_width()//2,
                                      rect.y + 26))

        # ── Start button ──────────────────────────────────────────────────────
        btn_rect = pygame.Rect(self.W//2 - 120, self.H - 68, 240, 44)
        pygame.draw.rect(self.screen, ACCENT_SEL, btn_rect, border_radius=10)
        pygame.draw.rect(self.screen, (255,255,255), btn_rect, 1, border_radius=10)
        btn_lbl  = self.font_xl.render("▶  START GAME", True, (255,255,255))
        self.screen.blit(btn_lbl, (btn_rect.centerx - btn_lbl.get_width()//2,
                                    btn_rect.centery - btn_lbl.get_height()//2))

        # Check start button click (already handled in event loop via ENTER,
        # but also handle direct click here)
        if pygame.mouse.get_pressed()[0] and btn_rect.collidepoint(mx, my):
            return  # will be caught next frame by MOUSEBUTTONDOWN

        pygame.display.flip()
