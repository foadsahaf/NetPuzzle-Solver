"""
puzzle.py  -  ماژول مشترک پروژه (بازی Net)

همه‌ی الگوریتم‌ها (BFS، DFS، A*) و GUI از این فایل استفاده می‌کنند.
در این فایل کلاس نداریم؛ فقط تابع و ساختار داده‌ی ساده (لیست و دیکشنری).

مفاهیم:
  - هر کاشی یک عدد ۰ تا ۱۵ است (ماسک بازوها). هر جهت یک بیت دارد:
        راست R=1   بالا U=2   چپ L=4   پایین D=8
    مثال: کاشی با بازوی راست و پایین  ->  1 + 8 = 9
  - board یعنی جدول: لیستی از سطرها، هر سطر لیستی از ماسک‌ها.
        board[r][c]  ->  سطر r (از بالا، از صفر)  و ستون c (از چپ، از صفر)
  - puzzle یعنی یک دیکشنری با کلیدهای:
        "width", "height", "tiles" (جدول اولیه)، "seed"، "name"
  - move یعنی سه‌تایی (r, c, k):  کاشی سطر r ستون c را k بار ۹۰ درجه ساعتگرد بچرخان.
    چرخش‌ها نسبت به جدول اولیه‌ی فایل حساب می‌شوند.
"""

import re
import sys

# ----------------------------------------------------------------------
# جهت‌ها
# ----------------------------------------------------------------------
R, U, L, D = 1, 2, 4, 8

# برای هر جهت:  (بیت جهت، تغییر سطر، تغییر ستون، بیت جهت مقابل در همسایه)
DIRS = [
    (R, 0, 1, L),
    (U, -1, 0, D),
    (L, 0, -1, R),
    (D, 1, 0, U),
]

# سه وضعیت ممکن برای نتیجه‌ی حل‌کننده (قرارداد بین تیم‌ها)
SOLVED = "SOLVED"                  # جواب پیدا شد
NO_SOLUTION = "NO_SOLUTION"        # کل فضای جستجو تمام شد و جوابی نبود
RESOURCE_LIMIT = "RESOURCE_LIMIT"  # به سقف زمان یا تعداد گره رسیدیم و متوقف شدیم


# ----------------------------------------------------------------------
# چرخش کاشی
# ----------------------------------------------------------------------
def rotate_cw(mask):
    """یک کاشی را ۹۰ درجه ساعتگرد می‌چرخاند: راست->پایین->چپ->بالا->راست."""
    return ((mask >> 1) | ((mask & 1) << 3)) & 15


def rotate(mask, k):
    """یک کاشی را k بار ۹۰ درجه ساعتگرد می‌چرخاند."""
    for _ in range(k % 4):
        mask = rotate_cw(mask)
    return mask


def distinct_rotations(mask):
    """
    لیست حالت‌های متفاوت یک کاشی را برمی‌گرداند، به شکل [(k, ماسک), ...].
    کاشی خط مستقیم فقط ۲ حالت متفاوت دارد، بقیه (انتها، گوشه، T) هر کدام ۴ حالت.
    این تابع برای تولید «عمل‌های ممکن» در جستجو استفاده می‌شود.
    """
    result = []
    seen = []
    for k in range(4):
        m = rotate(mask, k)
        if m not in seen:
            seen.append(m)
            result.append((k, m))
    return result


# ----------------------------------------------------------------------
# خواندن فایل بازی
# ----------------------------------------------------------------------
def read_save_file(path):
    """
    فایل ذخیره‌ی Simon Tatham را می‌خواند و یک دیکشنری از بخش‌هایش می‌دهد.
    هر خط فایل شکلش این است:   نام:طول:مقدار     مثلا   PARAMS :5:11x11
    """
    fields = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            parts = line.split(":", 2)
            if len(parts) == 3:
                fields[parts[0].strip()] = parts[2]
    return fields


