"""
game_visual.py — pygame front end for the adaptive code-builder game.

What changed from the navigation-DQN version
──────────────────────────────────────────────
  • No agent ever drives the snake any more. Movement is purely a UI
    affordance the HUMAN uses to pick a snippet — there is nothing left
    to "navigate" with an RL policy, so that DQN is gone entirely.
  • Hitting the board edge just stops the snake at the edge instead of
    ending the run — wrong picks already didn't end the run, and now
    neither does bumping a wall. The learner can always keep going.
  • A learner-model DQN (hint_policy.py) watches five live metrics —
    success rate, mistakes on this line, hints used, time spent, and
    progress — and decides whether to suggest a hint and how strong it
    should be (none / weak / medium / strong). Groq turns that decision
    into actual hint text.
  • Snippet/first-try/hint-free accuracy are gone. The sidebar instead
    tracks success rate and completion statistics, which is what
    actually matters for an adaptive tutor.
"""
from problem_generator import generate_problem
import textwrap
import math
import pygame

import snippets as snip_mod
import hint_policy
import questionnaire
from game import CodeBuilderGame
from config import GRID_SIZE, CELL_SIZE, WIDTH, HEIGHT

# ── Auto-fit the board to the actual screen ─────────────────────────────
# CELL_SIZE in config.py is just a preferred/default value. If the full
# window (board + sidebar) wouldn't fit on the user's screen, several
# sidebar controls are anchored to the BOTTOM of the window (hint button,
# generate button, questionnaire buttons, topic box) and would end up
# rendered off-screen. To prevent that, shrink the cell size (and the
# board dimensions that depend on it) so the window always fits with
# some room to spare for the taskbar/title bar.
_SIDEBAR_W_DEFAULT = 460
_SCREEN_MARGIN     = 120  # reserved for taskbar / window chrome

pygame.init()
try:
    _display_info = pygame.display.Info()
    _screen_w, _screen_h = _display_info.current_w, _display_info.current_h
except pygame.error:
    _screen_w, _screen_h = 1920, 1080

_max_cell_from_h = (_screen_h - _SCREEN_MARGIN) // GRID_SIZE
_max_cell_from_w = (_screen_w - _SCREEN_MARGIN - _SIDEBAR_W_DEFAULT) // GRID_SIZE
CELL_SIZE = max(48, min(CELL_SIZE, _max_cell_from_h, _max_cell_from_w))

WIDTH  = GRID_SIZE * CELL_SIZE
HEIGHT = GRID_SIZE * CELL_SIZE

# ── Palette ───────────────────────────────────────────────────────────────
BLACK        = (0,   0,   0)
WHITE        = (255, 255, 255)
GREEN        = (0,   210, 100)
DIM_GREEN    = (0,   130,  65)
RED          = (210,  50,  50)
ORANGE       = (255, 165,  30)
BLUE         = (70,  140, 255)
GRAY         = (55,   55,  55)
LIGHT_GRAY   = (160, 160, 160)
PANEL_BG     = (15,   15,  25)
CELL_BG      = (25,   25,  38)
HINT_YELLOW  = (255, 210,  60)
ERROR_BG     = (80,   18,  18)
SUCCESS_BG   = (10,   50,  20)
HINT_BTN_COL = (80,   70,   0)
HINT_BTN_HOV = (130, 110,   0)
BTN_NORMAL   = (50,   50,  80)
BTN_HOVER    = (80,   80, 130)
BTN_GREEN    = (30,  100,  50)
BTN_GREEN_H  = (40,  150,  70)
SUGGEST_COL  = (35,   60,  90)

SIDEBAR_W = 460
TOTAL_W   = WIDTH + SIDEBAR_W
TOTAL_H   = HEIGHT

PROB_BTN_W    = 108   # fixed width per problem tab (text has room to breathe)
PROB_BTN_GAP  = 6
PROB_BAR_H    = 26    # height of the tab row itself
PROB_SCROLL_H = 7     # height of the scrollbar track below the tabs

FS_TITLE = 25
FS_MAIN  = 19
FS_SMALL = 17

# Cell text sizing: cells are now fewer/bigger (see config.GRID_SIZE), so we
# let the font run noticeably bigger than before. Actual per-snippet sizing
# is computed adaptively in _get_cell_render() — this is just the ceiling/
# floor it searches between, so no text can ever spill past a cell's edge.
FS_CELL_MAX = max(14, min(21, round(CELL_SIZE * 0.175)))
FS_CELL_MIN = 10
FS_CELL     = FS_CELL_MAX   # default/starting size used by self.f_cell

LEVEL_COLOR = {"weak": LIGHT_GRAY, "medium": ORANGE, "strong": HINT_YELLOW}


