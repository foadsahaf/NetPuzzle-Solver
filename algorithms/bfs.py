# -*- coding: utf-8 -*-
"""
bfs.py - حل بازی Net با الگوریتم BFS (جستجوی سطح‌اول)

قرارداد این فایل (همان قرارداد همه‌ی الگوریتم‌های پروژه):
    solve(puzzle, max_seconds, max_nodes) -> new_result(...)
    توجه: اول «ثانیه» و بعد «تعداد گره».

تعریف مسئله (دقیقاً مثل dfs.py و برای گزارش):
    حالت (گره)  : (i, board) یعنی i کاشی اول (ردیف‌به‌ردیف، از بالا-چپ) گذاشته شده‌اند
                  و board جدول نیمه‌پر است (خانه‌های پرنشده صفرند).
    حالت اولیه  : (0, جدول پر از صفر)
    عمل         : کاشی شماره‌ی i را در یکی از جهت‌گیری‌های متمایزش بگذار
                  به شرطی که can_place تأیید کند (این همان «هرس» است).
    هزینه‌ی عمل : k = تعداد چرخش ساعتگرد از کاشی اولیه (در BFS دیده نمی‌شود؛ همه‌ی گام‌ها برابرند).
    آزمون هدف   : i == width * height و is_solved(board)

تفاوت BFS با DFS فقط ساختار frontier است: BFS صف (FIFO) دارد، DFS پشته (LIFO).
BFS اول همه‌ی گره‌های «۱ کاشی گذاشته‌شده» را می‌بیند، بعد «۲ کاشی» و همین‌طور تا ته.

ویژگی‌ها (برای ارائه):
    - کامل است: اگر جوابی باشد پیدایش می‌کند.
    - هزینه‌ی چرخش k را نمی‌بیند، پس «کمترین مجموع چرخش» را تضمین نمی‌کند
      (همه‌ی جواب‌ها در عمق یکسان، یعنی تعداد کل کاشی‌ها، هستند).
    - مشکل اصلی‌اش حافظه است: باید همه‌ی گره‌های یک سطح را هم‌زمان نگه دارد.
    - لیست visited لازم نیست: هر گره فقط از یک مسیر ساخته می‌شود (پیشوند یکتای چیدمان).

اجرا:   python bfs.py samples/sample1.sav
(گزارش در report_bfs.txt و حرکات در moves_bfs.txt هم ذخیره می‌شود.)
"""

import sys                              # خواندن آرگومان خط فرمان
import tracemalloc                      # اندازه‌گیری حافظه مصرفی
from collections import deque           # صف دوطرفه (popleft سریع)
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

# سقف‌های پیش‌فرض؛ باید با dfs.py و astar.py دقیقاً یکی باشند تا مقایسه عادلانه شود.
DEFAULT_MAX_SECONDS = 30                # حداکثر ۳۰ ثانیه
DEFAULT_MAX_NODES = 1_000_000           # حداکثر یک میلیون گره گسترش‌یافته