def parse_params(params):
    """رشته‌ی PARAMS مثل '11x11' را به (عرض، ارتفاع) تبدیل می‌کند."""
    m = re.match(r"^(\d+)x(\d+)(.*)$", params.strip())
    if not m:
        raise ValueError("فرمت PARAMS قابل فهم نیست: " + params)
    width, height, rest = int(m.group(1)), int(m.group(2)), m.group(3)
    if "w" in rest:
        raise ValueError("حالت wrap-around (جدول حلقه‌ای) پشتیبانی نمی‌شود.")
    if "b" in rest:
        raise ValueError("حالت دیوار (barrier) پشتیبانی نمی‌شود.")
    return width, height


def parse_desc(desc, width, height):
    """
    رشته‌ی DESC را به جدول تبدیل می‌کند.
    هر کاراکتر یک رقم hex است و یک کاشی را نشان می‌دهد.
    """
    if len(desc) != width * height:
        raise ValueError(
            "طول DESC برابر %d است ولی %d کاشی لازم است "
            "(شاید فایل دیوار یا wrap دارد که پشتیبانی نمی‌شود)."
            % (len(desc), width * height)
        )
    tiles = []
    for r in range(height):
        row = []
        for c in range(width):
            row.append(int(desc[r * width + c], 16))
        tiles.append(row)
    return tiles


def load_puzzle(path):
    """فایل .sav را می‌خواند و puzzle (دیکشنری) را برمی‌گرداند."""
    fields = read_save_file(path)
    if fields.get("GAME") != "Net":
        raise ValueError("این فایل مربوط به بازی Net نیست.")
    width, height = parse_params(fields["PARAMS"])
    tiles = parse_desc(fields["DESC"], width, height)
    return {
        "width": width,
        "height": height,
        "tiles": tiles,
        "seed": fields.get("SEED", ""),
        "name": path,
    }


# ----------------------------------------------------------------------
# کار با جدول
# ----------------------------------------------------------------------
def copy_board(board):
    return [row[:] for row in board]


def apply_moves(puzzle, moves):
    """
    حرکت‌ها را از جدول اولیه‌ی puzzle به ترتیب اجرا می‌کند و جدول نهایی را می‌دهد.
    (جدول اولیه‌ی خود puzzle تغییر نمی‌کند.)
    """
    board = copy_board(puzzle["tiles"])
    for r, c, k in moves:
        board[r][c] = rotate(board[r][c], k)
    return board


def board_to_moves(puzzle, board):
    """
    اگر الگوریتم جدول نهایی را پیدا کرد، این تابع آن را به لیست حرکت (r, c, k) تبدیل می‌کند.
    فقط کاشی‌هایی که باید بچرخند در لیست می‌آیند.
    """
    moves = []
    for r in range(puzzle["height"]):
        for c in range(puzzle["width"]):
            start = puzzle["tiles"][r][c]
            for k in range(4):
                if rotate(start, k) == board[r][c]:
                    if k > 0:
                        moves.append((r, c, k))
                    break
    return moves


