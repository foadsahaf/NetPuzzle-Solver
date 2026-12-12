import json
import math
import os
import random
import subprocess
import sys
import time

import pygame

# Backend (puzzle.py, verify.py, algorithms/) lives next to this file.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import puzzle as backend
from verify import verify as verify_solution

pygame.init()


pygame.display.set_caption("NET PUZZLE SOLVER")

WIDTH, HEIGHT = 1240, 900
MIN_W, MIN_H = 1100, 820
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)

try:
    pygame.scrap.init()
except pygame.error:
    pass

clock = pygame.time.Clock()

# Colors
BLACK = (0, 0, 0)
BG = (12, 17, 29)
PANEL = (20, 28, 44)
PANEL_ALT = (25, 35, 53)
BORDER = (43, 57, 78)
TEXT = (231, 238, 249)
MUTED = (143, 159, 183)
ACCENT = (74, 211, 190)
ACCENT_DARK = (29, 111, 109)
BLUE = (93, 154, 255)
BLUE_DARK = (35, 62, 112)
ORANGE = (255, 183, 102)
RED = (255, 113, 128)
WHITE = (240, 247, 255)

# Board colors (pure black board, subtle but visible grid)
TILE_ON = (3, 24, 28)
GRID_LINE = (42, 56, 80)
GRID_LINE_ON = (36, 110, 116)
HOVER_EDGE = (150, 208, 255)
HOVER_FILL = (8, 16, 28)

PIPE_ON = (126, 255, 232)          # connected pipe
PIPE_ON_GLOW = (45, 140, 142)
PIPE_OFF = (74, 95, 124)           # disconnected pipe
PIPE_OFF_EDGE = (30, 41, 60)

SOURCE_BG = (42, 30, 16)
SOURCE_LINE = (150, 105, 50)
SOURCE_FILL = (255, 183, 102)
SOURCE_EDGE = (255, 233, 196)
SOURCE_CORE = (92, 54, 18)

font_cache = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in font_cache:
        font_cache[key] = pygame.font.SysFont(
            "segoeui,arial", size, bold=bold
        )
    return font_cache[key]


def draw_text(surface, text, x, y, size=16,
              color=TEXT, bold=False):
    image = font(size, bold).render(str(text), True, color)
    surface.blit(image, (x, y))
    return image.get_rect(topleft=(x, y))


def fit_text(text, size, max_width, bold=False):
    """Shorten text with an ellipsis in the middle so it fits."""

    f = font(size, bold)

    if f.size(text)[0] <= max_width:
        return text

    left = len(text) // 2
    right = len(text) - left

    while left > 1 and right > 1:

        candidate = text[:left] + "..." + text[-right:]

        if f.size(candidate)[0] <= max_width:
            return candidate

        if left >= right:
            left -= 1
        else:
            right -= 1

    return text[:1] + "..."


def rounded(surface, rect, color, radius=12,
            border=None, width=1):
    pygame.draw.rect(
        surface, color, rect, border_radius=radius
    )

    if border:
        pygame.draw.rect(
            surface, border, rect,
            width, border_radius=radius
        )


# ==========================================
# ANIMATION HELPERS (all time-based)
# ==========================================

def now():
    return time.perf_counter()


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def ease_out_cubic(t):
    return 1.0 - (1.0 - t) ** 3


# Per-frame UI state, refreshed at the start of render().
ui_mouse = (-1, -1)
ui_down = False
ui_now = 0.0
ui_dt = 1 / 60
last_frame_time = None

hover_anim = {}     # key -> 0..1  (button / field hover amount)
press_anim = {}     # key -> 0..1  (button pressed amount)
press_flash = {}    # key -> time until which "pressed" look is forced
cell_hover = {}     # (row, col) -> 0..1

current_cursor = "arrow"


def smooth(store, key, target, speed=14.0):
    """
    Frame-rate independent exponential smoothing towards target.
    Uses the real elapsed time of the frame (ui_dt).
    """

    value = store.get(key, 0.0)

    value += (target - value) * (1.0 - math.exp(-speed * ui_dt))

    if abs(target - value) < 0.003:
        value = target

    store[key] = value

    return value


def set_cursor(kind):
    global current_cursor

    if kind == current_cursor:
        return

    current_cursor = kind

    try:
        pygame.mouse.set_cursor(
            {
                "hand": pygame.SYSTEM_CURSOR_HAND,
                "ibeam": pygame.SYSTEM_CURSOR_IBEAM,
            }.get(kind, pygame.SYSTEM_CURSOR_ARROW)
        )
    except Exception:
        pass


# ==========================================
# BOARD CONSTANTS
# ==========================================

