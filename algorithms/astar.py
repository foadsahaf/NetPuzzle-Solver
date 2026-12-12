"""
astar.py  -  حل‌کننده‌ی آگاهانه (A*) برای بازی Net

این ماژول فقط به puzzle.py وصل می‌شود (و با verify.py قابل راستی‌آزمایی است).
مثل بقیه‌ی پروژه فقط تابع و ساختار داده‌ی ساده دارد، کلاس ندارد.

استفاده:
    from puzzle import load_puzzle
    import astar

    puzzle = load_puzzle("samples/sample1.sav")
    result = astar.solve(puzzle, 30, 1_000_000)     # قرارداد پروژه: (puzzle, max_seconds, max_nodes)
    print(result["status"], result["moves"])

خروجی همان قالب ثابت puzzle.new_result است:
    {"status", "moves", "time_ms", "expanded", "kept"}
    moves : لیست (r, c, k) -- کاشی (r, c) را k بار ۹۰ درجه ساعتگرد بچرخان (نسبت به جدول اولیه)

------------------------------------------------------------------------
ایده‌ی کلی در چند جمله:
  جستجوی کور روی کل جدول غیرممکن است (برای ۱۱×۱۱ حدود 10^65 حالت). پس به‌جای
  «چیدمان کامل جدول»، برای هر خانه فهرست جهت‌هایی را نگه می‌داریم که هنوز ممکن‌اند
  (به این فهرست «دامنه» می‌گوییم). بعد دو کار را تکرار می‌کنیم:
     ۱) AC-3: جهت‌هایی از دامنه‌ها را که با همسایه‌ها نمی‌خوانند حذف کن
        (بیشتر کار همین‌جا انجام می‌شود و اغلب پازل بدون هیچ حدسی حل می‌شود).
     ۲) اگر هنوز خانه‌ی نامعلومی مانده، یکی را «حدس» بزن (شاخه بزن)؛ A* تصمیم می‌گیرد
        کدام شاخه اول بررسی شود.

تعریف مسئله (برای گزارش):
  حالت       : دامنه‌ی ممکن هر خانه، بعد از AC-3
  حالت اولیه : دامنه‌ی هر خانه = حالت‌های متفاوت کاشی اولیه، سپس AC-3
  اقدام      : خانه‌ای را که کمترین دامنه دارد (MRV) به یکی از مقدارهایش قطعی کن
  نتیجه      : قطعی کردن + AC-3  (اگر دامنه‌ای خالی شد: شاخه بن‌بست است)
  آزمون هدف  : همه‌ی دامنه‌ها یک‌عضوی، و شبکه درخت (بدون حلقه‌ی قطعی / مؤلفه‌ی بسته)
  هزینه      : هر چرخش ۹۰ درجه ساعتگرد = ۱  (یعنی جمع k ها)
               g = هزینه‌ی خانه‌های قطعی‌شده
               h = برای هر خانه‌ی قطعی‌نشده، کمترین هزینه‌ی چرخش در بین مقدارهای باقی‌مانده‌ی دامنه
  چرا h درست است؟
     admissible: هر خانه‌ی قطعی‌نشده حداقل همین‌قدر چرخش لازم دارد، پس h بیشتر از هزینه‌ی واقعی نیست.
     consistent: دامنه‌ها فقط کوچک می‌شوند، پس کمینه‌ها فقط بزرگ‌تر می‌شوند و g همان لحظه به‌اندازه‌ی
                 انتخاب واقعی (>= کمینه) بالا می‌رود. بنابراین h(s) <= cost + h(s').
  توجه: جواب پازل یکتاست، پس هزینه‌ی همه‌ی جواب‌ها برابر است؛ قدرت اصلی از AC-3 و MRV می‌آید.

نکته‌ی صادقانه برای گزارش و ارائه (درباره‌ی نقش هیوریستیک):
  روی بازی‌های آزمایشی، A* با h واقعی و A* با h = 0 تقریباً به یک اندازه گره گسترش می‌دهند
  (هر دو حدود ۴ گره). یعنی سرعت بالای این حل‌کننده بیشتر از «انتشار قیود» (AC-3 + MRV) می‌آید
  تا از خود هیوریستیک. برای نشان دادن این موضوع پارامتر use_heuristic=False گذاشته شده:
  با آن h همیشه صفر است و A* به جستجوی هزینه‌ی یکنواخت تبدیل می‌شود.
  در جدول نتایج هر دو حالت را کنار هم بیاورید.

نکته برای GUI: اگر حالت هدف از is_solved رد شود (باگ)، RuntimeError پرتاب می‌شود.
  فراخوانی solve در GUI را داخل try/except بگذارید.
------------------------------------------------------------------------
"""