def analyze(board):
    """
    جدول را بررسی می‌کند و سه عدد می‌دهد:
      loose_ends : تعداد بازوهایی که طرف مقابل ندارند (یا به بیرون جدول می‌روند)
      edges      : تعداد اتصال‌های کامل بین دو کاشی
      reached    : چند کاشی از کاشی (0,0) با اتصال‌های کامل قابل دسترسی‌اند
    """
    height = len(board)
    width = len(board[0])

    loose_ends = 0
    twice_edges = 0
    for r in range(height):
        for c in range(width):
            mask = board[r][c]
            for bit, dr, dc, opposite in DIRS:
                if mask & bit:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < height and 0 <= nc < width and board[nr][nc] & opposite:
                        twice_edges += 1  # هر اتصال از دو طرف شمرده می‌شود
                    else:
                        loose_ends += 1

    # پیمایش از کاشی (0,0) فقط از روی اتصال‌های کامل
    seen = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        r, c = stack.pop()
        for bit, dr, dc, opposite in DIRS:
            if board[r][c] & bit:
                nr, nc = r + dr, c + dc
                if 0 <= nr < height and 0 <= nc < width and board[nr][nc] & opposite:
                    if (nr, nc) not in seen:
                        seen.add((nr, nc))
                        stack.append((nr, nc))

    return {"loose_ends": loose_ends, "edges": twice_edges // 2, "reached": len(seen)}


def is_solved(board):
    """
    آزمون هدف. جدول وقتی حل شده که:
      ۱) هیچ بازوی آزاد نباشد،
      ۲) همه‌ی کاشی‌ها به هم وصل باشند،
      ۳) حلقه نداشته باشد (تعداد اتصال‌ها دقیقا کاشی‌ها منهای یک باشد).
    """
    total = len(board) * len(board[0])
    a = analyze(board)
    return a["loose_ends"] == 0 and a["reached"] == total and a["edges"] == total - 1


def can_place(board, r, c, mask):
    """
    برای جستجوی «کاشی به کاشی» (ردیف به ردیف، از بالا-چپ):
    آیا می‌شود ماسک mask را در خانه‌ی (r, c) گذاشت؟
    فرض: خانه‌های قبلی (سطرهای بالاتر، و خانه‌های چپ در همین سطر) پر شده‌اند.
    بررسی‌ها: بازو به بیرون جدول نرود، و با همسایه‌ی بالا و چپ هماهنگ باشد.
    (این همان «هرس» است: شاخه‌های بی‌امید همین‌جا قطع می‌شوند.)
    """
    height = len(board)
    width = len(board[0])
    if mask & L and c == 0:
        return False
    if mask & U and r == 0:
        return False
    if mask & R and c == width - 1:
        return False
    if mask & D and r == height - 1:
        return False
    if c > 0 and bool(mask & L) != bool(board[r][c - 1] & R):
        return False
    if r > 0 and bool(mask & U) != bool(board[r - 1][c] & D):
        return False
    return True


def new_result(status, moves, time_ms, expanded, kept):
    """
    قالب ثابت خروجی هر الگوریتم (قرارداد بین تیم‌ها).
      status   : یکی از SOLVED / NO_SOLUTION / RESOURCE_LIMIT
      moves    : لیست (r, c, k)  (اگر جواب نبود، لیست خالی)
      time_ms  : زمان فقط خود جستجو، به میلی‌ثانیه
      expanded : تعداد گره‌های گسترش‌یافته
      kept     : بیشترین تعداد گره‌ی نگهداری‌شده در حافظه (اندازه‌ی frontier)
    """
    return {
        "status": status,
        "moves": moves,
        "time_ms": time_ms,
        "expanded": expanded,
        "kept": kept,
    }


# ----------------------------------------------------------------------
# چاپ متنی
# ----------------------------------------------------------------------
SYMBOLS = {
    0: " ", 1: "╺", 2: "╹", 4: "╸", 8: "╻",
    3: "┗", 6: "┛", 12: "┓", 9: "┏", 5: "━", 10: "┃",
    7: "┻", 14: "┫", 13: "┳", 11: "┣", 15: "╋",
}


def board_to_text(board, use_unicode=True):
    """جدول را به متن تبدیل می‌کند. اگر ترمینال شکل‌ها را نشان نداد، use_unicode=False بزنید."""
    lines = []
    for row in board:
        if use_unicode:
            lines.append("".join(SYMBOLS[m] for m in row))
        else:
            lines.append(" ".join("%x" % m for m in row))
    return "\n".join(lines)


# ----------------------------------------------------------------------
# اجرای مستقیم:   python puzzle.py samples/sample1.sav [--ascii]
# ----------------------------------------------------------------------
if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) < 2:
        print("استفاده:  python puzzle.py <فایل .sav> [--ascii]")
        sys.exit(1)

    puzzle = load_puzzle(sys.argv[1])
    unicode_ok = "--ascii" not in sys.argv
    print("اندازه: %d x %d   seed: %s" % (puzzle["width"], puzzle["height"], puzzle["seed"]))
    print(board_to_text(puzzle["tiles"], unicode_ok))
    print("اطلاعات جدول اولیه:", analyze(puzzle["tiles"]))
    print("حل شده است؟", is_solved(puzzle["tiles"]))