GRID = 11
CENTER = (GRID // 2, GRID // 2)      # fixed source tile (row, col)

# Direction order used everywhere: North, East, South, West
DELTAS = [(-1, 0), (0, 1), (1, 0), (0, -1)]

# Same directions as screen angles in degrees (y axis points down)
DIR_ANGLES = [-90.0, 0.0, 90.0, 180.0]


# ==========================================
# DESC DECODING
# ==========================================

def decode_tile(character):
    """
    DESC hexadecimal mask:

    Right = 1
    Up    = 2
    Left  = 4
    Down  = 8

    Returns connections in order:
    North, East, South, West
    """

    value = int(character, 16)

    return (
        (value >> 1) & 1,  # North / Up
        (value >> 0) & 1,  # East / Right
        (value >> 3) & 1,  # South / Down
        (value >> 2) & 1,  # West / Left
    )


def decode_board(code):
    """
    Convert 121 hexadecimal characters
    into an 11x11 board.
    """

    if len(code) != 121:
        raise ValueError(
            "Puzzle code must contain exactly 121 characters."
        )

    if any(ch not in "0123456789abcdefABCDEF"
           for ch in code):
        raise ValueError(
            "Puzzle code must contain hexadecimal characters."
        )

    return [
        [
            decode_tile(code[row * 11 + col])
            for col in range(11)
        ]
        for row in range(11)
    ]


def mask_to_tile(mask):
    """Backend mask (R=1, U=2, L=4, D=8) -> (North, East, South, West)."""
    return decode_tile("%x" % mask)


def tile_to_mask(tile):
    """(North, East, South, West) -> backend mask (R=1, U=2, L=4, D=8)."""
    n, e, s, w = tile
    return e * 1 + n * 2 + w * 4 + s * 8


def board_to_masks(grid):
    return [[tile_to_mask(t) for t in row] for row in grid]


def rotate_connections(connections, clockwise=True):
    """
    Rotate a tile by 90 degrees.
    connections = (North, East, South, West)
    """

    n, e, s, w = connections

    if clockwise:
        return (w, n, e, s)

    return (e, s, w, n)


def make_board(seed=17):
    """
    Demo board: a random tree of pipes grown from the centre
    source (so every shape appears: ends, straights, corners,
    T-junctions, crosses), then every tile except the source
    is rotated randomly.
    """

    rng = random.Random(seed)

    links = [
        [[0, 0, 0, 0] for _ in range(GRID)]
        for _ in range(GRID)
    ]

    in_tree = {CENTER}
    frontier = []

    def add_frontier(r, c):
        for d, (dr, dc) in enumerate(DELTAS):
            nr, nc = r + dr, c + dc
            if (
                0 <= nr < GRID and 0 <= nc < GRID
                and (nr, nc) not in in_tree
            ):
                frontier.append((r, c, d))

    add_frontier(*CENTER)

    while frontier:

        i = rng.randrange(len(frontier))
        frontier[i], frontier[-1] = frontier[-1], frontier[i]
        r, c, d = frontier.pop()

        dr, dc = DELTAS[d]
        nr, nc = r + dr, c + dc

        if (nr, nc) in in_tree:
            continue

        links[r][c][d] = 1
        links[nr][nc][(d + 2) % 4] = 1

        in_tree.add((nr, nc))
        add_frontier(nr, nc)

    result = []

    for r in range(GRID):

        row = []

        for c in range(GRID):

            tile = tuple(links[r][c])

            if (r, c) != CENTER:
                for _ in range(rng.randrange(4)):
                    tile = rotate_connections(tile)

            row.append(tile)

        result.append(row)

    return result


# ==========================================
# CONNECTIVITY (visual only)
# ==========================================

def compute_connected(grid):
    """
    Returns the set of (row, col) tiles that are linked to the
    centre source through matching pipe ends.

    This is only a flood-fill used for highlighting - it is not
    a puzzle-solving algorithm.
    """

    seen = {CENTER}
    stack = [CENTER]

    while stack:

        r, c = stack.pop()

        for d, (dr, dc) in enumerate(DELTAS):

            if not grid[r][c][d]:
                continue

            nr, nc = r + dr, c + dc

            if not (0 <= nr < GRID and 0 <= nc < GRID):
                continue

            if (nr, nc) in seen:
                continue

            if grid[nr][nc][(d + 2) % 4]:
                seen.add((nr, nc))
                stack.append((nr, nc))

    return seen


# ==========================================
# TILE ROTATION + ANIMATION
# ==========================================

ROT_DURATION = 0.22          # seconds for one 90 degree turn

# (row, col) -> (start_angle_offset_deg, start_time)
rot_anim = {}


def tile_offset(r, c):
    """
    Current visual angle offset (degrees) of a tile. The board
    data already holds the NEW orientation; the drawn pipe starts
    at the old orientation and eases to the new one.
    """

    entry = rot_anim.get((r, c))

    if entry is None:
        return 0.0

    start_deg, start_time = entry

    t = (now() - start_time) / ROT_DURATION

    if t >= 1.0:
        rot_anim.pop((r, c), None)
        return 0.0

    return start_deg * (1.0 - ease_out_cubic(max(t, 0.0)))


def rotate_tile(r, c, clockwise=True):
    """
    Rotate one tile by 90 degrees (with animation).
    Every tile (the centre source included) can rotate, because
    a solution may need to turn the centre tile too. Repeated
    clicks stack smoothly because the new animation starts from
    the current angle.
    """

    current = tile_offset(r, c)

    board[r][c] = rotate_connections(board[r][c], clockwise)

    rot_anim[(r, c)] = (
        current + (-90.0 if clockwise else 90.0),
        now()
    )

    return True


# ==========================================
# SAVED PUZZLE (.sav) FILE LOADING - modular
# ==========================================
#
# Real Simon Tatham "Net" save files are parsed by puzzle.load_puzzle()
# (shared with the search algorithms), then converted to GUI tiles.


def validate_board(grid):
    """Make sure a parser returned a usable 11x11 board."""

    ok = (
        len(grid) == GRID
        and all(len(row) == GRID for row in grid)
        and all(
            len(tile) == 4 and all(v in (0, 1) for v in tile)
            for row in grid for tile in row
        )
    )

    if not ok:
        raise ValueError("Parser returned an invalid 11x11 board.")

    return [[tuple(tile) for tile in row] for row in grid]


def load_solved_file(path):
    """Validate and read a saved puzzle file, or raise ValueError."""

    if not path:
        raise ValueError("No file selected. Press BROWSE first.")

    name = os.path.basename(path)

    if not os.path.isfile(path):
        raise ValueError(name + " could not be found any more.")

    size = os.path.getsize(path)

    if size == 0:
        raise ValueError(name + " is empty.")

    if size > 1_000_000:
        raise ValueError(
            name + " is too large to be a saved puzzle."
        )

    try:
        puzzle_data = backend.load_puzzle(path)

    except (OSError, UnicodeDecodeError):
        raise ValueError("Cannot read " + name + " as a text save file.")

    except KeyError as error:
        raise ValueError(
            name + " is not a valid Net save file (missing "
            + str(error) + ")."
        )

    except ValueError:
        raise ValueError(
            name + " is not a supported Net save file (wrong game, "
            "wrap-around or barrier option, or bad DESC)."
        )

    if puzzle_data["width"] != GRID or puzzle_data["height"] != GRID:
        raise ValueError(
            name + " is %dx%d - this GUI only supports %dx%d."
            % (puzzle_data["width"], puzzle_data["height"], GRID, GRID)
        )

    return validate_board([
        [mask_to_tile(m) for m in row] for row in puzzle_data["tiles"]
    ])


def browse_for_file():
    """
    Native file picker (tkinter ships with Python, nothing to
    install). Shows .sav files by default; "All files" is the
    second option. Returns a path, "" if cancelled, or None if the
    dialog is unavailable.
    """

    try:
        import tkinter
        from tkinter import filedialog

        root = tkinter.Tk()
        root.withdraw()

        try:
            root.attributes("-topmost", True)
        except tkinter.TclError:
            pass

        path = filedialog.askopenfilename(
            title="Select saved puzzle (.sav)",
            filetypes=[
                ("Saved puzzle (*.sav)", "*.sav"),
                ("All files", "*.*"),
            ]
        )

        root.destroy()

        return path or ""

    except Exception:
        return None


# ==========================================
# STATE
# ==========================================

initial_board = make_board()
board = [row[:] for row in initial_board]

algorithms = [
    "BFS",
    "DFS",
    "A*"
]

selected_algorithm = "BFS"

input_text = ""
input_active = False
input_select_all = False

selected_file = ""

status_message = "Welcome! Click a pipe to rotate it and connect everything to the orange source."
status_color = ACCENT

info_values = {
    "Execution Time": "---",
    "Memory Usage": "---",
    "Max Frontier": "---",
    "Expanded Nodes": "---",
    "Total Rotations": "---",
    "Solution Length": "---",
    "Status": "Ready",
}

DEFAULT_FOOTER = (
    "NET PUZZLE  |  BFS  |  DFS  |  A*"
)

HINTS = {
    "load": "Decode the 121-character code above and show it on the board",
    "browse": "Choose a saved puzzle file (.sav) from your computer",
    "load_file": "Load the selected .sav file onto the board",
    "solve": "Run the selected algorithm on the current board (press again to stop)",
    "reset": "Put the board back to the last loaded puzzle",
    "clear": "Erase the puzzle code box",
}


# ==========================================
# LAYOUT
# ==========================================

ALGO_H = 172
CONTROLS_H = 134
PANEL_GAP = 14


def layout():
    """All interactive / drawn rectangles in one place."""

    w, h = screen.get_size()

    margin = 26
    input_y = 108
    input_h = 58
    file_y = 194
    file_h = 50
    content_y = file_y + file_h + 14
    bottom = h - 24

    input_rect = pygame.Rect(
        margin, input_y, w - 2 * margin - 158, input_h
    )

    load_rect = pygame.Rect(
        input_rect.right + 12, input_y, 146, input_h
    )

    file_field = pygame.Rect(
        margin, file_y, input_rect.width - 122, file_h
    )

    browse_rect = pygame.Rect(
        file_field.right + 8, file_y, 114, file_h
    )

    load_file_rect = pygame.Rect(
        input_rect.right + 12, file_y, 146, file_h
    )

    left_w = min(
        720,
        int((w - 3 * margin) * 0.61)
    )

    left = pygame.Rect(
        margin, content_y, left_w, bottom - content_y
    )

    right = pygame.Rect(
        left.right + 18,
        content_y,
        w - left.right - 18 - margin,
        bottom - content_y
    )

    board_area = pygame.Rect(
        left.x + 16,
        left.y + 40,
        left.width - 32,
        left.height - 40 - 34
    )

    algo_rect = pygame.Rect(
        right.x, right.y, right.width, ALGO_H
    )

    controls_rect = pygame.Rect(
        right.x,
        algo_rect.bottom + PANEL_GAP,
        right.width,
        CONTROLS_H
    )

    info_rect = pygame.Rect(
        right.x,
        controls_rect.bottom + PANEL_GAP,
        right.width,
        right.bottom - controls_rect.bottom - PANEL_GAP
    )

    cb_gap = 8
    cb_w = (controls_rect.width - 32 - cb_gap) // 2

    solve_rect = pygame.Rect(
        controls_rect.x + 16, controls_rect.y + 44, cb_w, 34
    )

    reset_rect = pygame.Rect(
        controls_rect.x + 16 + cb_w + cb_gap,
        controls_rect.y + 44, cb_w, 34
    )

    clear_rect = pygame.Rect(
        controls_rect.x + 16, controls_rect.y + 86,
        controls_rect.width - 32, 34
    )

    return {
        "w": w, "h": h, "margin": margin,
        "input_y": input_y, "input_h": input_h,
        "input": input_rect, "load": load_rect,
        "file_field": file_field, "browse": browse_rect,
        "load_file": load_file_rect,
        "left": left, "right": right,
        "board_area": board_area,
        "algo": algo_rect, "controls": controls_rect,
        "info": info_rect,
        "solve": solve_rect, "reset": reset_rect,
        "clear": clear_rect,
    }


def algorithm_button_rects(rect):

    btn_gap = 8
    btn_w = (rect.width - 32 - btn_gap) // 2

    rects = []

    for i in range(len(algorithms)):

        col = i % 2
        row = i // 2

        rects.append(pygame.Rect(
            rect.x + 16 + col * (btn_w + btn_gap),
            rect.y + 63 + row * 39,
            btn_w,
            31
        ))

    return rects, btn_w, btn_gap


def button_rects(L):
    """Every clickable button, keyed by an action name."""

    rects = {
        "load": L["load"],
        "browse": L["browse"],
        "load_file": L["load_file"],
        "solve": L["solve"],
        "reset": L["reset"],
        "clear": L["clear"],
    }

    algo_rects, _, _ = algorithm_button_rects(L["algo"])

    for name, rect in zip(algorithms, algo_rects):
        rects["algo:" + name] = rect

    return rects


# ==========================================
# BOARD GEOMETRY
# ==========================================

def board_geometry(rect):

    gap = 3

    tile_size = min(
        (rect.width - gap * (GRID - 1)) // GRID,
        (rect.height - gap * (GRID - 1)) // GRID
    )

    tile_size = max(tile_size, 8)

    board_size = tile_size * GRID + gap * (GRID - 1)

    start_x = rect.x + (rect.width - board_size) // 2
    start_y = rect.y + (rect.height - board_size) // 2

    return tile_size, gap, start_x, start_y


def tile_rect(geometry, r, c):

    tile_size, gap, start_x, start_y = geometry

    return pygame.Rect(
        start_x + c * (tile_size + gap),
        start_y + r * (tile_size + gap),
        tile_size,
        tile_size
    )


def tile_at(pos, rect):
    """Return (row, col) of the tile under pos, or None."""

    geometry = board_geometry(rect)
    tile_size, gap, start_x, start_y = geometry

    x = pos[0] - start_x
    y = pos[1] - start_y

    if x < 0 or y < 0:
        return None

    step = tile_size + gap

    c, r = x // step, y // step

    if not (0 <= r < GRID and 0 <= c < GRID):
        return None

    if x % step >= tile_size or y % step >= tile_size:
        return None

    return int(r), int(c)


# ==========================================
# PIPE DRAWING
# ==========================================

def draw_segment(surface, color, p1, p2, width):
    """Thick line that works at any angle (used while rotating)."""

    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]

    length = math.hypot(dx, dy)

    if length == 0:
        return

    nx = -dy / length * width / 2
    ny = dx / length * width / 2

    pygame.draw.polygon(
        surface,
        color,
        [
            (p1[0] + nx, p1[1] + ny),
            (p2[0] + nx, p2[1] + ny),
            (p2[0] - nx, p2[1] - ny),
            (p1[0] - nx, p1[1] - ny),
        ]
    )