import heapq
import sys
import time
from collections import deque

from puzzle import (
    DIRS, R, D,
    SOLVED, NO_SOLUTION, RESOURCE_LIMIT,
    distinct_rotations, board_to_moves, is_solved, new_result,
)

# ----------------------------------------------------------------------
# نمایش «دامنه» با یک عدد (bitmask)
# ----------------------------------------------------------------------
# هر کاشی یک ماسک ۰ تا ۱۵ است. دامنه‌ی یک خانه را با یک عدد ۱۶بیتی نشان می‌دهیم:
#   «بیت شماره‌ی m روشن» یعنی «ماسک m هنوز برای این خانه ممکن است».
# مثال: اگر یک خانه فقط بتواند ماسک 9 (راست+پایین) یا ماسک 3 (راست+بالا) باشد:
#   دامنه = (1 << 9) | (1 << 3) = 512 + 8 = 520
# مزیتش: «دامنه تک‌عضوی است؟» با یک عبارت ساده چک می‌شود:  d & (d - 1) == 0
#
# برای هر بازو (راست، بالا، چپ، پایین) دو مجموعه‌ی آماده می‌سازیم:
#   HAS[bit]  : همه‌ی ماسک‌هایی که آن بازو را «دارند»
#   LACK[bit] : همه‌ی ماسک‌هایی که آن بازو را «ندارند»
# بعداً برای سؤال‌هایی مثل «همسایه می‌تواند بازوی چپ داشته باشد؟» از آن‌ها استفاده می‌کنیم:
#   dom[j] & HAS[L]  != 0   یعنی «بله، هنوز ماسکی با بازوی چپ در دامنه‌ی همسایه هست»
HAS = {}
for _bit, _dr, _dc, _opp in DIRS:
    HAS[_bit] = sum(1 << m for m in range(16) if m & _bit)
LACK = {bit: 0xFFFF & ~HAS[bit] for bit in HAS}