def _make_children(puzzle, i, board):
    """
    فرزندان گره (i, board) را می‌سازد: کاشی شماره‌ی i را در هر جهت‌گیری ممکن می‌گذارد.
    جهت‌گیری‌ها به ترتیب k صعودی بررسی می‌شوند و فقط آن‌هایی که can_place تأیید کند می‌مانند.
    (اگر هیچ‌کدام جا نشد، لیست خالی است؛ یعنی این شاخه بن‌بست است و کنار گذاشته می‌شود.)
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
    اجرای BFS روی فضای «کاشی‌به‌کاشی».
    max_seconds یا max_nodes برابر None یعنی بدون محدودیت.
    زمان به ثانیه است (نتیجه در time_ms به میلی‌ثانیه برمی‌گردد).
    سقف max_nodes هم برای تعداد گره‌های گسترش‌یافته است و هم برای اندازه‌ی صف
    (چون BFS اول از همه حافظه را پر می‌کند).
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
    queue = deque()                     # صف BFS (FIFO)
    queue.append((0, empty_board))      # گره‌ی شروع
    expanded = 0                        # تعداد گره‌های گسترش‌یافته
    kept = 1                            # بیشترین اندازه صف

    while queue:                        # تا وقتی صف خالی نشده
        elapsed_ms = (perf_counter() - start_time) * 1000

        # بررسی سقف زمان
        if max_seconds is not None and elapsed_ms >= max_seconds * 1000:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms, expanded, kept)

        # بررسی سقف تعداد گره
        if max_nodes is not None and expanded >= max_nodes:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms, expanded, kept)

        i, board = queue.popleft()      # قدیمی‌ترین گره‌ی صف (ویژگی BFS)

        if i == total:                  # همه‌ی کاشی‌ها گذاشته شده‌اند: آزمون هدف
            if is_solved(board):
                moves = board_to_moves(puzzle, board)           # حرکات نسبت به جدول اولیه
                elapsed_ms = (perf_counter() - start_time) * 1000
                return new_result(SOLVED, moves, elapsed_ms, expanded, kept)
            continue                    # جدول کامل ولی حل‌نشده (مثلاً چند تکه): رد شو

        expanded += 1                   # یک گره گسترش یافت
        for child in _make_children(puzzle, i, board):
            queue.append((i + 1, child))        # فرزندان به انتهای صف می‌روند (به همین ترتیب)

        if len(queue) > kept:           # بیشترین اندازه صف
            kept = len(queue)

        # سقف حافظه: اگر صف از سقف گذشت، BFS دیگر قابل ادامه نیست
        if max_nodes is not None and len(queue) > max_nodes:
            elapsed_ms = (perf_counter() - start_time) * 1000
            return new_result(RESOURCE_LIMIT, [], elapsed_ms, expanded, kept)

    # صف خالی شد: کل فضا بررسی شد و جوابی نبود
    elapsed_ms = (perf_counter() - start_time) * 1000
    return new_result(NO_SOLUTION, [], elapsed_ms, expanded, kept)


def _format_memory(peak_bytes):
    """حافظه را به کیلوبایت یا مگابایت (هرکدام مناسب‌تر است) تبدیل می‌کند."""
    if peak_bytes >= 1024 * 1024:
        return "%.1f مگابایت" % (peak_bytes / 1024.0 / 1024.0)
    return "%.1f کیلوبایت" % (peak_bytes / 1024.0)


def _make_report(name, puzzle, result, peak_bytes):
    """متن گزارش نهایی را به‌صورت لیست خط‌ها می‌سازد."""
    lines = []
    lines.append("الگوریتم: BFS (کاشی‌به‌کاشی با هرس can_place)")
    lines.append("فایل بازی: %s   (اندازه %d x %d)" % (name, puzzle["width"], puzzle["height"]))
    lines.append("سقف منابع: %d ثانیه، %d گره"
                 % (DEFAULT_MAX_SECONDS, DEFAULT_MAX_NODES))
    lines.append("-" * 40)
    lines.append("وضعیت: %s" % result["status"])
    lines.append("تعداد حرکت جواب: %d" % len(result["moves"]))
    lines.append("زمان مصرفی: %.0f میلی‌ثانیه (با اندازه‌گیری حافظه کندتر می‌شود)" % result["time_ms"])
    lines.append("تعداد گره گسترش‌یافته: %d" % result["expanded"])
    lines.append("بیشترین اندازه صف: %d" % result["kept"])
    lines.append("بیشترین حافظه مصرفی: %s" % _format_memory(peak_bytes))
    lines.append("-" * 40)
    if result["status"] == SOLVED:
        lines.append("نتیجه: جواب پیدا شد؛ ولی BFS هزینه‌ی چرخش را نمی‌بیند و کمترین چرخش را تضمین نمی‌کند.")
        lines.append("یادآوری: BFS حافظه‌ی بیشتری از DFS می‌خورد (اندازه‌ی صف را با DFS مقایسه کن).")
    elif result["status"] == RESOURCE_LIMIT:
        lines.append("نتیجه: زمان یا حافظه (اندازه‌ی صف) تمام شد و جوابی پیدا نشد (توقف به دلیل محدودیت منابع).")
    else:
        lines.append("نتیجه: کل فضای جستجو بررسی شد و جوابی وجود ندارد.")
    return lines


if __name__ == "__main__":
    from puzzle import load_puzzle

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")        # برای چاپ فارسی

    if len(sys.argv) < 2:
        print("Usage: python bfs.py <file.sav>")
        raise SystemExit(1)

    puzzle_data = load_puzzle(sys.argv[1])              # خواندن بازی

    tracemalloc.start()                                 # شروع اندازه‌گیری حافظه
    result = solve(puzzle_data)                         # اجرای الگوریتم با سقف‌های پیش‌فرض
    _current, peak = tracemalloc.get_traced_memory()    # بیشترین حافظه
    tracemalloc.stop()

    lines = _make_report(sys.argv[1], puzzle_data, result, peak)
    for line in lines:
        print(line)
    with open("report_bfs.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    if result["status"] == SOLVED:
        from verify import verify, write_moves_file     # بررسی مستقل با verify.py
        write_moves_file("moves_bfs.txt", result["moves"])
        ok, message = verify(puzzle_data, result["moves"])
        print("داور (verify.py): " + message)
        if not ok:
            raise SystemExit(2)