# ── Tiny Button helper ───────────────────────────────────────────────────
class Button:
    def __init__(self, rect, label, color=BTN_NORMAL, hover=BTN_HOVER, font=None):
        self.rect  = pygame.Rect(rect)
        self.label = label
        self.color = color
        self.hover = hover
        self.font  = font

    def draw(self, surf):
        col = self.hover if self.rect.collidepoint(pygame.mouse.get_pos()) else self.color
        pygame.draw.rect(surf, col,        self.rect, border_radius=6)
        pygame.draw.rect(surf, LIGHT_GRAY, self.rect, 1, border_radius=6)
        if self.font:
            txt = self.font.render(self.label, True, WHITE)
            surf.blit(txt, txt.get_rect(center=self.rect.center))

    def clicked(self, event):
        return (event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and self.rect.collidepoint(event.pos))


# ── Main game class ──────────────────────────────────────────────────────
class SnakeGameVisual:

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((TOTAL_W, TOTAL_H))
        pygame.display.set_caption("Code Snake — adaptive hints")

        self.f_title = pygame.font.SysFont("consolas", FS_TITLE, bold=True)
        self.f_main  = pygame.font.SysFont("consolas", FS_MAIN)
        self.f_small = pygame.font.SysFont("consolas", FS_SMALL)
        self.f_bold  = pygame.font.SysFont("consolas", FS_MAIN, bold=True)
        self.f_cell  = pygame.font.SysFont("consolas", FS_CELL)
        self.clock   = pygame.time.Clock()

        # Cache of text -> (font, wrapped_lines, line_height) for the grid
        # cells. Built lazily per unique snippet string the first time it's
        # drawn, and reused every frame after that (recomputing pixel-exact
        # word wrap + font size on every single frame would be wasteful).
        self._cell_render_cache = {}

        # Puzzle logic + learner metrics live in the engine, not here.
        self.engine = CodeBuilderGame(problem_idx=0)

        # Hint policy: lazily loads trained weights (or a fresh net if
        # train.py hasn't been run yet — see hint_policy.load_agent).
        hint_policy.load_agent()

        self._build_prob_buttons()

        xo = WIDTH + 8
        self.btn_hint    = Button((xo, 0, 0, 32), "💡 Hint (H)",
                                  HINT_BTN_COL, HINT_BTN_HOV, self.f_bold)
        self.btn_restart = Button((TOTAL_W//2 - 70, TOTAL_H//2 + 60, 140, 36),
                                  "[ R ]  Restart", BTN_GREEN, BTN_GREEN_H, self.f_bold)

        
        self.btn_generate = Button(
            (xo, 0, 0, 32),
            "⚡ Generate",
            BTN_GREEN,
            BTN_GREEN_H,
            self.f_bold
        )
        self.topic_text = ""
        self.typing = False
        self._game_state = "playing"

        # Pre/Post questionnaire buttons + active form state
        self.active_form = None          # a QuestionnaireForm instance, or None
        self._state_before_form = "playing"
        self.btn_pre_quest = Button(
            (xo, 0, 0, 30), "📝 Pre-Questionnaire", BTN_NORMAL, BTN_HOVER, self.f_small)
        self.btn_post_quest = Button(
            (xo, 0, 0, 30), "📝 Post-Questionnaire", BTN_NORMAL, BTN_HOVER, self.f_small)

        self.reset()


    # ── Problem buttons (horizontally scrollable tab strip) ────────────────
    def _build_prob_buttons(self):
        xo = WIDTH + 8
        n  = snip_mod.problem_count()

        # Button rects are in LOCAL (content-space) coordinates — i.e. as if
        # laid out on an infinitely wide strip starting at x=0. Screen
        # position is computed at draw/click time by offsetting for the
        # viewport origin and the current scroll amount.
        self.prob_buttons = []
        for i in range(n):
            rect = pygame.Rect(i * (PROB_BTN_W + PROB_BTN_GAP), 0,
                                PROB_BTN_W, PROB_BAR_H)
            self.prob_buttons.append(
                Button(rect, snip_mod.PROBLEMS[i]["name"], BTN_NORMAL, BTN_HOVER, self.f_small))

        self.prob_content_w = max(0, n * (PROB_BTN_W + PROB_BTN_GAP) - PROB_BTN_GAP)
        self.prob_viewport = pygame.Rect(xo, 4, SIDEBAR_W - 16, PROB_BAR_H)
        self.prob_scrollbar_rect = pygame.Rect(
            xo, self.prob_viewport.bottom + 4, SIDEBAR_W - 16, PROB_SCROLL_H)

        self.prob_scroll_x = getattr(self, "prob_scroll_x", 0)
        self._prob_scroll_dragging = False
        self._prob_thumb_rect = None
        self._clamp_prob_scroll()

    def _clamp_prob_scroll(self):
        max_scroll = max(0, self.prob_content_w - self.prob_viewport.width)
        self.prob_scroll_x = max(0, min(self.prob_scroll_x, max_scroll))

    def _ensure_prob_visible(self, idx):
        """Auto-scroll the tab strip so the given problem's tab is in view."""
        if not (0 <= idx < len(self.prob_buttons)):
            return
        btn_rect = self.prob_buttons[idx].rect
        view_w   = self.prob_viewport.width
        if btn_rect.x < self.prob_scroll_x:
            self.prob_scroll_x = btn_rect.x
        elif btn_rect.right > self.prob_scroll_x + view_w:
            self.prob_scroll_x = btn_rect.right - view_w
        self._clamp_prob_scroll()

    def _drag_prob_scrollbar(self, mouse_x):
        track  = self.prob_scrollbar_rect
        thumb_w = self._prob_thumb_rect.width if self._prob_thumb_rect else 24
        max_scroll = max(0, self.prob_content_w - self.prob_viewport.width)
        if max_scroll <= 0:
            return
        new_thumb_x = max(track.x, min(mouse_x - self._prob_drag_offset, track.right - thumb_w))
        frac = (new_thumb_x - track.x) / max(1, (track.width - thumb_w))
        self.prob_scroll_x = frac * max_scroll
        self._clamp_prob_scroll()

    def _scroll_prob_to_track_click(self, mouse_x):
        track  = self.prob_scrollbar_rect
        thumb_w = self._prob_thumb_rect.width if self._prob_thumb_rect else 24
        max_scroll = max(0, self.prob_content_w - self.prob_viewport.width)
        if max_scroll <= 0:
            return
        target_x = max(track.x, min(mouse_x - thumb_w / 2, track.right - thumb_w))
        frac = (target_x - track.x) / max(1, (track.width - thumb_w))
        self.prob_scroll_x = frac * max_scroll
        self._clamp_prob_scroll()

    def _select_problem(self, idx):
        self.engine.select_problem(idx)
        self._after_reset()
        self._ensure_prob_visible(self.engine.problem_idx)

    # ── Reset ─────────────────────────────────────────────────────────────
    def reset(self):
        self.engine.reset()
        self._after_reset()
        return self.get_state()

    def _after_reset(self):
        self.snake        = [(5, 5)]
        self.facing       = (1, 0)   # which way the head is looking (for eyes)
        self._game_state  = "playing"

        # Hint panel
        self.hint_active = False
        self.hint_level  = None
        self.hint_text   = ""

        # Adaptive suggestion shown near the hint button (never auto-revealed)
        self.suggested_level = None

        # Feedback panel (correct pick)
        self.fb_msg    = ""
        self.fb_detail = ""
        self.fb_timer  = 0

        # Wrong-pick panel (persists until next move — does NOT end the run)
        self.wrong_msg     = ""
        self.wrong_detail  = ""
        self.wrong_active  = False
        self._last_wrong_text   = None
        self._last_wrong_reason = None

        # Reposition hint button now that we know sidebar width
        xo = WIDTH + 8
        bw = SIDEBAR_W - 16
        self.btn_hint.rect = pygame.Rect(xo, TOTAL_H - 44, bw, 34)
        self.btn_generate.rect = pygame.Rect(xo, TOTAL_H - 84, bw, 34)
        self.btn_post_quest.rect = pygame.Rect(xo, TOTAL_H - 165, bw, 30)
        self.btn_pre_quest.rect = pygame.Rect(xo, TOTAL_H - 199, bw, 30)
        self.spawn_snippets()

    # ── Spawn ─────────────────────────────────────────────────────────────
    def spawn_snippets(self):
        import random
        self.snippets = {}
        self._pos_of  = {}
        used = set(self.snake)
        indices = list(range(len(self.engine.all_snippets)))
        random.shuffle(indices)
        for i in indices:
            while True:
                pos = (random.randint(0, GRID_SIZE-1),
                       random.randint(0, GRID_SIZE-1))
                if pos not in used:
                    self.snippets[pos] = i
                    self._pos_of[i]    = pos
                    used.add(pos)
                    break

    # ── Hint (adaptive) ──────────────────────────────────────────────────
    def use_hint(self):
        """
        Ask the learner-model DQN what level of help fits right now.
        If it says "none", encourage another try instead of hinting.
        Otherwise ask Groq to phrase a hint at that level.
        """
        if self._game_state != "playing" or self.engine.done:
            return

        metrics = self.engine.get_metrics()
        level   = hint_policy.predict_hint_level(metrics)

        if level == "none":
            self.hint_active = False
            self._set_fb("You've got this — try once more before asking for a hint!",
                          "", error=False)
            return

        correct_line, why = self.engine.correct_line_info()
        text = hint_policy.generate_hint_text(
            level, correct_line, why,
            wrong_line=self._last_wrong_text,
            wrong_reason=self._last_wrong_reason,
            problem_name=self.engine.problem_name,
        )
        self.engine.register_hint()
        self.hint_level  = level
        self.hint_text   = text
        self.hint_active = True

    # ── Step ──────────────────────────────────────────────────────────────
    def step(self, action):
        if self._game_state != "playing":
            return self.get_state(), 0, True

        # Any movement dismisses the hint panel and wrong panel
        self.hint_active  = False
        self.wrong_active = False

        x, y = self.snake[0]
        if   action == 0: x -= 1; self.facing = (-1, 0)
        elif action == 1: x += 1; self.facing = (1, 0)
        elif action == 2: y -= 1; self.facing = (0, -1)
        elif action == 3: y += 1; self.facing = (0, 1)

        # Clamp at the board edge instead of ending the run.
        x = max(0, min(GRID_SIZE - 1, x))
        y = max(0, min(GRID_SIZE - 1, y))

        new_head = (x, y)
        reward   = -0.05

        if new_head in self.snippets:
            idx         = self.snippets[new_head]
            picked_text = self.engine.all_snippets[idx]
            result      = self.engine.attempt(picked_text)

            if result["correct"]:
                reward = 10
                self._set_fb(f"✓ {picked_text}", result.get("note", ""), error=False)
                self.suggested_level = None
                del self.snippets[new_head]
                del self._pos_of[idx]
                self.snake.insert(0, new_head)   # grow

                if result["done"]:
                    reward = 50
                    self._game_state = "complete"
            else:
                reward = -5
                self._last_wrong_text   = picked_text
                self._last_wrong_reason = result["reason"]
                self.wrong_msg    = f"✗ Wrong: {picked_text}"
                self.wrong_detail = result["reason"]
                self.wrong_active = True

                # Proactively check whether the policy now thinks the
                # learner could use help — shown as a suggestion only,
                # never auto-revealed.
                self.suggested_level = hint_policy.predict_hint_level(
                    self.engine.get_metrics()
                )

                self.snake.insert(0, new_head)
                self.snake.pop()
        else:
            self.snake.insert(0, new_head)
            self.snake.pop()

        return self.get_state(), reward, self.engine.done

    # ── Feedback helper ──────────────────────────────────────────────────
    def _set_fb(self, msg, detail, error=False):
        self.fb_msg    = msg
        self.fb_detail = detail
        self.fb_timer  = 70
        self.fb_error  = error

    # ── Draw: grid ───────────────────────────────────────────────────────
    def _draw_grid(self):
        for gx in range(GRID_SIZE):
            for gy in range(GRID_SIZE):
                r = pygame.Rect(gx*CELL_SIZE, gy*CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(self.screen, CELL_BG, r)
                pygame.draw.rect(self.screen, GRAY,    r, 1)

    def _draw_snake(self):
        for i, (gx, gy) in enumerate(self.snake):
            col = GREEN if i == 0 else BLUE
            pygame.draw.rect(self.screen, col,
                (gx*CELL_SIZE+1, gy*CELL_SIZE+1, CELL_SIZE-2, CELL_SIZE-2),
                border_radius=4)
            if i == 0:
                self._draw_snake_eyes(gx, gy)

    def _draw_snake_eyes(self, gx, gy):
        """Two small eyes on the head cell, oriented toward self.facing."""
        cx = gx * CELL_SIZE + CELL_SIZE / 2
        cy = gy * CELL_SIZE + CELL_SIZE / 2
        dx, dy = self.facing
        perp = (-dy, dx)   # perpendicular direction, to separate the two eyes

        fwd    = CELL_SIZE * 0.16   # how far the eyes sit toward the front
        spread = CELL_SIZE * 0.17   # how far apart the two eyes are
        eye_r  = max(3, round(CELL_SIZE * 0.10))
        pup_r  = max(1, round(eye_r * 0.5))
        pup_shift = eye_r * 0.35

        for sign in (-1, 1):
            ex = cx + dx*fwd + perp[0]*spread*sign
            ey = cy + dy*fwd + perp[1]*spread*sign
            pygame.draw.circle(self.screen, WHITE, (round(ex), round(ey)), eye_r)
            px = ex + dx*pup_shift
            py = ey + dy*pup_shift
            pygame.draw.circle(self.screen, (10, 10, 20), (round(px), round(py)), pup_r)

    # ── Adaptive, overflow-safe cell text fitting ───────────────────────────
    def _wrap_pixel(self, font, text, max_w):
        """Word-wrap text so every line's rendered PIXEL width fits max_w.
        Falls back to hard character-splitting for a single word that's
        wider than the cell on its own (e.g. a long identifier)."""
        words = text.split(" ")
        lines = []
        cur = ""
        for w in words:
            candidate = f"{cur} {w}".strip() if cur else w
            if font.size(candidate)[0] <= max_w:
                cur = candidate
                continue
            if cur:
                lines.append(cur)
                cur = ""
            if font.size(w)[0] <= max_w:
                cur = w
            else:
                piece = ""
                for ch in w:
                    if font.size(piece + ch)[0] <= max_w:
                        piece += ch
                    else:
                        lines.append(piece)
                        piece = ch
                cur = piece
        if cur:
            lines.append(cur)
        return lines or [""]

    def _get_cell_render(self, text):
        """Return (font, lines, line_h) for a snippet's text, guaranteed to
        fit within one grid cell — both width and height — at the largest
        font size that still fits. Result is cached per unique text."""
        cached = self._cell_render_cache.get(text)
        if cached:
            return cached

        stripped = text.strip()
        pad      = 8
        max_w    = CELL_SIZE - pad
        max_h    = CELL_SIZE - pad

        # Preference order: fewer lines beats bigger font. A big font
        # wrapped onto 2 lines is what made similar-looking distractors
        # hard to tell apart at a glance — a smaller font on ONE line is
        # far easier to scan and compare. So we first look for the
        # largest font that fits the WHOLE text on a single line; only
        # if no font in our range can do that do we fall back to
        # wrapping (largest font whose wrapped lines fit the cell).
        single_line_choice = None
        for size in range(FS_CELL_MAX, FS_CELL_MIN - 1, -1):
            font = pygame.font.SysFont("consolas", size)
            if font.size(stripped)[0] <= max_w and font.get_height() + 2 <= max_h:
                single_line_choice = (font, [stripped], font.get_height() + 2)
                break
        if single_line_choice:
            self._cell_render_cache[text] = single_line_choice
            return single_line_choice

        chosen = None
        for size in range(FS_CELL_MAX, FS_CELL_MIN - 1, -1):
            font    = pygame.font.SysFont("consolas", size)
            lines   = self._wrap_pixel(font, stripped, max_w)
            line_h  = font.get_height() + 2
            if len(lines) * line_h <= max_h:
                chosen = (font, lines, line_h)
                break

        if chosen is None:
            # Even the smallest font needs more lines than the cell has
            # room for — keep the smallest font and truncate with an
            # ellipsis rather than let text spill past the cell border.
            font   = pygame.font.SysFont("consolas", FS_CELL_MIN)
            lines  = self._wrap_pixel(font, stripped, max_w)
            line_h = font.get_height() + 2
            max_lines = max(1, max_h // line_h)
            if len(lines) > max_lines:
                lines = lines[:max_lines]
                last  = lines[-1]
                while last and font.size(last + "…")[0] > max_w:
                    last = last[:-1]
                lines[-1] = last + "…"
            chosen = (font, lines, line_h)

        self._cell_render_cache[text] = chosen
        return chosen

    def _draw_snippets(self):
        for (gx, gy), idx in self.snippets.items():
            text = self.engine.all_snippets[idx]
            font, lines, line_h = self._get_cell_render(text)

            px = gx * CELL_SIZE
            py = gy * CELL_SIZE
            cell_rect = pygame.Rect(px+1, py+1, CELL_SIZE-2, CELL_SIZE-2)
            pygame.draw.rect(self.screen, (35, 35, 55), cell_rect, border_radius=3)

            total_h = len(lines) * line_h
            start_y = py + max(2, (CELL_SIZE - total_h) // 2)

            # Belt-and-braces: clip to the cell so no line can ever visually
            # spill into a neighboring cell, even at the extremes.
            self.screen.set_clip(cell_rect)
            for li, ln in enumerate(lines):
                s = font.render(ln, True, ORANGE)
                # Left-aligned (not centered): code reads left-to-right and
                # keeps its indentation, and lining every cell up on the
                # same left edge makes it much easier to visually compare
                # near-identical distractors line by line.
                bx = px + 6
                self.screen.blit(s, (bx, start_y + li*line_h))
            self.screen.set_clip(None)

    # ── Draw: sidebar ────────────────────────────────────────────────────
    def _draw_sidebar(self):
        xo = WIDTH + 8
        bw = SIDEBAR_W - 16
        y  = 48

        prob = snip_mod.PROBLEMS[self.engine.problem_idx]

        self.screen.blit(self.f_title.render(prob["name"], True, GREEN), (xo, y)); y += 24
        desc_lines = self._wrap_pixel(self.f_small, prob["description"], bw)
        for dl in desc_lines:
            self.screen.blit(self.f_small.render(dl, True, LIGHT_GRAY), (xo, y)); y += 16
        y += 2
        pygame.draw.line(self.screen, GRAY, (xo, y), (xo+bw, y)); y += 8

        # Collected so far
        self.screen.blit(self.f_bold.render("Collected so far:", True, LIGHT_GRAY), (xo, y)); y += 18
        if self.engine.expected_idx == 0:
            self.screen.blit(self.f_small.render("(none yet)", True, GRAY), (xo+6, y)); y += 14
        else:
            for i in range(self.engine.expected_idx):
                self.screen.blit(
                    self.f_small.render(self.engine.target_code[i], True, DIM_GREEN), (xo+4, y))
                y += 14
        y += 2

        # Progress bar
        total_lines = len(self.engine.target_code)
        filled = int(bw * self.engine.expected_idx / max(total_lines, 1))
        pygame.draw.rect(self.screen, GRAY,  (xo, y, bw, 10), border_radius=4)
        pygame.draw.rect(self.screen, GREEN, (xo, y, filled, 10), border_radius=4)
        self.screen.blit(
            self.f_small.render(f"{self.engine.expected_idx}/{total_lines}", True, WHITE),
            (xo + bw + 4, y - 1))
        y += 16

        pygame.draw.line(self.screen, GRAY, (xo, y), (xo+bw, y)); y += 8

        # ── Hint panel (shown after a hint was generated) ───────────────
        if self.hint_active:
            ph = 96
            pygame.draw.rect(self.screen, (50, 45, 0), (xo, y, bw, ph), border_radius=6)
            pygame.draw.rect(self.screen, HINT_YELLOW, (xo, y, bw, ph), 1, border_radius=6)
            badge_col = LEVEL_COLOR.get(self.hint_level, HINT_YELLOW)
            self.screen.blit(
                self.f_bold.render(f"💡 Hint ({self.hint_level})", True, badge_col),
                (xo+5, y+4))
            for li, rl in enumerate(textwrap.wrap(self.hint_text, 45)[:3]):
                self.screen.blit(self.f_small.render(rl, True, WHITE), (xo+5, y+26+li*18))
            y += ph + 6

        # ── Wrong-pick panel (cleared on next move) ──────────────────────
        elif self.wrong_active:
            ph = 96
            pygame.draw.rect(self.screen, ERROR_BG, (xo, y, bw, ph), border_radius=6)
            pygame.draw.rect(self.screen, RED,      (xo, y, bw, ph), 1, border_radius=6)
            self.screen.blit(self.f_bold.render("✗ Wrong pick — keep going!", True, RED), (xo+5, y+4))
            for li, rl in enumerate(textwrap.wrap(self.wrong_detail, 42)[:3]):
                self.screen.blit(self.f_small.render(rl, True, WHITE), (xo+5, y+26+li*18))
            y += ph + 6

        # ── Correct-pick feedback (timed) ────────────────────────────────
        elif self.fb_timer > 0:
            ph = 68
            pygame.draw.rect(self.screen, SUCCESS_BG, (xo, y, bw, ph), border_radius=5)
            self.screen.blit(self.f_small.render(self.fb_msg[:42], True, GREEN), (xo+5, y+5))
            if self.fb_detail:
                for li, rl in enumerate(textwrap.wrap(self.fb_detail, 42)[:2]):
                    self.screen.blit(self.f_small.render(rl, True, HINT_YELLOW),
                                     (xo+5, y+26+li*18))
            self.fb_timer -= 1
            y += ph + 6

        pygame.draw.line(self.screen, GRAY, (xo, y), (xo+bw, y)); y += 8

        # ── Adaptive suggestion (only when not already showing a hint) ──
        if (not self.hint_active and self.suggested_level
                and self.suggested_level != "none"):
            col = LEVEL_COLOR.get(self.suggested_level, LIGHT_GRAY)
            pygame.draw.rect(self.screen, SUGGEST_COL, (xo, y, bw, 24), border_radius=5)
            self.screen.blit(
                self.f_small.render(
                    f"Hint suggests: {self.suggested_level} — press H for help", True, col),
                (xo+6, y+5))
            y += 30

        # ── Stats ─────────────────────────────────────────────────────────
        self.screen.blit(self.f_bold.render("Stats", True, LIGHT_GRAY), (xo, y)); y += 20

        stats = self.engine.completion_stats()
        rows = [
            ("Success rate", f"{stats['success_rate']*100:.0f}%  "
                              f"({stats['correct']}✓ / {stats['attempts']} attempts)"),
            ("Games played", str(stats['runs'])),
            ("Completed",    str(stats['completed'])),
            ("Hints this run", str(self.engine.run_hints_used)),
        ]
        for lbl, val in rows:
            self.screen.blit(self.f_small.render(lbl + ":", True, LIGHT_GRAY), (xo, y))
            self.screen.blit(self.f_small.render(val,       True, WHITE),       (xo+150, y))
            y += 16

        y += 4
        pygame.draw.line(self.screen, GRAY, (xo, y), (xo+bw, y)); y += 8

        for hint in ["Arrows: move", "H: hint   R: restart",
                     "[ ]/click tab: switch problem  (Esc exits box)"]:
            self.screen.blit(self.f_small.render(hint, True, GRAY), (xo, y)); y += 14
        # Topic input box
        input_rect = pygame.Rect(xo, TOTAL_H - 125, bw, 30)

        border_col = GREEN if self.typing else WHITE
        pygame.draw.rect(self.screen, border_col, input_rect, 2)

        txt_str = self.topic_text if self.topic_text else "Enter problem topic..."
        txt_col = WHITE if self.topic_text else LIGHT_GRAY
        txt = self.f_small.render(txt_str, True, txt_col)

        self.screen.blit(txt, (input_rect.x + 5, input_rect.y + 6))

        # Blinking text cursor — only shown while the box has focus, so it's
        # obvious the box is capturing keystrokes (and why other shortcuts
        # like [ ] or arrow keys won't do anything until you click away or
        # press Enter/Esc).
        if self.typing and (pygame.time.get_ticks() // 500) % 2 == 0:
            cursor_x = input_rect.x + 5 + (txt.get_width() if self.topic_text else 0) + 2
            cursor_y1 = input_rect.y + 6
            cursor_y2 = input_rect.y + input_rect.height - 6
            pygame.draw.line(self.screen, WHITE, (cursor_x, cursor_y1), (cursor_x, cursor_y2), 2)

        self.input_rect = input_rect

        # Existing buttons
        self.btn_generate.draw(self.screen)
        self.btn_hint.draw(self.screen)

        # Questionnaire buttons
        self.btn_pre_quest.draw(self.screen)
        self.btn_post_quest.draw(self.screen)
        
   

    def _fit_label(self, font, text, max_w):
        """Truncate text with an ellipsis so it fits within max_w pixels."""
        if font.size(text)[0] <= max_w:
            return text
        ell = "…"
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.size(text[:mid] + ell)[0] <= max_w:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + ell

    def _draw_prob_buttons(self):
        viewport = self.prob_viewport
        self.screen.set_clip(viewport)
        for i, btn in enumerate(self.prob_buttons):
            screen_rect = btn.rect.move(viewport.x - self.prob_scroll_x, viewport.y)
            if screen_rect.right < viewport.left or screen_rect.left > viewport.right:
                continue  # fully off-screen — skip drawing it
            if i == self.engine.problem_idx:
                pygame.draw.rect(self.screen, DIM_GREEN, screen_rect, border_radius=6)
                pygame.draw.rect(self.screen, GREEN,     screen_rect, 2, border_radius=6)
                col = WHITE
            else:
                pygame.draw.rect(self.screen, BTN_NORMAL, screen_rect, border_radius=6)
                col = LIGHT_GRAY
            label = self._fit_label(self.f_small, btn.label, screen_rect.width - 10)
            lbl = self.f_small.render(label, True, col)
            self.screen.blit(lbl, lbl.get_rect(center=screen_rect.center))
        self.screen.set_clip(None)

        self._draw_prob_scrollbar()

    def _draw_prob_scrollbar(self):
        track = self.prob_scrollbar_rect
        pygame.draw.rect(self.screen, (40, 40, 60), track, border_radius=3)

        view_w    = self.prob_viewport.width
        content_w = max(self.prob_content_w, 1)
        if content_w <= view_w:
            self._prob_thumb_rect = None
            return  # everything already fits — no thumb needed

        thumb_w    = max(24, int(view_w * view_w / content_w))
        max_scroll = content_w - view_w
        thumb_x    = track.x + int((track.width - thumb_w) * (self.prob_scroll_x / max_scroll))
        thumb_rect = pygame.Rect(thumb_x, track.y, thumb_w, track.height)

        col = GREEN if self._prob_scroll_dragging else LIGHT_GRAY
        pygame.draw.rect(self.screen, col, thumb_rect, border_radius=3)
        self._prob_thumb_rect = thumb_rect

    # ── Draw: overlays ───────────────────────────────────────────────────
    def _draw_complete_overlay(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 210))
        self.screen.blit(ov, (0, 0))
        cx = WIDTH // 2

        self.screen.blit(
            self.f_title.render("COMPLETE!", True, GREEN),
            self.f_title.render("COMPLETE!", True, GREEN).get_rect(center=(cx, HEIGHT//2 - 80)))

        stats = self.engine.completion_stats()
        lines_info = [
            f"Success rate:        {stats['success_rate']*100:.0f}%"
            f"  ({stats['correct']}✓ / {stats['attempts']})",
            f"Hints used this run: {self.engine.run_hints_used}",
            f"Runs completed:      {stats['completed']} / {stats['runs']}",
        ]
        for li, ln in enumerate(lines_info):
            s = self.f_main.render(ln, True, WHITE)
            self.screen.blit(s, s.get_rect(center=(cx, HEIGHT//2 - 40 + li*24)))

        self.btn_restart.draw(self.screen)
        h = self.f_small.render("or press  R  to restart", True, LIGHT_GRAY)
        self.screen.blit(h, h.get_rect(center=(cx, HEIGHT//2 + 106)))

    # ── Render ───────────────────────────────────────────────────────────
    def render(self):
        self.screen.fill(BLACK)
        pygame.draw.rect(self.screen, PANEL_BG, (WIDTH, 0, SIDEBAR_W, HEIGHT))

        self._draw_grid()
        self._draw_snake()
        self._draw_snippets()
        self._draw_prob_buttons()
        self._draw_sidebar()

        if self._game_state == "complete":
            self._draw_complete_overlay()

        if self.active_form is not None:
            self.active_form.draw(self.screen)

        pygame.display.flip()
        self.clock.tick(10)

    # ── State (kept for API parity with the original DQN-era interface) ───
    def get_state(self):
        hx, hy = self.snake[0]
        m = self.engine.get_metrics()
        return [m["success_rate"], m["mistakes"], m["hints_used"],
                m["time_spent"], m["progress"]]
    

    def generate_new_problem(self, topic):

        print("Generating topic:", topic)

        problem = generate_problem(topic)

        if not problem:
            print("Groq generation failed")
            return

        snip_mod.PROBLEMS.append(problem)

        self._build_prob_buttons()

        self._select_problem(len(snip_mod.PROBLEMS) - 1)

        print("Generated:", problem["name"])

    # ── Events ───────────────────────────────────────────────────────────
    def handle_event(self, event):

        # =========================
        # Active questionnaire form takes over all input
        # =========================
        if self.active_form is not None:
            result = self.active_form.handle_event(event)
            if result in ("submitted", "closed"):
                if result == "submitted":
                    self._set_fb("✓ Questionnaire submitted — thank you!", "", error=False)
                self.active_form = None
                self._game_state = self._state_before_form
            return None

        # =========================
        # Open a questionnaire (button click)
        # =========================
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_pre_quest.clicked(event):
                self._state_before_form = self._game_state
                self._game_state = "questionnaire"
                self.active_form = questionnaire.QuestionnaireForm(
                    questionnaire.PRE_QUESTIONS,
                    "AdaptCode — Pre-Game Questionnaire",
                    "pre_questionnaire_responses.csv",
                    (TOTAL_W, TOTAL_H),
                )
                return None
            if self.btn_post_quest.clicked(event):
                self._state_before_form = self._game_state
                self._game_state = "questionnaire"
                self.active_form = questionnaire.QuestionnaireForm(
                    questionnaire.POST_QUESTIONS,
                    "AdaptCode — Post-Game Questionnaire",
                    "post_questionnaire_responses.csv",
                    (TOTAL_W, TOTAL_H),
                )
                return None

        # =========================
        # Problem-picker tab strip (top of sidebar) — always available, so
        # you can jump to any problem at any time, mid-attempt or not.
        # Scrollable via drag, scrollbar track click, or mouse wheel.
        # =========================
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._prob_thumb_rect and self._prob_thumb_rect.collidepoint(event.pos):
                self._prob_scroll_dragging = True
                self._prob_drag_offset = event.pos[0] - self._prob_thumb_rect.x
                return None
            if self.prob_scrollbar_rect.collidepoint(event.pos):
                self._scroll_prob_to_track_click(event.pos[0])
                return None
            if self.prob_viewport.collidepoint(event.pos):
                local_x = event.pos[0] - self.prob_viewport.x + self.prob_scroll_x
                local_y = event.pos[1] - self.prob_viewport.y
                for i, btn in enumerate(self.prob_buttons):
                    if btn.rect.collidepoint((local_x, local_y)):
                        self.typing = False
                        self._select_problem(i)
                        return None

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self._prob_scroll_dragging:
                self._prob_scroll_dragging = False
                return None

        if event.type == pygame.MOUSEMOTION and self._prob_scroll_dragging:
            self._drag_prob_scrollbar(event.pos[0])
            return None

        if event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            if (self.prob_viewport.collidepoint(mouse_pos)
                    or self.prob_scrollbar_rect.collidepoint(mouse_pos)):
                # Trackpads send a horizontal two-finger swipe as event.x;
                # a plain vertical mouse wheel only sends event.y. Prefer
                # whichever axis actually moved so both control the strip.
                delta = event.x if event.x != 0 else event.y
                self.prob_scroll_x -= delta * 40
                self._clamp_prob_scroll()
                return None

        # =========================
        # Topic textbox handling
        # =========================
        if event.type == pygame.MOUSEBUTTONDOWN:

            if hasattr(self, "input_rect") and self.input_rect.collidepoint(event.pos):
                self.typing = True
            else:
                self.typing = False

            # Generate button
            if self.btn_generate.clicked(event):

                if self.topic_text.strip():

                    self.generate_new_problem(
                        self.topic_text.strip()
                    )

                    self.topic_text = ""

                return None

            # Hint button
            if self.btn_hint.clicked(event):
                self.use_hint()
                return None

        if event.type == pygame.KEYDOWN and self.typing:

            if event.key == pygame.K_BACKSPACE:
                self.topic_text = self.topic_text[:-1]

            elif event.key == pygame.K_RETURN:
                self.typing = False

            elif event.key == pygame.K_ESCAPE:
                # Explicit way to leave the textbox without submitting,
                # so keyboard shortcuts ([ ], arrows, H, R) work again.
                self.typing = False

            elif event.unicode and event.unicode.isprintable():
                self.topic_text += event.unicode

            # Non-printable keys (arrows, brackets' modifiers, etc. when
            # unicode is empty) fall through here and do nothing to the
            # textbox — they're simply not game shortcuts while typing.

            return None

        # =========================
        # Existing controls
        # =========================
        if event.type == pygame.KEYDOWN:
            k = event.key

            if k == pygame.K_r:
                self.reset()
                return None

            if k == pygame.K_h:
                self.use_hint()
                return None

            if k == pygame.K_LEFTBRACKET:
                self._select_problem(self.engine.problem_idx - 1)
                return None

            if k == pygame.K_RIGHTBRACKET:
                self._select_problem(self.engine.problem_idx + 1)
                return None

            if k == pygame.K_LEFT:
                return 0

            if k == pygame.K_RIGHT:
                return 1

            if k == pygame.K_UP:
                return 2

            if k == pygame.K_DOWN:
                return 3

        return None