# ----------------------------------------------------------------------
# آماده‌سازی
# ----------------------------------------------------------------------
def build_info(puzzle):
    """
    اطلاعاتی را که در طول جستجو عوض نمی‌شوند فقط یک بار حساب می‌کند.

    چرا شماره‌ی تخت؟ کار با یک عدد i ساده‌تر از جفت (r, c) است:
        i = r * width + c        و برعکس:   r, c = divmod(i, width)

    خروجی (یک دیکشنری):
      start[i]  : ماسک کاشی اولیه‌ی خانه‌ی i
      nbr[i]    : برای هر یک از چهار جهت یک سه‌تایی
                  (بیت جهت، بیت جهت مقابل، شماره‌ی همسایه)
                  اگر آن جهت از جدول بیرون می‌زند شماره‌ی همسایه -1 است.
      cost[i]   : دیکشنری  ماسک -> هزینه (k = کمترین تعداد چرخش ساعتگرد از کاشی اولیه)
      domains   : دامنه‌ی اولیه‌ی هر خانه (فقط چرخش‌های متفاوت همان کاشی)
    """
    width, height = puzzle["width"], puzzle["height"]
    n = width * height
    start = [puzzle["tiles"][i // width][i % width] for i in range(n)]

    nbr, cost, domains = [], [], []
    for i in range(n):
        r, c = divmod(i, width)

        # همسایه‌های خانه‌ی i در چهار جهت
        row = []
        for bit, dr, dc, opposite in DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < height and 0 <= nc < width:
                j = nr * width + nc
            else:
                j = -1          # این جهت به بیرون جدول می‌رود
            row.append((bit, opposite, j))
        nbr.append(row)

        # حالت‌های متفاوت این کاشی: [(k, ماسک), ...]
        # (کاشی خط مستقیم فقط ۲ حالت دارد، پس k=2 و k=3 تکراری‌اند و نمی‌آیند)
        rots = distinct_rotations(start[i])
        cost.append({m: k for k, m in rots})      # هزینه‌ی رسیدن به هر ماسک

        d = 0
        for k, m in rots:
            d |= 1 << m                            # بیت ماسک m را روشن کن
        domains.append(d)

    return {"width": width, "height": height, "n": n, "start": start,
            "nbr": nbr, "cost": cost, "domains": domains}


# ----------------------------------------------------------------------
# AC-3: حذف مقدارهایی که با همسایه‌ها نمی‌خوانند
# ----------------------------------------------------------------------
def refilter(info, dom, i):
    """
    دامنه‌ی خانه‌ی i را دوباره حساب می‌کند: فقط ماسک‌هایی می‌مانند که با «دامنه‌ی همسایه‌ها»
    سازگارند. (خود dom را عوض نمی‌کند؛ دامنه‌ی جدید را برمی‌گرداند.)

    قانون سازگاری برای هر بازو:
      - اگر ماسک ما بازویی به سمت همسایه دارد، همسایه باید «بتواند» بازوی مقابل را داشته باشد.
      - اگر ماسک ما آن بازو را ندارد، همسایه نباید «حتماً» بازوی مقابل را داشته باشد.
      - اگر آن سمت بیرون جدول است، ماسک ما نباید اصلاً آن بازو را داشته باشد.

    مثال: خانه‌ی گوشه‌ی بالا-چپ. بازوی بالا و چپ بیرون جدول‌اند،
    پس فقط ماسک‌های بدون U و L می‌مانند.
    """
    new_d = 0
    for m in range(16):
        if not (dom[i] >> m) & 1:
            continue                                # این ماسک که از قبل در دامنه نبود

        ok = True
        for bit, opposite, j in info["nbr"][i]:
            has = m & bit                           # آیا ماسک m این بازو را دارد؟
            if j < 0:                               # این سمت بیرون جدول است
                if has:
                    ok = False
                    break
                continue
            if has:
                # بازو داریم: همسایه باید هنوز بتواند بازوی مقابل را داشته باشد
                if not dom[j] & HAS[opposite]:
                    ok = False
                    break
            elif not dom[j] & LACK[opposite]:
                # بازو نداریم: ولی همسایه «حتماً» بازوی مقابل دارد (هیچ ماسک بدونش نمانده)
                # یعنی یک سیم از آن طرف می‌آید و ما نمی‌گیریم -> ناسازگار
                ok = False
                break
        if ok:
            new_d |= 1 << m
    return new_d


def propagate(info, dom, cells):
    """
    AC-3: از خانه‌های cells شروع می‌کند و دامنه‌ها را آن‌قدر کوچک می‌کند که دیگر چیزی تغییر نکند.
    dom را «درجا» عوض می‌کند.
    خروجی: True اگر همه‌چیز سالم است، False اگر دامنه‌ای خالی شد (یعنی این شاخه محال است).

    منطق: وقتی دامنه‌ی خانه‌ای کوچک شد، ممکن است همسایه‌هایش دیگر سازگار نباشند؛
    پس همسایه‌ها را هم دوباره بررسی می‌کنیم. این زنجیره ادامه دارد تا آرام بگیرد.
    """
    queue = deque(cells)       # صف خانه‌هایی که باید دوباره بررسی شوند
    inq = set(cells)           # برای اینکه یک خانه را دو بار پشت سر هم در صف نگذاریم
    while queue:
        i = queue.popleft()
        inq.discard(i)

        new_d = refilter(info, dom, i)
        if new_d == 0:
            return False                  # هیچ حالتی نمانده -> بن‌بست
        if new_d != dom[i]:               # دامنه کوچک شد
            dom[i] = new_d
            for bit, opposite, j in info["nbr"][i]:   # همسایه‌ها را دوباره چک کن
                if j >= 0 and j not in inq:
                    queue.append(j)
                    inq.add(j)
    return True


# ----------------------------------------------------------------------
# هرس سراسری: حلقه‌ی قطعی یا مؤلفه‌ی بسته
# ----------------------------------------------------------------------
def is_dead(info, dom):
    """
    AC-3 فقط قیدهای «دو خانه‌ی کنار هم» را می‌بیند. ولی «بدون حلقه» و «یک تکه بودن» شرط کل
    شبکه است و AC-3 آن را نمی‌بیند. این تابع آن دو را روی یال‌های «قطعی» چک می‌کند.

    یال قطعی: یالی که در همه‌ی حالت‌های باقی‌مانده‌ی دامنه وجود دارد (حتماً هست).
    یال نامعلوم: یالی که هنوز ممکن است باشد یا نباشد.

    دو حالتی که یعنی «این شاخه هرگز جواب نمی‌دهد» (True برمی‌گرداند):
      ۱) حلقه: یک یال قطعی دو خانه‌ای را وصل کند که از قبل به هم وصل بودند.
      ۲) مؤلفه‌ی بسته: یک تکه از شبکه هیچ یال نامعلومی ندارد (دیگر رشد نمی‌کند)
         ولی کل جدول را نمی‌پوشاند -> هرگز به بقیه وصل نمی‌شود.
    برای پیدا کردن «به هم وصل بودن» از Union-Find استفاده می‌کنیم.
    """
    n = info["n"]
    parent = list(range(n))   # Union-Find: هر خانه اول مؤلفه‌ی خودش است
    size = [1] * n            # اندازه‌ی هر مؤلفه
    unknown = [0] * n         # برای هر خانه: تعداد یال‌های نامعلوم کنارش

    def find(a):
        """ریشه‌ی مؤلفه‌ی a را پیدا می‌کند (با کوتاه‌کردن مسیر برای سرعت)."""
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in range(n):
        for bit, opposite, j in info["nbr"][i]:
            # هر یال را فقط یک بار می‌بینیم: از سمت «راست» و «پایین» هر خانه
            if bit not in (R, D) or j < 0:
                continue
            if dom[i] & LACK[bit] == 0:
                # هیچ ماسکی بدون این بازو نمانده -> این یال قطعی است
                a, b = find(i), find(j)
                if a == b:
                    return True               # حلقه!
                parent[a] = b                 # دو مؤلفه را یکی کن
                size[b] += size[a]
            elif dom[i] & HAS[bit]:
                # هم ماسک با بازو داریم هم بدون بازو -> یال نامعلوم است
                unknown[i] += 1
                unknown[j] += 1

    # برای هر مؤلفه: مجموع یال‌های نامعلومش
    unknown_sum = {}
    for i in range(n):
        root = find(i)
        unknown_sum[root] = unknown_sum.get(root, 0) + unknown[i]
    for i in range(n):
        if find(i) == i and unknown_sum[i] == 0 and size[i] < n:
            return True                       # مؤلفه‌ی بسته‌ی کوچک
    return False


# ----------------------------------------------------------------------
# هزینه و هیوریستیک
# ----------------------------------------------------------------------
def g_and_h(info, dom, use_heuristic=True):
    """
    g : هزینه‌ای که تا الان «قطعی» شده: مجموع k خانه‌هایی که دامنه‌شان تک‌عضوی است.
    h : تخمین هزینه‌ی باقی‌مانده: برای هر خانه‌ی قطعی‌نشده، «کمترین k» در بین
        مقدارهای باقی‌مانده‌ی دامنه‌اش.

    چرا h هیچ‌وقت بیشتر از هزینه‌ی واقعی نیست؟ هر خانه‌ی قطعی‌نشده بالاخره یکی از
    مقدارهای دامنه‌اش را می‌گیرد و هزینه‌اش حداقل همان کمینه است (A* درست و بهینه می‌ماند).

    مثال: دامنه‌ی یک خانه {k=0 , k=2} -> سهمش در h برابر 0 است.
          اگر AC-3 مقدار k=0 را حذف کند، دامنه {k=2} می‌شود و سهمش 2 می‌شود (g).
    """
    g = 0
    h = 0
    for i, d in enumerate(dom):
        if d & (d - 1) == 0:
            # تک‌عضوی: bit_length()-1 یعنی شماره‌ی تنها بیت روشن (همان ماسک)
            g += info["cost"][i][d.bit_length() - 1]
        elif use_heuristic:
            # اگر use_heuristic=False باشد h همیشه صفر می‌ماند (برای مقایسه در گزارش)
            h += min(info["cost"][i][m] for m in range(16) if (d >> m) & 1)
    return g, h


def choose_cell(info, dom):
    """
    MRV (Minimum Remaining Values): خانه‌ای را برای شاخه‌زدن انتخاب کن که کمترین گزینه را دارد.
    دلیل: خانه‌ی کم‌گزینه اگر اشتباه انتخاب شود زود معلوم می‌شود، پس شاخه‌های بد زود قطع می‌شوند.
    تساوی: خانه‌ای که همسایه‌ی قطعی‌شده‌ی بیشتری دارد (چون محدودتر است).
    خروجی: شماره‌ی خانه، یا -1 اگر همه‌ی دامنه‌ها تک‌عضوی‌اند (یعنی چیزی برای حدس زدن نمانده).
    """
    best = -1
    best_score = 10 ** 9
    for i, d in enumerate(dom):
        count = bin(d).count("1")               # اندازه‌ی دامنه
        if count <= 1:
            continue                            # قبلاً قطعی شده
        decided = 0
        for bit, opposite, j in info["nbr"][i]:
            if j >= 0 and dom[j] & (dom[j] - 1) == 0:
                decided += 1
        score = count * 10 - decided            # امتیاز کمتر = بهتر
        if score < best_score:
            best, best_score = i, score
    return best


def state_to_board(info, dom):
    """
    حالت (دامنه‌ها) را به یک جدول معمولی تبدیل می‌کند (برای is_solved و برای نمایش در GUI).
    خانه‌ی قطعی ماسک خودش را دارد؛ خانه‌ی قطعی‌نشده همان کاشی اولیه‌اش را نشان می‌دهد.
    """
    width = info["width"]
    flat = [d.bit_length() - 1 if d & (d - 1) == 0 else info["start"][i]
            for i, d in enumerate(dom)]
    return [flat[r * width:(r + 1) * width] for r in range(info["height"])]


# ----------------------------------------------------------------------
# A*
# ----------------------------------------------------------------------
def solve_astar(puzzle, max_nodes=None, max_seconds=None, on_expand=None, use_heuristic=True):
    """
    ورودی:
      puzzle      : دیکشنری puzzle.load_puzzle
      max_nodes   : سقف گره‌های گسترش‌یافته (None = بی‌نهایت)
      max_seconds : سقف زمان به ثانیه (None = بی‌نهایت)
      on_expand   : (اختیاری) تابعی که با هر گسترش صدا زده می‌شود: on_expand(board, expanded)
                    برای نمایش مرحله‌به‌مرحله در GUI
      use_heuristic : False یعنی h = 0 (برای مقایسه‌ی تأثیر هیوریستیک در گزارش)
    توجه: ترتیب پارامترهای این تابع max_nodes سپس max_seconds است. برای فراخوانی طبق
          قرارداد پروژه از solve(puzzle, max_seconds, max_nodes) پایین همین فایل استفاده کنید.
    خروجی: puzzle.new_result(status, moves, time_ms, expanded, kept)
        status   : SOLVED / NO_SOLUTION / RESOURCE_LIMIT
        expanded : چند گره گسترش دادیم
        kept     : بیشترین اندازه‌ی frontier (صف اولویت) -> مصرف حافظه
    """
    t0 = time.perf_counter()

    def elapsed_ms():
        return (time.perf_counter() - t0) * 1000.0

    # --- مرحله ۱: آماده‌سازی و AC-3 اولیه ---
    info = build_info(puzzle)
    root = list(info["domains"])
    if not propagate(info, root, list(range(info["n"]))):
        # حتی بدون هیچ حدسی دامنه‌ای خالی شد -> پازل اصلاً جواب ندارد
        return new_result(NO_SOLUTION, [], elapsed_ms(), 0, 0)

    # --- مرحله ۲: ساختن صف اولویت ---
    # هر عضو صف یک چهارتایی است:
    #   (f ، ابهام ، شمارنده ، حالت)
    # heapq همیشه «کوچک‌ترین» چهارتایی را اول بیرون می‌دهد، یعنی:
    #   ۱) کمترین f = g + h  (هدف A*)
    #   ۲) اگر f مساوی بود: کمترین «ابهام» (مجموع اندازه‌ی دامنه‌ها)، یعنی حالتی که بیشتر قطعی شده
    #   ۳) شمارنده فقط برای این است که اگر دو مورد کاملاً مساوی بودند، heapq سراغ مقایسه‌ی
    #      خود حالت‌ها (که معنایی ندارد) نرود. ضمناً ترتیب ورود را حفظ می‌کند.
    # حالت را به‌صورت tuple نگه می‌داریم تا تغییرناپذیر باشد و بشود در صف گذاشت.
    counter = 0
    g, h = g_and_h(info, root, use_heuristic)
    frontier = [(g + h, sum(bin(d).count("1") for d in root), counter, tuple(root))]
    expanded = 0     # تعداد گره‌های گسترش‌یافته
    kept = 1         # بیشترین اندازه‌ی صف (حافظه)

    # --- مرحله ۳: حلقه‌ی اصلی A* ---
    while frontier:
        f, ambiguity, _, state = heapq.heappop(frontier)   # بهترین گره‌ی فعلی
        dom = list(state)

        # حلقه‌ی قطعی یا مؤلفه‌ی بسته؟ این گره را دور بینداز
        if is_dead(info, dom):
            continue

        cell = choose_cell(info, dom)

        # --- آزمون هدف: همه‌ی دامنه‌ها تک‌عضوی‌اند ---
        if cell < 0:
            board = state_to_board(info, dom)
            if not is_solved(board):
                # نباید پیش بیاید. اگر آمد یعنی باگ در همین فایل است؛ بلند خطا می‌دهیم
                # تا یک جواب غلط بی‌صدا به GUI یا گزارش نرسد.
                raise RuntimeError("A*: حالت هدف از آزمون is_solved رد شد (باگ).")
            moves = board_to_moves(puzzle, board)          # ماسک‌ها -> لیست (r, c, k)
            return new_result(SOLVED, moves, elapsed_ms(), expanded, kept)

        # --- سقف‌های منابع (قبل از گسترش دادن) ---
        if max_nodes is not None and expanded >= max_nodes:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms(), expanded, kept)
        if max_seconds is not None and elapsed_ms() >= max_seconds * 1000.0:
            return new_result(RESOURCE_LIMIT, [], elapsed_ms(), expanded, kept)

        # --- گسترش دادن: خانه‌ی cell را به هر مقدار ممکنش قطعی کن ---
        expanded += 1
        if on_expand is not None:
            on_expand(state_to_board(info, dom), expanded)

        for m in range(16):
            if not (dom[cell] >> m) & 1:
                continue                                   # این ماسک در دامنه نیست
            child = dom[:]                                 # کپی (حالت پدر دست نخورد)
            child[cell] = 1 << m                           # قطعی کردن: دامنه فقط {m}

            # AC-3 را فقط از همسایه‌های خانه‌ی تغییرکرده شروع کن (بقیه تغییری ندیده‌اند)
            neighbours = [j for bit, opposite, j in info["nbr"][cell] if j >= 0]
            if not propagate(info, child, neighbours):
                continue                                   # دامنه‌ای خالی شد -> فرزند محال است

            g2, h2 = g_and_h(info, child, use_heuristic)
            counter += 1
            ambiguity2 = sum(bin(d).count("1") for d in child)
            heapq.heappush(frontier, (g2 + h2, ambiguity2, counter, tuple(child)))

        kept = max(kept, len(frontier))

    # صف خالی شد و به هدف نرسیدیم: کل فضای جستجو بررسی شد و جوابی نبود
    return new_result(NO_SOLUTION, [], elapsed_ms(), expanded, kept)


# ----------------------------------------------------------------------
# تابع استاندارد پروژه (همان قرارداد bfs.py و dfs.py)
# ----------------------------------------------------------------------
DEFAULT_MAX_SECONDS = 30            # حداکثر ۳۰ ثانیه
DEFAULT_MAX_NODES = 1_000_000       # حداکثر یک میلیون گره گسترش‌یافته


def solve(puzzle, max_seconds=DEFAULT_MAX_SECONDS, max_nodes=DEFAULT_MAX_NODES,
          use_heuristic=True):
    """
    همین تابع را GUI و runner صدا می‌زنند:  solve(puzzle, max_seconds, max_nodes)
    ترتیب پارامترها دقیقا مثل قرارداد پروژه است (اول ثانیه، بعد تعداد گره).
    فقط solve_astar را با ترتیب درست پارامترها صدا می‌زند.
    """
    return solve_astar(puzzle, max_nodes=max_nodes, max_seconds=max_seconds,
                       use_heuristic=use_heuristic)


# ----------------------------------------------------------------------
# اجرای مستقیم:   python astar.py samples/sample1.sav [moves.txt] [--no-h]
#   --no-h : بدون هیوریستیک (h = 0)
# ----------------------------------------------------------------------
if __name__ == "__main__":
    # برای اینکه حروف فارسی در ترمینال ویندوز درست چاپ شوند
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) < 2:
        print("استفاده:  python astar.py <فایل .sav> [فایل خروجی حرکات] [--no-h]")
        sys.exit(1)

    from puzzle import load_puzzle
    from verify import verify, write_moves_file

    use_h = "--no-h" not in sys.argv
    args = [a for a in sys.argv[1:] if a != "--no-h"]
    puzzle = load_puzzle(args[0])
    result = solve(puzzle, use_heuristic=use_h)
    print("هیوریستیک:", "فعال" if use_h else "خاموش (h = 0)")
    print("وضعیت:", result["status"])
    print("زمان: %.2f ms | گسترش: %d | بیشترین frontier: %d"
          % (result["time_ms"], result["expanded"], result["kept"]))
    if result["status"] == SOLVED:
        turns = sum(k for r, c, k in result["moves"])
        print("تعداد کاشی‌هایی که باید بچرخند: %d | مجموع چرخش‌ها (هزینه): %d"
              % (len(result["moves"]), turns))
        # داور مستقل (verify.py) جواب را از جدول اولیه دوباره اجرا و چک می‌کند
        ok, message = verify(puzzle, result["moves"])
        print("داور مستقل:", message)
        if len(args) > 1:
            write_moves_file(args[1], result["moves"])
            print("حرکات در", args[1], "ذخیره شد.")
        sys.exit(0 if ok else 2)
    sys.exit(1)
