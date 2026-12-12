# -*- coding: utf-8 -*-
"""
dfs.py - حل بازی Net با الگوریتم DFS (جستجوی عمق‌اول)

قرارداد این فایل (همان قرارداد همه‌ی الگوریتم‌های پروژه):
    solve(puzzle, max_seconds, max_nodes) -> new_result(...)
    توجه: اول «ثانیه» و بعد «تعداد گره».

تعریف مسئله (برای گزارش):
    حالت (گره)  : (i, board) یعنی i کاشی اول (ردیف‌به‌ردیف، از بالا-چپ) گذاشته شده‌اند
                  و board جدول نیمه‌پر است (خانه‌های پرنشده صفرند).
    حالت اولیه  : (0, جدول پر از صفر)
    عمل         : کاشی شماره‌ی i را در یکی از جهت‌گیری‌های متمایزش بگذار
                  به شرطی که can_place تأیید کند (این همان «هرس» است).
    هزینه‌ی عمل : k = تعداد چرخش ساعتگرد از کاشی اولیه (در DFS استفاده نمی‌شود).
    آزمون هدف   : i == width * height و is_solved(board)

تفاوت DFS با BFS فقط ساختار frontier است: BFS صف دارد، DFS پشته (stack).
DFS کوتاه‌ترین جواب (یا کمترین چرخش) را تضمین نمی‌کند.
DFS کامل است، چون درخت جستجو متناهی است (عمق دقیقاً تعداد کاشی‌هاست).
لیست visited لازم نیست: هر گره فقط از یک مسیر ساخته می‌شود (پیشوند یکتای چیدمان).

اجرا:   python dfs.py samples/sample1.sav
(گزارش در report_dfs.txt و حرکات در moves_dfs.txt هم ذخیره می‌شود.)
"""

import sys                              # خواندن آرگومان خط فرمان
import tracemalloc                      # اندازه‌گیری حافظه مصرفی
from time import perf_counter           # ساعت دقیق برای اندازه‌گیری زمان

from puzzle import (
    SOLVED,                             # وضعیت: جواب پیدا شد
    NO_SOLUTION,                        # وضعیت: کل فضا بررسی شد، جوابی نبود
    RESOURCE_LIMIT,                     # وضعیت: به سقف زمان یا گره رسیدیم
    board_to_moves,                     # تبدیل جدول نهایی به لیست حرکات
    can_place,                          # آیا این جهت‌گیری در این خانه جا می‌شود؟ (هرس)
    copy_board,                         # کپی جدول
    distinct_rotations,                 # جهت‌گیری‌های متمایز یک کاشی
    is_solved,                          # آزمون هدف
    new_result,                         # ساخت خروجی استاندارد
)

# سقف‌های پیش‌فرض؛ باید با bfs.py و astar.py دقیقاً یکی باشند تا مقایسه عادلانه شود.
DEFAULT_MAX_SECONDS = 30                # حداکثر ۳۰ ثانیه
DEFAULT_MAX_NODES = 1_000_000           # حداکثر یک میلیون گره گسترش‌یافته


def _make_children(puzzle, i, board):
    """
    فرزندان گره (i, board) را می‌سازد: کاشی شماره‌ی i را در هر جهت‌گیری ممکن می‌گذارد.
    جهت‌گیری‌ها به ترتیب k صعودی بررسی می‌شوند و فقط آن‌هایی که can_place تأیید کند می‌مانند.
    (اگر هیچ‌کدام جا نشد، لیست خالی است؛ یعنی بن‌بست و DFS خودبه‌خود برمی‌گردد.)
    خروجی: لیست جدول‌های جدید (هر کدام یک کپی با کاشی i گذاشته‌شده).
    """
    r, c = divmod(i, puzzle["width"])                           # شماره‌ی سطر و ستون خانه‌ی i
    children = []
    for _k, mask in distinct_rotations(puzzle["tiles"][r][c]):  # هر جهت‌گیری متمایز کاشی
        if can_place(board, r, c, mask):                        # هرس: با بالا و چپ و مرز جور است؟
            child = copy_board(board)                           # هر گره جدول خودش را دارد
            child[r][c] = mask                                  # کاشی i را بگذار
            children.append(child)
    return children