def draw_pipe(surface, rect, connections, connected,
              gap=3, source=False, offset=0.0):
    """
    offset = extra rotation in degrees (animation). The board data
    already holds the final orientation.
    """

    cx, cy = rect.center

    reach = rect.width // 2 + gap // 2 + 1
    thickness = max(5, rect.width // 7)

    if connected:
        color, edge = PIPE_ON, PIPE_ON_GLOW
    else:
        color, edge = PIPE_OFF, PIPE_OFF_EDGE

    degree = sum(connections)

    ends = []

    for angle, enabled in zip(DIR_ANGLES, connections):

        if not enabled:
            continue

        rad = math.radians(angle + offset)

        ends.append((
            cx + math.cos(rad) * reach,
            cy + math.sin(rad) * reach
        ))

    for p2 in ends:
        draw_segment(surface, edge, (cx, cy), p2, thickness + 4)

    for p2 in ends:
        draw_segment(surface, color, (cx, cy), p2, thickness)

    if source:

        size = int(rect.width * 0.66)

        box = pygame.Rect(0, 0, size, size)
        box.center = rect.center

        # gently pulsing glow so the source is easy to spot
        pulse = 0.5 + 0.5 * math.sin(ui_now * 2.6)
        grow = 6 + int(4 * pulse)

        glow = box.inflate(grow, grow)

        rounded(
            surface, glow,
            lerp_color((84, 55, 22), (150, 98, 36), pulse), 9
        )

        rounded(surface, box, SOURCE_FILL, 7, SOURCE_EDGE, 2)

        core = pygame.Rect(0, 0, size // 2, size // 2)
        core.center = rect.center

        rounded(surface, core, SOURCE_CORE, 4, SOURCE_EDGE, 1)

        return

    if degree >= 3:

        pygame.draw.circle(
            surface, edge, (cx, cy), int(thickness * 0.9) + 2
        )
        pygame.draw.circle(
            surface, color, (cx, cy), int(thickness * 0.9)
        )

    elif degree == 2:

        pygame.draw.circle(
            surface, color, (cx, cy), thickness // 2
        )

    elif degree == 1:

        # terminal (dead end)
        size = int(thickness * 2.2)

        box = pygame.Rect(0, 0, size, size)
        box.center = rect.center

        rounded(surface, box, edge, 4)

        inner = box.inflate(-4, -4)
        rounded(
            surface, inner,
            color if connected else (52, 68, 92), 3
        )


def draw_board(surface, rect, connected):

    geometry = board_geometry(rect)
    tile_size, gap, start_x, start_y = geometry

    # Pure black board background

    board_size = tile_size * GRID + gap * (GRID - 1)

    backdrop = pygame.Rect(
        start_x, start_y, board_size, board_size
    ).inflate(22, 22)

    rounded(surface, backdrop, BLACK, 10, BORDER, 1)

    hovered = tile_at(ui_mouse, rect)

    # Pass 1: tile backgrounds / grid lines (with smooth hover)

    for r in range(GRID):

        for c in range(GRID):

            tile = tile_rect(geometry, r, c)

            v = smooth(
                cell_hover, (r, c),
                1.0 if hovered == (r, c) else 0.0,
                16.0
            )

            if (r, c) == CENTER:
                fill, line = SOURCE_BG, SOURCE_LINE

            elif (r, c) in connected:
                fill, line = TILE_ON, GRID_LINE_ON

            else:
                fill, line = BLACK, GRID_LINE

            if v > 0:
                fill = lerp_color(fill, HOVER_FILL, 0.8 * v)
                line = lerp_color(line, HOVER_EDGE, v)

            rounded(
                surface, tile, fill, 4, line,
                2 if v > 0.45 else 1
            )

    # Pass 2: pipes (drawn after so neighbouring pipes join up)

    for r in range(GRID):

        for c in range(GRID):

            tile = tile_rect(geometry, r, c)

            is_source = (r, c) == CENTER

            draw_pipe(
                surface,
                tile,
                board[r][c],
                is_source or (r, c) in connected,
                gap,
                is_source,
                tile_offset(r, c)
            )

    return len(connected)


# ==========================================
# UI COMPONENTS
# ==========================================

def draw_shadow(surface, rect, strength, pressed):
    """Soft layered shadow below a button."""

    pad = 10
    steps = 5

    sh = pygame.Surface(
        (rect.width + 2 * pad, rect.height + 2 * pad),
        pygame.SRCALPHA
    )

    for i in range(steps):

        grow = (steps - 1 - i) * 2

        alpha = int(
            110 * strength * (i + 1) / steps
            * (1.0 - 0.5 * pressed)
        )

        layer = pygame.Rect(
            pad - grow, pad - grow,
            rect.width + 2 * grow, rect.height + 2 * grow
        )

        pygame.draw.rect(
            sh, (0, 0, 0, alpha), layer,
            border_radius=9 + grow
        )

    surface.blit(sh, (rect.x - pad, rect.y - pad + 3))


def draw_button(surface, rect, label, key,
                active=False, primary=False, tone=None):

    hovering = rect.collidepoint(ui_mouse)
    held = hovering and ui_down
    flashed = ui_now < press_flash.get(key, 0.0)

    h = smooth(
        hover_anim, key, 1.0 if hovering else 0.0, 14.0
    )
    p = smooth(
        press_anim, key, 1.0 if (held or flashed) else 0.0, 30.0
    )

    if tone == "blue":

        fill, edge, txt = BLUE_DARK, BLUE, WHITE

    elif active:

        fill, edge, txt = (22, 74, 80), ACCENT, WHITE

    elif primary:

        fill, edge, txt = ACCENT_DARK, ACCENT, WHITE

    else:

        fill, edge, txt = PANEL_ALT, BORDER, TEXT

    fill = lerp_color(fill, WHITE, 0.12 * h)
    fill = lerp_color(fill, BLACK, 0.22 * p)
    edge = lerp_color(edge, WHITE, 0.40 * h)

    # Rises 3px on hover, sinks slightly when pressed
    dy = round(-3.0 * h * (1.0 - p) + 1.5 * p)

    face = rect.move(0, dy)

    draw_shadow(surface, rect, 0.35 + 0.65 * h, p)

    rounded(surface, face, fill, 9, edge, 1)

    # faint top highlight for a raised look
    if h > 0.05:
        hl = lerp_color(fill, WHITE, 0.25 * h)
        pygame.draw.line(
            surface, hl,
            (face.x + 10, face.y + 2),
            (face.right - 10, face.y + 2)
        )

    rendered = font(14, True).render(label, True, txt)

    text_rect = rendered.get_rect(center=face.center)

    if active:

        text_rect.centerx += 8

        pygame.draw.circle(
            surface, ACCENT,
            (face.x + 14, face.centery), 4
        )

    surface.blit(rendered, text_rect)


def draw_panel(surface, rect, title):

    rounded(
        surface,
        rect,
        PANEL,
        14,
        BORDER,
        1
    )

    draw_text(
        surface,
        title.upper(),
        rect.x + 16,
        rect.y + 14,
        13,
        MUTED,
        True
    )


# ==========================================
# ACTIONS
# ==========================================

def reset_info(status="Ready"):

    info_values.update({
        "Execution Time": "---",
        "Memory Usage": "---",
        "Max Frontier": "---",
        "Expanded Nodes": "---",
        "Total Rotations": "---",
        "Solution Length": "---",
        "Status": status,
    })


def handle_load():

    if is_solving():
        return

    global board
    global initial_board
    global status_message
    global status_color

    try:

        board = decode_board(input_text)
        initial_board = [row[:] for row in board]
        rot_anim.clear()

        status_message = (
            "Puzzle loaded - click pipes to rotate them "
            "and connect everything to the orange source."
        )
        status_color = ACCENT

        reset_info("Loaded")

    except ValueError as error:

        status_message = str(error)
        status_color = RED

        info_values["Status"] = "Invalid input"


def select_file(path):

    global selected_file
    global status_message
    global status_color

    selected_file = path

    name = os.path.basename(path)

    if os.path.splitext(path)[1].lower() != ".sav":

        status_message = (
            name + " is not a .sav file - it will be checked "
            "when you press LOAD FILE."
        )
        status_color = ORANGE

    else:

        status_message = (
            name + " selected - press LOAD FILE to import it."
        )
        status_color = BLUE


def handle_browse():

    global status_message
    global status_color

    path = browse_for_file()

    # The native dialog blocks; drop events queued meanwhile.
    pygame.event.clear()

    if path is None:

        status_message = (
            "File dialog unavailable - drag a .sav file "
            "onto the window instead."
        )
        status_color = ORANGE

    elif path:

        select_file(path)


def handle_load_file():

    global board
    global initial_board
    global status_message
    global status_color

    try:

        board = load_solved_file(selected_file)
        initial_board = [row[:] for row in board]
        rot_anim.clear()

        status_message = (
            "Saved puzzle loaded from "
            + os.path.basename(selected_file) + "."
        )
        status_color = ACCENT

        reset_info("File loaded")

    except ValueError as error:

        status_message = str(error)
        status_color = RED if selected_file else ORANGE

        info_values["Status"] = "Invalid file"


# ---- solver (runs solve_runner.py in a separate process) ----

RUNNER = os.path.join(BASE_DIR, "solve_runner.py")
MAX_SECONDS = 30                 # same limits as bfs.py / dfs.py / astar.py
MAX_NODES = 1_000_000

solver = {"proc": None, "start": 0.0, "masks": None, "algo": ""}


def is_solving():
    return solver["proc"] is not None


def format_memory(peak_bytes):
    if peak_bytes >= 1024 * 1024:
        return "%.1f MB" % (peak_bytes / 1024.0 / 1024.0)
    return "%.1f KB" % (peak_bytes / 1024.0)


def start_solver():

    global status_message
    global status_color

    masks = board_to_masks(board)

    payload = json.dumps({
        "algo": selected_algorithm,
        "width": GRID,
        "height": GRID,
        "tiles": masks,
        "max_seconds": MAX_SECONDS,
        "max_nodes": MAX_NODES,
    })

    try:

        proc = subprocess.Popen(
            [sys.executable, RUNNER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=BASE_DIR,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        proc.stdin.write(payload.encode("utf-8"))
        proc.stdin.close()

    except OSError as error:

        status_message = "Could not start the solver: " + str(error)
        status_color = RED
        info_values["Status"] = "Error"
        return

    solver.update(
        proc=proc, start=now(), masks=masks, algo=selected_algorithm
    )

    reset_info("Running...")

    status_message = (
        selected_algorithm + " is searching (limit "
        + str(MAX_SECONDS) + " s / " + format(MAX_NODES, ",")
        + " nodes) - press STOP to cancel."
    )
    status_color = BLUE


def stop_solver(announce=True):

    global status_message
    global status_color

    proc = solver["proc"]

    if proc is None:
        return

    try:
        proc.kill()
        proc.wait(timeout=2)
    except Exception:
        pass

    for pipe in (proc.stdout, proc.stderr):
        try:
            pipe.close()
        except Exception:
            pass

    solver["proc"] = None

    if announce:
        reset_info("Stopped")
        status_message = "Search stopped."
        status_color = ORANGE


def handle_solve():
    """SOLVE starts the selected algorithm; while it runs it is STOP."""

    if is_solving():
        stop_solver()
    else:
        start_solver()


def poll_solver():
    """Called every frame: collect the result when the process ends."""

    global status_message
    global status_color

    proc = solver["proc"]

    if proc is None:
        return

    if proc.poll() is None:
        info_values["Status"] = (
            "Running... %.1fs" % (now() - solver["start"])
        )
        return

    out = proc.stdout.read().decode("utf-8", "replace")
    err = proc.stderr.read().decode("utf-8", "replace").strip()

    for pipe in (proc.stdout, proc.stderr):
        pipe.close()

    solver["proc"] = None

    try:
        result = json.loads(out)

    except ValueError:

        reset_info("Error")
        status_message = (
            "Solver crashed: "
            + (err.splitlines()[-1] if err else "no output")
        )
        status_color = RED
        return

    finish_solver(result)


def finish_solver(result):

    global status_message
    global status_color

    algo = solver["algo"]
    moves = [tuple(m) for m in result["moves"]]

    info_values.update({
        "Execution Time": "%.1f ms" % result["time_ms"],
        "Memory Usage": format_memory(result["peak_bytes"]),
        "Max Frontier": format(result["kept"], ","),
        "Expanded Nodes": format(result["expanded"], ","),
        "Total Rotations": str(sum(k for _r, _c, k in moves)),
        "Solution Length": str(len(moves)),
    })

    status = result["status"]

    if status == backend.SOLVED:

        start_puzzle = {
            "width": GRID,
            "height": GRID,
            "tiles": solver["masks"],
        }

        ok, _message = verify_solution(start_puzzle, moves)

        if not ok:

            info_values["Status"] = "Invalid solution"
            status_message = (
                algo + " returned a solution that verify.py rejected."
            )
            status_color = RED
            return

        # Animate the solution onto the board (k clockwise turns each).
        for r, c, k in moves:
            for _ in range(k % 4):
                rotate_tile(r, c, True)

        info_values["Status"] = "Solved"

        status_message = (
            algo + " solved it: " + str(len(moves))
            + " tiles rotated (checked by verify.py)."
        )
        status_color = ACCENT

    elif status == backend.NO_SOLUTION:

        info_values["Status"] = "No solution"
        status_message = (
            algo + " searched the whole space: this board has no solution."
        )
        status_color = RED

    else:

        info_values["Status"] = "Limit reached"
        status_message = (
            algo + " hit the " + str(MAX_SECONDS) + " s / "
            + format(MAX_NODES, ",")
            + " node limit before finding a solution."
        )
        status_color = ORANGE


def handle_reset():

    global board
    global status_message
    global status_color

    board = [row[:] for row in initial_board]
    rot_anim.clear()

    reset_info("Ready")

    status_message = "Board restored to initial configuration."
    status_color = MUTED


def handle_clear():

    global input_text
    global input_select_all
    global status_message
    global status_color

    input_text = ""
    input_select_all = False

    status_message = "Puzzle code cleared."
    status_color = MUTED

    info_values["Status"] = "Ready"


# ==========================================
# RENDER
# ==========================================

def render():

    global ui_mouse, ui_down, ui_now, ui_dt, last_frame_time

    t = now()

    ui_dt = (
        min(0.05, max(0.0, t - last_frame_time))
        if last_frame_time is not None else 1 / 60
    )

    last_frame_time = t
    ui_now = t
    ui_mouse = pygame.mouse.get_pos()
    ui_down = bool(pygame.mouse.get_pressed()[0])

    screen.fill(BG)

    L = layout()

    w = L["w"]
    h = L["h"]
    margin = L["margin"]
    input_y = L["input_y"]
    input_h = L["input_h"]
    input_rect = L["input"]
    left = L["left"]

    buttons = button_rects(L)

    hover_key = None

    for key, rect in buttons.items():
        if rect.collidepoint(ui_mouse):
            hover_key = key
            break

    hover_tile = tile_at(ui_mouse, L["board_area"])

    # Cursor feedback

    if hover_key or hover_tile:
        set_cursor("hand")
    elif input_rect.collidepoint(ui_mouse):
        set_cursor("ibeam")
    else:
        set_cursor("arrow")

    # Header

    draw_text(
        screen,
        "NET PUZZLE SOLVER",
        margin,
        22,
        28,
        TEXT,
        True
    )

    draw_text(
        screen,
        "AI Search Algorithm Visualization",
        margin + 2,
        59,
        15,
        MUTED
    )

    badge = pygame.Rect(
        w - margin - 152,
        30,
        152,
        30
    )

    rounded(
        screen,
        badge,
        (20, 49, 54),
        15,
        (40, 105, 103),
        1
    )

    draw_text(
        screen,
        "LIVE SOLVER",
        badge.x + 28,
        badge.y + 7,
        12,
        ACCENT,
        True
    )

    # Puzzle code input

    in_h = smooth(
        hover_anim, "input",
        1.0 if input_rect.collidepoint(ui_mouse) else 0.0
    )

    rounded(
        screen,
        input_rect,
        PANEL,
        10,
        ACCENT if input_active
        else lerp_color(BORDER, (96, 118, 150), in_h),
        2 if input_active else 1
    )

    shown = (
        input_text
        if input_text
        else "Click here, then type or paste a 121-character puzzle code..."
    )

    max_chars = max(20, (input_rect.width - 110) // 8)

    # Highlight Ctrl+A selection visually.

    if input_active and input_select_all and input_text:

        selection_width = min(
            input_rect.width - 86,
            font(14).size(input_text[:max_chars])[0] + 8
        )

        selection_rect = pygame.Rect(
            input_rect.x + 11,
            input_rect.y + 12,
            selection_width,
            32
        )

        rounded(
            screen,
            selection_rect,
            (48, 83, 127),
            5
        )

    draw_text(
        screen,
        shown[:max_chars],
        input_rect.x + 14,
        input_rect.y + 18,
        14,
        TEXT if input_text else MUTED
    )

    # Blinking caret

    if (
        input_active and not input_select_all
        and int(ui_now * 1.6) % 2 == 0
    ):

        caret_x = input_rect.x + 15 + (
            font(14).size(input_text[:max_chars])[0]
            if input_text else 0
        )

        pygame.draw.line(
            screen, ACCENT,
            (caret_x, input_rect.y + 16),
            (caret_x, input_rect.y + 40), 2
        )

    count = f"{len(input_text)}/121"

    count_color = (
        ACCENT
        if len(input_text) == 121
        else ORANGE if input_text
        else MUTED
    )

    draw_text(
        screen,
        count,
        input_rect.right - 66,
        input_rect.y + 18,
        13,
        count_color,
        True
    )

    draw_button(
        screen,
        L["load"],
        "LOAD PUZZLE",
        "load",
        primary=True
    )

    draw_text(
        screen,
        fit_text(status_message, 13, w - 2 * margin),
        margin,
        input_y + input_h + 6,
        13,
        status_color
    )

    # Saved puzzle (.sav) section (blue, separate from the code input)

    field = L["file_field"]

    f_h = smooth(
        hover_anim, "file_field",
        1.0 if field.collidepoint(ui_mouse) else 0.0
    )

    rounded(
        screen, field, (18, 27, 47), 10,
        lerp_color(BLUE, (170, 205, 255), 0.6 * f_h), 1
    )

    chip = pygame.Rect(field.x + 10, field.y + 12, 58, 26)

    rounded(screen, chip, BLUE_DARK, 7, BLUE, 1)

    draw_text(
        screen,
        ".SAV",
        chip.centerx - 14,
        chip.y + 5,
        12,
        WHITE,
        True
    )

    if selected_file:

        file_label = fit_text(
            os.path.basename(selected_file), 14,
            field.width - 100, True
        )
        file_color = TEXT

    else:

        file_label = "No .sav file selected"
        file_color = MUTED

    draw_text(
        screen,
        file_label,
        field.x + 80,
        field.y + 8,
        14,
        file_color,
        bool(selected_file)
    )

    draw_text(
        screen,
        "Saved puzzle upload  |  click BROWSE or drop a .sav file here",
        field.x + 80,
        field.y + 29,
        11,
        MUTED
    )

    draw_button(
        screen, L["browse"], "BROWSE...", "browse", tone="blue"
    )
    draw_button(
        screen, L["load_file"], "LOAD FILE", "load_file", tone="blue"
    )

    # Board

    draw_panel(
        screen,
        left,
        "Puzzle Board / 11 x 11"
    )

    # Legend (top-right of the board panel)

    lx = left.right - 16
    items = [
        ("Source", SOURCE_FILL, "square"),
        ("Disconnected", PIPE_OFF, "dot"),
        ("Connected", PIPE_ON, "dot"),
    ]

    for label, col, shape in items:

        tw = font(11).size(label)[0]
        lx -= tw

        draw_text(screen, label, lx, left.y + 15, 11, MUTED)

        lx -= 14

        if shape == "dot":
            pygame.draw.circle(screen, col, (lx + 5, left.y + 22), 5)
        else:
            pygame.draw.rect(
                screen, col,
                (lx, left.y + 17, 10, 10), border_radius=2
            )

        lx -= 14

    connected = compute_connected(board)

    draw_board(
        screen,
        L["board_area"],
        connected
    )

    total = GRID * GRID

    draw_text(
        screen,
        f"{total} tiles  |  {len(connected)} connected to source"
        + ("  |  ALL CONNECTED" if len(connected) == total else ""),
        left.x + 18,
        left.bottom - 24,
        11,
        ACCENT if len(connected) == total else MUTED
    )

    hint = "Left-click: rotate clockwise  |  Right-click: counter-clockwise"
    hint_w = font(11).size(hint)[0]

    draw_text(
        screen,
        hint,
        left.right - 18 - hint_w,
        left.bottom - 24,
        11,
        MUTED
    )

    # Algorithm selection

    algo_rect = L["algo"]

    draw_panel(
        screen,
        algo_rect,
        "Algorithm Selection"
    )

    draw_text(
        screen,
        "Choose a search strategy",
        algo_rect.x + 16,
        algo_rect.y + 39,
        12,
        MUTED
    )

    rects, btn_w, btn_gap = algorithm_button_rects(algo_rect)

    for algo, b in zip(algorithms, rects):

        draw_button(
            screen,
            b,
            algo,
            "algo:" + algo,
            active=(selected_algorithm == algo)
        )

    # "Selected" label sits in the empty slot next to the last button

    slot = pygame.Rect(
        algo_rect.x + 16 + btn_w + btn_gap,
        algo_rect.y + 63 + 2 * 39,
        btn_w,
        31
    )

    draw_text(
        screen,
        "Selected: " + selected_algorithm,
        slot.x + 4,
        slot.y + 8,
        12,
        ACCENT,
        True
    )

    # Controls

    draw_panel(
        screen,
        L["controls"],
        "Controls"
    )

    draw_button(
        screen, L["solve"],
        "STOP" if is_solving() else "SOLVE",
        "solve", primary=True
    )
    draw_button(screen, L["reset"], "RESET BOARD", "reset")
    draw_button(screen, L["clear"], "CLEAR CODE", "clear")

    # Information panel

    info_rect = L["info"]

    draw_panel(
        screen,
        info_rect,
        "Run Information"
    )

    rows = [
        ("Selected Algorithm", selected_algorithm),
        ("Execution Time", info_values["Execution Time"]),
        ("Memory Usage", info_values["Memory Usage"]),
        ("Max Frontier", info_values["Max Frontier"]),
        ("Expanded Nodes", info_values["Expanded Nodes"]),
        ("Total Rotations", info_values["Total Rotations"]),
        ("Solution Length", info_values["Solution Length"]),
        ("Status", info_values["Status"]),
    ]

    row_h = max(
        18,
        min(32, (info_rect.height - 52) // len(rows))
    )

    for i, (label, value) in enumerate(rows):

        y = info_rect.y + 44 + i * row_h

        if i % 2 == 0:

            pygame.draw.rect(
                screen,
                (23, 33, 50),
                (
                    info_rect.x + 8,
                    y,
                    info_rect.width - 16,
                    row_h
                ),
                border_radius=5
            )

        text_y = y + (row_h - 15) // 2

        draw_text(
            screen,
            label,
            info_rect.x + 16,
            text_y,
            12,
            MUTED
        )

        value_image = font(12, True).render(
            str(value),
            True,
            ACCENT if label == "Status" else TEXT
        )

        screen.blit(
            value_image,
            (
                info_rect.right - 16 - value_image.get_width(),
                text_y
            )
        )

    # Footer: contextual help while hovering, default text otherwise

    if hover_key:

        if hover_key.startswith("algo:"):
            footer = (
                "Use " + hover_key[5:] + " when SOLVE is pressed"
            )
        else:
            footer = HINTS.get(hover_key, DEFAULT_FOOTER)

        footer_color = (170, 188, 214)

    elif hover_tile == CENTER:

        footer = (
            "Source tile - every pipe connected to it lights up. "
            "Click to rotate it too."
        )
        footer_color = ORANGE

    elif hover_tile:

        footer = (
            "Click to rotate clockwise, right-click for "
            "counter-clockwise"
        )
        footer_color = (170, 188, 214)

    else:

        footer = DEFAULT_FOOTER
        footer_color = (83, 101, 127)

    draw_text(
        screen,
        footer,
        margin,
        h - 18,
        11,
        footer_color
    )

    pygame.display.flip()


# ==========================================
# MAIN LOOP
# ==========================================

def main():

    global screen
    global input_text
    global input_active
    global input_select_all
    global selected_algorithm
    global status_message
    global status_color

    running = True

    while running:

        L = layout()

        input_rect = L["input"]
        buttons = button_rects(L)

        for event in pygame.event.get():

            if event.type == pygame.QUIT:

                running = False

            elif event.type == pygame.VIDEORESIZE:

                screen = pygame.display.set_mode(
                    (max(event.w, MIN_W), max(event.h, MIN_H)),
                    pygame.RESIZABLE
                )

            elif event.type == pygame.DROPFILE:

                select_file(event.file)

            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button in (1, 3)
            ):

                pos = event.pos

                # Tile rotation (left = clockwise, right = counter)

                tile = tile_at(pos, L["board_area"])

                if tile is not None:

                    if is_solving():

                        status_message = (
                            "Solver is running - press STOP before "
                            "rotating tiles."
                        )
                        status_color = ORANGE

                    else:

                        rotate_tile(
                            tile[0], tile[1],
                            clockwise=(event.button == 1)
                        )

                        info_values["Status"] = "Ready"

                    continue

                if event.button != 1:
                    continue

                input_active = input_rect.collidepoint(pos)
                input_select_all = False

                clicked = None

                for key, rect in buttons.items():

                    if rect.collidepoint(pos):
                        clicked = key
                        break

                if clicked is None:
                    continue

                # Brief "pressed" look even for very quick clicks
                press_flash[clicked] = now() + 0.12

                if is_solving() and clicked != "solve":

                    status_message = (
                        "Solver is running - press STOP first."
                    )
                    status_color = ORANGE
                    continue

                if clicked == "load":
                    handle_load()

                elif clicked == "browse":
                    handle_browse()

                elif clicked == "load_file":
                    handle_load_file()

                elif clicked == "solve":
                    handle_solve()

                elif clicked == "reset":
                    handle_reset()

                elif clicked == "clear":
                    handle_clear()

                elif clicked.startswith("algo:"):

                    selected_algorithm = clicked[5:]

                    status_message = (
                        selected_algorithm
                        + " selected - press SOLVE to run it."
                    )
                    status_color = BLUE

            # Keyboard input

            elif (
                event.type == pygame.KEYDOWN
                and input_active
            ):

                ctrl = event.mod & (
                    pygame.KMOD_CTRL | pygame.KMOD_META
                )

                # Ctrl + A

                if event.key == pygame.K_a and ctrl:

                    input_select_all = bool(input_text)

                # Delete entire selected input

                elif event.key in (
                    pygame.K_BACKSPACE,
                    pygame.K_DELETE
                ):

                    if input_select_all:

                        input_text = ""
                        input_select_all = False

                    elif event.key == pygame.K_BACKSPACE:

                        input_text = input_text[:-1]

                # Enter loads puzzle

                elif event.key in (
                    pygame.K_RETURN, pygame.K_KP_ENTER
                ):

                    handle_load()

                # Ctrl + X

                elif event.key == pygame.K_x and ctrl:

                    if input_select_all:

                        input_text = ""
                        input_select_all = False

                # Ctrl + V

                elif event.key == pygame.K_v and ctrl:

                    try:

                        clipboard = pygame.scrap.get(
                            pygame.SCRAP_TEXT
                        )

                        if clipboard:

                            pasted = "".join(
                                clipboard.decode(
                                    "utf-8",
                                    errors="ignore"
                                ).replace("\x00", "").split()
                            )

                            if input_select_all:

                                input_text = pasted[:121]

                            else:

                                input_text = (
                                    input_text + pasted
                                )[:121]

                            input_select_all = False

                    except pygame.error:

                        status_message = (
                            "Clipboard paste is unavailable."
                        )

                        status_color = ORANGE

                # Typing replaces selected text

                elif (
                    event.unicode
                    and event.unicode.isprintable()
                    and not ctrl
                ):

                    if input_select_all:

                        input_text = event.unicode[:121]

                        input_select_all = False

                    elif len(input_text) < 121:

                        input_text += event.unicode

        poll_solver()

        render()

        clock.tick(60)

    stop_solver(announce=False)

    pygame.quit()


if __name__ == "__main__":
    main()