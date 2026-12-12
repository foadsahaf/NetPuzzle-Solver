"""
verify.py  -  داور مستقل: بررسی خودکار صحت جواب

ورودی: جدول اولیه (از فایل .sav) + لیست حرکات.
کار: حرکات را از جدول اولیه به ترتیب اجرا می‌کند و می‌بیند به حالت حل‌شده می‌رسیم یا نه.
این فایل هیچ ربطی به الگوریتم‌ها ندارد و فقط قوانین بازی را چک می‌کند.

فرمت فایل حرکات (هر خط یک حرکت):   سطر  ستون  تعداد_چرخش_ساعتگرد
    مثال:   3 5 2     یعنی کاشی سطر ۳ ستون ۵ را دو بار ۹۰ درجه بچرخان
    (شماره‌ها از صفر شروع می‌شوند. خط خالی و خطی که با # شروع شود نادیده گرفته می‌شود.)

اجرا:   python verify.py samples/sample1.sav moves.txt
"""

import sys

from puzzle import load_puzzle, apply_moves, analyze, is_solved, board_to_text


def verify(puzzle, moves):
    """
    خروجی: (ok, message)
      ok      : True اگر حرکات جدول را کاملا حل کنند
      message : توضیح فارسی (برای نمایش در ترمینال یا GUI)
    """
    height = puzzle["height"]
    width = puzzle["width"]

    # ۱) خود حرکات معتبر باشند
    for i, move in enumerate(moves):
        if len(move) != 3:
            return False, "حرکت شماره %d سه‌تایی (r, c, k) نیست." % (i + 1)
        r, c, k = move
        if not (isinstance(r, int) and isinstance(c, int) and isinstance(k, int)):
            return False, "حرکت شماره %d اعداد صحیح ندارد." % (i + 1)
        if not (0 <= r < height and 0 <= c < width):
            return False, "حرکت شماره %d خارج از جدول است: (%d, %d)." % (i + 1, r, c)
        if k < 0:
            return False, "حرکت شماره %d تعداد چرخش منفی دارد." % (i + 1)

    # ۲) اجرای حرکات از جدول اولیه
    board = apply_moves(puzzle, moves)

    # ۳) آزمون هدف، با توضیح دلیل در صورت شکست
    total = width * height
    a = analyze(board)
    if is_solved(board):
        return True, "جواب درست است (%d حرکت)." % len(moves)

    reasons = []
    if a["loose_ends"] > 0:
        reasons.append("%d بازوی آزاد" % a["loose_ends"])
    if a["reached"] < total:
        reasons.append("فقط %d از %d کاشی به هم وصلند" % (a["reached"], total))
    if a["loose_ends"] == 0 and a["reached"] == total and a["edges"] != total - 1:
        reasons.append("حلقه وجود دارد")
    return False, "جواب نادرست است: " + "، ".join(reasons) + "."


def read_moves_file(path):
    """فایل حرکات را می‌خواند و لیست (r, c, k) برمی‌گرداند."""
    moves = []
    with open(path, encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()
            if line == "" or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 3:
                raise ValueError("خط %d: سه عدد لازم است." % line_number)
            moves.append((int(parts[0]), int(parts[1]), int(parts[2])))
    return moves


def write_moves_file(path, moves):
    """لیست حرکات را در فایل می‌نویسد (برای ذخیره‌ی خروجی الگوریتم)."""
    with open(path, "w", encoding="utf-8") as f:
        for r, c, k in moves:
            f.write("%d %d %d\n" % (r, c, k))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) < 3:
        print("استفاده:  python verify.py <فایل .sav> <فایل حرکات>")
        sys.exit(1)

    puzzle = load_puzzle(sys.argv[1])
    moves = read_moves_file(sys.argv[2])
    ok, message = verify(puzzle, moves)
    print(message)
    if ok:
        print(board_to_text(apply_moves(puzzle, moves)))
    sys.exit(0 if ok else 2)