def solve(puzzle, max_seconds=DEFAULT_MAX_SECONDS, max_nodes=DEFAULT_MAX_NODES):
    """
    اجرای DFS روی فضای «کاشی‌به‌کاشی».
    max_seconds یا max_nodes برابر None یعنی بدون محدودیت.
    زمان به ثانیه است (نتیجه در time_ms به میلی‌ثانیه برمی‌گردد).
    """
    # --- اعتبارسنجی ورودی‌ها ---
    if max_seconds is not None and max_seconds < 0:
        raise ValueError("max_seconds نمی‌تواند منفی باشد.")
    if max_nodes is not None and max_nodes < 0:
        raise ValueError("max_nodes نمی‌تواند منفی باشد.")

    height = puzzle["height"]                                   # ارتفاع جدول
    width = puzzle["width"]                                     # عرض جدول
    if height <= 0 or width <= 0:
        raise ValueError("ابعاد جدول باید مثبت باشند.")
    if len(puzzle["tiles"]) != height:
        raise ValueError("تعداد سطرهای جدول با height سازگار نیست.")
    if any(len(row) != width for row in puzzle["tiles"]):
        raise ValueError("طول سطرهای جدول با width سازگار نیست.")

    total = width * height                                      # تعداد کل کاشی‌ها
    start_time = perf_counter()                                 # شروع زمان‌سنجی

    # اگر جدول از اول حل‌شده باشد، جستجو لازم نیست
    if is_solved(puzzle["tiles"]):
        elapsed_ms = (perf_counter() - start_time) * 1000
        return new_result(SOLVED, [], elapsed_ms, 0, 1)

    empty_board = [[0] * width for _ in range(height)]          # هیچ کاشی‌ای هنوز گذاشته نشده
    stack = [(0, empty_board)]          # پشته DFS (لیست؛ append و pop از انتها)
    expanded = 0                        # تعداد گره‌های گسترش‌یافته
    kept = 1                            # بیشترین اندازه پشته

    while stack:                        # تا وقتی پشته خالی نشده
        elapsed_ms = (perf_counter() - start_time) * 1000

        # بررسی سقف زمان
        if max_seconds is not None and elapsed_ms >= max_seconds * 1000:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms, expanded, kept)

        # بررسی سقف تعداد گره
        if max_nodes is not None and expanded >= max_nodes:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms, expanded, kept)

        i, board = stack.pop()          # آخرین گره اضافه‌شده (ویژگی DFS)

        if i == total:                  # همه‌ی کاشی‌ها گذاشته شده‌اند: آزمون هدف
            if is_solved(board):
                moves = board_to_moves(puzzle, board)           # حرکات نسبت به جدول اولیه
                elapsed_ms = (perf_counter() - start_time) * 1000
                return new_result(SOLVED, moves, elapsed_ms, expanded, kept)
            continue                    # جدول کامل ولی حل‌نشده (مثلاً چند تکه): رد شو

        expanded += 1                   # یک گره گسترش یافت
        children = _make_children(puzzle, i, board)

        # برعکس push می‌کنیم تا کوچک‌ترین k اول از پشته بیرون بیاید (اجرا قابل تکرار می‌شود)
        for child in reversed(children):
            stack.append((i + 1, child))
        if len(stack) > kept:           # بیشترین اندازه پشته
            kept = len(stack)

    # پشته خالی شد: کل فضا بررسی شد و جوابی نبود
    elapsed_ms = (perf_counter() - start_time) * 1000
    return new_result(NO_SOLUTION, [], elapsed_ms, expanded, kept)


def _make_report(name, puzzle, result, peak_bytes):
    """متن گزارش نهایی را به‌صورت لیست خط‌ها می‌سازد."""
    lines = []
    lines.append("الگوریتم: DFS (کاشی‌به‌کاشی با هرس can_place)")
    lines.append("فایل بازی: %s   (اندازه %d x %d)" % (name, puzzle["width"], puzzle["height"]))
    lines.append("سقف منابع: %d ثانیه، %d گره، بدون محدودیت عمق"
                 % (DEFAULT_MAX_SECONDS, DEFAULT_MAX_NODES))
    lines.append("-" * 40)
    lines.append("وضعیت: %s" % result["status"])
    lines.append("تعداد حرکت جواب: %d" % len(result["moves"]))
    lines.append("زمان مصرفی: %.0f میلی‌ثانیه (با اندازه‌گیری حافظه کندتر می‌شود)" % result["time_ms"])
    lines.append("تعداد گره گسترش‌یافته: %d" % result["expanded"])
    lines.append("بیشترین اندازه پشته: %d" % result["kept"])
    lines.append("بیشترین حافظه مصرفی: %.1f کیلوبایت" % (peak_bytes / 1024.0))   # DFS کم‌مصرف است؛ مگابایت 0.0 می‌شد
    lines.append("-" * 40)
    if result["status"] == SOLVED:
        lines.append("نتیجه: جواب پیدا شد؛ ولی DFS کوتاه‌ترین جواب را تضمین نمی‌کند (با BFS مقایسه کن).")
    elif result["status"] == RESOURCE_LIMIT:
        lines.append("نتیجه: زمان یا تعداد گره تمام شد و جوابی پیدا نشد (توقف به دلیل محدودیت منابع).")
    else:
        lines.append("نتیجه: کل فضای جستجو بررسی شد و جوابی وجود ندارد.")
    return lines


if __name__ == "__main__":
    from puzzle import load_puzzle

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")        # برای چاپ فارسی

    if len(sys.argv) < 2:
        print("Usage: python dfs.py <file.sav>")
        raise SystemExit(1)

    puzzle_data = load_puzzle(sys.argv[1])              # خواندن بازی

    tracemalloc.start()                                 # شروع اندازه‌گیری حافظه
    result = solve(puzzle_data)                         # اجرای الگوریتم با سقف‌های پیش‌فرض
    _current, peak = tracemalloc.get_traced_memory()    # بیشترین حافظه
    tracemalloc.stop()

    lines = _make_report(sys.argv[1], puzzle_data, result, peak)
    for line in lines:
        print(line)
    with open("report_dfs.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    if result["status"] == SOLVED:
        from verify import verify, write_moves_file     # بررسی مستقل با verify.py
        write_moves_file("moves_dfs.txt", result["moves"])
        ok, message = verify(puzzle_data, result["moves"])
        print("داور (verify.py): " + message)
        if not ok:
            raise SystemExit(2)
