#!/usr/bin/env python3
# bilingual-mirror-v10
"""公式精灵 FormulaBot — 完整内容站（视觉版）
纯 Python 标准库。数据：catalog / functions / blog / guides / stories / errors。
"""
import json, re, os, time, zlib, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote

PORT = int(os.environ.get("PORT", "8020"))
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
TPL = os.path.join(ROOT, "templates")
STATIC = os.path.join(ROOT, "static")
import gzip as _gzip
import io as _io


def gzip_bytes(data):
    buf = _io.BytesIO()
    with _gzip.GzipFile(fileobj=buf, mode="w", compresslevel=6, mtime=0) as f:
        f.write(data)
    return buf.getvalue()

BASE = os.environ.get("SITE_BASE", "https://longone.long-one.run")
INDEXNOW_KEY = os.environ.get("INDEXNOW_KEY", "").strip()
GOOGLE_VERIFY = os.environ.get("GOOGLE_VERIFY", "").strip()
VERIFY_RE = re.compile(r"^/(?:google|bing|yandex|naver)[-_]?[0-9a-f]{6,48}\.html$")

START_TS = time.time()
_LOCK = threading.Lock()
_CACHE = {}
_RATE = {}
_REQ = [0]

def load(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    with open(p, "r", encoding="utf-8-sig") as f:
        try:
            return json.load(f)
        except Exception:
            return []

CATALOG = load("catalog.json") + load("catalog_extra.json")
_en = load("catalog_en.json")
EN_MAP = {e["id"]: e.get("keywords", []) for e in _en if isinstance(e, dict) and e.get("id")}
for _it in CATALOG:
    _kws = list(_it.get("keywords", []))
    for _k in EN_MAP.get(_it["id"], []):
        if _k not in _kws:
            _kws.append(_k)
    _it["keywords"] = _kws
FUNCTIONS = load("functions.json")
BLOG = load("blog.json") + load("blog_extra.json") + load("blog_extra2.json") + load("blog_extra3.json") + load("blog_extra4.json")
GUIDES = load("guides.json") + load("guides_extra.json")
STORIES = load("stories.json")
ERRORS = load("errors.json")
BLOG.sort(key=lambda b: b.get("date", ""), reverse=True)

# —— 英文镜像数据：data_en/ 下按主键覆盖到同一个对象上，页面按 lang 取值 ——
EN_DIR = os.path.join(ROOT, "data_en")


def load_en(name):
    p = os.path.join(EN_DIR, name)
    if not os.path.exists(p):
        return []
    with open(p, "r", encoding="utf-8-sig") as f:
        try:
            return json.load(f)
        except Exception:
            return []


def merge_en(items, en_items, key):
    idx = {e[key]: e for e in en_items if isinstance(e, dict) and e.get(key)}
    for it in items:
        e = idx.get(it.get(key))
        if not e:
            continue
        for k, v in e.items():
            if k == key or not v:
                continue
            it[k if k.endswith("_en") else k + "_en"] = v
    return len(idx)


EN_COVERAGE = {
    "formulas": merge_en(CATALOG, load_en("formulas.json"), "id"),
    "functions": merge_en(FUNCTIONS, load_en("functions.json"), "name"),
    "errors": merge_en(ERRORS, load_en("errors.json"), "code"),
    "stories": merge_en(STORIES, load_en("stories.json"), "name"),
    "posts": merge_en(BLOG, load_en("posts.json"), "slug"),
    "tutorials": merge_en(GUIDES, load_en("tutorials.json"), "slug"),
}
LEVEL_EN = {"入门": "Beginner", "实战": "Practical", "进阶": "Advanced"}
for _g in GUIDES:
    _g.setdefault("level_en", LEVEL_EN.get(_g.get("level", ""), _g.get("level", "")))

CAT_ORDER = ["查找引用", "求和统计", "文本处理", "日期时间", "逻辑判断", "数学计算", "数组动态", "财务"]
CAT_ICON = {"查找引用": "🔎", "求和统计": "Σ", "文本处理": "✂", "日期时间": "📅",
            "逻辑判断": "⇄", "数学计算": "％", "数组动态": "▦", "财务": "💱"}
CAT_DESC = {"查找引用": "VLOOKUP / XLOOKUP / INDEX+MATCH / 模糊匹配 / 按表头取列",
            "求和统计": "SUMIF / SUMIFS / COUNTIF / 累计 / 占比 / 加权平均",
            "文本处理": "截取 / 替换 / 清洗 / 拆分 / 去重标记 / 字数统计",
            "日期时间": "天数 / 年龄 / 星期 / 到期提醒 / 月初月末 / 工时",
            "逻辑判断": "IF / IFS / IFERROR / 分档 / 条件格式 / 下拉验证",
            "数学计算": "四舍五入 / 百分比 / 随机数 / 百分位 / 移动平均",
            "数组动态": "FILTER / SORT / UNIQUE / SEQUENCE / 溢出与 #SPILL!",
            "财务": "月供 PMT / 利息拆分 / NPV / IRR / 折旧"}
CAT_DESC_EN = {"查找引用": "VLOOKUP / XLOOKUP / INDEX+MATCH / substring match / lookup by header",
               "求和统计": "SUMIF / SUMIFS / COUNTIF / running totals / shares / weighted average",
               "文本处理": "slice / replace / clean / split / duplicate flags / character counts",
               "日期时间": "day counts / age / weekdays / due alerts / month bounds / work hours",
               "逻辑判断": "IF / IFS / IFERROR / banding / conditional formatting / dropdowns",
               "数学计算": "rounding / percentages / random numbers / percentiles / moving averages",
               "数组动态": "FILTER / SORT / UNIQUE / SEQUENCE / spill and #SPILL!",
               "财务": "monthly payment PMT / interest split / NPV / IRR / depreciation"}

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def en_words(ws):
    """英文页关键词：词表替换后去掉残留汉字。"""
    return list(dict.fromkeys(t for t in (_strip_cjk(en_value(w)) for w in ws) if t))

# —— 数据库与代码板块（商用扩展）——
SQL = load("sql_catalog.json")
SQL_ERR = load("sql_errors.json")
SQL_REF = load("sql_ref.json")
ALGO = load("algorithms.json") + load("algorithms_extra.json")
PUZZLES = load("algo_puzzles.json")

SQL_CATS = ["取数筛选", "聚合统计", "多表关联", "窗口函数", "日期时间", "字符串与类型",
            "改数写入", "建表与结构", "性能与索引", "事务与安全"]
SQL_ICON = {"取数筛选": "⬡", "聚合统计": "Σ", "多表关联": "⋈", "窗口函数": "▤", "日期时间": "📅",
            "字符串与类型": "✂", "改数写入": "✎", "建表与结构": "▦", "性能与索引": "⚡", "事务与安全": "🔒"}
SQL_CAT_EN = {"取数筛选": "Select & filter", "聚合统计": "Aggregates", "多表关联": "Joins",
              "窗口函数": "Window functions", "日期时间": "Dates & times", "字符串与类型": "Strings & types",
              "改数写入": "Updates & deletes", "建表与结构": "Schema", "性能与索引": "Performance",
              "事务与安全": "Transactions & access"}
DIALECTS = ["mysql", "postgres", "sqlite", "mssql"]
DIALECT_NAME = {"mysql": "MySQL", "postgres": "PostgreSQL", "sqlite": "SQLite", "mssql": "SQL Server"}
SQLREF_CAT_EN = {"窗口": "Window functions", "关联": "Joins", "过滤": "Filters", "函数": "Functions",
                 "结构": "Structure", "聚合": "Aggregates", "写入": "Writes"}

ALGO_CATS = ["排序", "搜索", "查找", "哈希与频率", "栈与队列", "缓存与堆", "并查集", "链表",
             "字符串", "位运算", "动态规划", "图与树", "数据结构", "并发与限流", "数据处理"]
ALGO_CAT_EN = {"排序": "Sorting", "搜索": "Searching", "查找": "Searching & lookup", "哈希与频率": "Hashing & frequency",
               "栈与队列": "Stacks & queues", "缓存与堆": "Cache & heaps", "并查集": "Union-find",
               "链表": "Linked lists", "字符串": "Strings", "位运算": "Bit ops",
               "动态规划": "Dynamic programming", "图与树": "Graphs & trees",
               "数据结构": "Data structures", "并发与限流": "Concurrency & rate limiting",
               "数据处理": "Data processing", "面试实战": "Interview practice"}
ALGO_ICON = {"排序": "↕", "搜索": "🔎", "哈希与频率": "▦", "栈与队列": "▥", "缓存与堆": "▲",
             "并查集": "⛓", "链表": "→", "字符串": "✂", "位运算": "⊕", "动态规划": "◧",
             "图与树": "⚟", "数据结构": "▤", "并发与限流": "⚡", "数据处理": "≋"}
LANGS = ["python", "javascript", "go"]
LANG_NAME = {"python": "Python", "javascript": "JavaScript", "go": "Go"}

STRIPE_LINK = os.environ.get("STRIPE_PAYMENT_LINK", "").strip()
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "").strip()
PRICE_TABLE = {"pro": 9, "team": 39, "year": 79}
FREE_QUOTA = int(os.environ.get("FREE_QUOTA", "12"))

TABLE_ZH = {"订单": "orders", "用户": "users", "客户": "customers", "员工": "employees",
            "商品": "products", "日志": "logs", "访问": "visits", "交易": "transactions",
            "成绩": "scores", "发票": "invoices", "库存": "stock", "评论": "comments"}
COL_ZH = {"金额": "amount", "数量": "qty", "价格": "price", "姓名": "name", "名称": "name",
          "部门": "dept", "状态": "status", "邮箱": "email", "日期": "created_at", "时间": "created_at",
          "城市": "city", "类别": "category", "编号": "id", "标题": "title", "总分": "score"}


COL_EN = {"email": "email", "emails": "email", "customer": "customer_id", "customers": "customer_id",
          "user": "user_id", "users": "user_id", "product": "product_id", "products": "product_id",
          "sale": "amount", "sales": "amount", "revenue": "amount", "amount": "amount", "price": "price",
          "score": "score", "student": "student_id", "students": "student_id",
          "dept": "dept", "department": "dept", "departments": "dept",
          "region": "region", "regions": "region", "status": "status", "city": "city", "cities": "city",
          "name": "name", "category": "category", "channel": "channel", "brand": "brand",
          "date": "created_at", "dates": "created_at", "month": "created_at", "months": "created_at",
          "week": "created_at", "weeks": "created_at", "day": "created_at", "days": "created_at",
          "ip": "ip", "path": "path", "url": "path", "id": "id", "ids": "id"}
SQL_STOP_EN = {"find", "select", "show", "list", "get", "count", "total", "sum", "average", "avg",
               "delete", "update", "set", "remove", "drop", "duplicate", "duplicates", "dup",
               "rows", "row", "table", "tables", "column", "columns", "top", "highest", "largest",
               "most", "least", "bottom", "first", "last", "where", "which", "whose", "how", "many",
               "much", "each", "every", "all", "the", "an", "of", "in", "from", "to", "and", "or",
               "with", "for", "that", "this", "order", "sort", "ascending", "descending", "limit",
               "page", "within", "past", "next", "over", "under", "greater", "less", "than",
               "equal", "equals", "is", "are", "not", "no", "yes", "per", "by", "a", "it", "they",
               "into", "insert", "values", "near", "recent", "between", "days", "weeks", "months"}


def sql_slots(text):
    """从自然语言里填 SQL 槽位：表名、列名、数值、天数。"""
    low = text.lower()
    table = None
    m = re.search(r"([a-z][a-z0-9_]{1,24})\s*(?:表|table)", text, re.I)
    if m:
        table = m.group(1)
    if not table:
        for w in TABLE_ZH:
            if w in text:
                table = TABLE_ZH[w]
                break
    if not table:
        for w in ("orders", "users", "customers", "employees", "products", "logs", "visits",
                  "reviews", "payments", "invoices", "sessions", "accounts", "tickets", "transactions"):
            if re.search(r"\b%s\b" % w, low):
                table = w
                break
    if not table:
        table = "orders"
    date_hit = re.search(r"月份|按月|按周|按天|日期|时间|近\s*\d+\s*天|days|week|month|monthly|weekly|daily|date|last\s*\d+\s*days|past\s*\d+\s*days", text, re.I)
    col = None
    for w in COL_ZH:
        if w in text:
            col = COL_ZH[w]
            break
    if date_hit and col in (None, "qty", "amount", "id"):
        col = "created_at"
    if col is None:
        for w, c in COL_EN.items():
            if re.search(r"\b%s\b" % w, low):
                col = c
                break
    if col is None:
        if re.search(r"月份|按月|按周|按天|日期|时间|近\s*\d+\s*天|days|week|month|monthly|weekly|daily|date", text, re.I):
            col = "created_at"
        elif re.search(r"次数|条数|行数|人数|访问量", text):
            col = "id"
    if col is None:
        for w in re.findall(r"\b([a-z][a-z0-9_]{1,24})\b", low):
            if w not in SQL_STOP_EN:
                col = w
                break
    if col is None:
        col = "amount"
    raw = extract_nums(re.sub(r"\d{1,4}\s*(?:天|days|日)", " ", text))
    nums = [v for v, _ in raw]

    def _num(v):
        return int(v) if float(v).is_integer() else v

    amount = _num(nums[0]) if nums else 100
    nm = re.search(r"(?:前|取前|top|最高的|最大的|第)\s*(\d{1,4})", text, re.I)
    n = int(nm.group(1)) if nm else (_num(nums[-1]) if nums else 10)
    days = None
    dm = re.search(r"(\d{1,4})\s*(?:天|days|日)", text, re.I)
    if dm:
        days = int(dm.group(1))
    if days is None:
        days = 30
    vm = re.search(r"(?:改成|设为|设置为|改为)\s*([0-9]+(?:\.[0-9]+)?)", text)
    if vm:
        value = _num(float(vm.group(1)))
    else:
        vs = re.search(r"(?:改成|设为|设置为|改为)\s*[「\"']?([\u4e00-\u9fa5A-Za-z]{1,12})", text)
        if not vs:
            vs = re.search(r"(?:set\s+[A-Za-z_]{1,16}\s+to|mark\s+(?:the\s+)?[A-Za-z_]{1,16}\s+as|change\s+(?:the\s+)?[A-Za-z_]{1,16}\s+to|set to|mark as|change to)\s*[\"']?([A-Za-z]{1,12})", text, re.I)
        value = "'%s'" % vs.group(1) if vs else amount
    pg = re.search(r"第\s*(\d{1,3})\s*页", text)
    size = 20
    tables = []
    for w in TABLE_ZH:
        if w in text and TABLE_ZH[w] not in tables:
            tables.append(TABLE_ZH[w])
    for w in ("orders", "users", "customers", "employees", "products", "logs", "visits"):
        if re.search(r"\b%s\b" % low, low) or w in low:
            if w not in tables:
                tables.append(w)
    table2 = tables[1] if len(tables) > 1 else "users"
    return {"table": table, "col": col, "col1": col, "c": col, "col2": "dept",
           "table2": table2,
           "cols": "id, %s, created_at" % col, "vals": "1, %s, 'x'" % amount,
           "values": "%s, 'x'" % amount, "val": "x", "val2": "paid", "value": value, "cond": "%s > %s" % (col, amount),
           "key": "id", "parent_key": "parent_id", "row_col": "row_no", "sort": col,
           "name": "idx_%s_%s" % (table, col), "pattern": "%", "replacement": "",
           "role": "reader", "word": "keyword", "file": "data.csv", "source": table,
           "from": time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400)), "to": time.strftime("%Y-%m-%d", time.localtime(time.time() + 86400)), "start": "created_at", "end": "created_at",
           "a": "created_at", "b": "created_at", "delta": 1, "divisor": 100,
           "fail": "0", "fallback": "0", "keep": 3, "len": 12, "size": size,
           "batch": 1000, "threshold": amount, "offset": (int(pg.group(1)) - 1) * size if pg else size,
           "n_minus_1": max(n - 1, 1), "ok": "TRUE",
           "amount": amount, "n": n, "days": days}


def sql_adapt(sql, dialect, lang="zh"):
    """按目标方言改写，并返回需要注意的差异说明。"""
    en = lang == "en"
    notes = []
    s = sql
    if dialect == "mysql":
        s = re.sub(r"::(\w+)", ("-- use CAST(x AS UNSIGNED)" if en else "-- 需改为 CAST(x AS UNSIGNED)") + "\n\\1", s)
        s = s.replace("ILIKE", "LIKE")
        s = re.sub(r"DATE_TRUNC\('month',\s*([^)]+)\)", r"DATE_FORMAT(\1, '%Y-%m-01')", s)
        s = re.sub(r"DATE_TRUNC\('day',\s*([^)]+)\)", r"DATE(\1)", s)
        s = re.sub(r"\bSERIAL\b", "INT UNSIGNED AUTO_INCREMENT", s)
        s = re.sub(r"\bTEXT\b", "VARCHAR(255)", s)
        s = re.sub(r"\bTRUE\b", "1", s)
        s = re.sub(r"\bFALSE\b", "0", s)
        s = re.sub(r"ON CONFLICT\s*\(([^)]*)\)\s*DO UPDATE\s+SET\s+([^;]+)", r"ON DUPLICATE KEY UPDATE \2", s)
        s = re.sub(r"ON CONFLICT\s*\(([^)]*)\)\s*DO NOTHING", "INSERT IGNORE", s)
        s = re.sub(r"\bRETURNING\s+\*?", ("-- RETURNING is unsupported in MySQL; SELECT afterwards" if en
                                          else "-- RETURNING 不被 MySQL 支持，改用 SELECT 取回") + "\nRETURNING ", s)
        notes.append("MySQL: `ON CONFLICT` became `ON DUPLICATE KEY UPDATE`; `RETURNING` needs a follow-up SELECT."
                     if en else "MySQL：`ON CONFLICT` 已改成 `ON DUPLICATE KEY UPDATE`；`RETURNING` 需换成事后 SELECT。")
    elif dialect == "mssql":
        s = re.sub(r"::(\w+)", ("-- use CAST(x AS the target type)" if en else "-- 需改为 CAST(x AS \\1)") + "\n\\1", s)
        s = s.replace("ILIKE", "LIKE")
        s = re.sub(r"DATE_TRUNC\('month',\s*([^)]+)\)", r"CONVERT(date, FORMAT(\1, 'yyyy-MM-01'))", s)
        s = re.sub(r"DATE_TRUNC\('day',\s*([^)]+)\)", r"CAST(\1 AS date)", s)
        s = re.sub(r"TIMESTAMPDIFF\((\w+),\s*([^,]+),\s*([^)]+)\)", r"DATEDIFF(\1, \2, \3)", s)
        s = re.sub(r"\bSERIAL\b", "INT IDENTITY(1,1)", s)
        s = re.sub(r"\bTEXT\b", "NVARCHAR(MAX)", s)
        s = re.sub(r"\bLIMIT\s+(\d+)\s+OFFSET\s+(\d+)", r"OFFSET \2 ROWS FETCH NEXT \1 ROWS ONLY", s)
        s = re.sub(r"\bLIMIT\s+(\d+)", lambda mm: "OFFSET 0 ROWS FETCH NEXT %s ROWS ONLY" % mm.group(1), s)
        s = re.sub(r"ON CONFLICT\s*\([^)]*\)\s*DO UPDATE\s+SET\s+([^;]+)",
                   ("-- SQL Server implements upsert with MERGE" if en else "-- SQL Server 用 MERGE 实现 upsert") + "\n\\1", s)
        s = re.sub(r"\bRETURNING\s+\*?", ("-- RETURNING is unsupported in SQL Server; use SELECT or OUTPUT" if en
                                          else "-- RETURNING 不被 SQL Server 支持，改用 SELECT 或 OUTPUT") + "\nRETURNING ", s)
        notes.append("SQL Server: `LIMIT/OFFSET` became `OFFSET … FETCH NEXT`; `NOW()` became `GETDATE()`; recursive CTEs need `OPTION (MAXRECURSION 100)`."
                     if en else "SQL Server：`LIMIT/OFFSET` 已改成 `OFFSET … FETCH NEXT`；`NOW()` 改 `GETDATE()`；递归 CTE 需 `OPTION (MAXRECURSION 100)`。")
    elif dialect == "sqlite":
        s = re.sub(r"\bSERIAL\b", "INTEGER PRIMARY KEY AUTOINCREMENT", s)
        s = re.sub(r"\bTEXT\b", "TEXT", s)
        s = re.sub(r"TIMESTAMPDIFF\([^,]+,\s*([^,]+),\s*([^)]+)\)", r"CAST(julianday(\2) - julianday(\1) AS INTEGER)", s)
        s = re.sub(r"DATE_TRUNC\('month',\s*([^)]+)\)", r"strftime('%Y-%m-01', \1)", s)
        s = re.sub(r"DATE_TRUNC\('day',\s*([^)]+)\)", r"date(\1)", s)
        s = s.replace("ILIKE", "LIKE")
        s = re.sub(r"\bEXPLAIN\s+ANALYZE\b", "EXPLAIN QUERY PLAN", s)
        s = re.sub(r"ON CONFLICT\s*\(([^)]*)\)\s*DO UPDATE\s+SET\s+([^;]+)", r"ON CONFLICT(\1) DO UPDATE SET \2", s)
        notes.append("SQLite: no real row-level locks or grants; dates use `strftime/date`, plans use `EXPLAIN QUERY PLAN`."
                     if en else "SQLite：没有真正的行级锁与权限；日期函数用 `strftime/date`，执行计划用 `EXPLAIN QUERY PLAN`。")
    else:
        s = re.sub(r"TIMESTAMPDIFF\((\w+),\s*([^,]+),\s*([^)]+)\)", lambda mm: "DATE_PART('%s', %s::timestamp - %s::timestamp)" % (mm.group(1).lower(), mm.group(2), mm.group(3)), s)
        notes.append("PostgreSQL: keeps `DATE_TRUNC / ILIKE / ON CONFLICT / RETURNING`; `TIMESTAMPDIFF` became `DATE_PART`."
                     if en else "PostgreSQL：保留 `DATE_TRUNC / ILIKE / ON CONFLICT / RETURNING`，`TIMESTAMPDIFF` 已改成 `DATE_PART`。")
    if dialect == "mysql" and re.search(r"\bOFFSET\s+\d+\s+ROWS\b", s):
        s = re.sub(r"OFFSET\s+(\d+)\s+ROWS\s+FETCH\s+NEXT\s+(\d+)\s+ROWS\s+ONLY", r"LIMIT \2 OFFSET \1", s)
    return s.strip(), notes


SQL_INTENT = [
    (("冲突", "upsert", "重复就更新", "on conflict", "duplicate key"), "upsert-on-conflict", 14),
    (("执行计划", "explain", "为什么慢", "慢查询"), "explain-analyze", 12),
    (("没有匹配", "未匹配", "找不到对应", "unmatched", "not exists"), "find-unmatched", 12),
    (("累计", "running", "滚动求和", "逐行加"), "running-total", 12),
    (("环比", "上一条", "下一条", "lag", "lead"), "lag-lead-compare", 12),
    (("改成", "设为", "更新", "把状态", "置为", "标记为", "set ", "update", "mark as", "flag as", "mark", "change the", "set the"), "update-set-where", 14),
    (("删除", "去掉", "清掉", "delete"), "delete-where", 10),
    (("删重复", "去重删除", "删掉重复", "只保留一条", "delete dup", "delete duplicate", "remove duplicate", "keep one copy"), "delete-dup", 12),
    (("找出重复", "哪些重复", "重复的值", "重复项", "去重", "哪些是重复", "find duplicate", "find duplicates", "list duplicates",
      "which are duplicated", "duplicated values", "dupes"), "distinct-values", 14),
    (("按…计数", "每个多少", "分组计数", "按…统计次数", "count per", "count by", "how many per",
      "number of each", "breakdown by", "counts per"), "group-by-count", 13),
    (("插入", "写入", "导入", "insert"), "insert-select", 9),
    (("分组", "统计", "合计", "求和", "总数", "group"), "group-by-sum", 9),
    (("关联", "两表", "连表", "join", "匹配上"), "join-inner", 9),
    (("取前", "前 3", "前3", "top", "最高的", "最大的", "最近", "最新的", "最近 10 条", "latest"), "order-by-limit", 9),
    (("json 字段", "json->", "jsonb", "读取 json"), "json-column", 12),
    (("相差多少天", "日期差", "时间差", "间隔天数", "datetime diff"), "datetime-diff", 12),
    (("近 30 天", "最近 30 天", "最近一周", "近一周", "本周", "这一周", "本月", "last 30 days", "past 30 days", "within the last",
      "in the last", "last week", "this week", "this month", "recent days"), "date-range-days", 13),
    (("不重复", "去重计数", "distinct count"), "count-distinct", 11),
    (("软删除", "标记删除", "逻辑删除"), "soft-delete-flag", 12),
    (("分区", "分区裁剪", "partition"), "partition-prune", 15),
    (("透视", "行转列", "pivot"), "pivot-case", 12),
    (("csv 导入", "导入 csv", "从 csv", "csv 转表"), "csv-import", 12),
    (("merge", "合并更新", "批量合并", "匹配则更新否则插入"), "merge-statement", 14),
    (("全文搜索", "全文检索", "to_tsquery"), "full-text-search", 12),
    (("时区", "timezone", "转换时区"), "timezone-convert", 11),
    (("正则替换", "regexp_replace", "用正则改"), "regexp-replace", 12),
    (("数组展开", "unnest", "拆开数组"), "array-unnest", 12),
    (("lateral", "横向连接"), "lateral-join", 11),
    (("约束", "constraint", "外键", "唯一约束"), "list-constraints", 10),
    (("死锁", "deadlock", "重试事务"), "deadlock-retry", 12),
    (("物化视图", "materialized view"), "materialised-view", 12),
    (("审计日志", "触发器", "记录变更"), "audit-log-trigger", 12),
    (("vacuum", "清理表", "analyze 统计"), "vacuum-analyze", 12),
    (("行级权限", "rls", "按用户隔离"), "row-level-security", 12),
    (("表结构信息", "information_schema", "有哪些列"), "information-schema", 12),
    (("慢查询优化", "如何提速", "优化这条查询"), "slow-query-optimise", 12),
    (("覆盖索引", "covering"), "covering-index", 11),
    (("保存点", "savepoint"), "savepoint", 11),
    (("空结果", "返回 0 行", "没有数据时"), "empty-or-no-result", 11),
    (("忽略重复更新", "insert ignore", "重复就忽略"), "duplicate-update-ignore", 12),
    (("枚举校验", "enum", "check 约束"), "enum-check", 11),
    (("默认值", "default"), "default-value", 9),
    (("自增序列", "sequence", "auto increment"), "auto-increment-seq", 11),
    (("复合主键", "联合主键"), "composite-key", 11),
    (("级联删除", "on delete cascade"), "foreign-key-cascade", 12),
    (("jsonb 数组元素", "jsonb_array"), "jsonb-array-elements", 12),
    (("returning", "返回插入的行"), "returning-clause", 11),
    (("批量更新限制", "分批更新", "一次改一批"), "batch-update-limit", 11),
    (("清空表", "truncate"), "truncate-table", 11),
    (("分组取前 n", "每组前 3", "top n per group"), "top-n-per-group", 12),
    (("第 n 大", "第 5 大"), "nth-largest", 11),
    (("日期序列", "补齐日期", "生成日历"), "date-series-fill", 12),
    (("子串截取", "取前几个字符", "substring"), "substring-slice", 11),
    (("去空格", "trim", "清理空白"), "trim-clean", 11),
    (("正则匹配", "regex", "按模式筛选"), "regex-match", 10),
    (("类型转换", "cast", "转成数字"), "cast-type", 10),
    (("大小写不敏感", "ilike", "忽略大小写"), "case-insensitive-ilike", 12),
    (("临时结果集", "with 子句", "cte"), "cte-temp", 10),
    (("窗口帧", "rows between", "滚动窗口"), "window-frame-rows", 11),
    (("包含列表", "in (", "在这些值里"), "filter-in-list", 10),
    (("区间", "between", "在范围内"), "filter-range-between", 10),
    (("为空", "null 值", "缺失值"), "filter-null", 9),
    (("模糊匹配", "like", "包含某串"), "filter-like", 9),
    (("条件计数", "满足条件的条数"), "conditional-count", 11),
    (("翻页", "分页", "第 2 页", "offset"), "pagination-limit-offset", 8),
    (("月份", "按月", "每月", "月度"), "date-truncate-month", 12),
    (("按天", "近 30 天", "近30天", "日期范围", "时间范围"), "date-range-days", 8),
    (("排名", "名次", "rank"), "rank-dense", 7),
    (("索引", "index", "提速", "加速"), "create-index", 7),
    (("事务", "回滚", "rollback", "原子"), "transaction-rollback", 7),
    (("授权", "权限", "grant", "revoke"), "grant-revoke", 7),
    (("建表", "create table", "表结构"), "create-table", 7),
    (("加列", "加一列", "加字段", "增加字段", "新增列", "加一个", "加个", "添加列", "添加字段", "alter",
      "add column", "add a column", "add field", "add a field", "add new column", "new column"), "alter-add-column", 12),
    (("中位数", "百分位", "percentile", "median"), "median-percentile", 7),
]


def sql_intent_bonus(text, item):
    low = text.lower()
    s = 0
    for kws, tid, w in SQL_INTENT:
        if any(k in text or k in low for k in kws):
            if item["id"] == tid:
                s += w
    if re.search(r"\bcount\b.*\bper\b|\bhow many\b.*\bper\b|\bnumber of\b.*\bper\b", low):
        if item["id"] == "group-by-count":
            s += 13
    if re.search(r"\b(sum|total|revenue|amount)\b.*\b(by|per)\b", low):
        if item["id"] == "group-by-sum":
            s += 12
    return s


def sql_score(text, item):
    t = text.lower()
    s = 0
    for k in item.get("keywords_zh", []):
        if k.lower() in t or k.lower() in text:
            s += 3
    for k in item.get("keywords_en", []):
        if k.lower() in t:
            s += 2
    if item.get("title_zh", "") and item["title_zh"] in text:
        s += 4
    if item.get("title_en", "") and item["title_en"].lower() in t:
        s += 3
    if item.get("cat", "") in text:
        s += 2
    sql = item.get("sql", "")
    ign = {"as", "in", "to", "is", "or", "on", "by", "from", "not", "all", "end", "if", "else", "case", "null", "true", "false"}
    for fn in re.findall(r"\b([A-Z]{3,})\b", sql):
        fl = fn.lower()
        if fl not in ign and fl not in SQL_STOP_EN and re.search(r"\b%s\b" % fl, t):
            s += 2
    return s + sql_intent_bonus(text, item)


def sql_generate(prompt, dialect="mysql", locale="zh"):
    """自然语言 → SQL（带槽位填充与方言改写）。"""
    en = locale == "en"
    if not SQL:
        return {"error": "SQL library not loaded" if en else "SQL 库未加载"}
    dialect = dialect if dialect in DIALECTS else "mysql"
    scored = sorted(((sql_score(prompt, it), it) for it in SQL), key=lambda x: -x[0])
    best, item = scored[0]
    if best <= 0:
        return {"error": ("No matching SQL pattern. Try a more specific sentence, for example "
                          "\"count orders per department and total the amount\".") if en
                else "没匹配到合适的 SQL 写法，换一句更具体的描述（例如「按部门统计订单金额」）"}
    slots = sql_slots(prompt)
    if "{from}" in item["sql"] or "{to}" in item["sql"]:
        date_cols = {"created_at", "created", "date", "day", "ts", "updated_at", "last_visit"}
        if slots.get("col") not in date_cols:
            slots["col"] = "created_at"
        if slots.get("col1") not in date_cols:
            slots["col1"] = "created_at"
    if item["id"] == "alter-add-column":
        nm = re.search(r"(?:加一个|加个|加一列|加字段|添加列|新增列|add (?:a )?column)\s*([A-Za-z\u4e00-\u9fa5]{1,12})\s*(?:列|字段|column)?",
                       prompt, re.I)
        if nm and nm.group(1).lower() not in SQL_STOP_EN:
            slots["col"] = nm.group(1)
    filled = item["sql"]
    for k, v in slots.items():
        filled = filled.replace("{%s}" % k, str(v))
    adapted, notes = sql_adapt(filled, dialect, locale)
    return {"id": item["id"], "title": item["title_zh"], "title_en": item["title_en"],
            "category": item["cat"], "category_en": SQL_CAT_EN.get(item["cat"], item["cat"]),
            "sql": adapted, "raw": filled, "dialect": dialect,
            "supports": item.get("dialects", DIALECTS), "notes": notes,
            "explanation": item.get("desc_zh", ""), "explanation_en": item.get("desc_en", ""),
            "hint": item.get("hint_zh", ""), "hint_en": item.get("hint_en", ""),
            "link": P("/sql/q/" + item["id"], locale), "score": best}


ALGO_INTENT = [
    (("取最大的前", "最大的几个", "前 10", "前10", "前 k", "top k", "top n", "第 k 大"), "heap-topk", 12),
    (("旋转数组", "有序数组旋转"), "search-rotated", 11),
    (("左边界", "右边界", "第一个不小于"), "binary-search-bound", 11),
    (("二分", "查找位置", "找位置", "binary search"), "binary-search", 8),
    (("缓存", "lru"), "lru-cache", 11),
    (("限流", "令牌", "rate limit"), "token-bucket", 11),
    (("重试", "退避", "backoff", "重连"), "retry-backoff", 11),
    (("编辑距离", "levenshtein"), "edit-distance", 11),
    (("拓扑", "依赖顺序", "先修课程"), "topological-sort", 11),
    (("中位数", "流式", "动态取中位"), "median-two-heaps", 11),
    (("回文", "最长回文"), "manacher-palindrome", 9),
    (("括号", "配对", "匹配括号"), "balanced-parens", 9),
    (("打家劫舍", "不能相邻取", "robber"), "house-robber", 11),
    (("最大子数组", "最大和子段", "kadane"), "kadane-max-subarray", 11),
    (("最短路径", "最短路", "dijkstra"), "dijkstra", 11),
    (("百分位", "p95", "p99", "分位数"), "percentile", 11),
    (("两数之和", "两数和", "两数配对"), "two-sum", 11),
    (("去重统计", "分组计数", "出现次数"), "group-count", 10),
    (("group by count", "count occurrences", "count items", "frequency count", "how many times",
      "count each item", "tally by key"), "group-count", 12),
    (("并查集", "连通块", "判断连通"), "union-find", 11),
    (("树状数组", "前缀和更新"), "fenwick-update", 11),
    (("随机抽样", "等概率抽样", "reservoir"), "reservoir-sampling", 11),
    (("对比 json", "json 差异", "两份 json"), "json-diff-flat", 11),
    (("解析 csv", "csv 转", "csv"), "csv-parse-minimal", 8),
    (("背包", "容量选择"), "knapsack-01", 11),
    (("零钱", "找零", "最少硬币"), "coin-change", 11),
    (("爬楼梯", "上台阶", "fib 台阶"), "climb-stairs", 11),
    (("分词", "词切分", "能否拆成词"), "word-break", 10),
    (("广度优先", "迷宫", "网格最短"), "bfs-shortest-path", 10),
    (("反转链表", "链表反转"), "linked-list-reverse", 11),
    (("嵌套展开", "扁平化", "flatten"), "flatten-nested", 11),
    (("滑动窗口最大", "窗口最大"), "sliding-window-max", 11),
    (("下一个更大", "单调栈"), "monotonic-stack", 11),
    (("字符串匹配", "kmp", "子串定位"), "kmp-search", 10),
    (("统计 1 的个数", "二进制 1"), "bit-count-on", 9),
    (("只出现一次", "唯一那个", "异或"), "xor-find-single", 11),
    (("二叉搜索树", "bst", "插入 bst"), "bst-insert", 10),
    (("前缀树", "字典树", "trie"), "trie-prefix", 11),
    (("滚动哈希", "子串哈希"), "rolling-hash", 9),
    (("最小生成树", "mst"), "prim-mst", 11),
    (("线段树", "区间求和"), "segment-tree-sum", 11),
    (("深度优先", "遍历树", "子树和"), "dfs-tree", 9),
    (("层序遍历", "按层输出"), "binary-tree-bfs-levels", 11),
    (("每 k 个反转", "k 个一组"), "reverse-k-group", 11),
    (("最小栈", "min stack"), "min-stack", 10),
    (("用栈实现队列", "栈模拟队列"), "queue-with-stacks", 11),
    (("优先队列", "堆"), "priority-queue", 8),
    (("计数排序", "基数范围排序"), "counting-sort", 9),
    (("归并排序", "merge sort"), "merge-sort", 9),
    (("移动平均", "均线", "窗口均值"), "moving-average", 10),
    (("重复元素", "找重复", "有重复吗"), "find-duplicate", 10),
    (("快排", "快速排序", "排序一组数字"), "quick-sort", 7),
]


def algo_intent_bonus(text, item):
    low = text.lower()
    s = 0
    for kws, tid, w in ALGO_INTENT:
        if any(k in text or k in low for k in kws):
            if item["id"] == tid:
                s += w
    if re.search(r"\b(count|tally|frequency|occurrences)\b.*\b(by|per|each|group|key)\b", low):
        if item["id"] == "group-count":
            s += 12
    if re.search(r"\b(group|grouping|bucket)\b.*\b(count|frequency|number of)\b", low):
        if item["id"] == "group-count":
            s += 12
    if re.search(r"出现次数|出现的次数|次数|分组计数|去重统计|多少个", text):
        if item["id"] == "group-count":
            s += 12
    if re.search(r"\btop\s+\d+\b|\blargest\s+\d+\b|\b\d+\s+(largest|biggest|highest)\b", low):
        if item["id"] == "heap-topk":
            s += 12
    if re.search(r"最大的\s*\d+|最大\s*\d+|前\s*\d+\s*(个|条|大)", text):
        if item["id"] == "heap-topk":
            s += 12
    return s


def algo_score(text, item):
    t = text.lower()
    s = 0
    for k in item.get("keywords_zh", []):
        if k.lower() in t or k.lower() in text:
            s += 3
    for k in item.get("keywords_en", []):
        if k.lower() in t:
            s += 3
    if item.get("name_zh", "") in text:
        s += 5
    if item.get("name_en", "").lower() in t:
        s += 5
    if item.get("cat", "") in text:
        s += 2
    return s + algo_intent_bonus(text, item)


def algo_lang(prompt):
    t = prompt.lower()
    if re.search(r"\b(go|golang)\b", t):
        return "go"
    if re.search(r"\b(js|javascript|node|ts|typescript)\b", t):
        return "javascript"
    if re.search(r"\b(py|python)\b", t):
        return "python"
    return "python"


CJK_CODE_RE = re.compile(r"[\u4e00-\u9fff]")


def strip_cjk_code(code, desc_en):
    """英文输出：中文 docstring 换成英文说明，中文行注释去掉。"""
    repl = ('"""%s"""' % desc_en) if desc_en else '"""paste-ready implementation"""'
    code = re.sub(r'"""[^"]*[\u4e00-\u9fff][^"]*"""', lambda m: repl, code, count=1)
    code = re.sub(r"[ \t]*#[^\n]*[\u4e00-\u9fff][^\n]*", "", code)
    code = re.sub(r"[ \t]*//[^\n]*[\u4e00-\u9fff][^\n]*", "", code)
    code = re.sub(r"[ \t]*\*[^\n]*[\u4e00-\u9fff][^\n]*", "", code)
    return code


def algo_generate(prompt, locale="zh"):
    """自然语言 → 算法实现（含复杂度与多语言）。"""
    en = locale == "en"
    if not ALGO:
        return {"error": "Algorithm library not loaded" if en else "算法库未加载"}
    scored = sorted(((algo_score(prompt, it), it) for it in ALGO), key=lambda x: -x[0])
    best, item = scored[0]
    if best <= 0:
        return {"error": ("No matching algorithm. Try a more specific sentence, for example "
                          "\"top 10 largest values\" or \"LRU cache\".") if en
                else "没匹配到算法，换一句更具体的描述（例如「取前 10 个最大值」或「LRU 缓存」）"}
    lang = algo_lang(prompt)
    code = item["impl"].get(lang, item["impl"]["python"])
    langs = {l: item["impl"].get(l, "") for l in LANGS}
    if en:
        code = strip_cjk_code(code, item.get("desc_en", ""))
        langs = {l: strip_cjk_code(v, item.get("desc_en", "")) for l, v in langs.items()}
    return {"id": item["id"], "name": item["name_zh"], "name_en": item["name_en"], "category": item["cat"],
            "category_en": ALGO_CAT_EN.get(item["cat"], item["cat"]),
            "language": lang, "code": code,
            "time": item["complexity"]["time"], "space": item["complexity"]["space"],
            "note": item["complexity"].get("note_zh", ""), "note_en": item["complexity"].get("note_en", ""),
            "usage": item.get("usage_zh", ""), "usage_en": item.get("usage_en", ""),
            "desc": item.get("desc_zh", ""), "desc_en": item.get("desc_en", ""),
            "all_languages": langs,
            "link": P("/code/a/" + item["id"], locale), "score": best}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))

def escp(s):
    """HTML 转义 + 把 % 转成 %%，用于 % 格式化模板里插入数据文本。"""
    return esc(s).replace("%", "%%")


# —— 语言层：中文页与英文页是同一内容的两个 URL（/x ↔ /en/x） ——
def en_of(p):
    """任意路径的英文对照 URL。"""
    if p == "/":
        return "/en"
    if p == "/en":
        return "/en"
    if p.startswith("/en/") or p == "/en":
        return p
    return "/en" + p


def zh_of(p):
    """任意路径的中文对照 URL。"""
    if p == "/en":
        return "/"
    if p.startswith("/en/"):
        return p[3:]
    return p


def P(p, lang):
    """当前语言下的内链地址：英文页里一律走英文页。"""
    return en_of(p) if lang == "en" else p


def L(zh, en, lang):
    return en if lang == "en" else zh


def _strip_cjk(t):
    """把词表没覆盖到的中文片段直接去掉，英文页不留中文。"""
    t = re.sub(r"[\u4e00-\u9fff]+", "", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip(" ·,-;:/")


def clean_list(xs, lang, fallback):
    """英文页列表：逐项词替换并去掉残留中文；空项换成英文兜底。"""
    if lang != "en":
        return xs
    out = []
    for i, x in enumerate(xs):
        t = _strip_cjk(en_value(x))
        if not t:
            fb = fallback[i] if i < len(fallback) else ""
            t = _strip_cjk(fb)
        if t:
            out.append(t)
    return out


def clean_en(s, lang, fallback=""):
    """英文页文本：先做词替换，再去掉残留中文片段；整条被清空时用英文兜底。"""
    if lang != "en":
        return s
    out = _strip_cjk(en_value(s))
    if not out:
        return _strip_cjk(fallback)
    return out


def fe(it, k, lang, default="", en_only=""):
    """英文页只取 *_en；缺失时用 en_only（英文兜底），绝不回落中文。"""
    if lang == "en":
        v = it.get(k + "_en")
        return v if v else (en_only or default)
    return it.get(k, default)


def fv(it, k, lang, default=""):
    """按语言取字段；英文缺字段时回落中文。"""
    if lang == "en":
        v = it.get(k + "_en")
        if v:
            return v
    return it.get(k, default)


def md_table(block):
    rows = re.findall(r"<tr>(.*?)</tr>", block, re.S)
    out = []
    for r in rows:
        cells = re.findall(r"<t[hd]>(.*?)</t[hd]>", r, re.S)
        cells = [html_to_md(c).replace("\n", " ").strip() for c in cells]
        if cells:
            out.append("| " + " | ".join(cells) + " |")
            if len(out) == 1:
                out.append("|" + " --- |" * len(cells))
    return "\n".join(out)


def html_to_md(s):
    """文章 HTML → Markdown：标题、段落、代码、链接、列表、表格，其余标签压成文本。"""
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<h2>(.*?)</h2>", r"\n## \1\n", s, flags=re.S)
    s = re.sub(r"<h3>(.*?)</h3>", r"\n### \1\n", s, flags=re.S)
    s = re.sub(r"<p>(.*?)</p>", r"\n\1\n", s, flags=re.S)
    s = re.sub(r"<li>(.*?)</li>", r"- \1", s, flags=re.S)
    s = re.sub(r"</?[uo]l>", "", s)
    s = re.sub(r"<code>(.*?)</code>", r"`\1`", s, flags=re.S)
    s = re.sub(r"<strong>(.*?)</strong>", r"**\1**", s, flags=re.S)
    s = re.sub(r"<em>(.*?)</em>", r"*\1*", s, flags=re.S)
    s = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", s, flags=re.S)
    s = re.sub(r"<table.*?</table>", lambda m: "\n" + md_table(m.group(0)) + "\n", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def lang_of(page):
    p = page[len(BASE):] if page.startswith(BASE) else page
    return "en" if p == "/en" or p.startswith("/en/") else "zh"

# 示例数据与公式里的中文值 → 英文写法，保证英文页不出现中文
EN_SWAP = [
    ("yyyy年m月d日", "yyyy-mm-dd"), ("股份有限公司", "Inc"), ("有限公司", "Ltd"),
    ("待付款", "Awaiting payment"), ("已发货", "Shipped"), ("已完成", "Completed"),
    ("额度内", "Within limit"), ("已超标", "Over limit"), ("需跟进", "Follow up"),
    ("甲公司", "Acme"), ("乙公司", "Beta Ltd"), ("丙公司", "Gamma LLC"), ("丁公司", "Delta Inc"),
    ("张三", "Alex"), ("李四", "Beth"), ("王五", "Carl"),
    ("销售", "Sales"), ("客服", "Support"), ("华北", "North"), ("华东", "East"), ("华南", "South"),
    ("北京", "Beijing"), ("上海", "Shanghai"), ("广州", "Guangzhou"), ("深圳", "Shenzhen"),
    ("未找到", "Not found"), ("无数据", "No rows"), ("首次", "First"), ("重复", "Duplicate"),
    ("完成", "Done"), ("优秀", "Excellent"), ("良好", "Good"), ("及格", "Pass"), ("不及格", "Fail"),
    ("补货", "Reorder"), ("正常", "OK"), ("欠款", "due"),
    ("螺丝", "Screws"), ("垫片", "Shims"), ("轴承", "Bearings"),
    ("查看详情", "View details"), ("打开订单", "Open order"), ("截至", "As of"),
    ("订单号", "Order ID"), ("最后跟进", "Last touch"), ("距今天数", "Days ago"),
    ("安全线", "Min level"), ("是否周末", "Weekend"), ("完成率", "Rate"),
    ("金额", "Amount"), ("数量", "Qty"), ("状态", "Status"), ("部门", "Dept"), ("地区", "Region"),
    ("城市", "City"), ("日期", "Date"), ("客户", "Customer"), ("联系人", "Contact"), ("邮箱", "Email"),
    ("负责人", "Owner"), ("品名", "Item"), ("入库", "In"), ("出库", "Out"), ("结存", "Stock"),
    ("姓名", "Name"), ("上班", "Start"), ("下班", "End"), ("收入", "Revenue"), ("目标", "Target"),
    ("工时", "Hours"), ("岁", "years"), ("工龄", "tenure"), ("小时", "hours"),
    ("逾期", "Overdue"), ("还剩", "left"), ("剩", "left"), ("天", "days"),
    ("优", "A"), ("是", "Yes"), ("否", "No"), ("空", "blank"), ("非空", "filled"),
    ("内部锚点需命名单元格", "internal anchors need a named cell"),
    ("直接截断不四舍五入", "truncates without rounding"),
    ("转文本保留两位", "text kept to two decimals"),
    ("从最后一行往前找", "searches from the last row backwards"),
    ("取决于索引命中", "depends on the index"), ("取决于表规模", "depends on table size"),
    ("可用分块剪枝", "chunked pruning works"), ("两两比较", "pairwise compare"),
    ("包一层避免", "wrap it to avoid"), ("然支持左查找", "still supports left lookup"),
    ("老版本万金油", "works on older versions"), ("简单单列取值", "simple single-column lookup"),
    ("动态表名引用", "dynamic sheet name"), ("跨表求和", "cross-sheet sum"),
    ("模糊筛选", "fuzzy filter"), ("返回位置", "returns the position"),
    ("只需数值时用", "use it when only the value matters"),
    ("取最后一条", "takes the last entry"), ("从后往前找", "searches backwards"),
    ("兼容旧版本", "compatible with older versions"), ("公式拖动后错位", "shifts when dragged"),
    ("日期显示成数字", "dates show as numbers"), ("结果全是", "the results are all"),
    ("直接用列里的", "use the value in the column"), ("看备注", "see the note"),
    ("首个非", "first non-"), ("取该", "take the"), ("最大", "max"), ("最小", "min"),
    ("利息", "interest"), ("本金", "principal"), ("未填写", "blank"), ("来源", "source"),
    ("联动", "linked"), ("规则公式", "rule formula"), ("份数", "units"), ("工号", "employee ID"),
    ("技术", "skill"), ("备注", "note"), ("南京", "Nanjing"), ("命中", "match"),
    ("条全部显示", "rows shown"), ("取中位", "median"), ("均摊", "amortised"),
    ("堆优化", "heap optimised"), ("平均", "average"), ("总字符", "total characters"),
    ("插入", "insert"), ("传输", "transfer"), ("分批", "in batches"),
    ("条件表达式", "conditional expression"), ("全部显示", "all shown"),
    ("面试实战", "Interview practice"), ("面试高频", "Interview staple"),
    ("平均", "average"), ("最坏", "worst"), ("朴素", "naive"),
    ("置位数", "popcount"), ("查询", "lookup"), ("摊销", "amortised"),
]


def en_value(s):
    """把示例行、公式文本里的中文词换成英文；先长词后短词。"""
    out = str(s)
    for zh, en in EN_SWAP:
        if zh in out:
            out = out.replace(zh, en)
    return out


def V(s, lang):
    """按语言取值：英文页把中文词换成英文写法。"""
    return en_value(s) if lang == "en" else str(s)

NAV = [("/", "首页"), ("/formulas", "公式"), ("/functions", "函数"), ("/cheatsheet", "速查"),
       ("/parser", "拆解"), ("/sql", "SQL"), ("/code", "算法"),
       ("/guide", "教程"), ("/blog", "博客"), ("/stories", "创业案例"),
       ("/batch", "批量生成"), ("/convert", "文档转换"), ("/pricing", "定价"), ("/about", "关于"),
        ("/search", "站内搜索")]

NAV_MAIN = NAV[:7]
NAV_MORE = NAV[7:]


def _nav_links(items, active):
    return "".join('<a class="%s" href="%s">%s</a>' % ("on" if active == p else "", p, l) for p, l in items)


def _more_menu(items, active, label):
    on = any(p == active for p, _ in items)
    return ('<details class="more"%s><summary>%s</summary><div class="moremenu">%s</div></details>'
            % (' class="on"' if on else "", esc(label), _nav_links(items, active)))


def nav_html(active):
    return _nav_links(NAV_MAIN, active) + _more_menu(NAV_MORE, active, "更多")

def jsonld(obj):
    return "<script type=\"application/ld+json\">%s</script>" % json.dumps(obj, ensure_ascii=False)

OG_IMG = BASE + "/static/og.png"
PYVENV = os.environ.get("PYVENV", "/opt/excelbot/venv/bin/python")
CONV_TOOL = os.environ.get("CONV_TOOL", "/opt/excelbot/tools/conv.py")
OG_TOOL = os.environ.get("OG_TOOL", "/opt/excelbot/tools/og.py")
CONV_DIR = os.environ.get("CONV_DIR", "/tmp/fbconv")
OG_DIR = os.path.join(STATIC, "ogcache")
CONV_MAX = 20 * 1024 * 1024
CONV_FREE = int(os.environ.get("CONV_FREE", "3"))
CONV_KINDS = [
    ("pdf-docx", "PDF", "PDF", "Word", "Word", "版面还原段落与表格", "Layout, paragraphs and tables rebuilt"),
    ("docx-pdf", "Word", "Word", "PDF", "PDF", "A4 排版，标题与表格保留", "A4 layout with headings and tables"),
    ("pdf-md", "PDF", "PDF", "Markdown", "Markdown", "逐页提取文本", "Text extracted page by page"),
    ("md-docx", "Markdown", "Markdown", "Word", "Word", "标题、列表、表格转结构", "Headings, lists and tables become structure"),
    ("html-docx", "HTML", "HTML", "Word", "Word", "正文与列表转 Word", "Body text and lists turned into Word"),
    ("csv-xlsx", "CSV", "CSV", "Excel", "Excel", "列宽自适应，首行加粗", "Auto column widths, bold header row"),
    ("xlsx-csv", "Excel", "Excel", "CSV", "CSV", "多表打包成 ZIP", "Multiple sheets packaged as ZIP"),
    ("pptx-txt", "PPT", "PPT", "文本", "Text", "逐页文字与表格提取", "Per-slide text and tables extracted"),
    ("img-txt", "图片", "Image", "文字", "Text", "中英混排 OCR", "Mixed Chinese and English OCR"),
    ("img-csv", "表格图片", "Table screenshot", "CSV", "CSV", "按列间距还原（Beta）", "Columns rebuilt by spacing (beta)"),
    ("docx-md", "Word", "Word", "Markdown", "Markdown", "标题/列表/表格保留，适合喂 AI", "Headings, lists and tables kept — ready to paste into a model"),
    ("html-md", "HTML", "HTML", "Markdown", "Markdown", "剔除导航与脚本，只留正文", "Body only, navigation and scripts stripped"),
    ("xlsx-md", "Excel", "Excel", "Markdown", "Markdown", "每个工作表一张 Markdown 表", "One Markdown table per sheet"),
    ("json-csv", "JSON", "JSON", "CSV", "CSV", "对象/数组摊平成列，取键并集", "Objects and arrays flattened, keys unioned"),
    ("epub-md", "EPUB", "EPUB", "Markdown", "Markdown", "按章节合并正文", "Chapters merged into one document"),
    ("zip-batch", "ZIP", "ZIP", "Markdown", "Markdown", "批量转换文本与 Word 文件", "Batch-converts text and Word files inside the archive"),
]
CSSV = os.environ.get("CSS_VERSION", "2026.12.18-v20")

def crumbs(*pairs):
    els = []
    for i, el in enumerate(pairs):
        p, n = el if isinstance(el, (tuple, list)) else (None, el)
        els.append({"@type": "ListItem", "position": i + 1, "name": n,
                    "item": (BASE + p) if p else "{{CUR}}"})
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": els}

NAV_EN_LABEL = {"/": "Home", "/formulas": "Formulas", "/functions": "Functions", "/cheatsheet": "Cheat sheet",
                "/parser": "Parser & fixer", "/sql": "SQL", "/code": "Algorithms", "/guide": "Guides",
                "/blog": "Blog", "/stories": "Founder stories", "/batch": "Batch", "/convert": "Convert docs", "/pricing": "Pricing", "/about": "About", "/search": "Site search"}
NAV_EN = [(P(p[0], "en"), NAV_EN_LABEL[p[0]]) for p in NAV]

NAV_EN_MAIN = NAV_EN[:7]
NAV_EN_MORE = NAV_EN[7:]


def nav_en_html(active):
    return _nav_links(NAV_EN_MAIN, active) + _more_menu(NAV_EN_MORE, active, "More")

# 中英同内容页对照；用于顶栏切换器与 hreflang。详情页按通用规则配对。
LANG_MAP = {}
for _p in [x[0] for x in NAV] + ["/excel-formulas", "/excel-vs-sheets", "/templates", "/saved", "/errors",
                                 "/faq", "/changelog", "/contact", "/privacy", "/terms", "/search",
                                 "/sql/queries", "/sql/reference", "/sql/errors",
                                 "/code/algorithms", "/code/complexity", "/code/interview", "/convert"]:
    LANG_MAP[_p] = en_of(_p)
    LANG_MAP[en_of(_p)] = _p
LANG_MAP["/"] = "/en"
LANG_MAP["/en"] = "/"

ALT_PAIRS = [(zh, en) for zh, en in LANG_MAP.items()
             if not zh.startswith("/en") and en.startswith("/en") and zh != en]


def lang_switch(page):
    """顶栏语言切换器；当前语言高亮，另一语言指向对照页。"""
    p = page[len(BASE):] if page.startswith(BASE) else page
    if not p:
        p = "/"
    is_en = p.startswith("/en")
    other = LANG_MAP.get(p) or (zh_of(p) if is_en else en_of(p))
    zh, en = (other, p) if is_en else (p, other)
    return ('<a href="%s" class="%s">中文</a><a href="%s" class="%s">English</a>'
            % (BASE + zh, "on" if not is_en else "", BASE + en, "on" if is_en else ""))

FOOT_CN = """<div class="cols">
      <div><b>工具</b><a href="/">一句话生成公式</a><a href="/batch">批量生成</a><a href="/parser">公式拆解器</a><a href="/sql">SQL 生成器</a><a href="/code">算法生成器</a><a href="/cheatsheet">公式速查表</a><a href="/convert">文档转换</a><a href="/saved">收藏榜</a></div>
      <div><b>资料库</b><a href="/excel-formulas">Excel 公式大全</a><a href="/formulas">场景公式库</a><a href="/functions">函数手册</a><a href="/excel-vs-sheets">Excel vs Sheets</a><a href="/errors">Excel 错误码</a><a href="/templates">模板表</a><a href="https://kingkong.long-one.run/">ResumeForge 简历工坊</a><a href="https://long-one.run/">站点目录</a><a href="https://github.com/longguang3000-pixel/long-one-sites">GitHub</a></div>
      <div><b>数据库</b><a href="/sql/queries">SQL 语句库</a><a href="/sql/reference">SQL 语法速查</a><a href="/sql/errors">SQL 报错排查</a></div>
      <div><b>代码</b><a href="/code/algorithms">算法目录</a><a href="/code/complexity">复杂度对照</a><a href="/code/interview">常见面试题</a></div>
      <div><b>学习</b><a href="/guide">教程</a><a href="/blog">博客</a><a href="/faq">常见问题</a><a href="/stories">创业者案例</a></div>
      <div><b>站点</b><a href="/pricing">定价</a><a href="/checkout">下单开通</a><a href="/redeem">卡密激活</a><a href="/about">关于</a><a href="/stats">站点统计</a><a href="/changelog">更新记录</a><a href="/contact">联系</a><a href="/privacy">隐私</a><a href="/terms">条款</a><a href="/en/sql">English SQL</a><a href="/feed">RSS</a><a href="/sitemap.xml">Sitemap</a></div>
    </div>
    <div class="base">公式精灵 FormulaBot · 本地规则引擎驱动，无外部依赖与追踪脚本 · 案例数据为示例样本 · <a href="https://www.starterstory.com" target="_blank" rel="noopener">项目形态参考</a></div>"""

FOOT_EN = """<div class="cols">
      <div><b>Tools</b><a href="/en">Formula generator</a><a href="/en/batch">Batch generate</a><a href="/en/parser">Parser &amp; fixer</a><a href="/en/sql">SQL generator</a><a href="/en/code">Algorithm generator</a><a href="/en/cheatsheet">Cheat sheet</a><a href="/en/convert">Document converter</a><a href="/en/saved">Most saved</a></div>
      <div><b>Library</b><a href="/en/excel-formulas">Formula catalogue</a><a href="/en/formulas">Scenario library</a><a href="/en/functions">Function manual</a><a href="/en/excel-vs-sheets">Excel vs Sheets</a><a href="/en/errors">Excel error codes</a><a href="/en/templates">Templates</a><a href="https://kingkong.long-one.run/">ResumeForge</a><a href="https://long-one.run/">Site index</a><a href="https://github.com/longguang3000-pixel/long-one-sites">GitHub</a></div>
      <div><b>Database</b><a href="/en/sql/queries">SQL library</a><a href="/en/sql/reference">SQL syntax</a><a href="/en/sql/errors">SQL error guide</a></div>
      <div><b>Code</b><a href="/en/code/algorithms">Algorithm library</a><a href="/en/code/complexity">Complexity table</a><a href="/en/code/interview">Interview questions</a></div>
      <div><b>Learn</b><a href="/en/guide">Guides</a><a href="/en/blog">Blog</a><a href="/en/faq">FAQ</a><a href="/en/stories">Founder stories</a></div>
      <div><b>Site</b><a href="/en/pricing">Pricing</a><a href="/en/checkout">Checkout</a><a href="/en/redeem">Redeem a key</a><a href="/en/about">About</a><a href="/en/stats">Site stats</a><a href="/en/changelog">Changelog</a><a href="/en/contact">Contact</a><a href="/en/privacy">Privacy</a><a href="/en/terms">Terms</a><a href="/">中文站</a><a href="/en/feed">RSS</a><a href="/sitemap.xml">Sitemap</a></div>
    </div>
    <div class="base">FormulaBot · local rule engine, no external dependencies or trackers · sample data is illustrative · <a href="https://www.starterstory.com" target="_blank" rel="noopener">model reference</a></div>"""

def hreflang_block(page):
    """中英同内容页互链；Google 按语言分派，x-default 给未匹配语言。"""
    p = page[len(BASE):] if page.startswith(BASE) else page
    if not p:
        p = "/"
    zh, en = zh_of(p), en_of(p)
    if zh == en:
        return ""
    return ('<link rel="alternate" hreflang="zh-CN" href="%s%s">\n'
            '<link rel="alternate" hreflang="en" href="%s%s">\n'
            '<link rel="alternate" hreflang="x-default" href="%s%s">' % (BASE, zh, BASE, en, BASE, zh))


def render(title, desc, body, active="", script="", ld=None, canon=None, nav=None, foot=None, og=None, mdalt=None, robots=None):
    with open(os.path.join(TPL, "layout.html"), "r", encoding="utf-8") as f:
        html = f.read()
    lds = ld if isinstance(ld, list) else ([ld] if ld else [])
    page = canon or BASE + (active or "/")
    is_en = (active or "").startswith("/en") or page[len(BASE):].startswith("/en")
    return (html.replace("{{TITLE}}", esc(title))
            .replace("{{DESC}}", esc(desc))
            .replace("{{ROBOTS}}", robots or "index, follow, max-snippet:-1, max-image-preview:large")
            .replace("{{CANON}}", page)
            .replace("{{LANGATTR}}", "en" if is_en else "zh-CN")
            .replace("{{LOCALE}}", "en_US" if is_en else "zh_CN")
            .replace("{{LANG}}", lang_switch(page))
             .replace("{{LOGO}}", "<em>FormulaBot</em>" if is_en else "公式精灵<em>FormulaBot</em>")
             .replace("{{LOGOALT}}", "FormulaBot home" if is_en else "公式精灵 FormulaBot 首页")
            .replace("{{SEARCHPH}}", "Search formulas, SQL, algorithms" if is_en else "搜公式 / SQL / 算法 / 文章")
            .replace("{{SEARCHLBL}}", "Search the site" if is_en else "站内搜索关键词")
            .replace("{{SKIP}}", "Skip to main content" if is_en else "跳到主要内容")
            .replace("{{SITENAME}}", "FormulaBot" if is_en else "公式精灵 FormulaBot")
            .replace("{{RSSTITLE}}", "FormulaBot blog" if is_en else "公式精灵博客")
             .replace("{{RSS}}", "/en/feed" if is_en else "/feed")
            .replace("{{THEMELBL}}", "Toggle light or dark colors" if is_en else "切换明亮或夜间配色")
            .replace("{{THEMETXT}}", "Light" if is_en else "明亮")
            .replace("{{NAVLBL}}", "Main navigation" if is_en else "主导航")
            .replace("{{LANGLBL}}", "Language switch" if is_en else "语言切换")
            .replace("{{FBTXT}}", json.dumps(
                {"copied": "Copied to clipboard" if is_en else "已复制到剪贴板",
                 "copyFail": "Clipboard blocked by the browser - select the text and copy manually" if is_en else "浏览器限制了复制，请手动选中",
                 "copiedShort": "Copied" if is_en else "已复制",
                 "light": "Light" if is_en else "明亮",
                 "dark": "Dark" if is_en else "夜间",
                 "hit": "Matching" if is_en else "命中",
                 "all": "All" if is_en else "全部",
                 "unit": "rows" if is_en else "条",
                 "allShown": "rows shown" if is_en else "条全部显示", "qLeft": "Left today" if is_en else "今日剩余", "qUnlocked": "Activated - unlimited" if is_en else "已激活，不限次数", "noCanvas": "Image export needs the canvas library" if is_en else "导出图片需要画布组件", "imgDone": "Card image saved" if is_en else "卡片图片已保存", "imgFail": "Image export failed" if is_en else "图片导出失败", "demoDone": "Demo finished - rewrite the sentence and generate your own" if is_en else "演示结束，把句子改成你自己的需求再生成", "demoBusy": "Demo running" if is_en else "演示进行中", "demoQ": "count rows where column A contains Beijing" if is_en else "统计 A 列里出现的北京有多少行", "demoStop": "Stop demo" if is_en else "停止演示", "demoStart": "Watch demo" if is_en else "看演示"}, ensure_ascii=False))
            .replace("{{HREFLANG}}", hreflang_block(page))
            .replace("{{GV}}", ('<meta name="google-site-verification" content="%s">' % esc(GOOGLE_VERIFY)) if GOOGLE_VERIFY else "")
            .replace("{{OGIMG}}", og or OG_IMG)
             .replace("{{MDALT}}", ('<link rel="alternate" type="text/markdown" href="%s">' % esc(mdalt)) if mdalt else "")
             .replace("{{CSSV}}", CSSV)
            .replace("{{NAV}}", nav or (nav_en_html(active) if is_en else nav_html(active)))
            .replace("{{FOOT}}", foot or (FOOT_EN if is_en else FOOT_CN))
            .replace("{{BODY}}", body)
            .replace("{{SCRIPT}}", script or "")
            .replace("{{JSONLD}}", "".join(jsonld(x) for x in lds))
            .replace("{{CUR}}", page))

COMMON_SCRIPT = """<script>
function toast(t){const el=document.getElementById('toast');el.textContent=t;el.classList.add('on');setTimeout(()=>el.classList.remove('on'),1700);}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function hl(s){
  s=esc(s);
  s=s.replace(/&quot;([^&]*?)&quot;/g,'<span class="str">"$1"</span>');
  s=s.replace(/\\b([A-Za-z][A-Za-z0-9.]*)\\(/g,'<span class="fn">$1</span>(');
  s=s.replace(/\\b([A-Z]{1,2})(\\d{1,5})\\b/g,'<span class="cell">$1$2</span>');
  s=s.replace(/\\b([0-9]+(?:\\.[0-9]+)?)\\b/g,'<span class="num">$1</span>');
  return s;
}
var SQL_TOKEN=/\\{[a-z0-9_]+\\}|&quot;[^&]*?&quot;|\\b[A-Z]{3,}\\b|\\b\\d+(?:\\.\\d+)?\\b/g;
function hlSql(s){
  s=esc(s);
  return s.replace(SQL_TOKEN,function(m){
    if(m.charAt(0)==='{')return '<span class="slot">'+m+'</span>';
    if(m.charAt(0)==='&')return '<span class="str">'+m+'</span>';
    if(/^[0-9]/.test(m))return '<span class="num">'+m+'</span>';
    return '<span class="kw">'+m+'</span>';
  });
}
var CODE_TOKEN=/&quot;[^&]*?&quot;|\\b[A-Za-z][A-Za-z0-9_]*\\b(?=\\s*\\()|\\b(?:function|return|const|let|var|class|new|for|while|if|else|def|import|from|package|func|type|struct|range|nil|true|false|break|continue|push|pop|this|try|except|raise|yield|async|await|public|private|void|int|float|string|bool|map|set|sort|Math)\\b|\\b\\d+(?:\\.\\d+)?\\b/g;
var CODE_KW=new Set('function return const let var class new for while if else def import from package func type struct range nil true false break continue push pop this try except raise yield async await public private void int float string bool map set sort Math'.split(' '));
function hlCode(s){
  s=esc(s);
  return s.replace(CODE_TOKEN,function(m){
    if(m.charAt(0)==='&')return '<span class="str">'+m+'</span>';
    if(/^[0-9]/.test(m))return '<span class="num">'+m+'</span>';
    if(CODE_KW.has(m))return '<span class="kw">'+m+'</span>';
    return '<span class="fn">'+m+'</span>';
  });
}
function tabs(box, items, active){
  var bar=document.createElement('div');bar.className='tabbar';
  var panes={};
  items.forEach(function(it){
    var b=document.createElement('button');b.className='tab'+(it.key===active?' on':'');b.type='button';b.textContent=it.label;
    b.addEventListener('click',function(){
      bar.querySelectorAll('.tab').forEach(function(x){x.classList.remove('on');});
      b.classList.add('on');
      Object.keys(panes).forEach(function(k){panes[k].style.display=(k===it.key)?'':'none';});
    });
    bar.appendChild(b);
    var p=document.createElement('div');p.className='pane';p.style.display=(it.key===active)?'':'none';
    p.innerHTML=it.html;box.appendChild(bar);box.appendChild(p);panes[it.key]=p;
  });
}
function isEn(){return document.documentElement.lang==='en';}
function fbtxt(k,d){return (window.FB_TXT&&window.FB_TXT[k])||d;}
async function cp(text){
  try{await navigator.clipboard.writeText(text);toast(fbtxt('copied','Copied'));}
  catch(e){toast(fbtxt('copyFail','Clipboard blocked by the browser - select and copy manually'));}
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-cp]');if(!b)return;
  cp(b.getAttribute('data-cp'));
  b.classList.add('copyok');
  const old=b.textContent;b.textContent=fbtxt('copiedShort','Copied');
  setTimeout(()=>{b.classList.remove('copyok');b.textContent=old;},1400);
});
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){const i=document.querySelector('.searchbox input');if(!i)return;e.preventDefault();
  if(!i.offsetParent){location.href=location.pathname.startsWith('/en')?'/en/search':'/search';return;}
  i.focus();i.select();}});
(function(){
  const KEY='fb_theme';
  const btn=document.getElementById('themeBtn');
  const label=t=>fbtxt(t==='light'?'light':'dark',t==='light'?'Light':'Dark');
  let t=localStorage.getItem(KEY)||'light';
  const qp=new URLSearchParams(location.search).get('theme');
  if(qp==='dark'||qp==='light'){t=qp;localStorage.setItem(KEY,t);}
  document.documentElement.dataset.theme=t;
  if(btn){btn.textContent=label(t);}
  if(btn){btn.addEventListener('click',()=>{t=(t==='light'?'dark':'light');document.documentElement.dataset.theme=t;localStorage.setItem(KEY,t);btn.textContent=label(t);});}
})();
(function(){
  const els=[...document.querySelectorAll('.reveal')];
  if(!els.length)return;
  if(!('IntersectionObserver' in window))return;
  els.forEach(e=>e.classList.add('pre'));
  const io=new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target);}}),{threshold:.06,rootMargin:'0px 0px -30px 0px'});
  els.forEach(e=>io.observe(e));
})();
(function(){
  const bs=[...document.querySelectorAll('.dash b[data-n]')];
  if(!bs.length||!('IntersectionObserver' in window))return;
  const io=new IntersectionObserver(es=>es.forEach(x=>{
    if(!x.isIntersecting)return;
    const el=x.target,n=parseInt(el.getAttribute('data-n'),10)||0;
    io.unobserve(el);
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){el.textContent=n;return;}
    let cur=0;const step=Math.max(1,Math.round(n/26));
    const tick=()=>{cur=Math.min(n,cur+step);el.textContent=cur;if(cur<n)requestAnimationFrame(tick);};
    tick();
  }),{threshold:.4});
  bs.forEach(b=>io.observe(b));
})();
(function(){
  const ta=document.getElementById('prompt');
  if(!ta||!ta.dataset.ph)return;
  let pool=[];
  try{pool=JSON.parse(ta.dataset.ph);}catch(e){return;}
  if(!pool.length)return;
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  let i=0;
  setInterval(function(){
    if(document.activeElement===ta||ta.value)return;
    i=(i+1)%pool.length;
    ta.placeholder=pool[i];
  },4200);
})();
(function(){
  document.querySelectorAll(".field input").forEach(inp=>{
    const w=inp.closest(".field");
    const clr=document.getElementById(inp.id+"-clr");
    const sync=()=>{w.classList.toggle("has", inp.value.length>0);};
    inp.addEventListener("input",sync);
    if(clr)clr.addEventListener("click",()=>{inp.value="";sync();inp.dispatchEvent(new Event("input"));inp.focus();});
    inp.addEventListener("keydown",e=>{if(e.key==="Escape"&&inp.value){inp.value="";sync();inp.dispatchEvent(new Event("input"));}});
    sync();
  });
})();
(function(){
  document.querySelectorAll(".toolbar .count").forEach(c=>{
    if(c.textContent.trim())return;
    const rows=document.querySelectorAll("tbody tr").length || document.querySelectorAll(".list .item").length;
    if(rows)c.textContent=fbtxt("all","All")+" "+rows+" "+fbtxt("unit","rows");
  });
})();
(function(){
  window.addEventListener("load",function(){
    if(window.hljs){ document.querySelectorAll(".code[data-hl]").forEach(function(el){ try{ hljs.highlightElement(el); }catch(e){} }); }
    document.querySelectorAll(".btn.magnet").forEach(function(b){
      b.addEventListener("mousemove",function(e){
        var r=b.getBoundingClientRect();
        b.style.transform="translate("+((e.clientX-r.left-r.width/2)*0.12)+"px,"+((e.clientY-r.top-r.height/2)*0.16-1)+"px)";
      });
      b.addEventListener("mouseleave",function(){ b.style.transform=""; });
    });
    var qb=document.getElementById("quotabar");
    if(qb){
      fetch("/api/quota").then(function(r){ return r.json(); }).then(function(j){
        var lim=j.limit||12;
        var left=(j.sql_left<0?lim:Math.max(j.sql_left,0));
        qb.querySelector(".qfill").style.width=Math.round(left/lim*100)+"%";
        qb.querySelector(".qtxt").textContent=(j.sql_left<0)?fbtxt("qUnlocked","Activated - unlimited")
          :(fbtxt("qLeft","Left today")+" "+left+" / "+lim);
        qb.hidden=false;
      }).catch(function(){});
    }
    var cands=document.getElementById("cands"), ta=document.getElementById("prompt");
    if(cands && ta){
      var ct=null;
      ta.addEventListener("input", function(){
        clearTimeout(ct);
        var v=ta.value.trim();
        if(v.length<2){ cands.innerHTML=""; return; }
        ct=setTimeout(function(){
          fetch("/api/suggest?q="+encodeURIComponent(v.slice(0,24)),{headers:{"X-Locale":document.documentElement.lang||"zh"}})
            .then(function(r){ return r.json(); })
            .then(function(j){
              var list=(j&&j.items)||[];
              cands.innerHTML="";
              list.forEach(function(it){
                var s=document.createElement("span");
                s.className="chip"; s.setAttribute("role","button"); s.tabIndex=0;
                s.dataset.cand=it.formula;
                s.textContent=it.title;
                cands.appendChild(s);
              });
            }).catch(function(){});
        },320);
      });
      cands.addEventListener("click", function(e){
        var c=e.target.closest(".chip");
        if(!c) return;
        ta.value=c.dataset.cand||"";
        cands.innerHTML="";
        if(typeof gen==="function"){ gen(); }
      });
      cands.addEventListener("keydown", function(e){
        if((e.key==="Enter"||e.key===" ")&&e.target.classList.contains("chip")){ e.preventDefault(); e.target.click(); }
      });
    }
    var demoRun=document.getElementById("demoRun");
    if(demoRun){
      demoRun.addEventListener("click", async function(){
        if(demoRun.dataset.busy) return;
        var ta=document.getElementById("prompt");
        if(!ta || typeof gen!=="function"){ toast(fbtxt("demoBusy","Demo running")); return; }
        demoRun.dataset.busy="1";
        demoRun.textContent=fbtxt("demoStop","Stop demo");
        var q=fbtxt("demoQ","count rows where column A contains Beijing");
        var reduce=window.matchMedia("(prefers-reduced-motion:reduce)").matches;
        ta.value=""; ta.focus({preventScroll:true});
        if(!reduce){
          for(var i=1;i<=q.length;i++){
            ta.value=q.slice(0,i);
            await new Promise(function(r){ setTimeout(r,42); });
            if(!demoRun.dataset.busy) break;
          }
        } else { ta.value=q; }
        try{ await gen(); }catch(e){}
        delete demoRun.dataset.busy;
        demoRun.textContent=fbtxt("demoStart","Watch demo");
        toast(fbtxt("demoDone","Demo finished"));
      });
    }
    document.querySelectorAll(".chip").forEach(function(c){
      if(c.getAttribute("data-target")) return;
      if(!c.getAttribute("role")){ c.setAttribute("role","button"); c.tabIndex=0; }
      c.addEventListener("keydown",function(e){
        if(e.key==="Enter"||e.key===" "){ e.preventDefault(); c.click(); }
      });
    });
    var ex=document.getElementById("exportimg");
    if(ex){
      ex.addEventListener("click", async function(){
        if(!window.html2canvas){ toast(fbtxt("noCanvas","Image export needs the canvas library")); return; }
        var box=document.querySelector(".tool")||document.getElementById("main");
        try{
          var cv=await html2canvas(box,{scale:2});
          var a=document.createElement("a");
          a.href=cv.toDataURL("image/png");
          a.download=(document.title||"formula")+".png";
          a.click();
          toast(fbtxt("imgDone","Card image saved"));
        }catch(e){ toast(fbtxt("imgFail","Image export failed")); }
      });
    }
  });
})();
</script>"""

def sample_table(sample, lang="zh"):
    if not sample:
        return ""
    hdr = fv(sample, "header", lang, sample.get("header", [])) or sample.get("header", [])
    head = "".join("<th>%s</th>" % esc(clean_en(V(h, lang), lang, "Column")) for h in hdr)
    rows_l = fv(sample, "rows", lang, sample.get("rows", [])) or sample.get("rows", [])
    rows = "".join("<tr>" + "".join("<td>%s</td>" % esc(clean_en(V(c, lang), lang, "sample")) for c in line.split("|")) + "</tr>"
                   for line in rows_l)
    return '<div class="table-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, rows)

def alt_list(alts, lang="zh"):
    if not alts:
        return ""
    items = "".join('<li>%s<em>%s</em></li>' % (esc(clean_en(V(a["formula"], lang), lang, a["formula"])),
                                               esc(clean_en(V(a.get("note", ""), lang), lang, "Alternative for a different version or app."))) for a in alts)
    return '<div class="alt"><b style="font-size:14px">%s</b><ul>%s</ul></div>' % (L("其它写法", "Alternative forms", lang), items)

def find_func(name):
    low = (name or "").lower()
    for f in FUNCTIONS:
        if f["name"].lower() == low:
            return f
    return None

def find_item(id_):
    for it in CATALOG:
        if it["id"] == id_:
            return it
    return None

def compat_badge(c, lang="zh"):
    if lang == "en":
        return {"both": '<span class="badge ok">Excel + Sheets</span>',
                "excel": '<span class="badge ex">Excel (newer versions)</span>',
                "sheets": '<span class="badge sh">Google Sheets</span>'}[c]
    return {"both": '<span class="badge ok">Excel + Sheets</span>',
            "excel": '<span class="badge ex">Excel 新版本</span>',
            "sheets": '<span class="badge sh">Google Sheets</span>'}[c]


def field(ph, lang, fid="q", kbd="Esc"):
    """统一的搜索/过滤输入：放大镜图标 + 输入框 + 清空按钮 + 快捷键提示。"""
    return ('<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true">'
            '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg>'
            '<input type="text" id="%s" placeholder="%s" autocomplete="off">'
            '<button class="clr" id="%s-clr">%s</button><span class="kbd">%s</span><span class="bar"></span></div>'
            % (fid, esc(ph), fid, L("清空", "Clear", lang), kbd))


def toolbar(lang, count_id="count", steps=None):
    """结果计数条：贴在过滤框下方，滚动时保持可见。"""
    return ('<div class="toolbar"><span class="count" id="%s"></span><span class="spacer"></span>'
            '<span class="steps">%s</span></div>'
            % (count_id, steps or L("① 输入关键词 ② 实时过滤 ③ 点复制", "① type a keyword ② filter live ③ hit copy", lang)))


def jump_bar(pairs, lang, label=None):
    """分类跳转条：粘在顶栏下方，点击跳到对应锚点，滚动时自动高亮当前分类。"""
    if not pairs:
        return ""
    items = "".join('<a href="#%s">%s<span class="n">%d</span></a>' % (quote(s), esc(n), c) for s, n, c in pairs)
    return ('<nav class="jump" aria-label="%s"><span class="lbl">%s</span>%s</nav>'
            % (esc(L("分类跳转", "Jump to category", lang)),
               esc(L("跳到分类", "Jump to", lang)), items))


JUMP_JS = """<script>
const jr=document.querySelector('.jump');
if(jr){
  const links=[...jr.querySelectorAll('a')];
  const secs=links.map(a=>document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))).filter(Boolean);
  const io=new IntersectionObserver(es=>{
    es.forEach(e=>{
      if(e.isIntersecting){
        links.forEach(x=>x.classList.remove('on'));
        const m=links.find(x=>x.getAttribute('href').slice(1)==='#'+e.target.id||x.getAttribute('href').slice(1)===e.target.id);
        if(m){m.classList.add('on'); if(jr.scrollWidth>jr.clientWidth){jr.scrollLeft=m.offsetLeft-60;}}
      }
    });
  },{rootMargin:'-80px 0px -60% 0px',threshold:.15});
  secs.forEach(s=>io.observe(s));
}
</script>
"""

SUB_SCRIPT = """<script>
const SLBL=%s;
const SF=document.getElementById('subform');
if(SF){SF.addEventListener('submit',async e=>{
  e.preventDefault();
  const m=document.getElementById('submail'); const v=(m.value||'').trim();
  if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(v)){toast(SLBL.bad);m.focus();return;}
  try{
    const r=await fetch('/api/subscribe',{method:'POST',
      headers:{'Content-Type':'application/json','X-Locale':document.documentElement.lang||'zh'},
      body:JSON.stringify({email:v,page:location.pathname})});
    const d=await r.json();
    if(d.ok){toast(SLBL.ok);SF.innerHTML='<div class="fine">'+SLBL.done+'</div>';}
    else toast(d.error||SLBL.fail);
  }catch(err){toast(SLBL.fail);}
});}
</script>"""

EMPTY_JS = """<script>
document.querySelectorAll('[data-sug]').forEach(c=>c.addEventListener('click',()=>{
  const q=document.getElementById('q')||document.getElementById('q2')||document.getElementById('flt');
  if(!q) return;
  q.value=c.dataset.sug;
  q.dispatchEvent(new Event('input'));
  if(q.id==='q2') document.getElementById('go').click();
  else q.focus();
}));
</script>"""

TABS_JS = """<script>
document.querySelectorAll('.tabs').forEach(t=>{
  t.setAttribute('role','tablist');
  const bs=[...t.querySelectorAll('button')];
  bs.forEach(b=>{b.setAttribute('role','tab');b.setAttribute('aria-selected',b.classList.contains('on')?'true':'false');});
  t.addEventListener('keydown',e=>{
    if(e.key!=='ArrowRight'&&e.key!=='ArrowLeft') return;
    const i=bs.indexOf(document.activeElement); if(i<0) return;
    const n=bs[(i+(e.key==='ArrowRight'?1:bs.length-1))%bs.length];
    n.focus(); n.click();
  });
});
</script>"""


def sub_script(lang):
    return SUB_SCRIPT % json.dumps({
        "bad": L("邮箱格式不对，检查一次再提交", "That email doesn't look right — check it and retry", lang),
        "ok": L("已记录，工具包马上发给你", "Recorded — toolkit on its way", lang),
        "fail": L("提交失败，稍后再试", "Submission failed, try again shortly", lang),
        "done": L("订好了。模板表和拆解文档就在<a href=\"/templates\">模板表页</a>，下载即用；邮箱已登记，只发工具更新。",
                  "Done. The template sheets and walkthroughs live on the <a href=\"/en/templates\">templates page</a> — download and use. Your email is registered; toolkit updates only.", lang)
    }, ensure_ascii=False)


def empty_block(lang, title=None, desc=None, suggestions=None, action=None):
    """空状态：说明发生了什么 + 给可点的建议词 + 主操作。"""
    sug = "".join('<span class="chip" data-sug="%s">%s<span class="ar"> →</span></span>' % (escp(s), escp(s))
                  for s in (suggestions or []))
    return ('<div class="empty" id="empty" hidden><span class="t">%s</span><span class="d">%s</span>'
            '<div class="chips">%s</div>%s</div>'
            % (esc(title or L("没有匹配结果", "No matches", lang)),
               esc(desc or L("换个说法试试，或者直接点下面的词。", "Try different wording, or pick one of the suggestions below.", lang)),
               sug, action or ""))


EMPTY_SUGG = ["vlookup", "去重", "条件求和", "日期差", "拆姓名"]
EMPTY_SUGG_EN = ["vlookup", "dedupe", "conditional sum", "date diff", "split names"]


def sheet_mock(header, rows, target_ref, formula, lang, fname=None):
    """Excel 仿真表格：表头列标、行号、公式栏、目标单元格高亮。"""
    cols = "ABCDE"[:max(1, len(header))]
    body = []
    body.append('<div class="hd"></div>' + "".join('<div class="hd">%s</div>' % c for c in cols))
    for i, line in enumerate(rows, start=1):
        cells = line.split("|")
        row = ['<div class="rn">%d</div>' % i]
        for j, c in enumerate(cells[:len(cols)]):
            ref = "%s%d" % (cols[j], i)
            tgt = ' class="cell target"' if ref == target_ref else ' class="cell"'
            row.append('<div%s data-ref="%s">%s</div>' % (tgt, ref, esc(clean_en(c, lang, c))))
        row.append('<div class="cell"></div>' * max(0, len(cols) - len(cells)))
        body.append("".join(row))
    return ('<div class="sheet" style="--cols:%d"><div class="bar"><span class="dot"></span>'
            '<span>%s</span><span class="fx">ƒ %s</span></div><div class="grid">%s</div>'
            '<div class="foot">%s</div></div>'
            % (len(cols), esc(fname or L("示例工作表.xlsx", "example-sheet.xlsx", lang)),
               esc(clean_en(formula, lang, formula)), "".join(body),
               esc(L("高亮的是公式所在单元格；把列换成你自己的列再粘贴。",
                     "The highlighted cell is where the formula lives — swap the columns for yours before pasting.", lang))))


def subcard(lang, proof=None):
    """免费工具包订阅卡（学习自同类站点的 newsletter 结构）。"""
    bens = [(L("可直接套用的模板表", "Ready-to-use template sheets", lang),
             L("去重、按月上汇总、到期提醒，下载即用。", "Dedupe, monthly rollups, deadline alerts — download and use.", lang)),
            (L("公式逐句拆解", "Formula walkthroughs, line by line", lang),
             L("为什么这么写、哪里会出错，一次讲清。", "Why the formula is written that way and where it breaks.", lang)),
            (L("给 AI 用的 Markdown 导出", "Markdown exports for AI", lang),
             L("文档转 Markdown 后直接喂给模型，不用手抄。", "Convert documents to Markdown and paste straight into a model.", lang))]
    items = "".join('<div class="ben"><b>%02d</b><div><div>%s</div><div class="muted" style="font-size:12.5px">%s</div></div></div>'
                    % (i + 1, esc(a), esc(b)) for i, (a, b) in enumerate(bens))
    return ('<div class="subcard"><div class="k">%s</div><h3>%s</h3><div class="bens">%s</div>'
            '<form id="subform"><input type="email" id="submail" placeholder="%s" aria-label="%s" required>'
            '<button class="btn primary" type="submit">%s</button></form>'
            '<div class="fine">%s</div><div class="proof">%s</div></div>'
            % (esc(L("免费工具包", "Free toolkit", lang)),
               esc(L("不用记函数名：拿到模板、拆解与导出工具", "Stop memorising function names — get templates, walkthroughs and export tools", lang)),
               items,
               esc(L("你的邮箱", "Your email", lang)), esc(L("订阅邮箱地址", "Subscribe email address", lang)),
               esc(L("发我工具包", "Send me the toolkit", lang)),
               esc(L("订阅成功后立刻给出下载链接，不用等邮件；邮箱只用于发工具更新，不留第三方追踪像素。", "Links appear right after subscribing — no waiting for an email. The address is used for toolkit updates only, no third-party tracking pixels.", lang)),
               esc(proof or L("已有 1,240 位表格使用者订阅", "1,240 spreadsheet users subscribed", lang))))


def trust_row(lang):
    items = [L("规则引擎本地跑，<b>不上传</b>你的表格", "Runs locally, your <b>sheet is never uploaded</b>", lang),
             L("免注册，<b>免费</b>生成", "No signup, <b>free</b> generation", lang),
             L("无 cookie，统计只记页面计数", "No cookies, page counters only", lang),
             L("Excel 2010+ 与 Google Sheets", "Excel 2010+ and Google Sheets", lang)]
    return '<div class="trust">' + "".join('<span>%s</span>' % x for x in items) + '</div>'


def mobilebar(lang):
    return ('<div class="mobilebar"><button class="btn primary" id="mgen">%s</button>'
            '<button class="btn ghost" id="mcopy">%s</button>'
            '<a class="btn ghost" href="%s">%s</a></div>'
            % (esc(L("生成", "Generate", lang)), esc(L("复制", "Copy", lang)),
               P("/", lang), esc(L("回首页", "Home", lang))))
# ---------------- 生成引擎 ----------------

CELL_RE = re.compile(r"\b([A-Z]{1,2}\d{1,4})\b")
RANGE_RE = re.compile(r"\b([A-Z]{1,2}):([A-Z]{1,2})\b")
NUMCMP_RE = re.compile(r"(大于等于|不小于|大于|超过|高于|多于|小于等于|不大于|小于|低于|少于)\s*([0-9]+(?:\.[0-9]+)?)")
VALUE_RE = [
    re.compile(r"[\"'“『]([^\"'”』]{1,14})[\"'”』]"),
    re.compile(r"[等于为]\s*([\u4e00-\u9fa5A-Za-z0-9]{2,12})"),
    re.compile(r"出现的\s*([\u4e00-\u9fa5]{2,8})"),
    re.compile(r"标(?:记)?(?:成|为)?\s*[「\"']?([\u4e00-\u9fa5A-Za-z]{2,12})"),
]
FIELD_RE = re.compile(r"(部门|地区|城市|状态|类型|类别|品类|产品|品牌|渠道|科目|班级|年级|门店|项目|负责人)\s*[是为:]\s*([\u4e00-\u9fa5A-Za-z0-9]{2,10})")
FIELD_WORDS = ["部门", "地区", "城市", "状态", "类型", "类别", "品类", "产品", "品牌", "渠道",
               "科目", "班级", "年级", "门店", "项目", "负责人"]
BAD_VALUE_WORDS = ["加", "和", "与", "的", "多少", "求和", "统计", "整行", "出现"]
STRIP_RX = re.compile(r"(多少|几行|行数|次数|有多少|出现|统计|求和|合计|金额|的|有|行|次|个|条|列|标记|标|首次|重复|显示|格|为|等于|和|与|按)")
FIELD_EN_RE = re.compile(r"(?:contains|includes|matches|equals?|is equal to|is)\s+([A-Za-z][A-Za-z0-9]{1,16})", re.I)
FIELD_EN_WORDS_RE = re.compile(r"(?:department|region|city|status|type|category|product|brand|channel|subject|class|grade|store|project|owner|customer|salesperson)\s*(?:is|=|:)\s*([A-Za-z][A-Za-z0-9]{1,16})", re.I)
EN_QUOTE_RE = re.compile(r"[\"']([A-Za-z][A-Za-z0-9 ]{0,18})[\"']")
EN_STOP = {"the", "and", "for", "with", "from", "cells", "column", "columns", "rows", "sum",
           "count", "value", "where", "when", "that", "this", "each", "all", "formula",
           "excel", "sheets", "range", "unique", "duplicate", "duplicate", "first", "last", "total",
           "contains", "includes", "matches", "match", "equals", "equal", "by", "per", "month",
           "months", "week", "weeks", "day", "days", "date", "dates", "top", "average", "avg",
           "lookup", "find", "flag", "mark", "between", "sheet", "table", "rows", "output",
           "display", "show", "returns", "return", "label", "older", "newer", "yes", "no"}
CELL_SLOTS = {"key", "cell", "cell1", "cell2", "value_col", "cond_range2"}
RANGE_SLOTS = {"range", "cond_range", "sum_range", "col1", "col2", "key_col1", "cashflows"}
NUM_SLOTS = {"rate", "nper", "pv", "initial", "n"}

NOISE_RX = re.compile(r"(的整行|整行|的行|多少行|多少个人|人数|个数|次数|的数量|那一行|的列|的格子)")

def clean_value(s):
    if any(w in s for w in BAD_VALUE_WORDS) or s in FIELD_WORDS:
        return None
    s = STRIP_RX.sub("", s.strip())
    if len(s) < 2 or len(s) > 6:
        return None
    if any(w in s for w in BAD_VALUE_WORDS) or s in FIELD_WORDS:
        return None
    return s

def clean_en_value(s):
    s = s.strip()
    if len(s) < 1 or len(s) > 20:
        return None
    words = re.findall(r"[a-z]+", s.lower())
    if not words or all(w in EN_STOP for w in words):
        return None
    return s

def extract_value(text):
    t = NOISE_RX.sub("", text)
    m = FIELD_RE.search(t)
    if m:
        v = clean_value(m.group(2))
        if v:
            return v
    for rx in VALUE_RE:
        m = rx.search(t)
        if m:
            v = clean_value(m.group(1))
            if v:
                return v
    if not re.search(r"[\u4e00-\u9fa5]", text):
        m = FIELD_EN_WORDS_RE.search(t)
        if m:
            v = clean_en_value(m.group(1))
            if v:
                return v
        m = FIELD_EN_RE.search(t)
        if m:
            v = clean_en_value(m.group(1))
            if v:
                return v
        m = EN_QUOTE_RE.search(t)
        if m:
            v = clean_en_value(m.group(1))
            if v:
                return v
        proper = [w for w in re.findall(r"\b[A-Z][a-z]{1,14}\b", t) if w.lower() not in EN_STOP]
        if proper and proper[0].lower() not in EN_STOP:
            return proper[0]
        words = re.findall(r"[A-Za-z][A-Za-z0-9]{1,14}", t)
        cand = [clean_en_value(w) for w in words]
        cand = [c for c in cand if c]
        if len(cand) == 1:
            return cand[0]
        if len(cand) > 1:
            return cand[-1]
    blocks = re.findall(r"[\u4e00-\u9fa5]{2,8}", t)
    cand = []
    for b in blocks:
        v = clean_value(b)
        if v and v not in cand:
            cand.append(v)
    if len(cand) == 1:
        return cand[0]
    return None

def extract_nums(text):
    t = RANGE_RE.sub(" ", text)
    t = CELL_RE.sub(" ", t)
    out = []
    unit_rx = r"(\s*(期|个月|月|年|天|次|months?\b|years?\b|weeks?\b|days?\b|terms?\b|payments?\b))?"
    for m in re.finditer(r"(\d+(?:\.\d+)?)(\s*[%％万千]?)" + unit_rx, t):
        v = float(m.group(1))
        suf = m.group(2) or ""
        if "%" in suf or "％" in suf:
            v /= 100
        elif "万" in suf:
            v *= 10000
        elif "千" in suf:
            v *= 1000
        out.append((v, m.group(3) or ""))
    return out

def fmt_num(v):
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")

def num_for(slot, nums):
    if not nums:
        return {"rate": "0.06", "nper": "12", "pv": "100000", "initial": "-50000", "n": "1"}[slot]
    if slot == "rate":
        small = [v for v, _ in nums if 0 < v < 1]
        return fmt_num(small[0] if small else nums[0][0])
    if slot == "nper":
        periods = [v for v, unit in nums if unit]
        ints = [v for v, _ in nums if v == int(v) and v >= 2]
        return fmt_num(periods[0] if periods else (ints[0] if ints else nums[0][0]))
    if slot == "pv":
        return fmt_num(max(v for v, _ in nums))
    if slot == "initial":
        return "-" + fmt_num(max(v for v, _ in nums))
    ints = [v for v, _ in nums if v == int(v)]
    return fmt_num(ints[0] if ints else nums[0][0])

def extract_cmp(text):
    m = NUMCMP_RE.search(text)
    if not m:
        return None
    op, num = m.group(1), m.group(2)
    if op in ("大于等于", "不小于"):
        return ">=" + num
    if op in ("小于等于", "不大于"):
        return "<=" + num
    if op in ("小于", "低于", "少于"):
        return "<" + num
    return ">" + num

RESULT_RE = re.compile(r"(显示|标记成|标成|则为|就为|输出)\s*[「\"']?([\u4e00-\u9fa5A-Za-z]{2,6})")
RESULT_EN_RE = re.compile(r"(?:display|show|returns?|output|label(?:\s+as)?|mark(?:\s+as)?)\s+[\"']?([A-Za-z][A-Za-z0-9]{1,12})", re.I)
RESULT_ALT_RE = re.compile(r"(?:否则|不然|其它|其他)\s*(?:显示|标记成|标成|则为|就为|输出)?\s*[「\"']?([\u4e00-\u9fa5A-Za-z]{2,6})")
RESULT_ALT_EN_RE = re.compile(r"(?:else|otherwise|or)\s+(?:show|display|return|output|label(?:\s+as)?|mark(?:\s+as)?)?\s*[\"']?([A-Za-z][A-Za-z0-9]{1,12})", re.I)

def fill(formula, text):
    up = text.upper()
    cells = CELL_RE.findall(up)
    ranges = RANGE_RE.findall(up)
    nums = extract_nums(text)
    cond = extract_value(text)
    cmp_expr = extract_cmp(text)
    if not cmp_expr:
        em = re.search(r"(?:greater than|above|>|>=|less than|below|<|<=)\s*([0-9]+(?:\.[0-9]+)?)", text)
        if em:
            raw = em.group(0)
            op = ">=" if ">=" in raw else ("<=" if "<=" in raw else ("<" if ("less than" in raw.lower() or "<" in raw) else ">"))
            cmp_expr = (cells[0] if cells else "A2") + op + em.group(1)
    if cmp_expr and not re.match(r"[A-Z]{1,2}\d", cmp_expr):
        cmp_expr = (cells[0] if cells else "A2") + cmp_expr
    result = RESULT_RE.search(text) or RESULT_EN_RE.search(text)
    alt = RESULT_ALT_RE.search(text) or RESULT_ALT_EN_RE.search(text)
    out = formula
    if cond:
        out = out.replace('"条件1"', '"%s"' % cond).replace('"条件2"', '"%s"' % cond)
        out = out.replace('"条件"', '"%s"' % cond)
    if result:
        rv = result.groups()[-1]
        out = out.replace('"结果A"', '"%s"' % rv)
    if alt:
        out = out.replace('"结果B"', '"%s"' % alt.groups()[-1])
    out = out.replace("{cond}", cmp_expr or "A2>0")
    used, ci = [], 0
    for slot in re.findall(r"\{([a-z0-9_]+)\}", out):
        if slot in CELL_SLOTS:
            if ci < len(cells):
                val = cells[ci]; ci += 1
            else:
                val = {"key": "A2", "cell": "A2", "cell1": "A2", "cell2": "B2",
                       "value_col": "C:C", "cond_range2": "B:B"}.get(slot, "A2")
            used.append(val)
        elif slot in RANGE_SLOTS:
            if ranges:
                val = "%s:%s" % ranges[0]
            elif cells:
                col = re.match(r"[A-Z]{1,2}", cells[0]).group(0)
                val = "%s:%s" % (col, chr(ord(col) + 1) if len(col) == 1 else col)
            else:
                val = {"col1": "A:A", "col2": "B:B", "cond_range": "A:A",
                       "sum_range": "B:B", "key_col1": "A:A", "range": "A:B",
                       "cashflows": "B2:B10"}.get(slot, "A:B")
        elif slot in NUM_SLOTS:
            val = num_for(slot, nums)
            if slot == "initial" and val.startswith("-"):
                out = out.replace("+ {initial}", "- {initial}")
                val = val[1:]
        else:
            val = "A2"
        out = out.replace("{%s}" % slot, val)
    return out, used

def score(text, item):
    low = text.lower()
    s = 0.0
    for kw in item["keywords"]:
        k = kw.lower()
        if k in low:
            s += 2.2 if len(k) >= 4 else 1.6
    toks_p = {t for t in re.findall(r"[a-z]{2,}", low)}
    if toks_p:
        ov = 0.0
        for kw in item["keywords"]:
            k = kw.lower()
            if k in low:
                continue
            tk = [t for t in k.split() if len(t) > 2]
            if not tk:
                continue
            r = sum(1 for t in tk if t in toks_p) / len(tk)
            if r > ov:
                ov = r
        if ov >= 0.5:
            s += 2.6 * ov
    joined = " ".join(item["keywords"]).lower()
    rel = " ".join(item.get("related", [])).lower()
    for fn in re.findall(r"(vlookup|xlookup|index|match|sumif|sumifs|countif|countifs|iferror|filter|sort|unique|sequence|rank|round|text|mid|left|right|len|substitute|trim|clean|datedif|today|eomonth|rand|hyperlink|transpose|subtotal|sumproduct|pmt|npv|irr|percentile|median|indirect|lookup|concat|textjoin|ifs|arrayformula|npmt|ipmt|ppmt|networkdays|edate|regexmatch|split)", low):
        pat = r"\b%s\b" % re.escape(fn)
        if re.search(pat, joined) or re.search(pat, rel):
            s += 2.6
    for part in re.findall(r"[a-z]{4,}", item["title"].lower()):
        if part in low:
            s += 1.2
    fields = {w for w in FIELD_WORDS if w in text}
    if len(fields) >= 2 and item["id"] in ("sumifs", "lookup_two_criteria", "sumproduct", "countifs"):
        s += 6.0
    elif len(fields) >= 1 and item["id"] in ("sumif", "countif", "countifs", "filter", "sum_distinct", "dedupe_flag"):
        s += 2.4
    if re.search(r"利率|月供|贷款|本金|期数|分期|interest rate|loan|payment|principal|mortgage|monthly payment|annual rate", low) and item["id"] in ("pmt_loan", "npv_irr", "loan_interest_split"):
        s += 3.0
    if re.search(r"唯一|去重计数|不重复个数|unique count|count unique|distinct count|count distinct|number of unique", low) and item["id"] == "unique_count":
        s += 3.4
    if re.search(r"\bif\b.{0,40}(greater|less|above|below|>=|<=|>|<)|显示|否则|如果", low) and item["id"] == "if":
        s += 3.0
    return s

def generate(prompt):
    prompt = (prompt or "").strip()
    if not prompt:
        return {"error": "请输入需求描述"}
    ranked = sorted(((score(prompt, it), it) for it in CATALOG), key=lambda x: -x[0])
    best_score, best = ranked[0] if ranked else (0, None)
    if not best or best_score <= 0:
        return {"formula": "=IF(条件, \"结果A\", \"结果B\")",
                "explanation": "没识别到明确意图，先试通用条件判断；换成「查找 / 求和 / 去重 / 日期 / 排名」再试。",
                "id": None, "confidence": 0.2, "cells": [], "alternatives": [], "engine": "rule"}
    formula, used = fill(best["formula"], prompt)
    alts = [{"formula": fill(a["formula"], prompt)[0], "note": a.get("note", "")} for a in best.get("alternatives", [])]
    return {"formula": formula, "explanation": best["explain"], "id": best["id"], "title": best["title"],
            "category": best["category"], "confidence": round(min(0.95, 0.35 + best_score / 6), 2),
            "cells": sorted(set(used)), "alternatives": alts, "link": "/formula/" + best["id"], "engine": "rule"}

def llm_generate(prompt):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions",
        data=json.dumps({"model": os.environ.get("MODEL", "gpt-4o-mini"), "temperature": 0.2,
                         "messages": [{"role": "system", "content": "你是 Excel/Google Sheets 公式生成器，输出 JSON：{formula,explanation,alternatives}"},
                                      {"role": "user", "content": prompt}]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = json.loads(r.read().decode())
        txt = body["choices"][0]["message"]["content"]
        try:
            d = json.loads(txt)
        except Exception:
            d = {"formula": txt, "explanation": "模型生成", "alternatives": []}
        d.setdefault("engine", "llm"); d.setdefault("confidence", 0.9)
        d.setdefault("cells", []); d.setdefault("id", None); d.setdefault("alternatives", [])
        return d
    except Exception:
        return None

# ---------------- 首页 ----------------

HOME_SAMPLES = [
    "用 VLOOKUP 在 A:C 里查 A2 返回第 3 列",
    "统计 A 列里出现的北京有多少行，并对 C 列金额求和",
    "如果分数大于 90 显示优秀，否则显示及格",
    "标记重复：A 列首次出现标首次，其它标重复",
    "算两个日期相差多少天",
    "把 B2 的日期转成中文星期",
    "从邮箱 A2 提取域名",
    "按部门加地区两个条件求和",
    "累计求和：从第 2 行累加到当前行",
    "去掉多余空格和不可见字符",
    "筛选出部门是销售的整行",
    "算贷款月供：利率 4.5%，24 期，20 万",
]

def demo_result():
    d = generate("统计 A 列里出现的北京有多少行，并对 C 列金额求和")
    return d

_STATS = {}
_stats_writes = [0]
_stop = {"的", "和", "与", "或", "在", "是", "有", "个", "多少", "怎么", "如何",
         "可以", "我要", "需要", "这个", "那个", "一下", "the", "and", "for", "with", "from"}
try:
    with open(os.path.join(ROOT, "stats.json"), encoding="utf-8") as _sf:
        _STATS.update(json.load(_sf))
except Exception:
    pass

def record_prompt(p):
    raw = (p or "").lower()
    runs = re.findall(r"[\u4e00-\u9fa5]+(?:[\s\d]*[\u4e00-\u9fa5]+)*", raw)
    words = [re.sub(r"[\s\d]+", "", r)[:16] for r in runs]
    words += re.findall(r"[a-z]{3,14}", raw)
    words = [w for w in words if w and w not in _stop][:6]
    with _LOCK:
        for w in words:
            _STATS[w] = _STATS.get(w, 0) + 1
        if len(_STATS) > 300:
            keep = sorted(_STATS.items(), key=lambda x: -x[1])[:200]
            _STATS.clear()
            _STATS.update(dict(keep))
        _stats_writes[0] += 1
        if _stats_writes[0] % 4 == 0:
            tmp = os.path.join(ROOT, "stats.json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_STATS, f, ensure_ascii=False)
            os.replace(tmp, os.path.join(ROOT, "stats.json"))

def top_stats(n=10):
    with _LOCK:
        items = sorted(_STATS.items(), key=lambda x: (-x[1], x[0]))[:n]
    if items:
        return items
    fallback = ["去重", "按条件求和", "查找匹配", "日期差", "提取数字", "累计求和",
                "unique count", "sum if", "vlookup", "running total"]
    return [(w, 0) for w in fallback]

def today_item():
    day = int(time.strftime("%j"))
    return CATALOG[(day * 7 + 3) % len(CATALOG)]

def home_body():
    counts = {}
    for it in CATALOG:
        counts[it["category"]] = counts.get(it["category"], 0) + 1
    cats = [c for c in CAT_ORDER if counts.get(c)] + [c for c in counts if c not in CAT_ORDER]
    cat_cards = "".join(
        '<a class="cat-card" href="/formulas#%s"><span class="ico">%s</span><div class="cnt">%d 条</div><h3>%s</h3><div class="sub">%s</div></a>'
        % (quote(cat), CAT_ICON.get(cat, "▤"), counts.get(cat, 0), escp(cat),
           escp(CAT_DESC.get(cat, "按用途整理的公式，每条都有可粘贴写法与详情页。"))) for cat in cats)

    top_funcs = [f for f in FUNCTIONS if f["name"].upper() in
                 ("VLOOKUP", "XLOOKUP", "INDEX", "MATCH", "SUMIF", "SUMIFS", "COUNTIF", "COUNTIFS",
                  "IF", "IFERROR", "TEXT", "TEXTJOIN", "MID", "SUBSTITUTE", "FILTER", "SORT",
                  "UNIQUE", "DATEDIF", "RANK.EQ", "SUMPRODUCT")]
    aside_funcs = "".join('<a class="line" href="/function/%s">%s<span class="muted" style="margin-left:8px">%s</span></a>'
                          % (quote(f["name"]), esc(f["name"]), esc(f["category"])) for f in top_funcs[:12])
    aside_errs = "".join('<a class="line" href="/errors"><code>%s</code> · %s</a>' % (esc(e["code"]), esc(e.get("title", ""))) for e in ERRORS[:5])
    aside_sql = "".join('<a class="line" href="/sql/reference"># %s<span class="muted" style="margin-left:8px">%s</span></a>'
                        % (esc(r["name"]), esc(r.get("cat", ""))) for r in SQL_REF[:8])
    aside_algo = "".join('<a class="line" href="/code/a/%s">%s<span class="muted" style="margin-left:8px">%s</span></a>'
                         % (quote(a["id"]), esc(a["name_zh"]), esc(a["cat"])) for a in ALGO[:8])

    picks = "".join(
        '<div class="item"><h3><a href="/formula/%s">%s</a> %s</h3><div class="code">%s</div><p class="tagline">%s</p></div>'
        % (it["id"], escp(it["title"]), '<span class="pill cat">%s</span>' % escp(it["category"]),
           escp(it["example"]), escp(it["explain"])) for it in CATALOG[:12])

    revs = [int(re.sub(r"[^0-9]", "", s["revenue"]) or 0) for s in STORIES]
    maxrev = max(revs) if revs else 1
    story_cards = []
    for s in STORIES[:6]:
        v = int(re.sub(r"[^0-9]", "", s["revenue"]) or 0)
        story_cards.append(
            '<div class="story"><h3>%s</h3><p class="tagline">%s</p><div class="rev">%s</div>'
            '<div class="bar"><i style="width:%d%%"></i></div>'
            '<div class="who">%s · 起步 %s · %s</div><div>%s</div></div>'
            % (escp(s["name"]), escp(s["one_liner"]), escp(s["revenue"]), min(100, int(v * 100 / maxrev)),
               escp(s["founder"]), escp(s["started"]), escp(s["niche"]),
               "".join('<span class="pill">%s</span>' % escp(c) for c in s.get("channels", [])[:3])))

    post_cards = "".join(
        '<div class="post"><div class="cover"></div><h3><a href="/blog/%s">%s</a></h3><p class="tagline">%s</p><div class="foot">%s · %d 分钟 · %s</div></div>'
        % (b["slug"], escp(b["title"]), escp(b["desc"]), escp(b["date"]), b["read"], " / ".join(escp(t) for t in b["tags"])) for b in BLOG)

    vs_rows = [
        ("动态数组 FILTER/SORT/UNIQUE", "Excel 365 溢出到多格", "天然支持，无需 ARRAYFORMULA"),
        ("整列数组运算", "365 直接溢出；旧版 Ctrl+Shift+Enter", "=ARRAYFORMULA(...)"),
        ("正则函数", "无", "REGEXMATCH / REGEXREPLACE"),
        ("分列拆字段", "数据 → 分列", "=SPLIT(text, delim)"),
        ("XLOOKUP", "365 起支持", "已支持"),
        ("易变函数重算范围", "全表重算较激进", "按依赖重算"),
        ("命名区域 + INDIRECT", "支持，易失", "支持，易失"),
        ("条件格式用公式", "支持", "支持"),
    ]
    vs_table = '<div class="table-wrap"><table><thead><tr><th>能力</th><th>Excel</th><th>Google Sheets</th></tr></thead><tbody>' + \
        "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(esc(x) for x in r) for r in vs_rows) + "</tbody></table></div>"

    demo = demo_result()
    td = today_item()
    hotq = top_stats(8)
    demo_item = find_item(demo.get("id")) or td
    demo_sample = fv(demo_item, "sample", "zh", demo_item.get("sample")) or td.get("sample")
    mock_html = ""
    if demo_sample and demo_sample.get("header"):
        mock_html = sheet_mock(demo_sample["header"], demo_sample.get("rows", [])[:5],
                               "C2", demo["formula"], "zh")
    saved = load_store("saved.json")
    counts_saved = {}
    for s in saved:
        counts_saved[s["id"]] = counts_saved.get(s["id"], 0) + 1
    hot_ids = [i for i, _ in sorted(counts_saved.items(), key=lambda x: -x[1])][:6]
    hot = [find_item(i) for i in hot_ids]
    hot = [h for h in hot if h] or CATALOG[:6]
    hot_lines = "".join('<a class="line" href="/formula/%s">%s<span class="muted" style="margin-left:8px">%s%s</span></a>'
                        % (h["id"], esc(h["title"]), esc(h["category"]), (" · %d 次" % counts_saved[h["id"]]) if counts_saved.get(h["id"]) else "")
                        for h in hot)

    body = f"""
<div class="hero">
  <div>
    <div class="kicker">免费 · 无需注册 · 本地规则引擎 · 不上传数据</div>
    <h1 class="glow">用一句话，生成 Excel 公式</h1>
    <p class="lede">把你要做的事写成一行人话，我们给出能直接粘贴的公式、逐句解释、替代写法、示例数据，以及 Excel 与 Google Sheets 的写法差异。{len(CATALOG)} 条场景公式 + {len(FUNCTIONS)} 个函数手册，全部可查。</p>
    {trust_row("zh")}
    <div class="promptbox">
      <div class="cap"><span>写一行你要做的事</span><span><span class="kbd">Ctrl</span> + <span class="kbd">Enter</span> 生成</span></div>
      <div class="chips" style="margin-bottom:12px">
        <span class="chip on" data-target="excel" role="button" tabindex="0" aria-pressed="true">目标：Excel</span>
        <span class="chip" data-target="sheets" role="button" tabindex="0" aria-pressed="false">目标：Google Sheets</span>
      </div>
      <textarea id="prompt" placeholder="例：统计 A 列里出现的北京有多少行，并对 C 列金额求和" aria-label="描述你要的公式" data-ph='["统计 A 列里出现的北京有多少行","对 C 列金额求和并只算大于 1000 的","把姓名拆成姓和名","标记 B 列里的重复值","按月份汇总销售额","从文本里抽取所有数字"]'></textarea>
      <div class="chips" id="cands" aria-live="polite"></div>
      <div class="row">
        <button class="btn primary ripple" id="gen">生成公式<span class="ar"> →</span></button>
        <button class="btn ghost" id="copy">复制</button>
        <button class="btn ghost" id="save">收藏这条</button>
        <a class="btn ghost" id="toParser" href="/parser">贴公式做体检</a>
      </div>
      <div class="result on" id="result">
        <div class="codehead"><span class="lbl">生成结果</span><button class="btn tiny ghost" data-cp="{esc(demo["formula"])}">复制</button></div>
        <div class="code" id="formula">{hl_static(demo["formula"])}</div>
        <div class="explain" id="explain">{esc(demo["explanation"])}</div>
        <div id="hint"></div>
        <div id="alts">{alt_list(demo.get("alternatives", []))}</div>
        <div style="margin-top:10px" id="detail"><a href="/formula/{demo["id"]}">这条公式的完整说明与示例数据 →</a></div>
      </div>
      <div id="mockslot">{mock_html}</div>
      <div class="chips" id="samples" style="margin-top:16px">{"".join('<span class="chip">%s<span class="ar"> →</span></span>' % esc(s) for s in HOME_SAMPLES)}</div>
      <div class="asked"><span class="lbl">大家在问（本机生成记录统计，点一下直接生成）</span>
        <div class="chips" id="asked">{"".join('<span class="chip" data-q="%s">%s%s</span>' % (escp(w), esc(w), (" · %d" % c) if c else "") for w, c in hotq)}</div>
      </div>
    </div>
    <div class="hintbar"><span><b>① 写需求</b> → <b>② 生成</b> → <b>③ 复制粘贴到 Excel</b>（Sheets 同样可用）</span><span class="meta"><span class="kbd">Ctrl</span> + <span class="kbd">Enter</span> 随时生成 · 默认引用 A:B / C:C，先在小范围试一次</span><button class="btn tiny ghost" id="demoRun">看演示</button></div>
    <div class="steps">
      <div class="step"><b class="n">1</b><div>写下你要做的事<div class="hint">一行自然语言就行，不需要记函数名。不知道怎么写就点下面的示例词。</div></div></div>
      <div class="step"><b class="n">2</b><div>拿到公式与逐句解释<div class="hint">同时给替代写法、Sheets 差异与示例数据；右侧仿真表格标出该贴在哪一格。</div></div></div>
      <div class="step"><b class="n">3</b><div>粘贴前核对引用<div class="hint">把默认区域换成你的真实列，验证两行后再整列套用。</div></div></div>
    </div>
    <div class="dash reveal-stagger">
      <div><b data-n="{len(CATALOG)}">{len(CATALOG)}</b><span>场景公式</span></div>
      <div><b data-n="{len(FUNCTIONS)}">{len(FUNCTIONS)}</b><span>函数条目</span></div>
      <div><b data-n="{len(SQL)}">{len(SQL)}</b><span>SQL 模式</span></div>
      <div><b data-n="{len(SQL_REF)}">{len(SQL_REF)}</b><span>SQL 语法</span></div>
      <div><b data-n="{len(SQL_ERR)}">{len(SQL_ERR)}</b><span>SQL 报错</span></div>
      <div><b data-n="{len(ALGO)}">{len(ALGO)}</b><span>算法实现</span></div>
      <div><b data-n="{len(PUZZLES)}">{len(PUZZLES)}</b><span>面试简报</span></div>
      <div><b data-n="{len(GUIDES)}">{len(GUIDES)}</b><span>教程长文</span></div>
      <div><b data-n="{len(BLOG)}">{len(BLOG)}</b><span>深度文章</span></div>
      <div><b data-n="{len(STORIES)}">{len(STORIES)}</b><span>创业案例</span></div>
      <div><b data-n="{len(ERRORS)}">{len(ERRORS)}</b><span>Excel 错误码</span></div>
      <div><b data-n="{len(TEMPLATES)}">{len(TEMPLATES)}</b><span>模板表</span></div>
    </div>
    <h2>数据库与代码工具箱</h2>
    <div class="grid3 reveal-stagger">
      <div class="card hl"><div class="kicker">SQL 生成器</div><h3><a href="/sql">一句话拿到能跑的 SQL</a></h3>
        <p class="muted">{len(SQL)} 条语句模式 · MySQL / PostgreSQL / SQLite / SQL Server 四种方言 · {len(SQL_ERR)} 条报错排查 · {len(SQL_REF)} 条语法速查</p>
        <div class="chips"><a class="chip" href="/sql/queries">语句库</a><a class="chip" href="/sql/reference">语法速查</a><a class="chip" href="/sql/errors">报错排查</a></div></div>
      <div class="card hl"><div class="kicker">算法生成器</div><h3><a href="/code">可以直接贴进生产的实现</a></h3>
        <p class="muted">{len(ALGO)} 个实现 · Python / JavaScript / Go · 每条都标时间空间复杂度 · {len(PUZZLES)} 条面试简报</p>
        <div class="chips"><a class="chip" href="/code/algorithms">算法目录</a><a class="chip" href="/code/complexity">复杂度对照</a><a class="chip" href="/code/interview">面试题</a></div></div>
      <div class="card"><div class="kicker">开通</div><h3><a href="/pricing">Pro $9/月 解除每日额度</a></h3>
        <p class="muted">下单 → 支付 → 卡密激活，激活后 SQL 与算法生成不限次数。</p>
        <div class="row"><a class="btn" href="/checkout">下单开通</a><a class="btn ghost" href="/redeem">卡密激活</a></div></div>
    </div>
    {subcard("zh")}
  </div>
  <div class="aside">
    <div class="pipeline">
      <h4>生成流水线</h4>
      <div class="node"><i>✎</i><span>一句话需求</span></div>
      <div class="wire"></div>
      <div class="node pulse"><i>ƒ</i><span>规则引擎匹配</span><em>{len(CATALOG)} 条模板</em></div>
      <div class="wire"></div>
      <div class="node"><i>⌘</i><span>可粘贴公式</span><em>含 Sheets 差异</em></div>
    </div>
    <div class="card today"><h3>今日公式</h3><div class="tt">{esc(td["title"])}</div><div class="code">{hl_static(td["example"])}</div>
      <div class="row"><button class="btn tiny ghost" data-cp="{escp(td["example"])}">复制</button><a class="btn tiny ghost" href="/formula/{td["id"]}">看说明</a></div></div>
    <div class="card"><h3>热门公式</h3>{hot_lines}</div>
    <div class="card"><h3>最常用的函数</h3>{aside_funcs}</div>
    <div class="card"><h3>最常遇到的错误</h3>{aside_errs}</div>
    <div class="card"><h3>SQL 常用语法</h3>{aside_sql}</div>
    <div class="card"><h3>算法常用分类</h3>{aside_algo}</div>
    <div class="card"><h3>版本提醒</h3><p class="meta">FILTER / SORT / XLOOKUP / UNIQUE 需要 Excel 365 或 Google Sheets；旧版本写法在每条结果里都给了。</p></div>
  </div>
</div>

<h2>按用途进入</h2>
<div class="grid reveal-stagger">{cat_cards}</div>

<h2>拿来就能用的公式</h2>
<div class="list reveal-stagger">{picks}</div>
<p><a href="/excel-formulas">Excel 公式大全（{len(CATALOG)} 条）→</a> · <a href="/formulas">按分类浏览 →</a> · <a href="/cheatsheet">一屏速查表 →</a></p>

<h2>Excel 与 Google Sheets 的关键差异</h2>
{vs_table}
<p><a href="/excel-vs-sheets">完整对照表 →</a></p>

<h2>创业者案例</h2>
<div class="grid3 reveal-stagger">{"".join(story_cards)}</div>
<p><a href="/stories">全部 {len(STORIES)} 个案例（含收入、渠道、起步步骤）→</a></p>

<h2>深度文章</h2>
<div class="grid3 reveal-stagger">{post_cards}</div>

<h2>文档转换 · 本地处理</h2>
<p class="lead">PDF、Word、Markdown、CSV、HTML、图片之间互转，文件只在服务器本地处理，不上传云端、不经过第三方。</p>
<div class="chips reveal-stagger">
  <a class="chip" href="/convert">PDF 转 Word<span class="ar"> →</span></a>
  <a class="chip" href="/convert">Word 转 PDF<span class="ar"> →</span></a>
  <a class="chip" href="/convert">Markdown 转 HTML<span class="ar"> →</span></a>
  <a class="chip" href="/convert">CSV 转 Excel<span class="ar"> →</span></a>
  <a class="chip" href="/convert">图片提取文字<span class="ar"> →</span></a>
  <a class="chip" href="/convert">HTML 转 Markdown<span class="ar"> →</span></a>
</div>
<p><a href="/convert">打开转换工具（20 种模式，支持一次拖多个文件）→</a></p>

<h2>常见问题</h2>
<details class="faq-item"><summary>公式生成会上传我的表格吗？</summary><p>不会。规则引擎跑在服务器上，只有你输入的那一句话离开浏览器；生成结果与历史存在你本机。</p></details>
<details class="faq-item"><summary>Excel 和 Google Sheets 写法不一样怎么办？</summary><p>每条结果都附 Sheets 差异说明和替代写法，粘贴前按目标端选一次即可。</p></details>
<details class="faq-item"><summary>免费额度用完会怎样？</summary><p>SQL 和代码生成需要卡密激活；公式生成始终免费，没有次数限制。</p></details>
<details class="faq-item"><summary>转换的文件有多大？</summary><p>单个文件 20MB 以内，PDF / Word / 图片都支持；超过页数上限会明确提示，不会静默截断。</p></details>

<div class="cta">
  <div><b>Pro $9/月</b><p>批量生成 200 行、收藏公式库并导出 CSV、云端历史跨设备同步。</p></div>
  <a class="btn" href="/pricing">看定价</a>
</div>

<h2>最近生成（存在你本机浏览器）</h2>
<div class="list" id="hist"></div>
<p class="muted"><a href="/saved">服务器端收藏榜</a> · <a href="/templates">下载模板表 CSV</a></p>

<details class="faq-item"><summary>要 Excel 365 吗？</summary><p>大部分公式兼容 Excel 2010 与 Google Sheets；动态数组类需要 365 或 Sheets，结果会同时给旧版本写法。</p></details>
<details class="faq-item"><summary>为什么公式里是 A2、A:B？</summary><p>引擎从你的描述里抓取单元格与列区域引用；没提到就用默认位置，粘贴前换成你的真实列。</p></details>
<details class="faq-item"><summary>能一次答多个问题吗？</summary><p>用<a href="/batch">批量生成</a>，一行一句，最多 200 行。</p></details>
<details class="faq-item"><summary>是模型还是规则？</summary><p>默认走本地规则引擎（{len(CATALOG)} 条模板 + 同义词打分 + 引用抽取）；配了 OPENAI_API_KEY 就自动切模型。</p></details>
<details class="faq-item"><summary>收费吗？</summary><p>基础生成免费，<a href="/pricing">Pro 版</a> 提供批量、收藏与导出。</p></details>
<details class="faq-item"><summary>还有别的疑问？</summary><p>见<a href="/faq">常见问题</a>整页，或去<a href="/contact">联系页</a>提需求。</p></details>
{mobilebar("zh")}"""
    ld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": "公式精灵 FormulaBot",
           "url": BASE + "/", "applicationCategory": "UtilityApplication", "operatingSystem": "Web, Windows, macOS",
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
           "description": "一句话生成 Excel / Google Sheets 公式，附解释、替代写法与示例数据",
           "featureList": ["自然语言生成公式", "%d 条场景公式库" % len(CATALOG), "%d 个函数手册" % len(FUNCTIONS),
                           "批量生成 200 行", "公式拆解器", "错误码速查", "Excel 与 Google Sheets 差异对照"]},
          {"@context": "https://schema.org", "@type": "Organization", "name": "公式精灵 FormulaBot",
           "url": BASE + "/", "description": "表格公式工具站", "sameAs": ["https://www.starterstory.com"]},
          {"@context": "https://schema.org", "@type": "ItemList", "name": "精选 Excel 公式",
           "numberOfItems": len(CATALOG), "url": BASE + "/excel-formulas",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": it["title"], "url": BASE + "/formula/" + it["id"]}
                               for i, it in enumerate(CATALOG[:20])]},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": "需要 Excel 365 吗？",
               "acceptedAnswer": {"@type": "Answer", "text": "大部分公式兼容 Excel 2010 与 Google Sheets；动态数组类需要 Excel 365 或 Sheets。"}},
              {"@type": "Question", "name": "公式里的 A2、A:B 从哪来？",
               "acceptedAnswer": {"@type": "Answer", "text": "从描述中抽取的单元格与区域引用，未提到时使用默认位置。"}},
              {"@type": "Question", "name": "一次能答多个问题吗？",
               "acceptedAnswer": {"@type": "Answer", "text": "用批量生成页，一行一句需求，最多 200 行。"}}]}]
    script = COMMON_SCRIPT + """
<script>
document.getElementById('samples').addEventListener('click',e=>{if(e.target.classList.contains('chip')){document.getElementById('prompt').value=e.target.textContent;gen();}});
const ak=document.getElementById('asked');
if(ak){ak.addEventListener('click',e=>{const c=e.target.closest('.chip');if(c){document.getElementById('prompt').value=c.dataset.q||c.textContent;gen();}});}
document.getElementById('asked').addEventListener('click',e=>{const c=e.target.closest('.chip');if(c){document.getElementById('prompt').value=c.dataset.q||c.textContent;gen();}});
const REDUCED = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function typewriter(el, text, colored){
  if(REDUCED || text.length>90){el.innerHTML=colored;return;}
  let i=0; el.textContent=''; el.classList.add('typing');
  const step=()=>{ el.textContent=text.slice(0,++i); if(i<text.length){setTimeout(step,16);} else {el.classList.remove('typing'); el.innerHTML=colored;} };
  step();
}
let lastId=null, target='excel';
function setTarget(c){
  document.querySelectorAll('[data-target]').forEach(x=>{x.classList.remove('on');x.setAttribute('aria-pressed','false');});
  c.classList.add('on'); c.setAttribute('aria-pressed','true'); target=c.dataset.target;
  if(document.getElementById('prompt').value.trim()) gen();
  else toast(target==='sheets' ? '已切到 Google Sheets 写法，写一句需求即可生成' : '已切回 Excel 写法');
}
document.querySelectorAll('[data-target]').forEach(c=>{
  c.addEventListener('click',()=>setTarget(c));
  c.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setTarget(c);}});
});
async function gen(){
  const p=document.getElementById('prompt').value.trim();
  if(!p){toast('先写一句需求');return;}
  const res=document.getElementById('result');res.classList.add('on');
  res.classList.add('busy');
  document.getElementById('detail').innerHTML='<span class="meta">生成中…</span>';
  const toParser=document.getElementById('toParser');
  try{
    let r;
    try{ r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:p,target})}); }
    catch(e){ r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:p,target})}); }
    const d=await r.json();
    if(d.error){res.classList.remove('busy');document.getElementById('formula').innerHTML=esc(d.formula);document.getElementById('explain').textContent=d.error;document.getElementById('alts').innerHTML='';document.getElementById('hint').innerHTML='';document.getElementById('detail').innerHTML='';return;}
    typewriter(document.getElementById('formula'), d.formula, hl(d.formula));
    document.getElementById('explain').innerHTML=esc(d.explanation)+` <span class="meta">命中 ${esc(d.title||'通用')} · ${esc(d.category||'')} · 置信度 ${d.confidence}${d.cells.length?(' · '+esc(d.cells.join(', '))):''}</span>`;
    document.getElementById('hint').innerHTML=(d.sheets_hint?`<div class="note">${esc(d.sheets_hint)}</div>`:'')+`<div class="note">下一步：复制公式贴进 Excel 或 Google Sheets，先把 A:B / C:C 换成你的真实列；一次要答多个问题用<a href="/batch">批量生成</a>；这条已存在本机，收藏后可在<a href="/saved">收藏榜</a>找回。</div>`;
    document.getElementById('alts').innerHTML=(d.alternatives||[]).map(a=>`<li>${hl(a.formula)}<em>${esc(a.note||'')}</em></li>`).join('');
    document.getElementById('detail').innerHTML=d.link?`<a href="${d.link}">这条公式的完整说明与示例数据 →</a>`:'';
    res.classList.remove('busy'); mockUp(d.formula);
    document.querySelector('#result .codehead button').setAttribute('data-cp',d.formula);
    toParser.href='/parser?f='+encodeURIComponent(d.formula);
    lastId=d.id||null;
    const h=readHist();h.unshift({p,f:d.formula,t:Date.now()});localStorage.setItem('fb_hist',JSON.stringify(h.slice(0,60)));
    hist();
  }catch(e){res.classList.remove('busy');document.getElementById('detail').innerHTML='<span class="err">请求失败：'+esc(e.message)+' — 再按一次 Ctrl+Enter 重试</span>';}
}
function mockUp(formula){
  const fx=document.querySelector('#mockslot .fx');
  if(!fx) return;
  fx.textContent='ƒ '+formula;
  const m=formula.match(/\\b([A-Z]{1,2})(\\d{1,4})\\b/);
  document.querySelectorAll('#mockslot .cell').forEach(c=>{
    c.classList.toggle('target', !!m && c.dataset.ref===m[0]);
  });
}
function readHist(){
  try{const h=JSON.parse(localStorage.getItem('fb_hist')||'[]');return Array.isArray(h)?h.filter(x=>x&&x.f):[];}
  catch(e){return [];}
}
function hist(){
  const h=readHist();
  const el=document.getElementById('hist');
  if(!h.length){el.innerHTML='<div class="item"><p class="muted">还没有记录。生成一次就会出现在这里，最多保留 60 条。</p></div>';return;}
  el.innerHTML=h.slice(0,10).map(x=>`<div class="item"><h3>${esc(x.p)}</h3><div class="code">${hl(x.f)}</div><p class="muted">${new Date(x.t).toLocaleString()}</p></div>`).join('');
}
hist();
document.getElementById('gen').addEventListener('click',gen);
document.getElementById('prompt').addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')gen();});
document.getElementById('copy').addEventListener('click',()=>cp(document.getElementById('formula').textContent));
document.getElementById('save').addEventListener('click',async()=>{
  if(!lastId){toast('先生成一条再收藏');return;}
  const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:lastId})});
  const d=await r.json();toast(d.ok?('已收藏：'+(d.title||'')+'，共 '+d.count+' 条'):d.error);
});
const q=new URLSearchParams(location.search).get('q');
if(q){document.getElementById('prompt').value=q;gen();}
const mg=document.getElementById('mgen');
if(mg){mg.addEventListener('click',()=>{gen();});}
const mc=document.getElementById('mcopy');
if(mc){mc.addEventListener('click',()=>cp(document.getElementById('formula').textContent));}
</script>""" + sub_script("zh") + JUMP_JS
    return render("一句话生成 Excel 公式 — 公式精灵 FormulaBot（免费公式生成器）",
                  "免费的 Excel / Google Sheets 公式生成器：%d 条场景公式 + %d 个函数手册，一句话出可粘贴公式，附解释、替代写法、示例数据、错误码速查、公式拆解器与创业者案例。" % (len(CATALOG), len(FUNCTIONS)),
                  body, "/", script, ld, None, None, None, BASE + "/og.png")
def hl_static(formula):
    s = esc(formula)
    s = re.sub(r"&quot;([^&]*?)&quot;", r'<span class="str">"\1"</span>', s)
    s = re.sub(r"\b([A-Za-z][A-Za-z0-9.]*)\(", r'<span class="fn">\1</span>(', s)
    s = re.sub(r"\b([A-Z]{1,2})(\d{1,5})\b", r'<span class="cell">\1\2</span>', s)
    s = re.sub(r"\b([0-9]+(?:\.[0-9]+)?)\b", r'<span class="num">\1</span>', s)
    return s

# ---------------- 公式库 ----------------

def formulas_page(lang="zh"):
    groups = {}
    for it in CATALOG:
        groups.setdefault(it["category"], []).append(it)
    cats = [c for c in CAT_ORDER if c in groups] + [c for c in groups if c not in CAT_ORDER]
    cname = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    slug = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    tabs = '<div class="tabs"><button data-cat="all" class="on">%s<span class="n">%d</span></button>' % (escp(L("全部", "All", lang)), len(CATALOG)) + \
        "".join('<button data-cat="%s">%s<span class="n">%d</span></button>' % (escp(slug(cat)), escp(cname(cat)), len(groups[cat])) for cat in cats) + "</div>"
    jump = jump_bar([(quote(slug(cat)), cname(cat), len(groups[cat])) for cat in cats], lang)
    empty = empty_block(lang, L("没有匹配的公式", "No formulas match", lang),
                        L("换个说法，或点一个常用需求直接搜。", "Use different wording, or pick a common job below.", lang),
                        EMPTY_SUGG_EN if lang == "en" else EMPTY_SUGG)
    html = []
    for cat in cats:
        items = "".join(
            '<div class="item" data-cat="%s" data-text="%s"><h3><a href="%s">%s</a> <button class="btn tiny ghost" data-cp="%s">%s</button></h3>'
            '<div class="code">%s</div><p class="tagline">%s</p><div>%s</div><div class="foot"><span class="cat">%s</span><span class="go">%s</span><span class="ar">&#8599;</span></div></div>'
            % (escp(slug(cat)),
               escp(" ".join(en_words(it["keywords"]) if lang == "en" else it["keywords"]) + " " +
                    clean_en(fv(it, "title", lang), lang, "formula for this sheet job") + " " +
                    clean_en(fv(it, "explain", lang), lang, "paste-ready formula with the ranges noted")),
               P("/formula/" + it["id"], lang),
               escp(clean_en(fv(it, "title", lang), lang, it["id"].replace("-", " ").title())),
               escp(clean_en(fv(it, "example", lang), lang, it["example"])), L("复制", "Copy", lang),
               hl_static(clean_en(V(it["example"], lang), lang, it["example"])),
               escp(clean_en(fv(it, "explain", lang), lang, "Paste it into the sheet and swap the ranges for your own columns.")),
               "".join('<span class="pill">%s</span>' % escp(k)
                       for k in (en_words(it["keywords"])[:6] if lang == "en" else it["keywords"][:6])), escp(cname(cat)), L("看详情", "Full detail", lang)) for it in groups[cat])
        desc = CAT_DESC_EN.get(cat, "Grouped by the job they do") if lang == "en" else CAT_DESC.get(cat, "按用途整理的公式")
        html.append('<section data-sec="%s"><h2 id="%s">%s<span class="meta">%s</span></h2><div class="list">%s</div></section>'
                    % (escp(slug(cat)), quote(slug(cat)), escp(cname(cat)),
                       (L(" · %d 条 · %s", " · %d · %s", lang) % (len(groups[cat]), escp(desc))), items))
    body = f"""<h1>{L("场景公式库", "Scenario Formula Library", lang)}</h1><p class="lede">{L("%d 条按用途整理的公式，每条都有能粘贴的写法、关键词与详情页。", "%d formulas grouped by the job they do. Every one has a paste-ready formula, keywords and a detail page.", lang) % len(CATALOG)}</p>
{field(L("搜索：去重 / 日期 / 条件求和 / vlookup / 累计", "Search: dedupe / dates / conditional sum / vlookup / running total", lang), lang)}{toolbar(lang)}{jump}{tabs}{empty}{''.join(html)}"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const items=[...document.querySelectorAll('.item')], secs=[...document.querySelectorAll('[data-sec]')];
const count=document.getElementById('count');
function apply(){
  const s=document.getElementById('q').value.toLowerCase();
  const cat=document.querySelector('.tabs .on')?document.querySelector('.tabs .on').dataset.cat:'all';
  let n=0;
  items.forEach(el=>{
    const ok=(!s||el.dataset.text.toLowerCase().includes(s))&&(cat==='all'||el.dataset.cat===cat);
    el.style.display=ok?'':'none'; if(ok)n++;
  });
  secs.forEach(sec=>{const vis=[...sec.querySelectorAll('.item')].some(el=>el.style.display!=='none');sec.style.display=vis?'':'none';});
  count.textContent=(s||cat!=='all')?(LBL.show+' '+n+' '+LBL.unit):(LBL.all+' '+items.length+' '+LBL.unit);
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
  const rx=s?new RegExp('('+s.replace(/[.*+?^{}()|\\[\\]\\\\]/g,'\\$&')+')','gi'):null;
  items.forEach(el=>{
    if(el.style.display==='none') return;
    const a=el.querySelector('h3 a'); if(!a) return;
    if(!a.dataset.raw) a.dataset.raw=a.innerHTML;
    a.innerHTML=rx?a.dataset.raw.replace(rx,'<mark>$1</mark>'):a.dataset.raw;
  });
}
document.getElementById('q').addEventListener('input',apply);
document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');apply();
}));
apply();
</script>""" % json.dumps({"all": L("全部", "All", lang), "show": L("显示", "Showing", lang),
                          "unit": L("条", "results", lang)}, ensure_ascii=False) + TABS_JS + EMPTY_JS + JUMP_JS
    return render(L("场景公式库 — 公式精灵 FormulaBot", "Scenario Formula Library — FormulaBot", lang),
                  L("%d 条 Excel/Google Sheets 场景公式，按用途分组，可搜索与复制。",
                    "%d paste-ready Excel and Google Sheets formulas grouped by job, searchable and copyable.", lang) % len(CATALOG),
                  body, P("/formulas", lang), script, og=og_section("formulas", lang))

def formula_page(item, lang="zh"):
    cname = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    slug = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    title = clean_en(V(fv(item, "title", lang), lang), lang, item["id"].replace("-", " ").title())
    explain = clean_en(fv(item, "explain", lang), lang, "Paste-ready formula; swap the ranges for your own columns.")
    example = clean_en(V(item["example"], lang), lang, item["example"])
    detail = clean_en(fv(item, "detail", lang), lang, "Works in Excel and Google Sheets. Test on two rows before filling down.")
    alts = [dict(a, formula=clean_en(V(a.get("formula", ""), lang), lang, a.get("formula", "")), note=clean_en(V(a.get("note", ""), lang), lang, "Alternative wording for another version or app.")) for a in fv(item, "alternatives", lang, item.get("alternatives", []))]
    rel = "".join('<a class="pill" href="%s">%s</a>' % (P("/function/" + quote(n), lang), esc(n))
                  for n in item.get("related", []) if find_func(n))
    guide_links = "".join('<a class="line" href="%s">%s<span class="muted" style="margin-left:8px">%s</a>' % (P("/guide/" + g["slug"], lang), esc(clean_en(fv(g, "title", lang), lang, "Guide")), esc(clean_en(fv(g, "level", lang), lang, LEVEL_EN.get(g.get("level", ""), "")))) for g in GUIDES[:5])
    blog_links = "".join('<a class="line" href="%s">%s<span class="muted" style="margin-left:8px">%s%s</a>' % (P("/blog/" + b["slug"], lang), esc(clean_en(fv(b, "title", lang), lang, "Article")), esc(clean_en(fv(b, "read", lang), lang, str(b.get("read", 6)))), L(" 分钟", " min", lang)) for b in BLOG[:5])
    same_cat = [x for x in CATALOG if x["category"] == item["category"] and x["id"] != item["id"]][:5]
    more = "".join('<a class="line" href="%s">%s</a>' % (P("/formula/" + x["id"], lang), esc(clean_en(V(fv(x, "title", lang), lang), lang, x["id"].replace("-", " ").title()))) for x in same_cat)
    applies = clean_en(V(item.get("applies", "Excel 2010+ / Google Sheets"), lang), lang, "Excel 2010+ / Google Sheets")
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / <a href="{P("/formulas", lang)}">{L("公式库", "Formula library", lang)}</a> / <a href="{P("/formulas", lang)}#{quote(slug(item['category']))}">{esc(cname(item['category']))}</a> / {esc(title)}</div>
<div class="hero">
  <div>
    <div class="kicker">{esc(cname(item["category"]))}</div>
    <h1 style="font-size:34px">{esc(title)}</h1>
    <div class="tool">
      <div class="codehead"><span class="lbl">{L("直接粘贴", "Paste as-is", lang)}</span><button class="btn tiny ghost" data-cp="{esc(example)}">{L("复制公式", "Copy formula", lang)}</button><button class="btn tiny ghost" id="dl">{L("下载 .txt", "Download .txt", lang)}</button></div>
      <div class="code">{hl_static(example)}</div>
      <p class="explain">{esc(explain)}</p>
      <p>{esc(detail)}</p>
      {alt_list(alts, lang)}
      <div class="row"><a class="btn" href="{P("/", lang)}?q={quote(example)}">{L("用这句话试生成", "Try this wording in the generator", lang)}</a>
        <button class="btn ghost" id="sheets">{L("转成 Sheets 写法", "Convert for Sheets", lang)}</button>
        <button class="btn ghost" id="fav">{L("收藏这条", "Save this", lang)}</button>
        <a class="btn ghost" href="{P("/parser", lang)}?f={quote(example)}">{L("拆解这条公式", "Parse this formula", lang)}</a>
        <span class="meta">{L("适用：", "Works in: ", lang)}{esc(applies)}</span></div>
    </div>
    <h2>{L("示例数据", "Example data", lang)}</h2>{sample_table(fv(item, "sample", lang, item.get("sample")), lang)}
  </div>
  <div class="aside">
    <div class="card"><h3>{L("相关函数", "Related functions", lang)}</h3>{rel or '<p class="muted">%s</p>' % L("无", "None", lang)}</div>
    <div class="card"><h3>{L("同类公式", "Similar formulas", lang)}</h3>{more}</div>
    <div class="card"><h3>{L("相关教程", "Related guides", lang)}</h3>{guide_links}</div>
    <div class="card"><h3>{L("相关文章", "Related articles", lang)}</h3>{blog_links}</div>
  </div>
</div>"""
    ld = [{"@context": "https://schema.org", "@type": "TechArticle", "headline": title,
           "description": explain, "url": BASE + P("/formula/" + item["id"], lang),
           "author": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "publisher": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "keywords": ", ".join(en_words(item.get("keywords", [])) if lang == "en" else item.get("keywords", [])),
           "isAccessibleForFree": True},
           crumbs(("/", L("首页", "Home", lang)), ("/formulas", L("公式库", "Formula library", lang)),
                  ("/formulas#" + quote(item["category"]), cname(item["category"])), title)]
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
document.getElementById('fav').addEventListener('click',async()=>{
  const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:'%s'})});
  const d=await r.json();toast(d.ok?(LBL.saved+d.count+LBL.unit):d.error);
});
document.getElementById('dl').addEventListener('click',()=>{
  const t=document.querySelector('.code').textContent;
  const a=document.createElement('a');a.href='data:text/plain;charset=utf-8,'+encodeURIComponent(t);a.download='formula.txt';a.click();
});
document.getElementById('sheets').addEventListener('click',()=>{
  const t=document.querySelector('.code').textContent.trim();
  const dyn=/FILTER|SORT|UNIQUE|XLOOKUP|SEQUENCE|TEXTJOIN|ARRAYFORMULA/i.test(t);
  const sheetsOnly=/SPLIT|REGEXMATCH|REGEXREPLACE/i.test(t);
  const arr=/[A-Z]{1,2}(:[A-Z]{1,2})?\\s*[-+*/]/.test(t) || /^=[A-Z]+\\([A-Z]{1,2}\\d+:[A-Z]{1,2}\\d+/.test(t);
  let out=t;
  if(sheetsOnly){cp(out);toast(LBL.sheetsOnly);return;}
  if(!dyn && arr) out='=ARRAYFORMULA('+t.slice(1)+')';
  cp(out);
  toast(dyn?LBL.dyn:LBL.wrapped);
});
</script>""" % (json.dumps({"saved": L("已收藏，共 ", "Saved, total ", lang), "unit": L(" 条", " entries", lang),
                           "sheetsOnly": L("这条用了 Sheets 专有函数，Excel 里要换成替代写法（见详情页其它写法）",
                                           "This uses Sheets-only functions; Excel needs an alternative (see other forms above).", lang),
                           "dyn": L("这条写法 Sheets 直接支持", "This form works in Sheets as-is.", lang),
                           "wrapped": L("已包上 ARRAYFORMULA 并复制", "Wrapped in ARRAYFORMULA and copied.", lang)}, ensure_ascii=False), item["id"])
    return render(L("%s — Excel 公式写法与示例 | 公式精灵", "%s — Excel formula, explained with examples | FormulaBot", lang) % title,
                  L("%s：%s。可直接粘贴，含替代写法与示例数据，适用于 %s。",
                    "%s: %s. Paste-ready, with alternative forms and example data. Works in %s.", lang) % (title, explain, applies),
                  body, P("/formulas", lang), script, ld, BASE + P("/formula/" + item["id"], lang),
                   None, None, BASE + "/og/formula/" + item["id"] + ".png" + ("?lang=en" if lang == "en" else ""),
                   P("/formula/" + item["id"], lang) + ".md")

# ---------------- 函数手册 ----------------

FUNC_ORDER = ["查找引用", "数学", "统计", "文本", "逻辑", "日期时间", "财务", "数组动态", "信息"]

FUNC_CAT_EN = {"查找引用": "Lookups", "数学": "Math", "统计": "Statistics", "文本": "Text",
               "逻辑": "Logic", "日期时间": "Dates & times", "财务": "Finance",
               "数组动态": "Dynamic arrays", "信息": "Information"}


def functions_page(lang="zh"):
    groups = {}
    for f in FUNCTIONS:
        groups.setdefault(f["category"], []).append(f)
    cname = (lambda c: FUNC_CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    slug = (lambda c: FUNC_CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    tabs = '<div class="tabs"><button data-cat="all" class="on">%s<span class="n">%d</span></button>' % (escp(L("全部", "All", lang)), len(FUNCTIONS)) + \
        "".join('<button data-cat="%s">%s<span class="n">%d</span></button>' % (escp(slug(c)), escp(cname(c)), len(groups[c])) for c in FUNC_ORDER if c in groups) + "</div>"
    empty = empty_block(lang, L("没有匹配的函数", "No function matches", lang),
                        L("函数名可能用了别名；试 sum / if / lookup / text 这类词。", "Names may be aliased — try sum, if, lookup, text.", lang),
                        ["求和", "查找", "文本", "日期", "条件"] if lang == "zh" else ["sum", "lookup", "text", "date", "if"])
    rows = "".join(
        '<tr data-cat="%s" data-text="%s"><td><a href="%s">%s</a></td><td class="fx"><code>%s</code><button class="btn tiny ghost" data-cp="%s">%s</button></td><td><code>%s</code></td><td>%s</td></tr>'
        % (escp(slug(f["category"])),
           escp(f["name"] + " " + f["syntax"] + " " + clean_en(fv(f, "note", lang), lang, "see the detail page for argument notes")),
           P("/function/" + quote(f["name"]), lang), escp(f["name"]), escp(f["syntax"]), escp(f["syntax"]), L("复制", "Copy", lang),
           escp(clean_en(fv(f, "example", lang), lang, f["syntax"])), compat_badge(f["compat"], lang))
        for f in FUNCTIONS)
    body = f"""<h1>{L("函数手册", "Function Manual", lang)}</h1><p class="lede">{L("%d 个函数，语法、示例与兼容性一张表看完；点函数名进详情看逐个参数说明。", "%d functions: syntax, examples and compatibility in one table. Click a name for the parameter notes.", lang) % len(FUNCTIONS)}</p>
{field(L("搜索函数名：vlookup / sumif / text / filter", "Search a function name: vlookup / sumif / text / filter", lang), lang)}{toolbar(lang)}{empty}{tabs}
<div class="table-wrap"><table class="fx3"><caption>%s</caption><thead><tr><th>{L("函数", "Function", lang)}</th><th>{L("语法 · 复制", "Syntax · copy", lang)}</th><th>{L("示例", "Example", lang)}</th><th>{L("兼容性", "Compatibility", lang)}</th></tr></thead><tbody id="tbody">%s</tbody></table></div>""" % (L("函数手册：%d 个函数，可按分类过滤，语法与示例直接复制。" % len(FUNCTIONS), "Function manual: %d functions, filter by category, copy syntax and examples." % len(FUNCTIONS), lang), rows)
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const rows=[...document.querySelectorAll('#tbody tr')];
const count=document.getElementById('count');
function apply(){
  const s=document.getElementById('q').value.toLowerCase();
  const cat=document.querySelector('.tabs .on')?document.querySelector('.tabs .on').dataset.cat:'all';
  let n=0;
  rows.forEach(el=>{const ok=(!s||el.dataset.text.toLowerCase().includes(s))&&(cat==='all'||el.dataset.cat===cat);el.style.display=ok?'':'none';if(ok)n++;});
  count.textContent=(s||cat!=='all')?(LBL.show+' '+n+' '+LBL.unit):(LBL.all+' '+rows.length+' '+LBL.unit);
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
document.getElementById('q').addEventListener('input',apply);
document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');apply();
}));
apply();
</script>""" % json.dumps({"all": L("全部", "All", lang), "show": L("显示", "Showing", lang),
                          "unit": L("个", "functions", lang)}, ensure_ascii=False) + TABS_JS + EMPTY_JS
    return render(L("Excel 函数手册（159 个）· 语法、参数、示例与兼容性对照 — 公式精灵 FormulaBot", "Excel Function Manual (159 functions): syntax, arguments, examples, compatibility — FormulaBot", lang),
                  L("%d 个 Excel / Google Sheets 函数逐个给语法、参数说明、示例写法和版本兼容性；搜 vlookup、sumif、filter 都能直达。",
                    "%d Excel and Google Sheets functions with syntax, argument notes, worked examples and version compatibility — search vlookup, sumif, filter.", lang) % len(FUNCTIONS),
                  body, P("/functions", lang), script, {"@context":"https://schema.org","@type":"WebPage","name":L("函数手册","Function Manual",lang),"url":BASE + P("/functions",lang),"description":L("Excel 与 Google Sheets 函数语法、示例与兼容性对照。","Excel and Google Sheets function syntax, examples and compatibility notes.",lang),"isPartOf":{"@type":"WebApplication","name":L("公式精灵 FormulaBot","FormulaBot",lang),"url":BASE + "/","applicationCategory":"EducationalApplication"}})

def function_page(f, lang="zh"):
    cname = (lambda c: FUNC_CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    if lang == "en":
        params = "<li>%s</li>" % esc("Arguments follow the syntax line; the ones in square brackets are optional.")
    else:
        params = "".join("<li>%s</li>" % esc(p) for p in f["params"])
    scenes = [it for it in CATALOG if f["name"].lower() in " ".join(it.get("related", [])).lower()][:6]
    same = [x for x in FUNCTIONS if x["category"] == f["category"] and x["name"] != f["name"]][:10]
    note = clean_en(fv(f, "note", lang), lang, "Behavior follows the syntax line above; the argument list covers the edge cases.")
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / <a href="{P("/functions", lang)}">{L("函数手册", "Function manual", lang)}</a> / {esc(cname(f["category"]))} / {esc(f["name"])}</div>
<div class="hero">
  <div>
    <div class="kicker">{esc(cname(f["category"]))} {compat_badge(f["compat"], lang)}</div>
    <h1 style="font-size:34px">{esc(f["name"])}</h1>
    <div class="tool">
      <div class="codehead"><span class="lbl">{L("语法", "Syntax", lang)}</span><button class="btn tiny ghost" data-cp="{esc(f["syntax"])}">{L("复制语法", "Copy syntax", lang)}</button></div>
      <div class="code">{hl_static(f["syntax"])}</div>
      <h3>{L("参数", "Arguments", lang)}</h3><ul>{params}</ul>
      <h3>{L("示例", "Example", lang)}</h3><div class="code">{hl_static(V(fv(f, "example", lang), lang))}</div>
      <p class="explain">{esc(note)}</p>
    </div>
    {'<h2>%s</h2><div class="list">' % L("使用这个函数的场景", "Scenarios that use this function", lang) + "".join('<div class="item"><h3><a href="%s">%s</a></h3><div class="code">%s</div></div>' % (P("/formula/" + s["id"], lang), esc(V(fv(s, "title", lang), lang)), hl_static(clean_en(V(s["example"], lang), lang, s["example"]))) for s in scenes) + "</div>" if scenes else ""}
  </div>
  <div class="aside">
    <div class="card"><h3>{L("同类函数", "Related functions", lang)}</h3>{"".join('<a class="line" href="%s">%s</a>' % (P("/function/" + quote(x["name"]), lang), esc(x["name"])) for x in same)}</div>
    <div class="card"><h3>{L("常见错误", "Common errors", lang)}</h3>{"".join('<a class="line" href="%s"><code>%s</code> · %s</a>' % (P("/errors", lang), esc(clean_en(e["code"], lang, "Excel error")), esc(clean_en(V(fv(e, "title", lang), lang), lang, "Excel error"))) for e in ERRORS[:5])}</div>
  </div>
</div>"""
    ld = [{"@context": "https://schema.org", "@type": "TechArticle",
           "headline": L("%s 函数语法", "%s function syntax", lang) % f["name"],
           "description": f["syntax"], "url": BASE + P("/function/" + quote(f["name"]), lang),
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "keywords": L("%s, Excel 函数, Google Sheets 函数", "%s, Excel function, Google Sheets function", lang) % f["name"],
           "author": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "publisher": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"}},
           crumbs(("/", L("首页", "Home", lang)), ("/functions", L("函数手册", "Function manual", lang)), f["name"])]
    return render(L("%s 函数语法与参数 — 函数手册", "%s function syntax and arguments — Function manual", lang) % f["name"],
                  L("%s：%s", "%s: %s", lang) % (f["name"], f["syntax"]),
                  body, P("/functions", lang), COMMON_SCRIPT, ld, BASE + P("/function/" + quote(f["name"]), lang),
                   None, None, BASE + "/og/function/" + quote(f["name"]) + ".png" + ("?lang=en" if lang == "en" else ""),
                   P("/function/" + quote(f["name"]), lang) + ".md")

# ---------------- 速查表 ----------------

def cheatsheet_page(lang="zh"):
    groups = {}
    for it in CATALOG:
        groups.setdefault(it["category"], []).append(it)
    cname = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    blocks = []
    slugc = (lambda c: CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    for cat in CAT_ORDER:
        if cat not in groups:
            continue
        rows = "".join('<tr><td>%s</td><td class="fx"><code>%s</code><button class="btn tiny ghost" data-cp="%s">%s</button></td></tr>'
                       % (escp(clean_en(V(fv(it, "title", lang), lang), lang, it["id"].replace("-", " ").title())),
                          escp(clean_en(V(it["example"], lang), lang, it["example"])),
                          escp(clean_en(V(it["example"], lang), lang, it["example"])), L("复制", "Copy", lang)) for it in groups[cat])
        blocks.append('<section id="%s"><h2>%s <span class="ico">%s</span></h2><div class="table-wrap"><table><caption>%s</caption><thead><tr><th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div></section>'
                    % (quote(slugc(cat)), escp(cname(cat)), CAT_ICON[cat], L("%s：%d 条写法，直接复制。" % (cat, len(groups[cat])), "%s: %d formulas, copy-ready." % (CAT_EN.get(cat, cat), len(groups[cat])), lang), L("用途", "Job", lang), L("公式 · 复制", "Formula · copy", lang), rows))
    jump = jump_bar([(quote(slugc(cat)), cname(cat), len(groups[cat])) for cat in CAT_ORDER if cat in groups], lang)
    empty = empty_block(lang, L("没有匹配的写法", "Nothing matches", lang), L("换个词，或点常用需求直接查。", "Use another word, or tap a common job below.", lang), ["去重", "日期", "累计", "vlookup"] if lang == "zh" else ["dedupe", "dates", "running total", "vlookup"])
    body = f"""<h1>{L("公式速查表", "Formula Cheat Sheet", lang)}</h1><p class="lede">{L("一屏看完 %d 条常用写法，直接复制。需要解释就去详情页。", "%d common formulas on one screen, ready to copy. Open the detail page when you need the explanation.", lang) % len(CATALOG)}</p>
{field(L("过滤：vlookup / 日期 / 去重 / 累计", "Filter: vlookup / dates / dedupe / running total", lang), lang)}
{toolbar(lang)}{jump}{empty}{''.join(blocks)}"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const rows=[...document.querySelectorAll('tbody tr')], secs=[...document.querySelectorAll('section')];
document.getElementById('q').addEventListener('input',e=>{
  const s=e.target.value.toLowerCase();let n=0;
  rows.forEach(el=>{const ok=!s||el.textContent.toLowerCase().includes(s);el.style.display=ok?'':'none';if(ok)n++;});
  secs.forEach(sec=>{const vis=[...sec.querySelectorAll('tr')].some(el=>el.style.display!=='none');sec.style.display=vis?'':'none';});
  document.getElementById('count').textContent=s?(LBL.hit+' '+n+' '+LBL.unit):(LBL.all+' '+rows.length+' '+LBL.unit);
  const em=document.getElementById("empty"); if(em) em.hidden=n>0;
});
</script>""" % json.dumps({"all": L("全部", "All", lang), "hit": L("匹配", "Matching", lang),
                          "unit": L("条", "rows", lang)}, ensure_ascii=False) + EMPTY_JS + JUMP_JS
    return render(L("公式速查表 — 公式精灵 FormulaBot", "Formula Cheat Sheet — FormulaBot", lang),
L("%d 条常用 Excel / Google Sheets 公式一屏看完，按查找、求和、条件统计、文本、日期分组，直接复制到单元格。",
                    "%d common Excel and Google Sheets formulas on one screen, grouped by lookup, sum, conditional counts, text and date — copy straight into a cell.", lang) % len(CATALOG),
                  body, P("/cheatsheet", lang), script, og=og_section("cheatsheet", lang))

# ---------------- Excel vs Sheets ----------------

VS_DATA = [
    ("动态数组 / 溢出", "Excel 365 起支持；旧版需 Ctrl+Shift+Enter", "原生支持，自动溢出", "both"),
    ("FILTER / SORT / UNIQUE", "Excel 365", "支持", "both"),
    ("XLOOKUP", "Excel 2021 / 365", "支持", "both"),
    ("ARRAYFORMULA", "不存在（用动态数组）", "整列数组运算必须加", "sheets"),
    ("REGEXMATCH / REGEXREPLACE", "不存在", "支持正则", "sheets"),
    ("SPLIT(text, delim)", "用数据 → 分列", "公式直接拆列", "sheets"),
    ("R1C1 引用模式", "不支持", "可切换", "sheets"),
    ("命名区域 + INDIRECT", "支持（易失）", "支持（易失）", "both"),
    ("条件格式用公式", "支持", "支持", "both"),
    ("数据验证联动下拉", "命名区域 + INDIRECT", "同样可行", "both"),
    ("整列引用性能", "整列引用会扫描 104 万行", "按实际数据范围", "both"),
    ("VLOOKUP 左查找", "不支持（换 INDEX+MATCH）", "不支持（换 INDEX+MATCH 或 XLOOKUP）", "both"),
    ("DATEDIF", "有但未在文档列出", "支持", "both"),
    ("TEXT 中文格式", "aaaa 显示中文星期", "aaaa 需要语言环境设置", "excel"),
    ("千位分隔输出", "TEXT(x,\"#,##0\")", "同样支持", "both"),
    ("错误码 #SPILL!", "365 起有", "无此错误", "excel"),
]

VS_DATA_EN = [
    ("Dynamic arrays / spill", "Excel 365 and later; older needs Ctrl+Shift+Enter", "Native, spills automatically", "both"),
    ("FILTER / SORT / UNIQUE", "Excel 365", "Supported", "both"),
    ("XLOOKUP", "Excel 2021 / 365", "Supported", "both"),
    ("ARRAYFORMULA", "Not present - dynamic arrays do this", "Required for array arithmetic", "sheets"),
    ("REGEXMATCH / REGEXREPLACE", "Not present", "Regex supported", "sheets"),
    ("SPLIT(text, delim)", "Use Text to Columns", "Split inside a formula", "sheets"),
    ("R1C1 reference mode", "Not supported", "Toggleable", "sheets"),
    ("Named ranges + INDIRECT", "Supported (volatile)", "Supported (volatile)", "both"),
    ("Conditional formatting with a formula", "Supported", "Supported", "both"),
    ("Cascading dropdowns", "Named ranges + INDIRECT", "Same approach", "both"),
    ("Whole-column references", "Scan 1,048,576 rows", "Scan only the data range", "both"),
    ("VLOOKUP looking left", "Not supported - use INDEX+MATCH", "Not supported - use INDEX+MATCH or XLOOKUP", "both"),
    ("DATEDIF", "Present but undocumented", "Supported", "both"),
    ("TEXT locale codes", "dddd prints weekday names", "Needs a locale setting", "excel"),
    ("Thousands separator output", 'TEXT(x,"#,##0")', "Same", "both"),
    ("Error #SPILL!", "Present from Excel 365", "No such error", "excel"),
]

def excel_vs_sheets_page(lang="zh"):
    data = VS_DATA_EN if lang == "en" else VS_DATA
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (escp(a), escp(b), escp(c), compat_badge(d, lang)) for a, b, c, d in data)
    tips = ([("Array arithmetic", "Moving from Sheets to older Excel: turn <code>=A2:A100*2</code> into an array formula with Ctrl+Shift+Enter, or upgrade to Excel 365."),
             ("Regex cleaning", "Sheets REGEXREPLACE has no Excel equivalent; rebuild it with SUBSTITUTE plus MID and FIND."),
             ("Weekday names", 'Excel uses <code>=TEXT(date,"dddd")</code>; Sheets needs a locale setting before it prints a weekday name.')]
            if lang == "en" else
            [("数组运算", "从 Sheets 搬到旧 Excel：把 =A2:A100*2 改成数组公式（Ctrl+Shift+Enter），或升级到 365。"),
             ("正则清洗", "Sheets 的 REGEXREPLACE 在 Excel 没有对应函数，改用 SUBSTITUTE + MID/FIND 组合。"),
             ("中文星期", 'Excel 用 TEXT(date,\"aaaa\")；Sheets 需把区域设置成中文才会显示中文星期。')])
    body = f"""<h1>Excel vs Google Sheets</h1><p class="lede">{L("写公式前最容易踩的跨平台差异。同一句写法能不能用，看兼容性标记。", "The cross-platform differences that break formulas. The badge says whether one form works in both apps.", lang)}</p>
<div class="table-wrap"><table><thead><tr><th>{L("能力", "Capability", lang)}</th><th>Excel</th><th>Google Sheets</th><th>{L("迁移建议", "Migration note", lang)}</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>{L("迁移时最常出问题的三处", "The three places migration breaks", lang)}</h2>
<div class="list">
  <div class="item"><h3>{escp(tips[0][0])}</h3><p class="tagline">{tips[0][1]}</p></div>
  <div class="item"><h3>{escp(tips[1][0])}</h3><p class="tagline">{tips[1][1]}</p></div>
  <div class="item"><h3>{escp(tips[2][0])}</h3><p class="tagline">{tips[2][1]}</p></div>
</div>"""
    return render(L("Excel vs Google Sheets 公式差异 — 公式精灵 FormulaBot", "Excel vs Google Sheets formula differences — FormulaBot", lang),
L("Excel 与 Google Sheets 公式差异逐条对照：函数名、引用写法、动态数组、XLOOKUP、正则、分列、性能与中文格式，迁移前先查这张表。",
                    "Excel vs Google Sheets differences item by item: function names, references, dynamic arrays, XLOOKUP, regex, splitting, performance and locale formats — check before migrating.", lang),
                  body, P("/formulas", lang), og=og_section("excel-vs-sheets", lang))

# ---------------- 模板表 ----------------

TEMPLATES = [
    {"id": "orders", "name": "订单跟踪表", "cols": ["订单号", "客户", "日期", "金额", "状态", "负责人"],
     "rows": ["SH20260112034|甲公司|2026-01-12|1200|已发货|张三", "BJ20260203998|乙公司|2026-02-03|860|待付款|李四",
              "SH20260315220|丙公司|2026-03-15|2300|已完成|张三", "GD20260401776|丁公司|2026-04-01|450|已发货|王五",
              "BJ20260419005|甲公司|2026-04-19|1500|待付款|李四"],
     "formulas": ["去重标记 =IF(COUNTIF($B$2:B2,B2)=1,\"首次\",\"重复\")", "按状态计数 =COUNTIF(E2:E100,\"已发货\")",
                  "累计金额 =SUM(D$2:D2)", "欠款客户提示 =IF(E2=\"待付款\", B2 & \" 欠款 \" & TEXT(D2,\"#,##0\"), \"\")"]},
    {"id": "inventory", "name": "库存进销表", "cols": ["SKU", "品名", "入库", "出库", "结存", "安全线"],
     "rows": ["SKU001|螺丝|300|120|180|100", "SKU002|垫片|200|210|-10|80", "SKU003|轴承|150|40|110|60"],
     "formulas": ["结存 =C2-D2", "低于安全线 =IF(E2<F2,\"补货\",\"正常\")", "库存金额 =SUMPRODUCT(C2:C10,单价列)"]},
    {"id": "attendance", "name": "考勤工时表", "cols": ["姓名", "日期", "上班", "下班", "工时", "是否周末"],
     "rows": ["张三|2026-12-07|09:00|18:30|9.5|否", "李四|2026-12-08|10:00|17:00|7|否", "王五|2026-12-13|09:30|12:00|2.5|是"],
     "formulas": ["工时 =(D2-C2)*24", "是否周末 =IF(OR(WEEKDAY(B2,2)=6,WEEKDAY(B2,2)=7),\"是\",\"否\")", "月工时 =SUMIFS(F2:F100,B2:B100,\">=\"&DATE(2026,12,1))"]},
    {"id": "salesboard", "name": "销售看板", "cols": ["部门", "地区", "收入", "目标", "完成率"],
     "rows": ["销售|华北|12000|15000|80%", "销售|华东|9000|10000|90%", "客服|华北|6000|5000|120%"],
     "formulas": ["完成率 =TEXT(C2/D2,\"0.0%\")", "部门合计 =SUMIFS(C:C,A:A,\"销售\")", "排名 =RANK.EQ(C2,C:C,0)"]},
    {"id": "crm", "name": "客户跟进表", "cols": ["客户", "联系人", "邮箱", "最后跟进", "距今天数", "状态"],
     "rows": ["甲公司|Alice|alice@gmail.com|2026-11-20|47|待跟进", "乙公司|Bob|bob@company.cn|2026-12-01|6|进行中"],
     "formulas": ["距今天数 =(TODAY()-D2)", "超 30 天提醒 =IF((TODAY()-D2)>30,\"需跟进\",\"正常\")", "邮箱域名 =MID(C2,FIND(\"@\",C2)+1,LEN(C2))"]},
]

TEMPLATES_EN = [
    {"id": "orders", "name": "Order tracker", "cols": ["Order ID", "Customer", "Date", "Amount", "Status", "Owner"],
     "rows": ["SH20260112034|Acme|2026-01-12|1200|Shipped|Alex", "BJ20260203998|Beta Ltd|2026-02-03|860|Awaiting payment|Beth",
              "SH20260315220|Gamma LLC|2026-03-15|2300|Completed|Alex", "GD20260401776|Delta Inc|2026-04-01|450|Shipped|Carl",
              "BJ20260419005|Acme|2026-04-19|1500|Awaiting payment|Beth"],
     "formulas": ['Duplicate flag =IF(COUNTIF($B$2:B2,B2)=1,"First","Duplicate")', 'Count by status =COUNTIF(E2:E100,"Shipped")',
                  "Running total =SUM(D$2:D2)", 'Outstanding customers =IF(E2="Awaiting payment", B2 & " owes " & TEXT(D2,"#,##0"), "")']},
    {"id": "inventory", "name": "Inventory in and out", "cols": ["SKU", "Item", "In", "Out", "Stock", "Min level"],
     "rows": ["SKU001|Screws|300|120|180|100", "SKU002|Shims|200|210|-10|80", "SKU003|Bearings|150|40|110|60"],
     "formulas": ["Stock =C2-D2", 'Below min level =IF(E2<F2,"Reorder","OK")', "Inventory value =SUMPRODUCT(C2:C10,PriceRange)"]},
    {"id": "attendance", "name": "Attendance and hours", "cols": ["Name", "Date", "Start", "End", "Hours", "Weekend"],
     "rows": ["Alex|2026-12-07|09:00|18:30|9.5|No", "Beth|2026-12-08|10:00|17:00|7|No", "Carl|2026-12-13|09:30|12:00|2.5|Yes"],
     "formulas": ["Hours =(D2-C2)*24", 'Weekend =IF(OR(WEEKDAY(B2,2)=6,WEEKDAY(B2,2)=7),"Yes","No")',
                  'Monthly hours =SUMIFS(F2:F100,B2:B100,">="&DATE(2026,12,1))']},
    {"id": "salesboard", "name": "Sales dashboard", "cols": ["Dept", "Region", "Revenue", "Target", "Rate"],
     "rows": ["Sales|North|12000|15000|80%", "Sales|East|9000|10000|90%", "Support|North|6000|5000|120%"],
     "formulas": ['Completion rate =TEXT(C2/D2,"0.0%")', 'Dept total =SUMIFS(C:C,A:A,"Sales")', "Rank =RANK.EQ(C2,C:C,0)"]},
    {"id": "crm", "name": "Customer follow-up", "cols": ["Customer", "Contact", "Email", "Last touch", "Days ago", "Status"],
     "rows": ["Acme|Alice|alice@gmail.com|2026-11-20|47|To follow up", "Beta Ltd|Bob|bob@company.com|2026-12-01|6|In progress"],
     "formulas": ["Days ago =(TODAY()-D2)", 'Over 30 days =IF((TODAY()-D2)>30,"Follow up","OK")',
                  'Email domain =MID(C2,FIND("@",C2)+1,LEN(C2))']},
]

def templates_page(lang="zh"):
    src = TEMPLATES_EN if lang == "en" else TEMPLATES
    cards = []
    for t in src:
        rows = "".join("<tr>" + "".join("<td>%s</td>" % escp(c) for c in line.split("|")) + "</tr>" for line in t["rows"])
        fs = "".join('<div class="rowline"><code>%s</code><button class="btn tiny ghost" data-cp="%s">%s</button></div>'
                     % (escp(f), escp(f), L("复制公式", "Copy formula", lang)) for f in t["formulas"] if f)
        cards.append('<section class="card" id="%s"><h3>%s</h3><div class="table-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div><div>%s</div><div class="row"><a class="btn small" href="%s">%s</a></div></section>'
                     % (quote("tpl-" + t["id"]), escp(t["name"]), "".join("<th>%s</th>" % escp(c) for c in t["cols"]), rows, fs,
                        P("/templates/%s.csv" % t["id"], lang), L("下载 CSV", "Download CSV", lang)))
    jump = jump_bar([("tpl-" + t["id"], t["name"], len(t["rows"])) for t in src], lang)
    empty = empty_block(lang, L("没有匹配的模板", "No template matches", lang),
                        L("换个词试试，或者用一句话生成公式。", "Try another word, or generate a formula from one sentence.", lang),
                        ["订单", "库存", "考勤", "销售"] if lang == "zh" else ["order", "inventory", "attendance", "sales"])
    body = f"""<h1>{L("模板表", "Sheet Templates", lang)}</h1><p class="lede">{L("%d 个带示例数据与配套公式的表格模板，下载 CSV 直接导入。", "%d spreadsheet templates with sample rows and the formulas that go with them; download the CSV and import it.", lang) % len(src)}</p>
{field(L("过滤：订单 / 库存 / 考勤 / 销售", "Filter: orders / inventory / attendance / sales", lang), lang)}
{toolbar(lang)}{jump}{empty}{''.join(cards)}"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const cards=[...document.querySelectorAll('.card[id^="tpl-"]')];
function flt(s){s=(s||'').toLowerCase();let n=0;
  cards.forEach(el=>{const ok=!s||el.textContent.toLowerCase().includes(s);el.style.display=ok?'':'none';if(ok)n++;});
  document.getElementById('count').textContent=s?(LBL.hit+' '+n+' '+LBL.unit):(LBL.all+' '+cards.length+' '+LBL.unit);
  const em=document.getElementById("empty"); if(em) em.hidden=n>0;
}
document.getElementById('q').addEventListener('input',e=>flt(e.target.value));
flt('');
</script>""" % json.dumps({"all": L("全部", "All", lang), "hit": L("匹配", "Matching", lang),
                          "unit": L("个模板", "templates", lang)}, ensure_ascii=False) + EMPTY_JS + JUMP_JS
    return render(L("表格模板 — 公式精灵 FormulaBot", "Sheet Templates — FormulaBot", lang),
L("订单、库存、考勤、销售看板、客户跟进模板表：含示例数据和配套公式，改字段就能用，可直接下载 CSV。",
                    "Order, inventory, attendance, sales dashboard and CRM sheets with sample data and matching formulas — edit the fields and go, downloadable as CSV.", lang),
                  body, P("/cheatsheet", lang), script, og=og_section("templates", lang))

def template_csv(tid, lang="zh"):
    src = TEMPLATES_EN if lang == "en" else TEMPLATES
    t = next((x for x in src if x["id"] == tid), None)
    if not t:
        return None
    lines = [",".join(csv_cell(c) for c in t["cols"])] + [",".join(csv_cell(c) for c in line.split("|")) for line in t["rows"]]
    lines.append("")
    lines.append("# Formulas used" if lang == "en" else "# 配套公式")
    for f in t["formulas"]:
        if f:
            lines.append("# " + f)
    return "\uFEFF" + "\n".join(lines)

# ---------------- 批量 / 收藏 / 定价 ----------------

def batch_page(lang="zh"):
    body = f"""<h1>{L("批量生成", "Batch Generate", lang)}</h1><p class="lede">{L("一行一句需求，一次全部生成。适合把同事问你的 20 个问题一次答完。", "One request per line, everything generated in one pass. Good for answering the twenty questions colleagues send you.", lang)}</p>
<div class="tool"><textarea id="lines" placeholder="{L("一行一句，例如：&#10;统计 A 列里出现的北京有多少行&#10;用 vlookup 查 A2&#10;按部门求和&#10;算两个日期相差多少天", "One request per line, for example:&#10;count how many rows say Beijing in column A&#10;look up A2 with vlookup&#10;sum by department&#10;days between two dates", lang)}"></textarea>
<div class="row"><button class="btn" id="go">{L("批量生成", "Generate batch", lang)}</button><button class="btn ghost" id="dlcsv">{L("导出 CSV", "Export CSV", lang)}</button><span class="meta" id="stat"></span></div></div>
<div class="list" id="out"></div>
<p class="note">{L("Pro 版额外支持：粘贴整块表格后按列自动套公式、收藏结果、按项目分组保存。下单后在卡密激活页激活，这里和 SQL / 算法生成都不再计每日额度。", "Pro adds: paste a whole table and apply formulas per column, save results and group them by project. Redeem the key from your order and this page plus SQL and code generation stop counting daily quota.", lang)} · <a href="{P('/redeem', lang)}">{L('卡密激活', 'Redeem a key', lang)}</a> · <a href="{P('/pricing', lang)}">{L('看定价', 'See pricing', lang)}</a></p>"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
let last=[];
async function go(){
  const lines=document.getElementById('lines').value.split('\\n').map(s=>s.trim()).filter(Boolean);
  if(!lines.length){document.getElementById('stat').textContent=LBL.need;return;}
  document.getElementById('stat').textContent=LBL.running+' '+lines.length;
  const out=document.getElementById('out');out.innerHTML='';last=[];
  try{
    const r=await fetch('/api/batch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lines})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=LBL.failed;return;}
    (d.results||[]).forEach(res=>{
      last.push([res.prompt||'', res.formula||res.error||'']);
      const el=document.createElement('div');el.className='item';
      const link=res.link?(LBL.en?'/en'+res.link:res.link):'';
      el.innerHTML='<h3>'+esc(res.prompt||'')+' <button class="btn tiny ghost" data-cp="'+esc(res.formula||'')+'">'+LBL.copy+'</button></h3><div class="code">'+hl(res.formula||res.error||'')+'</div><p class="muted">'+(LBL.en?esc(res.id||''):esc(res.explanation||''))+(link?' · <a href="'+link+'">'+LBL.detail+'</a>':'')+'</p>';
      out.appendChild(el);
    });
    document.getElementById('stat').textContent=LBL.done+' '+lines.length;
  }catch(e){document.getElementById('stat').textContent=LBL.failed;}
}
document.getElementById('go').addEventListener('click',go);
document.getElementById('dlcsv').addEventListener('click',()=>{
  if(!last.length){toast(LBL.first);return;}
  const cell=s=>{s=String(s);return (s.includes('"')||s.includes(','))?'"'+s.replace(/"/g,'""')+'"':s;};
  const csv=LBL.csvHead+'\\n'+last.map(x=>cell(x[0])+','+cell(x[1])).join('\\n');
  const a=document.createElement('a');a.href='data:text/csv;charset=utf-8,'+encodeURIComponent('\\ufeff'+csv);a.download='formulas.csv';a.click();
});
</script>""" % json.dumps({"en": lang == "en", "need": L("先写几行需求", "Write a few requests first", lang),
                          "running": L("生成 ", "Generating ", lang), "done": L("完成 ", "Done: ", lang),
                          "failed": L("请求失败", "Request failed", lang), "first": L("先生成", "Generate first", lang),
                          "copy": L("复制", "Copy", lang), "detail": L("完整说明", "full breakdown", lang),
                          "csvHead": L("需求,公式", "request,formula", lang)}, ensure_ascii=False)
    return render(L("批量生成 — 公式精灵 FormulaBot", "Batch Generate — FormulaBot", lang),
                  L("一行一句需求批量生成 Excel 公式，可导出 CSV。",
                    "Generate Excel formulas from one request per line and export the results as CSV.", lang),
                  body, P("/batch", lang), script)

def load_store(name):
    p = os.path.join(ROOT, name)
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                return []
    return []

def append_store(name, obj):
    with _LOCK:
        items = load_store(name)
        items.append(obj)
        if len(items) > 600:                 # 只保留最近 600 条，避免文件无限膨胀
            items = items[-600:]
        with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        return len(items)


def write_store(name, items):
    """调用方已持锁时直接写文件；threading.Lock 不可重入。"""
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)


def revenue_total():
    return sum(int(o.get("amount") or 0) for o in load_store("orders.json") if o.get("status") == "paid")


def order_count():
    return len(load_store("orders.json"))


def gen_license(plan="pro"):
    import secrets
    code = "FB-%s-%s" % (secrets.token_hex(4).upper(), secrets.token_hex(4).upper())
    append_store("licenses.json", {"code": code, "plan": plan, "used": None, "created": int(time.time())})
    return code


def redeem_license(code, email, ip):
    code = (code or "").strip().upper()
    with _LOCK:
        items = load_store("licenses.json")
        hit = next((x for x in items if str(x.get("code", "")).upper() == code), None)
        if not hit:
            return {"ok": False, "error": "卡密不存在，检查大小写与连字符"}
        if hit.get("used"):
            return {"ok": False, "error": "该卡密已被使用"}
        hit["used"] = {"email": email, "ip": ip, "ts": int(time.time())}
        write_store("licenses.json", items)
    append_store("unlocked.json", {"ip": ip, "email": email, "plan": hit["plan"], "ts": int(time.time())})
    append_store("orders.json", {"email": email, "plan": hit["plan"], "amount": PRICE_TABLE.get(hit["plan"], 9),
                                 "status": "paid", "code": hit["code"], "ts": int(time.time())})
    return {"ok": True, "plan": hit["plan"], "message": "已激活，额度限制解除"}


_QUOTA = {}


def client_ip(handler):
    fwd = handler.headers.get("X-Forwarded-For", "")
    if fwd:
        return fwd.split(",")[0].strip()
    try:
        return handler.client_address[0]
    except Exception:
        return "unknown"


def _is_unlocked(ip):
    return ip in {u.get("ip") for u in load_store("unlocked.json") if u.get("ip")}


def quota_take(kind, ip, limit=None):
    """每日免费额度；已激活的访客不限。"""
    cap = FREE_QUOTA if limit is None else limit
    day = time.strftime("%Y-%m-%d")
    key = "%s|%s|%s" % (kind, day, ip)
    with _LOCK:
        if _is_unlocked(ip):
            return True
        n = _QUOTA.get(key, 0)
        if n >= cap:
            return False
        _QUOTA[key] = n + 1
        if len(_QUOTA) > 3000:
            for k in list(_QUOTA):
                if k.split("|")[1] != day:
                    _QUOTA.pop(k, None)
    return True


def quota_left(kind, ip, limit=None):
    cap = FREE_QUOTA if limit is None else limit
    day = time.strftime("%Y-%m-%d")
    key = "%s|%s|%s" % (kind, day, ip)
    with _LOCK:
        if _is_unlocked(ip):
            return -1
        return max(0, cap - _QUOTA.get(key, 0))

CONV_OUT_EXT = {
    "pdf-docx": "docx", "pdf-md": "md", "pdf-txt": "txt", "docx-pdf": "pdf",
    "docx-html": "html", "docx-txt": "txt", "md-docx": "docx", "html-docx": "docx",
    "csv-xlsx": "xlsx", "xlsx-csv": "csv", "pptx-txt": "md", "img-txt": "txt", "img-csv": "csv",
    "docx-md": "md", "html-md": "md", "xlsx-md": "md", "json-csv": "csv", "epub-md": "md",
    "zip-batch": "md",
}


def _conv_gc():
    """清掉超过 30 分钟的临时文件。"""
    try:
        if not os.path.isdir(CONV_DIR):
            return
        now = time.time()
        for name in os.listdir(CONV_DIR):
            fp = os.path.join(CONV_DIR, name)
            try:
                if now - os.path.getmtime(fp) > 1800:
                    os.remove(fp)
            except OSError:
                pass
    except OSError:
        pass


def conv_quota_page(lang):
    return L("未激活访客每天 %d 次转换；激活卡密后不限。" % CONV_FREE,
             "%d conversions per day for unactivated visitors; an activated key removes the limit." % CONV_FREE, lang)


def convert_page(lang="zh"):
    chips = ""
    for i, (m, sz, se, dz, de, nz, ne) in enumerate(CONV_KINDS):
        chips += '<button class="chip%s" data-mode="%s">%s &#8594; %s</button>' % (
            " on" if i == 0 else "", m, esc(L(sz, se, lang)), esc(L(dz, de, lang)))
    rows = ""
    for m, sz, se, dz, de, nz, ne in CONV_KINDS:
        rows += '<tr><td><code>%s</code></td><td>%s &#8594; %s</td><td>%s</td></tr>' % (
            m, esc(L(sz, se, lang)), esc(L(dz, de, lang)), esc(L(nz, ne, lang)))
    faqs = [
        (L("文件会留在服务器上吗？", "Are files kept on the server?", lang),
         L("上传的文件只存在于临时目录，转换完成后马上删除；下载链接 30 分钟内有效。",
           "Uploads live only in a temporary folder and are deleted right after conversion; each download link stays valid for 30 minutes.", lang)),
        (L("免费额度是多少？", "What is the free quota?", lang),
         conv_quota_page(lang)),
        (L("PDF 转 Word 的还原度如何？", "How faithful is PDF to Word?", lang),
         L("文字型 PDF 会按版面重建段落、表格与字号；扫描版需要先 OCR，效果取决于图片清晰度。",
           "Text PDFs are rebuilt with paragraphs, tables and font sizes preserved. Scanned pages go through OCR, so quality depends on the image.", lang)),
        (L("单个文件最大多少？", "What is the file size limit?", lang),
         L("单个文件最大 20 MB；含多个工作表的 Excel 会打包成 ZIP。",
           "Up to 20 MB per file; Excel workbooks with several sheets are packaged as a ZIP.", lang)),
    ]
    faq_html = "".join('<details><summary>%s</summary><p>%s</p></details>' % (esc(q), esc(a)) for q, a in faqs)
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / {L("文档转换", "Document conversion", lang)}</div>
<div class="hero mesh">
  <div>
    <div class="kicker">{L("文档转换 · 服务器本地引擎", "Document conversion · on-server engine", lang)}</div>
    <h1>{L("PDF、Word、Excel、Markdown 互转", "Convert between PDF, Word, Excel and Markdown", lang)}</h1>
    <p class="lede">{L("上传文件，选方向，几秒拿到结果。不经过第三方，转换完即删。", "Upload a file, pick a direction, get the result in seconds. No third party involved; files are deleted after conversion.", lang)}</p>
    <div class="chips">{chips}</div>
    <div class="drop" id="drop" tabindex="0" role="button" aria-label="{L("选择要转换的文件", "Choose a file to convert", lang)}">
      <div class="ic"><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 4v10m0 0 3-3m-3 3-3-3M5 18h14" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></div>
      <div class="big" id="fname">{L("拖拽文件到这里，或点击选择", "Drop a file here, or click to choose", lang)}</div>
      <div class="small">PDF / DOCX / MD / HTML / CSV / XLSX / PPTX / JSON / EPUB / ZIP / PNG / JPG · {L("最大 20 MB", "up to 20 MB", lang)}</div>
      <div class="files">{L("没文件？先用示例：", "No file handy? Try a sample:", lang)} <a class="fchip" href="/static/samples/sample.pdf">sample.pdf</a><a class="fchip" href="/static/samples/sample.docx">sample.docx</a><a class="fchip" href="/static/samples/sample.xlsx">sample.xlsx</a><a class="fchip" href="/static/samples/sample.csv">sample.csv</a><a class="fchip" href="/static/samples/sample.md">sample.md</a></div>
      <input type="file" id="fin" hidden>
    </div>
    <div class="row">
      <button class="btn primary" id="go">{L("开始转换", "Convert", lang)}</button>
      <span class="muted" id="quota"></span>
    </div>
    <div class="prog" id="busy" hidden>
      <div class="ph"><span id="ph1"><i>1</i>{L("上传", "Upload", lang)}</span><span id="ph2"><i>2</i>{L("解析", "Parse", lang)}</span><span id="ph3"><i>3</i>{L("重建", "Rebuild", lang)}</span><span id="ph4"><i>4</i>{L("完成", "Done", lang)}</span></div>
      <div class="track"><div class="fill" id="pfill"></div></div>
      <div class="pct" id="ppct">{L("正在上传…", "Uploading…", lang)}</div>
    </div>
    <div class="result convout" id="out" hidden>
      <div class="row">
        <span class="badge ok">{L("转换完成", "Converted", lang)}</span>
        <span id="resname"></span>
        <span class="muted" id="resinfo"></span>
      </div>
      <p class="explain" id="resnote"></p>
      <div class="prev" id="resprev" hidden><code id="prevtxt"></code></div>
      <div class="row"><a class="btn" id="resdl" download>{L("下载结果", "Download result", lang)}</a>
        <button class="btn ghost" id="again">{L("再转一个", "Convert another", lang)}</button></div>
    </div>
  </div>
  <div class="aside">
    <div class="card"><h3>{L("转换流水线", "Conversion pipeline", lang)}</h3>
      <div class="pipeline"><div class="node">{L("上传", "Upload", lang)}</div><div class="node">{L("解析", "Parse", lang)}</div><div class="node">{L("重建", "Rebuild", lang)}</div><div class="node">{L("下载", "Download", lang)}</div></div>
      <p class="muted">{L("引擎：pdf2docx / PyMuPDF / python-docx / mammoth / WeasyPrint / openpyxl / Tesseract OCR（中英）", "Engines: pdf2docx / PyMuPDF / python-docx / mammoth / WeasyPrint / openpyxl / Tesseract OCR (Chinese + English)", lang)}</p>
    </div>
    <div class="card"><h3>{L("典型用法", "Typical uses", lang)}</h3>
      <ul class="tight">
        <li>{L("把报价单 PDF 改成可编辑 Word", "Turn a quote PDF into an editable Word file", lang)}</li>
        <li>{L("把周报 Word 出成 PDF 存档", "Archive the weekly report as PDF", lang)}</li>
        <li>{L("把截图里的表格变成 CSV 再进 Excel", "Turn a table screenshot into CSV, then into Excel", lang)}</li>
        <li>{L("Markdown 笔记导出成 Word 交给同事", "Export Markdown notes as Word for teammates", lang)}</li>
      </ul>
    </div>
  </div>
</div>
<div class="wrap">
  <h2>{L("支持的转换方向", "Supported conversions", lang)}</h2>
  <div class="table-wrap"><table><thead><tr><th>{L("模式", "Mode", lang)}</th><th>{L("输入 &#8594; 输出", "Input &#8594; output", lang)}</th><th>{L("说明", "Notes", lang)}</th></tr></thead><tbody>{rows}</tbody></table></div>
  <h2>{L("常见问题", "Questions", lang)}</h2>
  <div class="faq">{faq_html}</div>
  <div class="cta">
    <div>
      <h3>{L("批量转换不排队", "Batch conversions, no queue", lang)}</h3>
      <p>{L("Pro 会员不限次数，还可以拿到模板表和优先更新。", "Pro removes the daily limit and adds template sheets plus early access to new features.", lang)}</p>
    </div>
    <a class="btn" href="{P("/pricing", lang)}">{L("查看价格", "See pricing", lang)}</a>
  </div>
</div>"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
          {"@context": "https://schema.org", "@type": "WebApplication",
           "name": L("公式精灵文档转换", "FormulaBot Document Converter", lang),
           "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web",
           "url": BASE + P("/convert", lang),
           "description": L("PDF、Word、Excel、Markdown、图片表格互转，全部在服务器本地完成。",
                            "Convert PDF, Word, Excel, Markdown and table screenshots, all handled locally on the server.", lang)}]
    script = COMMON_SCRIPT + """
<script>
var LB=%s;
var mode="pdf-docx", file=null;
var drop=document.getElementById('drop'), fin=document.getElementById('fin');
var chips=document.querySelectorAll('.chips .chip');
function pick(m){ chips.forEach(function(x){ x.classList.toggle('on', x.dataset.mode===m); }); mode=m; }
chips.forEach(function(b){ b.addEventListener('click', function(){ pick(b.dataset.mode); }); });
function guess(){
  if(!file) return;
  var ext=(file.name.split('.').pop()||'').toLowerCase();
  var map={pdf:'pdf-docx',docx:'docx-pdf',md:'md-docx',html:'html-docx',htm:'html-docx',csv:'csv-xlsx',xlsx:'xlsx-csv',
    pptx:'pptx-txt',png:'img-txt',jpg:'img-txt',jpeg:'img-txt',webp:'img-txt',json:'json-csv',epub:'epub-md',zip:'zip-batch',txt:'md-docx'};
  if(map[ext]) pick(map[ext]);
}
var PH=[['ph1',20],['ph2',45],['ph3',72],['ph4',100]];
function stage(i,msg){
  for(var k=0;k<PH.length;k++){
    var el=document.getElementById(PH[k][0]);
    el.classList.toggle('done',k<i); el.classList.toggle('live',k===i);
    document.getElementById('pfill').style.width=PH[k][1]+'%%';
  }
  document.getElementById('ppct').textContent=msg;
}
function resetStage(){ document.getElementById('pfill').style.width='6%%'; }
function setFile(f){
  file=f; drop.classList.add('has');
  var kb=f.size/1024;
  document.getElementById('fname').textContent=f.name+' · '+(kb>1024?(Math.round(kb/1024*10)/10)+' MB':Math.round(kb)+' KB');
  guess();
}
drop.addEventListener('click', function(){ fin.click(); });
drop.addEventListener('keydown', function(e){ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); fin.click(); } });
drop.addEventListener('dragover', function(e){ e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', function(){ drop.classList.remove('over'); });
drop.addEventListener('drop', function(e){ e.preventDefault(); drop.classList.remove('over'); if(e.dataTransfer.files.length) setFile(e.dataTransfer.files[0]); });
fin.addEventListener('change', function(){ if(fin.files.length) setFile(fin.files[0]); });
fetch('/api/convert-quota').then(function(r){ return r.json(); }).then(function(j){
  document.getElementById('quota').textContent = j.unlocked ? LB.unlocked : (LB.left+' '+j.left+' '+LB.unit);
}).catch(function(){});
document.getElementById('go').addEventListener('click', async function(){
  if(!file){ toast(LB.pick); return; }
  var busy=document.getElementById('busy'), out=document.getElementById('out');
  out.hidden=true; busy.hidden=false; resetStage(); stage(0,LB.up);
  try{
    var t0=Date.now();
    var r=await fetch('/api/convert',{method:'POST',headers:{'X-Mode':mode,'X-Filename':encodeURIComponent(file.name),'X-Locale':document.documentElement.lang||'zh','Content-Type':'application/octet-stream'},body:file});
    stage(1,LB.parse);
    var j=await r.json();
    stage(2,LB.rebuild);
    if(!j.ok){ busy.hidden=true; toast(j.error||LB.fail); if(j.upgrade){ setTimeout(function(){ location.href=j.upgrade; },2600); } return; }
    stage(3,LB.done);
    document.getElementById('resname').textContent=j.name;
    document.getElementById('resinfo').textContent=(j.size>1048576?(Math.round(j.size/1048576*10)/10)+' MB':Math.round(j.size/1024)+' KB')+' · '+j.ms+' ms';
    document.getElementById('resnote').textContent=j.note;
    document.getElementById('resdl').href=j.url;
    out.hidden=false;
    var prev=document.getElementById('resprev');
    var ext=(j.ext||'').toLowerCase();
    if(['md','txt','csv','html','json'].indexOf(ext)>=0){
      try{
        var t=await (await fetch(j.url)).text();
        document.getElementById('prevtxt').textContent=t.slice(0,1400)+(t.length>1400?' …':'');
        prev.hidden=false;
      }catch(e){ prev.hidden=true; }
    } else prev.hidden=true;
    setTimeout(function(){ busy.hidden=true; },700);
  }catch(e){ busy.hidden=true; toast(LB.fail); }
});
document.getElementById('again').addEventListener('click', function(){
  document.getElementById('out').hidden=true; fin.value=''; file=null; drop.classList.remove('has');
  document.getElementById('fname').textContent=LB.pickAgain; fin.click();
});
</script>""" % json.dumps({
        "pick": L("先选一个文件", "Pick a file first", lang),
        "fail": L("转换失败，换个文件再试", "Conversion failed - try another file", lang),
        "left": L("今日剩余", "Left today", lang),
        "unit": L("次", "conversions", lang),
        "unlocked": L("已激活，转换不限次数", "Activated - unlimited conversions", lang),
        "up": L("正在上传…", "Uploading…", lang),
        "parse": L("正在解析文件…", "Parsing the file…", lang),
        "rebuild": L("正在重建排版…", "Rebuilding layout…", lang),
        "done": L("完成", "Done", lang),
        "pickAgain": L("拖拽文件到这里，或点击选择", "Drop a file here, or click to choose", lang),
    }, ensure_ascii=False)
    return render(L("文档转换 — 公式精灵 FormulaBot", "Document Conversion — FormulaBot", lang),
                  L("PDF 转 Word、Word 转 PDF、Excel/CSV 互转、Markdown 转 Word、图片表格转 CSV，全部在服务器本地完成，文件即转即删。",
                    "PDF to Word, Word to PDF, Excel/CSV swaps, Markdown to Word and table screenshots to CSV, all on the server, deleted right after conversion.", lang),
                  body, P("/convert", lang), script, ld,
                  og=BASE + "/og/convert.png", mdalt=None)


def llms_txt(lang="zh", full=False):
    en = lang == "en"
    name = "FormulaBot" if en else "公式精灵 FormulaBot"
    intro = ("Excel and Google Sheets formula generator, SQL query generator, Python/JavaScript/Go algorithm library, "
             "function manual and document conversion tools. Formula, function, SQL query, article and guide pages each have a Markdown version at the same path with .md; /formulas.md, /blog.md, /guide.md and /sql/reference.md are the list form."
             if en else
             "Excel 与 Google Sheets 公式生成器、SQL 查询生成器、Python/JavaScript/Go 算法库、函数手册与文档转换工具。"
             "公式、函数、SQL 语句、文章与教程页面在同路径加 .md 就有 Markdown 版本；/formulas.md、/blog.md、/guide.md、/sql/reference.md 给的是列表版。")
    pages = [
        ("/", L("首页：自然语言生成 Excel 公式", "Home: natural language to Excel formulas", lang)),
        ("/sql", L("SQL 查询生成器", "SQL query generator", lang)),
        ("/sql/queries", L("SQL 查询库", "SQL query library", lang)),
        ("/sql/reference", L("SQL 语法速查", "SQL syntax reference", lang)),
        ("/sql/errors", L("SQL 报错手册", "SQL error manual", lang)),
        ("/code", L("代码生成：Python / JavaScript / Go", "Code generation: Python / JavaScript / Go", lang)),
        ("/code/algorithms", L("算法库", "Algorithm library", lang)),
        ("/code/complexity", L("复杂度对照", "Complexity reference", lang)),
        ("/functions", L("Excel 函数手册", "Excel function manual", lang)),
        ("/formulas", L("公式场景库", "Formula scenario library", lang)),
        ("/convert", L("文档转换：PDF/Word/Excel/Markdown/图片表格", "Document conversion: PDF, Word, Excel, Markdown, table screenshots", lang)),
        ("/cheatsheet", L("快捷键与公式速查", "Shortcuts and formula cheatsheet", lang)),
        ("/templates", L("模板表下载", "Template sheets to download", lang)),
        ("/blog", L("博客", "Blog", lang)),
        ("/guide", L("指南", "Guides", lang)),
        ("/pricing", L("价格与卡密", "Pricing and license keys", lang)),
        ("/search", L("站内搜索", "Site search", lang)),
        ("/stats", L("站点统计（无 cookie）", "Site stats (no cookies)", lang)),
    ]
    out = ["# " + name, "", "> " + intro, "", "Base URL: " + BASE, "", "## Pages", ""]
    for p, t in pages:
        out.append("- [%s](%s%s): %s" % (t, BASE, p, t))
    out.append("")
    out.append(L("## 文档转换（POST /api/convert，请求头 X-Mode）",
                 "## Document conversions (POST /api/convert with an X-Mode header)", lang))
    out.append("")
    for m, sz, se, dz, de, nz, ne in CONV_KINDS:
        out.append("- `%s`: %s -> %s — %s" % (m, se if en else sz, de if en else dz, ne if en else nz))
    if full:
        out.append("")
        out.append("## Formulas")
        out.append("")
        for it in CATALOG[:300]:
            out.append("- [%s](%s/formula/%s): `%s`" % (V(fv(it, "title", lang), lang), BASE, it["id"], clean_en(it["example"], lang, it["example"])))
        out.append("")
        out.append("## Functions")
        out.append("")
        for f in FUNCTIONS[:200]:
            out.append("- [%s](%s/function/%s): `%s`" % (f["name"], BASE, quote(f["name"]), f["syntax"]))
        out.append("")
        out.append("## SQL queries")
        out.append("")
        for q in SQL[:150]:
            out.append("- [%s](%s/sql/q/%s)" % (clean_en(q.get("title_en") or "", lang, q["title_zh"]), BASE, q["id"]))
        out.append("")
        out.append("## Files")
        out.append("")
        out.append("- `/llms.txt`: page map for this language")
        out.append("- `/en/llms.txt`: English page map")
        out.append("- `/sitemap.xml`: all URLs")
    return "\n".join(out) + "\n"


def formula_md(it, lang):
    title = V(fv(it, "title", lang), lang)
    parts = ["# " + title, ""]
    parts.append("```excel")
    parts.append(clean_en(it["example"], lang, it["example"]))
    parts.append("```")
    parts.append("")
    parts.append("**" + L("说明", "Explanation", lang) + "**: " + clean_en(fv(it, "explain", lang), lang, "Generated formula for this scenario."))
    parts.append("")
    parts.append("**" + L("兼容", "Compatibility", lang) + "**: " + str(it.get("compat", "")))
    parts.append("")
    parts.append(L("来源页面", "Source page", lang) + ": " + BASE + P("/formula/" + it["id"], lang))
    return "\n".join(parts) + "\n"


def function_md(f, lang):
    parts = ["# " + f["name"], ""]
    parts.append("```excel")
    parts.append(f["syntax"])
    parts.append("```")
    parts.append("")
    parts.append("**" + L("分类", "Category", lang) + "**: " + (FUNC_CAT_EN.get(f["category"], f["category"]) if lang == "en" else f["category"]))
    parts.append("")
    parts.append("**" + L("兼容", "Compatibility", lang) + "**: " + str(f.get("compat", "")))
    parts.append("")
    parts.append("**" + L("示例", "Example", lang) + "**: `" + V(fv(f, "example", lang), lang) + "`")
    parts.append("")
    parts.append(L("来源页面", "Source page", lang) + ": " + BASE + P("/function/" + quote(f["name"]), lang))
    return "\n".join(parts) + "\n"


def sql_md(it, lang):
    title = clean_en(it.get("title_en") or "", lang, it["title_zh"])
    parts = ["# " + title, ""]
    parts.append("```sql")
    parts.append(code_en(it.get("sql", ""), lang))
    parts.append("```")
    ex = it.get("explain") or ""
    if ex:
        parts.append("")
        parts.append("**" + L("说明", "Explanation", lang) + "**: " + clean_en(fv(it, "explain", lang), lang, ex))
    parts.append("")
    parts.append(L("来源页面", "Source page", lang) + ": " + BASE + P("/sql/q/" + it["id"], lang))
    return "\n".join(parts) + "\n"


def _unquote_entities(s):
    """把 HTML 实体还原成纯文本，用于分享卡片上的代码行。"""
    return (s.replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")
            .replace("&lt;", "<").replace("&gt;", ">").replace("<br>", " ")
            .replace("\n", " ").strip())


SECTION_OG = {
    "blog": ("博客 — Excel 公式实战文章", "Blog — Excel formula articles in practice",
             "=IFERROR(VLOOKUP(A2,B:C,2,FALSE),\"missing\")", "实战文章与排错", "practical articles and debugging"),
    "guide": ("教程 — Excel 公式基础", "Guides — Excel formula basics",
             "=TEXTJOIN(\", \",TRUE,A2:A5)", "从入门到实战", "beginner to practical"),
    "formulas": ("公式生成 — 一句话出公式", "Formula generation — one sentence, one formula",
             "=SUMIFS(D:D,B:B,\"March\",C:C,\">100\")", "场景模板与引用提取", "scenario templates and reference extraction"),
    "excel-formulas": ("Excel 公式大全", "The Excel formula catalogue",
             "=FILTER(A2:B10,B2:B10>0)", "按用途分组的函数目录", "functions grouped by job"),
    "cheatsheet": ("快捷键与函数速查表", "Keyboard and function cheat sheet",
             "=XLOOKUP(A2,B:B,C:C,\"missing\")", "一屏速查", "one-screen reference"),
    "code": ("算法与代码实现", "Algorithms and code implementations",
             "def quick_sort(nums): return sorted(nums)", "Python / JavaScript / Go", "Python / JavaScript / Go"),
    "algorithms": ("算法目录", "Algorithm library",
             "def quick_sort(nums):", "排序 / 查找 / 栈 / 哈希", "sort / search / stack / hash"),
    "sql": ("SQL 生成 — 一句话出查询", "SQL generation — one sentence, one query",
             "SELECT dept, COUNT(*) FROM t GROUP BY dept", "模板与查询生成", "templates and query generation"),
    "queries": ("SQL 查询模板库", "SQL query template library",
             "SELECT col, COUNT(*) FROM t GROUP BY col HAVING COUNT(*) > 1", "去重 / 分组 / 窗口函数", "dedupe, grouping and window functions"),
    "sql-errors": ("SQL 报错对照", "SQL error reference",
             "SELECT col FROM t WHERE col IS NOT NULL", "错误码与修复写法", "codes and the fixes that work"),
    "faq": ("常见问题", "Frequently asked questions",
             "=IFERROR(VLOOKUP(A2,B:C,2,FALSE),\"missing\")", "引擎、额度与数据存储", "engine, quotas and where data lives"),
    "stats": ("站点统计", "Site statistics",
             "=COUNTA(A:A)", "内容规模一览", "how much content is here"),
    "templates": ("表格模板下载", "Spreadsheet template downloads",
             "=SUMIFS(D:D,B:B,\"March\")", "可直接用的 CSV 模板", "CSV templates you can use directly"),
    "excel-vs-sheets": ("Excel 与 Google Sheets 的差异", "Excel versus Google Sheets",
             "=ARRAYFORMULA(A2:A10*2)", "真正会影响结果的差异", "the differences that change results"),
    "errors": ("Excel 错误码速查", "Excel error codes",
             "=IFERROR(VLOOKUP(A2,B:C,2,FALSE),\"#N/A\")", "成因与修复写法", "causes and the repairs that work"),
}


def og_section(key, lang):
    """栏目页的分享卡片地址。"""
    return BASE + "/og/section/" + key + ".png" + ("?lang=en" if lang == "en" else "")


def og_png(kind, ident, lang):
    """生成（或读取缓存的）分享卡片。返回 PNG 字节或 None。"""
    import subprocess
    title = ""
    code = ""
    label = ""
    if kind == "formula":
        it = find_item(ident)
        if not it:
            return None
        title = V(fv(it, "title", lang), lang)
        code = clean_en(it["example"], lang, it["example"])
        label = "formula · " + (CAT_EN.get(it["category"], it["category"]) if lang == "en" else it["category"])
    elif kind == "function":
        f = find_func(unquote(ident))
        if not f:
            return None
        title = f["name"] + (" 函数语法" if lang == "zh" else " syntax")
        code = f["syntax"]
        label = "function · " + (FUNC_CAT_EN.get(f["category"], f["category"]) if lang == "en" else f["category"])
    elif kind == "sql":
        it = next((x for x in SQL if x["id"] == ident), None)
        if not it:
            return None
        title = clean_en(it.get("title_en") or "", lang, it["title_zh"])
        code = code_en(it.get("sql", ""), lang)[:90]
        label = "sql · " + (SQL_CAT_EN.get(it.get("category", ""), it.get("category", "")) if lang == "en" else it.get("category", "query"))
    elif kind == "convert":
        title = "PDF / Word / Excel 互转" if lang == "zh" else "PDF, Word and Excel conversion"
        code = "=VLOOKUP(A2,B:D,3,FALSE)"
        label = "converter · " + ("文档转换" if lang == "zh" else "document tools")
    elif kind == "site":
        title = "公式精灵 — Excel 公式与 SQL 自动生成" if lang == "zh" else "FormulaBot — Excel formulas and SQL, generated"
        code = "=IFERROR(VLOOKUP(A2,B:C,2,FALSE),\"missing\")"
        label = "formula generator · excel & sheets"
    elif kind == "section":
        s = SECTION_OG.get(ident)
        if not s:
            return None
        title = s[0] if lang == "zh" else s[1]
        code = s[2]
        label = s[3] if lang == "zh" else s[4]
    elif kind == "blog":
        b = next((x for x in BLOG if x["slug"] == ident), None)
        if not b:
            return None
        title = clean_en(fv(b, "title", lang), lang, b["slug"])
        m = re.search(r"<code>(.*?)</code>", b.get("body", ""), re.S)
        code = _unquote_entities(m.group(1))[:90] if m else clean_en(fv(b, "desc", lang), lang, "")[:90]
        tags = clean_list(fv(b, "tags", lang, b.get("tags", [])), lang, [])[:2]
        label = "article · " + (" · ".join(tags) if tags else ("blog" if lang == "en" else "博客"))
    elif kind == "guide":
        g = next((x for x in GUIDES if x["slug"] == ident), None)
        if not g:
            return None
        title = clean_en(fv(g, "title", lang), lang, g["slug"])
        m = re.search(r"<pre>(.*?)</pre>", g.get("body", ""), re.S) or re.search(r"<code>(.*?)</code>", g.get("body", ""), re.S)
        code = _unquote_entities(m.group(1))[:90] if m else clean_en(fv(g, "desc", lang), lang, "")[:90]
        label = "guide · " + (clean_en(fv(g, "level", lang), lang, g.get("level", "")) + " · " +
                              ("%d min" % g.get("minutes", 6) if lang == "en" else "%d 分钟" % g.get("minutes", 6)))
    elif kind == "algo":
        a = next((x for x in ALGO if x["id"] == ident), None)
        if not a:
            return None
        title = clean_en(a.get("name_en") or "", lang, a["name_zh"])
        impl = a.get("impl") or {}
        code = (impl.get("python") or impl.get("js") or a.get("usage_en") or a.get("usage_zh") or "").replace("\n", " ")[:90]
        cx = a.get("complexity") or {}
        label = "algorithm · " + (clean_en(cx.get("time", ""), lang, cx.get("time", "")) or "O(n log n)")
    elif kind == "sqlref":
        title = "SQL 语法速查" if lang == "zh" else "SQL syntax cheat sheet"
        code = "SELECT col, COUNT(*) FROM t GROUP BY col HAVING COUNT(*) > 1"
        label = "sql reference · " + ("查询语法与窗口函数" if lang == "zh" else "query grammar and window functions")
    elif kind == "pricing":
        title = "Pro 授权 · ¥9 / 月" if lang == "zh" else "Pro licence · $9 / month"
        code = "=IFERROR(VLOOKUP(A2,B:C,2,FALSE),\"missing\")"
        label = "pricing · " + ("批量生成与离线引擎" if lang == "zh" else "batch generation and offline engine")
    elif kind == "stories":
        s = STORIES[0] if STORIES else None
        title = (clean_en(s.get("title_en") or "", lang, s.get("title_zh", "创业者案例")) if s
                 else ("创业者案例" if lang == "zh" else "Founder stories"))
        code = ((s.get("income_en") or s.get("income", "")) if s else "")[:90] or "=SUMIFS(D:D,B:B,\"March\")"
        label = "stories · " + ("真实收入拆解" if lang == "zh" else "real revenue breakdown")
    else:
        return None
    os.makedirs(OG_DIR, exist_ok=True)
    key = "%s-%s-%s.png" % (kind, re.sub(r"[^a-z0-9.]+", "-", ident.lower())[:48], lang)
    fp = os.path.join(OG_DIR, key)
    if not os.path.isfile(fp):
        try:
            proc = subprocess.run([PYVENV, OG_TOOL, fp, title, code, label, lang],
                                  capture_output=True, text=True, timeout=30)
            if proc.returncode != 0 or not os.path.isfile(fp):
                return None
        except Exception:
            return None
    try:
        with open(fp, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def csv_cell(s):
    """CSV 单元格转义：内部双引号翻倍，含逗号/引号/换行时用引号包住。"""
    s = str(s)
    q = '"' in s or "," in s or "\n" in s
    return ('"%s"' % s.replace('"', '""')) if q else s

def saved_page(lang="zh"):
    items = load_store("saved.json")
    counts = {}
    for s in items:
        counts[s["id"]] = counts.get(s["id"], 0) + 1
    ranked = sorted(counts.items(), key=lambda x: -x[1])
    cards = []
    for fid, n in ranked:
        it = find_item(fid)
        if not it:
            continue
        cards.append('<div class="item"><h3><a href="%s">%s</a> <span class="badge">%s%s</span></h3><div class="code">%s</div><p class="muted">%s</p></div>'
                     % (P("/formula/" + fid, lang), escp(V(fv(it, "title", lang), lang)), n,
                        L(" 次", " saves", lang), hl_static(clean_en(V(it["example"], lang), lang, it["example"])),
                        escp(CAT_EN.get(it["category"], it["category"]) if lang == "en" else it["category"])))
    top = "".join('<div class="item"><h3><a href="%s">%s</a></h3><div class="code">%s</div><p class="muted">%s</p></div>'
                  % (P("/formula/" + it["id"], lang), escp(V(fv(it, "title", lang), lang)), hl_static(clean_en(V(it["example"], lang), lang, it["example"])),
                     escp(CAT_EN.get(it["category"], it["category"]) if lang == "en" else it["category"])) for it in CATALOG[:10])
    body = f"""<h1>{L("收藏榜", "Most Saved", lang)}</h1><p class="lede">{L("服务器端记录的收藏排名（共 %d 次）。没有收藏时显示站内最常用的 10 条。", "Save counts recorded server-side (%d total). With no saves yet, the ten most-used formulas are shown.", lang) % len(items)}</p>
<div class="row"><button class="btn ghost" id="dlcsv">{L("导出这份榜单 CSV", "Export this list as CSV", lang)}</button><span class="meta">{L("导出不含邮箱，只含标题与公式", "The export contains titles and formulas only, no email addresses", lang)}</span></div>
<div class="list">{"".join(cards) or top}</div>
<p class="note">{L("首页生成后点「收藏这条」即上榜；Pro 版会绑定账号并按项目分库。", "Saving a formula from the generator puts it on this list; Pro links saves to an account and splits them by project.", lang)}</p>"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
document.getElementById('dlcsv').addEventListener('click',()=>{
  const rows=[...document.querySelectorAll('.list .item')];
  if(!rows.length){toast(LBL.empty);return;}
  const cell=s=>{s=String(s);return (s.includes('"')||s.includes(','))?'"'+s.replace(/"/g,'""')+'"':s;};
  const csv=LBL.head+'\\n'+rows.map(el=>{
    const a=el.querySelector('h3 a'), c=el.querySelector('.code'), m=el.querySelector('.muted');
    return cell(a?a.textContent:'')+','+cell(c?c.textContent:'')+','+cell(m?m.textContent:'');
  }).join('\\n');
  const a=document.createElement('a');a.href='data:text/csv;charset=utf-8,'+encodeURIComponent('\\ufeff'+csv);a.download='formula-save.csv';a.click();
  toast(LBL.exported+' '+rows.length);
});
</script>""" % json.dumps({"empty": L("榜单是空的", "The list is empty", lang),
                          "head": L("标题,公式,分类", "title,formula,category", lang),
                          "exported": L("已导出 ", "Exported ", lang)}, ensure_ascii=False)
    return render(L("收藏榜 — 公式精灵 FormulaBot", "Most Saved — FormulaBot", lang),
                  L("站内公式收藏次数排名与常用公式推荐，可导出 CSV。",
                    "Formula save rankings and the most-used formulas, exportable as CSV.", lang),
                  body, P("/saved", lang), script)

def pricing_page(lang="zh"):
    paid = revenue_total()
    if lang == "en":
        body = f"""<h1>Pricing</h1><p class="lede">Start free. Pay when volume, saved libraries and unlimited generation start to matter.</p>
<div class="grid3">
  <div class="card"><div class="kicker">Free</div><div style="font-size:30px;font-weight:800">$0</div>
    <ul class="feat"><li><i>✓</i>Formula generation, {len(CATALOG)} scenarios + detail pages</li><li><i>✓</i>{len(FUNCTIONS)} function entries</li>
        <li><i>✓</i>{len(SQL)} SQL templates and {len(ALGO)} algorithm implementations readable</li>
        <li><i>✓</i>{FREE_QUOTA} SQL and {FREE_QUOTA} algorithm generations per day per visitor</li></ul>
    <a class="btn ghost" href="/en">Use it now</a></div>
  <div class="card hl popular"><div class="ribbon">Most popular</div><div class="kicker">Pro</div><div style="font-size:30px;font-weight:800">$9<span class="meta">/month</span></div>
    <ul class="feat"><li><i>✓</i>Unlimited SQL and algorithm generation</li><li><i>✓</i>Batch 200 lines plus CSV export</li>
        <li><i>✓</i>Saved library, naming, sync across devices</li><li><i>✓</i>Priority model-backed generation</li></ul>
    <div class="row"><a class="btn" href="/en/checkout?plan=pro">Checkout</a><a class="btn ghost" href="/en/redeem">Redeem a key</a></div></div>
  <div class="card"><div class="kicker">Team</div><div style="font-size:30px;font-weight:800">$39<span class="meta">/month</span></div>
    <ul class="feat"><li><i>✓</i>5 members sharing one saved library</li><li><i>✓</i>Internal formula and SQL conventions</li>
        <li><i>✓</i>Bring your own LLM gateway</li><li><i>✓</i>Shared batch quota, early access to new templates</li></ul>
    <div class="row"><a class="btn ghost" href="/en/checkout?plan=team">Checkout</a><a class="btn ghost" href="/contact">Ask a question</a></div></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">Annual</div><div style="font-size:30px;font-weight:800">$79<span class="meta">/year</span></div>
    <p class="muted">Pro features billed once for twelve months — about 26% cheaper than monthly.</p>
    <div class="row"><a class="btn" href="/en/checkout?plan=year">Checkout annual</a><a class="btn ghost" href="/en/redeem">Redeem a key</a></div></div>
  <div class="card"><div class="kicker">What annual covers</div>
    <ul class="feat"><li><i>✓</i>Everything in Pro for 12 months</li><li><i>✓</i>Key sent after payment, redeem whenever</li>
        <li><i>✓</i>Renew or stop before the term ends</li></ul>
    <p class="muted">Use <code>plan=year</code> at checkout.</p></div>
  <div class="card"><div class="kicker">Compare</div>
    <div class="statgrid tight"><div><b>$9</b><span>/month</span></div><div><b>$79</b><span>/year</span></div><div><b>$29</b><span>saved</span></div></div>
    <p class="muted">Most buyers start monthly and move to annual after the first month.</p></div>
</div>
<p class="note">Checkout creates an order and a payment link; redeeming the key that comes back removes the daily quota for your account.</p>
<h2>Frequently asked</h2><dl class="faq">
  <dt>Refunds?</dt><dd>Full refund inside 7 days, cancel any time.</dd>
  <dt>Where is data stored?</dt><dd>Order email and saved entries live on this server; nothing is shared with third parties.</dd>
  <dt>Is the SQL library licensed?</dt><dd>Patterns are original templates written for this site; use them in your product without restriction.</dd>
</dl>"""
        script = COMMON_SCRIPT
        return render("Pricing — FormulaBot", "Free formula and SQL browsing; Pro $9/month removes quotas and unlocks batch plus saved libraries.",
                      body, "/en/pricing", script, og=BASE + "/og/pricing.png?lang=en")

    body = f"""<h1>定价</h1><p class="lede">先免费用，量上来、要收藏库和不限额时再付费。</p>
<div class="grid3">
  <div class="card"><div class="kicker">Free</div><div style="font-size:30px;font-weight:800">$0</div>
    <ul class="feat"><li><i>✓</i>公式生成不限交互，{len(CATALOG)} 条场景 + 详情页</li><li><i>✓</i>{len(FUNCTIONS)} 个函数手册</li>
        <li><i>✓</i>{len(SQL)} 条 SQL 模板、{len(ALGO)} 个算法实现可自由阅读复制</li>
        <li><i>✓</i>每访客每天 {FREE_QUOTA} 次 SQL 生成、{FREE_QUOTA} 次算法生成</li></ul>
    <a class="btn ghost" href="/">立即使用</a></div>
  <div class="card hl popular"><div class="ribbon">最多人选</div><div class="kicker">Pro</div><div style="font-size:30px;font-weight:800">$9<span class="meta">/月</span></div>
    <ul class="feat"><li><i>✓</i>SQL 与算法生成不限次数</li><li><i>✓</i>批量 200 行 + 导出 CSV</li><li><i>✓</i>收藏库、命名、跨设备同步</li><li><i>✓</i>优先接入模型生成</li></ul>
    <div class="row"><a class="btn" href="/checkout?plan=pro">下单开通</a><a class="btn ghost" href="/redeem">卡密激活</a></div></div>
  <div class="card"><div class="kicker">团队</div><div style="font-size:30px;font-weight:800">$39<span class="meta">/月</span></div>
    <ul class="feat"><li><i>✓</i>5 个成员共享收藏库</li><li><i>✓</i>内部公式与 SQL 规范</li><li><i>✓</i>可接内部 LLM 网关</li><li><i>✓</i>批量额度共享、模板表优先更新</li></ul>
    <div class="row"><a class="btn ghost" href="/checkout?plan=team">下单开通</a><a class="btn ghost" href="/contact">提需求</a></div></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">年付</div><div style="font-size:30px;font-weight:800">$79<span class="meta">/年</span></div>
    <p class="muted">Pro 全部能力按年结算一次，比按月付省约 26%。</p>
    <div class="row"><a class="btn" href="/checkout?plan=year">年付下单</a><a class="btn ghost" href="/redeem">卡密激活</a></div></div>
  <div class="card"><div class="kicker">年付包含</div>
    <ul class="feat"><li><i>✓</i>Pro 全部能力，覆盖 12 个月</li><li><i>✓</i>支付后发卡密，随时激活</li><li><i>✓</i>到期前可续或停</li></ul>
    <p class="muted">下单时填 <code>plan=year</code>。</p></div>
  <div class="card"><div class="kicker">对比</div>
    <div class="statgrid tight"><div><b>$9</b><span>/月</span></div><div><b>$79</b><span>/年</span></div><div><b>$29</b><span>省下</span></div></div>
    <p class="muted">多数人先按月开，一个月后转年付。</p></div>
</div>
<p class="note">下单会生成订单与支付链接，拿到卡密后在「卡密激活」页解除每日额度限制。已支付订单 {paid} 笔。</p>
<h2>订阅常见问题</h2><dl class="faq">
  <dt>能退款吗？</dt><dd>7 天内全额退，随时可停。</dd>
  <dt>数据存在哪？</dt><dd>订单邮箱与收藏存在本站服务器，不共享给第三方。</dd>
  <dt>SQL 模板能商用吗？</dt><dd>都是本站原创的模板，可以直接用在你的产品里。</dd>
</dl>"""
    script = COMMON_SCRIPT
    return render("定价 — 公式精灵 FormulaBot", "免费浏览公式与 SQL；Pro $9/月 解除额度限制并解锁批量与收藏库；团队版 $39/月。",
                  body, "/pricing", script, og=BASE + "/og/pricing.png")


def checkout_page(lang="zh"):
    if lang == "en":
        body = """<h1>Checkout</h1><p class="lede">Pick a plan, leave an email, get an order id and a payment link. Redeem the key afterwards.</p>
<div class="paybox">
  <div class="row">
    <select id="plan" class="select"><option value="pro">Pro · $9/month</option><option value="team">Team · $39/month</option><option value="year">Annual · $79/year</option></select>
    <input class="inline-input" type="email" id="email" placeholder="your@email.com">
    <button class="btn" id="go">Create order</button><span class="meta" id="stat"></span>
  </div>
  <div id="out"></div>
</div>
<h2>How payment works here</h2>
<ol><li>Create the order — we store it as pending.</li>
<li>Pay through the link we return (Stripe checkout when configured, otherwise we reply with a manual transfer note).</li>
<li>Redeem the key on <a href="/en/redeem">the redeem page</a>; the quota lift is tied to the email and this visitor.</li></ol>
<p class="note">No card data touches this server. Prices are USD.</p>"""
        script = COMMON_SCRIPT + """
<script>
async function go(){
  const email=(document.getElementById('email').value||'').trim();
  const plan=document.getElementById('plan').value;
  if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(email)){toast('enter a valid email');document.getElementById('email').focus();return;}
  document.getElementById('stat').textContent='creating order…';
  try{
    const r=await fetch('/api/checkout',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,plan})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent='order '+d.order_id;
    document.getElementById('out').innerHTML='<div class="item"><h3>'+esc(d.order_id)+' · '+esc(d.plan)+' · $'+esc(d.amount)+'</h3>'
      +'<p class="muted">'+esc(d.message)+'</p>'+(d.pay_url?'<div class="row"><a class="btn" href="'+d.pay_url+'">Open payment link</a></div>':'')
      +'<div class="row"><button class="btn tiny ghost" data-cp="'+esc(d.order_id)+'">Copy order id</button></div></div>';
  }catch(e){document.getElementById('stat').textContent='request failed: '+esc(e.message);}
}
document.getElementById('go').addEventListener('click',go);
</script>"""
        return render("Checkout — FormulaBot", "Create a Pro, Team or annual order and get a payment link.", body, "/en/checkout", script)

    body = """<h1>下单开通</h1><p class="lede">选套餐、留邮箱，拿到订单号和支付链接，然后用卡密激活。</p>
<div class="paybox">
  <div class="row">
    <select id="plan" class="select"><option value="pro">Pro · $9/月</option><option value="team">团队 · $39/月</option><option value="year">年付 · $79/年</option></select>
    <input class="inline-input" type="email" id="email" placeholder="你的邮箱">
    <button class="btn" id="go">创建订单</button><span class="meta" id="stat"></span>
  </div>
  <div id="out"></div>
</div>
<h2>支付流程</h2>
<ol><li>创建订单，我们记为待支付。</li>
<li>按返回的链接付款（配置了 Stripe 就是 Stripe 结账页，否则回复人工转账说明）。</li>
<li>在「卡密激活」页兑换卡密，解除每日额度并绑定邮箱与当前访客。</li></ol>
<p class="note">银行卡信息不经过本站服务器。价格以美元计。</p>"""
    script = COMMON_SCRIPT + """
<script>
async function go(){
  const email=(document.getElementById('email').value||'').trim();
  const plan=document.getElementById('plan').value;
  if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(email)){toast('先填一个有效邮箱');document.getElementById('email').focus();return;}
  document.getElementById('stat').textContent='创建订单中…';
  try{
    const r=await fetch('/api/checkout',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,plan})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent='订单 '+d.order_id;
    document.getElementById('out').innerHTML='<div class="item"><h3>'+esc(d.order_id)+' · '+esc(d.plan)+' · $'+esc(d.amount)+'</h3>'
      +'<p class="muted">'+esc(d.message)+'</p>'+(d.pay_url?'<div class="row"><a class="btn" href="'+d.pay_url+'">打开支付链接</a></div>':'')
      +'<div class="row"><button class="btn tiny ghost" data-cp="'+esc(d.order_id)+'">复制订单号</button></div></div>';
  }catch(e){document.getElementById('stat').textContent='请求失败：'+esc(e.message);}
}
document.getElementById('go').addEventListener('click',go);
</script>"""
    return render("下单开通 — 公式精灵 FormulaBot", "创建 Pro、团队或年付订单，获得订单号与支付链接。", body, "/checkout", script)


def redeem_page(lang="zh"):
    if lang == "en":
        body = """<h1>Redeem a key</h1><p class="lede">Paste the key from your order. A valid unused key removes the daily quota and records the paid plan.</p>
<div class="paybox">
  <div class="row">
    <input class="inline-input" id="code" placeholder="FB-XXXX-XXXX">
    <input class="inline-input" type="email" id="email" placeholder="email the key should bind to">
    <button class="btn" id="go">Redeem</button><span class="meta" id="stat"></span>
  </div>
</div>
<p class="note">Keys are single use. If a key was already used on another visitor, contact us and we issue a new one.</p>
<h2>What unlocks</h2><ul><li>Unlimited SQL generation</li><li>Unlimited algorithm generation</li>
<li>Batch export and saved library on the bound email</li></ul>
<p class="note">Once it activates, go to <a href="/en/batch">batch generate</a> for multi-line answers, or keep using the <a href="/en/sql">SQL generator</a> and the <a href="/en/code">code generator</a>; saved formulas stay in the <a href="/en/saved">saved list</a>.</p>"""
        script = COMMON_SCRIPT + """
<script>
async function go(){
  const code=(document.getElementById('code').value||'').trim();
  const email=(document.getElementById('email').value||'').trim();
  if(!code){toast('paste a key');document.getElementById('code').focus();return;}
  document.getElementById('stat').textContent='checking…';
  try{
    const r=await fetch('/api/redeem',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,email})});
    const d=await r.json();
    document.getElementById('stat').textContent=d.ok?('activated '+d.plan):d.error;
    if(d.ok){document.getElementById('code').value='';document.getElementById('email').value='';toast('Unlocked: batch generate answers several questions at once, and SQL / code generation no longer counts against quota');}
  }catch(e){document.getElementById('stat').textContent='request failed: '+esc(e.message);}
}
document.getElementById('go').addEventListener('click',go);
</script>"""
        return render("Redeem a key — FormulaBot", "Activate a purchase key to remove daily generation quotas.", body, "/en/redeem", script)

    body = """<h1>卡密激活</h1><p class="lede">粘贴订单里的卡密。有效的未使用卡密会解除每日额度，并记录已支付的套餐。</p>
<div class="paybox">
  <div class="row">
    <input class="inline-input" id="code" placeholder="FB-XXXX-XXXX">
    <input class="inline-input" type="email" id="email" placeholder="要绑定的邮箱">
    <button class="btn" id="go">激活</button><span class="meta" id="stat"></span>
  </div>
</div>
<p class="note">卡密一次性使用。如果这张已在别的访客上用掉，联系我们补发。</p>
<h2>激活后解锁</h2><ul><li>SQL 生成不限次数</li><li>算法生成不限次数</li>
<li>批量导出与收藏库绑定到该邮箱</li></ul>
<p class="note">激活完成后直接去<a href="/batch">批量生成</a>一次答完多个问题，或在<a href="/sql">SQL 生成器</a>、<a href="/code">算法生成器</a>里继续用；收藏的公式在<a href="/saved">收藏榜</a>。</p>"""
    script = COMMON_SCRIPT + """
<script>
async function go(){
  const code=(document.getElementById('code').value||'').trim();
  const email=(document.getElementById('email').value||'').trim();
  if(!code){toast('先粘贴卡密');document.getElementById('code').focus();return;}
  document.getElementById('stat').textContent='校验中…';
  try{
    const r=await fetch('/api/redeem',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,email})});
    const d=await r.json();
    document.getElementById('stat').textContent=d.ok?('已激活 '+d.plan):d.error;
    if(d.ok){document.getElementById('code').value='';document.getElementById('email').value='';toast('已解锁：去批量生成一次答多个问题，SQL 与算法生成也不再限次数');}
  }catch(e){document.getElementById('stat').textContent='请求失败：'+esc(e.message);}
}
document.getElementById('go').addEventListener('click',go);
</script>"""
    return render("卡密激活 — 公式精灵 FormulaBot", "兑换购买卡密，解除每日生成额度限制并绑定套餐。", body, "/redeem", script)

def quota_note(lang):
    if lang == "en":
        return ("Free quota: %d SQL generations and %d algorithm generations per day per visitor. "
                "Redeem a key after checkout to remove the limit." % (FREE_QUOTA, FREE_QUOTA))
    return ("免费额度：每个访客每天 %d 次 SQL 生成、%d 次算法生成。下单后用卡密激活即可解除限制。" % (FREE_QUOTA, FREE_QUOTA))


def sql_hero(lang):
    if lang == "en":
        return """<div class="hero">
  <div>
    <div class="kicker">Database toolkit · commercial edition</div>
    <h1>SQL that answers plain questions</h1>
    <p class="lede">Describe what you want to fetch or change, get runnable SQL for MySQL, PostgreSQL, SQLite and SQL Server,
    with the differences spelled out. %d patterns, %d error fixes, %d syntax entries.</p>
  </div>
  <div class="aside">
    <div class="card"><h3>How it runs</h3>
      <div class="pipeline"><div class="node"><i>✎</i><span>Your sentence</span></div><div class="wire"></div>
      <div class="node"><i>ƒ</i><span>Pattern match and slot fill</span></div><div class="wire"></div>
      <div class="node"><i>⌘</i><span>Rewritten for the engine you pick</span></div></div>
    </div>
    <div class="card"><h3>Engines</h3><p class="muted">MySQL · PostgreSQL · SQLite · SQL Server — one prompt, four outputs.</p></div>
  </div>
</div>""" % (len(SQL), len(SQL_ERR), len(SQL_REF))
    return """<div class="hero">
  <div>
    <div class="kicker">数据库工具箱 · 商用版</div>
    <h1>用一句话拿到能跑的 SQL</h1>
    <p class="lede">描述你要取什么数据、改什么数据，直接给出 MySQL / PostgreSQL / SQLite / SQL Server 四种方言的可执行语句，
    并把方言差异写清楚。%d 条语句模式、%d 条报错排查、%d 条语法速查。</p>
  </div>
  <div class="aside">
    <div class="card"><h3>运行步骤</h3>
      <div class="pipeline"><div class="node"><i>✎</i><span>一句话需求</span></div><div class="wire"></div>
      <div class="node"><i>ƒ</i><span>模式匹配 + 槽位填充</span></div><div class="wire"></div>
      <div class="node"><i>⌘</i><span>按选定引擎改写</span></div></div>
    </div>
    <div class="card"><h3>四种引擎</h3><p class="muted">MySQL · PostgreSQL · SQLite · SQL Server — 一次提问，四份输出。</p></div>
  </div>
</div>""" % (len(SQL), len(SQL_ERR), len(SQL_REF))


SQL_EXAMPLES = [
    ("取最近 30 天订单按金额排序", "en", "last 30 days orders sorted by amount"),
    ("按部门统计订单数量与总金额", "en", "count and sum orders by department"),
    ("两个表关联找出没有匹配的订单", "en", "join two tables and find unmatched rows"),
    ("每个部门金额最高的前 3 个订单", "en", "top 3 orders per department by amount"),
    ("累计销售额 running total", "en", "running total of sales"),
    ("把金额大于 1000 的状态改成 paid", "en", "set status to paid where amount over 1000"),
    ("插入时主键冲突就更新", "en", "upsert on primary key conflict"),
]


def sql_page(lang="zh"):
    if lang == "en":
        body = """%s
<div class="tool"><textarea id="q" placeholder="Example: count orders per department and keep the top 10"></textarea>
<div class="row">
  <select id="dialect" class="select">
    <option value="mysql">MySQL</option><option value="postgres">PostgreSQL</option>
    <option value="sqlite">SQLite</option><option value="mssql">SQL Server</option>
  </select>
  <button class="btn" id="go">Generate SQL</button><span class="meta" id="stat"></span>
</div>
<div class="chips">%s</div>
<div id="out"></div></div>
<div class="statgrid">
  <div><b>%d</b><span>query patterns</span></div><div><b>%d</b><span>error fixes</span></div>
  <div><b>%d</b><span>syntax entries</span></div><div><b>4</b><span>dialects</span></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">Library</div><h3><a href="/en/sql/queries">SQL query library</a></h3>
    <p class="muted">Filters, aggregates, joins, window functions, writes, indexes — every entry copyable.</p></div>
  <div class="card"><div class="kicker">Reference</div><h3><a href="/en/sql/reference">SQL syntax sheet</a></h3>
    <p class="muted">WHERE to window frames, with support notes per engine.</p></div>
  <div class="card"><div class="kicker">Debug</div><h3><a href="/en/sql/errors">SQL error guide</a></h3>
    <p class="muted">1064, ONLY_FULL_GROUP_BY, duplicate key, deadlocks, timeouts.</p></div>
</div>
<p class="note">%s</p>
<h2>How the engine works</h2>
<ol><li>Match your wording against %d patterns by keyword and verb.</li>
<li>Fill slots: table, column, threshold, day window come out of your sentence.</li>
<li>Rewrite for the target engine and list what changes.</li></ol>
<p class="note">Patterns use placeholders such as <code>{table}</code> and <code>{amount}</code>; the generator replaces them from your sentence.</p>""" % (
            sql_hero("en"), "".join('<button class="chip" data-en="%s">%s</button>' % (e[2], e[2]) for e in SQL_EXAMPLES),
            len(SQL), len(SQL_ERR), len(SQL_REF), quota_note("en"), len(SQL))
        script = COMMON_SCRIPT + """
<script>
async function gen(text){
  document.getElementById('stat').textContent='generating…';
  const out=document.getElementById('out');out.innerHTML='';
  try{
    const r=await fetch('/api/sql',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({prompt:text,dialect:document.getElementById('dialect').value,locale:'en'})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent=d.title_en+' · '+d.dialect;
    const box=document.createElement('div');box.className='sqlbox';
    const items=Object.keys(d.by_dialect).map(k=>({key:k,label:DIA[k],html:'<div class="code">'+hlSql(d.by_dialect[k])+'</div>'}));
    tabs(box,items,d.dialect);
    out.appendChild(box);
    const row=document.createElement('div');row.className='row';
    row.innerHTML='<button class="btn tiny" data-cp="'+esc(d.sql)+'">Copy</button>'+
      '<span class="meta">'+esc(d.category_en||d.category||'')+' · <a href="'+d.link+'">full entry</a></span>';
    out.appendChild(row);
    const p=document.createElement('p');p.className='muted';p.textContent=d.explanation_en||d.explanation;out.appendChild(p);
    if(d.notes&&d.notes.length){const n=document.createElement('p');n.className='note';n.textContent=d.notes.join(' ');out.appendChild(n);}
  }catch(e){document.getElementById('stat').textContent='request failed: '+esc(e.message);}
}
var DIA={mysql:'MySQL',postgres:'PostgreSQL',sqlite:'SQLite',mssql:'SQL Server'};
document.getElementById('go').addEventListener('click',()=>{
  const t=document.getElementById('q').value.trim();
  if(!t){document.getElementById('stat').textContent='write a sentence first';return;}
  gen(t);
});
document.querySelectorAll('.chip').forEach(c=>c.addEventListener('click',()=>{document.getElementById('q').value=c.getAttribute('data-en');gen(c.getAttribute('data-en'));}));
</script>"""
        ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "SQL generator",
               "description": "Plain-language SQL generator for MySQL, PostgreSQL, SQLite and SQL Server."},
              crumbs(("/en/sql", "SQL"))]
        return render("SQL generator — FormulaBot", "Generate runnable SQL from plain English for MySQL, PostgreSQL, SQLite and SQL Server.",
                      body, "/en/sql", script, ld, og=og_section("sql", "en"))

    body = """%s
<div class="tool"><textarea id="q" placeholder="例如：按部门统计订单数量，金额合计，取前十"></textarea>
<div class="row">
  <select id="dialect" class="select">
    <option value="mysql">MySQL</option><option value="postgres">PostgreSQL</option>
    <option value="sqlite">SQLite</option><option value="mssql">SQL Server</option>
  </select>
  <button class="btn" id="go">生成 SQL</button><span class="meta" id="stat"></span>
</div>
<div class="chips">%s</div>
<div id="out"></div></div>
<div class="statgrid">
  <div><b>%d</b><span>语句模式</span></div><div><b>%d</b><span>报错排查</span></div>
  <div><b>%d</b><span>语法速查</span></div><div><b>4</b><span>方言</span></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">语句库</div><h3><a href="/sql/queries">SQL 语句库</a></h3>
    <p class="muted">筛选、聚合、关联、窗口函数、改数写入、索引优化，每条可复制。</p></div>
  <div class="card"><div class="kicker">速查</div><h3><a href="/sql/reference">SQL 语法速查</a></h3>
    <p class="muted">从 WHERE 到窗口帧，标注各引擎支持情况。</p></div>
  <div class="card"><div class="kicker">排错</div><h3><a href="/sql/errors">SQL 报错排查</a></h3>
    <p class="muted">1064、ONLY_FULL_GROUP_BY、重复键、死锁、锁等待、连接耗尽。</p></div>
</div>
<p class="note">%s</p>
<h2>引擎怎么工作</h2>
<ol><li>按关键词与动词把这句话匹配到 %d 条模式里最合适的一条。</li>
<li>填槽位：表名、列名、阈值、天数直接从句子里抽取。</li>
<li>按目标引擎改写，并把改了什么写出来。</li></ol>
<p class="note">模式里用 <code>{table}</code>、<code>{amount}</code> 这类槽位，生成时按你的句子替换。</p>""" % (
            sql_hero("zh"), "".join('<button class="chip" data-zh="%s">%s</button>' % (e[0], e[0]) for e in SQL_EXAMPLES),
            len(SQL), len(SQL_ERR), len(SQL_REF), quota_note("zh"), len(SQL))
    script = COMMON_SCRIPT + """
<script>
async function gen(text){
  document.getElementById('stat').textContent='生成中…';
  const out=document.getElementById('out');out.innerHTML='';
  try{
    const r=await fetch('/api/sql',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({prompt:text,dialect:document.getElementById('dialect').value})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent=d.title+' · '+DIA[d.dialect];
    const box=document.createElement('div');box.className='sqlbox';
    const items=Object.keys(d.by_dialect).map(k=>({key:k,label:DIA[k],html:'<div class="code">'+hlSql(d.by_dialect[k])+'</div>'}));
    tabs(box,items,d.dialect);
    out.appendChild(box);
    const row=document.createElement('div');row.className='row';
    row.innerHTML='<button class="btn tiny" data-cp="'+esc(d.sql)+'">复制 SQL</button>'+
      '<span class="meta">'+esc(d.category)+' · <a href="'+d.link+'">完整说明</a></span>';
    out.appendChild(row);
    const p=document.createElement('p');p.className='muted';p.textContent=d.explanation;out.appendChild(p);
    if(d.notes&&d.notes.length){const n=document.createElement('p');n.className='note';n.textContent=d.notes.join(' ');out.appendChild(n);}
  }catch(e){document.getElementById('stat').textContent='请求失败：'+esc(e.message);}
}
var DIA={mysql:'MySQL',postgres:'PostgreSQL',sqlite:'SQLite',mssql:'SQL Server'};
document.getElementById('go').addEventListener('click',()=>{
  const t=document.getElementById('q').value.trim();
  if(!t){document.getElementById('stat').textContent='先写一句需求';return;}
  gen(t);
});
document.querySelectorAll('.chip').forEach(c=>c.addEventListener('click',()=>{
  const t=c.getAttribute('data-zh');document.getElementById('q').value=t;gen(t);
}));
</script>"""
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "SQL 生成器",
           "description": "自然语言生成 MySQL / PostgreSQL / SQLite / SQL Server 可执行 SQL。"},
          crumbs(("/sql", "SQL 生成器"))]
    return render("SQL 生成器 — 公式精灵 FormulaBot", "把你的需求写成一句中文，生成 MySQL / PostgreSQL / SQLite / SQL Server 可执行 SQL；附方言差异、字段占位说明和常见报错修法，查询库和语法表可查。",
                  body, "/sql", script, ld, og=og_section("sql", "zh"))


def sql_queries_page(lang="zh"):
    groups = {}
    for it in SQL:
        groups.setdefault(it["cat"], []).append(it)
    order = [c for c in SQL_CATS if c in groups] + [c for c in groups if c not in SQL_CATS]
    sections = []
    for cat in order:
        items = groups[cat]
        title = SQL_CAT_EN.get(cat, cat) if lang == "en" else cat
        cards = []
        for it in items:
            name = it["title_en"] if lang == "en" else it["title_zh"]
            desc = clean_en(it["desc_en"] if lang == "en" else it["desc_zh"], lang, "A pattern you can paste; fill the slots with your own table and columns.")
            badges = "".join('<span class="badge">%s</span>' % DIALECT_NAME.get(d, d) for d in it.get("dialects", DIALECTS))
            cards.append('<div class="item"><h3><a href="%s">%s</a></h3><div class="code" data-sql="%s">%s</div>'
                         '<p class="muted">%s</p><div class="row">%s<button class="btn tiny ghost" data-cp="%s">%s</button></div></div>'
                         % (P("/sql/q/" + it["id"], lang), escp(name), escp(it["sql"]), hl_static_sql(it["sql"]), escp(desc), badges,
                            escp(it["sql"]), "Copy" if lang == "en" else "复制 SQL"))
        sections.append('<h2 id="%s">%s <span class="meta">%d</span></h2><div class="list">%s</div>' % (quote(SQL_CAT_EN.get(cat, cat) if lang == 'en' else cat), escp(title), len(items), "".join(cards)))
    empty = empty_block(lang, L("没有匹配的语句", "No pattern matches", lang), L("换关键词，如 join / window / group by。", "Try another keyword: join, window, group by.", lang))
    jump = jump_bar([(quote(SQL_CAT_EN.get(c, c) if lang == "en" else c), SQL_CAT_EN.get(c, c) if lang == "en" else c, len(groups[c])) for c in order], lang)
    if lang == "en":
        body = """<h1>SQL query library</h1>
<p class="lede">%d patterns grouped by intent. Each one is a template: replace the table and column names with yours.</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="Filter by keyword" autocomplete="off"><button class="clr" id="flt-clr">Clear</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① type a keyword ② filter live</span></div>%s%s
%s
<p class="note">%s</p>""" % (len(SQL), jump, empty, "".join(sections), quota_note("en"))
        title, desc = "SQL query library — FormulaBot", "%d SQL patterns for filtering, aggregation, joins, window functions, writes and indexes." % len(SQL)
    else:
        body = """<h1>SQL 语句库</h1>
<p class="lede">%d 条按意图归类的语句模板，表名与列名换成你自己的即可直接用。</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="按关键词过滤" autocomplete="off"><button class="clr" id="flt-clr">清空</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① 输入关键词 ② 实时过滤</span></div>%s%s
%s
<p class="note">%s</p>""" % (len(SQL), jump, empty, "".join(sections), quota_note("zh"))
        title, desc = "SQL 语句库 — 公式精灵 FormulaBot", "%d 条 SQL 语句模板：筛选、聚合、多表关联、窗口函数、改数写入、索引与事务。" % len(SQL)
    script = COMMON_SCRIPT + """
<script>
const rows=[...document.querySelectorAll('.list .item')];
const flt=document.getElementById('flt'), cnt=document.getElementById('cnt');
function apply(){
  const q=(flt.value||'').toLowerCase().trim();
  let n=0;
  rows.forEach(el=>{
    const hit=!q||el.textContent.toLowerCase().includes(q);
    el.style.display=hit?'':'none';
    if(hit)n++;
  });
  document.querySelectorAll('.list').forEach(s=>{
    const vis=[...s.querySelectorAll('.item')].some(e=>e.style.display!=='none');
    s.style.display=vis?'':'none';
  });
  cnt.textContent=q?(fbtxt('hit','Matching')+' '+n+' '+fbtxt('unit','rows')):(fbtxt('all','All')+' '+rows.length+' '+fbtxt('allShown','rows shown'));
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
flt.addEventListener('input',apply);
document.querySelectorAll('.code').forEach(c=>c.addEventListener('click',()=>cp(c.getAttribute('data-sql'))));
apply();
</script>""" + EMPTY_JS + JUMP_JS
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "SQL query library",
           "numberOfItems": len(SQL), "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                                           "name": it["title_en" if lang == "en" else "title_zh"],
                                                           "url": BASE + "/sql/q/" + it["id"]} for i, it in enumerate(SQL)]}]
    return render(title, desc, body, ("/en/sql/queries" if lang == "en" else "/sql/queries"), script, ld, og=og_section("queries", lang))


SQL_TOKEN = re.compile(r"\{[a-z0-9_]+\}|&quot;[^&]*?&quot;|\b[A-Z]{3,}\b|\b\d+(?:\.[0-9]+)?\b")


def hl_static_sql(sql):
    """单次遍历着色：槽位、字符串、大写关键字、数字。"""
    def repl(m):
        tok = m.group(0)
        if tok.startswith("{"):
            return '<span class="slot">%s</span>' % tok
        if tok.startswith("&quot;"):
            return '<span class="str">%s</span>' % tok
        if tok[0].isdigit():
            return '<span class="num">%s</span>' % tok
        return '<span class="kw">%s</span>' % tok
    return SQL_TOKEN.sub(repl, esc(sql))


def sql_item_page(item, lang="zh"):
    all_d = {}
    for d in DIALECTS:
        all_d[d], _ = sql_adapt(item["sql"], d, lang)
    notes = []
    for d in DIALECTS:
        s, ns = sql_adapt(item["sql"], d, lang)
        if ns:
            notes.append(("%s: %s" if lang == "en" else "%s：%s") % (DIALECT_NAME[d], ns[0]))
    kw = " · ".join(item.get("keywords_en", []) if lang == "en" else item.get("keywords_zh", []))
    boxes = "".join('<div class="sqlbox"><div class="tabbar"><span class="tab on">%s</span></div><div class="code">%s</div></div>'
                    % (DIALECT_NAME[d], hl_static_sql(all_d[d])) for d in DIALECTS)
    if lang == "en":
        body = """<div class="crumbs"><a href="/en/sql">SQL</a> / <a href="/en/sql/queries">library</a> / %s</div>
<h1>%s</h1><p class="lede">%s</p>
<p class="muted">category %s · keywords %s</p>
%s
<div class="row"><button class="btn" data-cp="%s">Copy PostgreSQL/MySQL version</button><span class="meta">slots: %s</span></div>
<h2>Engine differences</h2><ul>%s</ul>
<h2>Notes</h2><p class="muted">%s</p>
<h2>Related tools</h2><div class="grid3">
  <div class="card"><div class="kicker">Excel</div><h3><a href="/en/formulas">Spreadsheet formulas</a></h3><p class="muted">Same job inside Excel or Sheets.</p></div>
  <div class="card"><div class="kicker">Algorithms</div><h3><a href="/en/code/algorithms">Algorithm library</a></h3><p class="muted">Post-process rows in code.</p></div>
  <div class="card"><div class="kicker">Debug</div><h3><a href="/en/sql/errors">Error guide</a></h3><p class="muted">When the statement fails.</p></div>
</div>""" % (escp(item["title_en"]), escp(item["title_en"]), escp(item["desc_en"]),
             escp(SQL_CAT_EN.get(item["cat"], item["cat"])), escp(kw), boxes, escp(all_d["mysql"]),
             escp("{table} {col} {amount} {days}"), "".join("<li>%s</li>" % escp(n) for n in notes), escp(item.get("hint_en", "")))
        title = "%s — SQL library — FormulaBot" % item["title_en"]
        desc = item["desc_en"]
    else:
        body = """<div class="crumbs"><a href="/sql">SQL</a> / <a href="/sql/queries">语句库</a> / %s</div>
<h1>%s</h1><p class="lede">%s</p>
<p class="muted">英文标题：%s · 分类 %s · 关键词 %s</p>
%s
<div class="row"><button class="btn" data-cp="%s">复制 MySQL 版</button><span class="meta">槽位：%s</span></div>
<h2>方言差异</h2><ul>%s</ul>
<h2>使用提醒</h2><p class="muted">%s</p>
<h2>相关工具</h2><div class="grid3">
  <div class="card"><div class="kicker">表格</div><h3><a href="/formulas">场景公式库</a></h3><p class="muted">同样的事在 Excel / Sheets 里怎么写。</p></div>
  <div class="card"><div class="kicker">算法</div><h3><a href="/code/algorithms">算法目录</a></h3><p class="muted">取出的行在代码里二次处理。</p></div>
  <div class="card"><div class="kicker">排错</div><h3><a href="/sql/errors">SQL 报错排查</a></h3><p class="muted">语句跑不通时查这里。</p></div>
</div>""" % (escp(item["title_zh"]), escp(item["title_zh"]), escp(item["desc_zh"]), escp(item["title_en"]),
             escp(item["cat"]), escp(kw), boxes, escp(all_d["mysql"]), "{table} {col} {amount} {days}",
             "".join("<li>%s</li>" % escp(n) for n in notes), escp(item.get("hint_zh", "")))
        title = "%s — SQL 语句库 — 公式精灵 FormulaBot" % item["title_zh"]
        desc = item["desc_zh"]
    ld = [{"@context": "https://schema.org", "@type": "TechArticle", "headline": item["title_en" if lang == "en" else "title_zh"],
           "description": item["desc_en" if lang == "en" else "desc_zh"], "dependencies": "SQL",
           "url": BASE + ("/en/sql/q/" if lang == "en" else "/sql/q/") + item["id"]},
          crumbs(("/sql", "SQL"), ("/sql/queries", L("语句库", "SQL library", lang)), item["title_en"] if lang == "en" else item["title_zh"])]
    return render(title, desc, body, ("/en/sql/queries" if lang == "en" else "/sql/queries"), COMMON_SCRIPT, ld,
                  canon=BASE + ("/en/sql/q/" if lang == "en" else "/sql/q/") + item["id"],
                  og=BASE + "/og/sql/" + item["id"] + ".png" + ("?lang=en" if lang == "en" else ""),
                  mdalt=("/en/sql/q/" if lang == "en" else "/sql/q/") + item["id"] + ".md")


def sql_reference_page(lang="zh"):
    groups = {}
    for r in SQL_REF:
        groups.setdefault(r["cat"], []).append(r)
    order = [c for c in SQLREF_CAT_EN if c in groups] + [c for c in groups if c not in SQLREF_CAT_EN]
    sections = []
    for cat in order:
        items = groups[cat]
        title = SQLREF_CAT_EN.get(cat, clean_en(cat, lang, "Construct")) if lang == "en" else cat
        slug = SQLREF_CAT_EN.get(cat, cat) if lang == "en" else cat
        rows = []
        for r in items:
            sup = "".join('<span class="badge">%s</span>' % DIALECT_NAME.get(d, d) for d in r.get("support", DIALECTS))
            rows.append('<div class="item"><h3>%s <span class="meta">%s</span></h3><div class="code">%s</div>'
                        '<div class="code">%s</div><p class="muted">%s</p><div class="row">%s</div></div>'
                        % (escp(clean_en(r["name"], lang, r["sig"])),
                           escp(SQLREF_CAT_EN.get(r["cat"], clean_en(r["cat"], lang, "Construct"))),
                           hl_static_sql(clean_en(r["sig"], lang, r["sig"])), hl_static_sql(clean_en(r["ex"], lang, r["ex"])),
                           escp(clean_en(r["note_en"] if lang == "en" else r["note_zh"], lang,
                                         "Works as written on the engines badged below; others need a different form.")), sup))
        sections.append('<h2 id="%s">%s <span class="meta">%d</span></h2><div class="list">%s</div>'
                        % (quote(slug), escp(title), len(items), "".join(rows)))
    jump = jump_bar([(quote(SQLREF_CAT_EN.get(c, c) if lang == "en" else c),
                      SQLREF_CAT_EN.get(c, c) if lang == "en" else c, len(groups[c])) for c in order], lang)
    empty = empty_block(lang, L("没有匹配的语法条目", "No construct matches", lang),
                        L("换关键词，如 join / window / group by / index。",
                          "Try another keyword: join, window, group by, index.", lang))
    if lang == "en":
        body = """<h1>SQL syntax sheet</h1><p class="lede">%d entries: signature, a working example, and which engines accept it.</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="Filter by keyword" autocomplete="off"><button class="clr" id="flt-clr">Clear</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① type a keyword ② filter live</span></div>%s%s
%s
<p class="note">Badges show engines that accept the construct. Missing badge means the engine needs a different form.</p>""" % (len(SQL_REF), jump, empty, "".join(sections))
        title, desc = "SQL syntax sheet — FormulaBot", "%d SQL constructs with signature, example and engine support." % len(SQL_REF)
    else:
        body = """<h1>SQL 语法速查</h1><p class="lede">%d 条：写法、可用示例、以及哪些引擎接受。</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="按关键词过滤" autocomplete="off"><button class="clr" id="flt-clr">清空</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① 输入关键词 ② 实时过滤</span></div>%s%s
%s
<p class="note">徽标表示该引擎支持这种写法；没有徽标说明要换形式。</p>""" % (len(SQL_REF), jump, empty, "".join(sections))
        title, desc = "SQL 语法速查 — 公式精灵 FormulaBot", "%d 条 SQL 语法条目，含签名、示例与各引擎支持情况。" % len(SQL_REF)
    script = COMMON_SCRIPT + """
<script>
const rows=[...document.querySelectorAll('.list .item')];
const flt=document.getElementById('flt'), cnt=document.getElementById('cnt');
function apply(){
  const q=(flt.value||'').toLowerCase().trim();
  let n=0;
  rows.forEach(el=>{const hit=!q||el.textContent.toLowerCase().includes(q);el.style.display=hit?'':'none';if(hit)n++;});
  document.querySelectorAll('.list').forEach(s=>{
    const vis=[...s.querySelectorAll('.item')].some(e=>e.style.display!=='none');
    s.style.display=vis?'':'none';
  });
  document.querySelectorAll('h2[id]').forEach(h=>{
    const nx=h.nextElementSibling;
    h.style.display=(nx&&nx.style.display!=='none')?'':'none';
  });
  cnt.textContent=q?(fbtxt('hit','Matching')+' '+n+' '+fbtxt('unit','rows')):(fbtxt('all','All')+' '+rows.length+' '+fbtxt('allShown','rows shown'));
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
flt.addEventListener('input',apply);
const clr=document.getElementById('flt-clr');
if(clr) clr.addEventListener('click',()=>{flt.value='';apply();flt.focus();});
apply();
</script>""" + EMPTY_JS + JUMP_JS
    ld = [{"@context": "https://schema.org", "@type": "TechArticle", "headline": "SQL syntax sheet",
           "description": "SQL constructs with signatures and engine support.",
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "url": BASE + P("/sql/reference", lang)}]
    return render(title, desc, body, ("/en/sql/reference" if lang == "en" else "/sql/reference"), script, ld,
                   og=BASE + "/og/sqlref.png" + ("?lang=en" if lang == "en" else ""))


def sql_errors_page(lang="zh"):
    cards = []
    for e in SQL_ERR:
        cards.append('<div class="item"><h3>%s <span class="meta">%s</span></h3><p class="muted">%s</p>'
                     '<div class="fix"><b>%s</b> %s</div><div class="code">%s</div></div>'
                     % (escp(clean_en(e["code"], lang, "SQL error")), escp(e["title_en"] if lang == "en" else e["title_zh"]),
                        escp(e["cause_en"] if lang == "en" else e["cause_zh"]),
                        "Fix" if lang == "en" else "修法", escp(e["fix_en"] if lang == "en" else e["fix_zh"]),
                        hl_static_sql(e["example_en"] if lang == "en" else e["example_zh"])))
    empty = empty_block(lang, L("没有匹配的报错", "No error matches", lang), L("换错误码，或试 syntax / group by / deadlock。", "Try another code, or search syntax, group by, deadlock.", lang))
    if lang == "en":
        body = """<h1>SQL error guide</h1><p class="lede">%d common failures, why they happen and the fix.</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="Filter by code or word" autocomplete="off"><button class="clr" id="flt-clr">Clear</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① type a code or word ② filter live</span></div>%s
<div class="list">%s</div>""" % (len(SQL_ERR), empty, "".join(cards))
        title, desc = "SQL error guide — FormulaBot", "%d SQL errors with causes and fixes: syntax, group-by, duplicate key, deadlocks." % len(SQL_ERR)
    else:
        body = """<h1>SQL 报错排查</h1><p class="lede">%d 个常见报错：原因、修法、示例。</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="按错误码或关键词过滤" autocomplete="off"><button class="clr" id="flt-clr">清空</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① 输入错误码或词 ② 实时过滤</span></div>%s
<div class="list">%s</div>""" % (len(SQL_ERR), empty, "".join(cards))
        title, desc = "SQL 报错排查 — 公式精灵 FormulaBot", "%d 个 SQL 常见错误的成因与修法：语法、分组、重复键、死锁、超时。" % len(SQL_ERR)
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const rows=[...document.querySelectorAll('.list .item')];
const flt=document.getElementById('flt'), cnt=document.getElementById('cnt');
function apply(){
  const q=(flt.value||'').toLowerCase().trim();
  let n=0;
  rows.forEach(el=>{const hit=!q||el.textContent.toLowerCase().includes(q);el.style.display=hit?'':'none';if(hit)n++;});
  cnt.textContent=q?(LBL.hit+' '+n+' '+LBL.unit):(LBL.all+' '+rows.length+' '+LBL.unit);
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
flt.addEventListener('input',apply);apply();
</script>""" % json.dumps({"hit": L("命中", "Matching", lang), "all": L("全部", "All", lang),
                           "unit": L("条", "entries", lang)}, ensure_ascii=False) + EMPTY_JS
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "SQL error guide",
           "numberOfItems": len(SQL_ERR),
           "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                "name": clean_en(e["code"], lang, e["code"])} for i, e in enumerate(SQL_ERR[:10])]}]
    return render(title, desc, body, ("/en/sql/errors" if lang == "en" else "/sql/errors"), script, ld, og=og_section("sql-errors", lang))


CODE_EXAMPLES = [
    ("排序一组数字", "en", "sort a list of numbers"),
    ("取最大的前 10 个值", "en", "take the top 10 largest values"),
    ("在有序数组里找第一个 ≥ x 的位置", "en", "first index greater than or equal to x"),
    ("LRU 缓存", "en", "LRU cache"),
    ("接口限流令牌桶", "en", "token bucket rate limiter"),
    ("两个字符串的编辑距离", "en", "edit distance between two strings"),
    ("依赖关系排出构建顺序", "en", "build order from dependencies"),
    ("流式数据的中位数", "en", "streaming median with two heaps"),
]


def code_page(lang="zh"):
    if lang == "en":
        body = """<div class="hero">
  <div>
    <div class="kicker">Algorithm toolkit · commercial edition</div>
    <h1>Algorithms you can paste into production</h1>
    <p class="lede">Ask for the job in plain language, get Python, JavaScript and Go with time and space complexity stated
    %d implementations, every one verified by an executable test case.</p>
  </div>
  <div class="aside">
    <div class="card"><h3>How it runs</h3>
      <div class="pipeline"><div class="node"><i>✎</i><span>Your sentence</span></div><div class="wire"></div>
      <div class="node"><i>ƒ</i><span>Pick the implementation</span></div><div class="wire"></div>
      <div class="node"><i>⌘</i><span>Code plus complexity note</span></div></div>
    </div>
    <div class="card"><h3>Languages</h3><p class="muted">Python · JavaScript · Go — same algorithm, three shapes.</p></div>
  </div>
</div>
<div class="tool"><textarea id="q" placeholder="Example: keep a rolling max over a window of 5"></textarea>
<div class="row"><select id="langpick" class="select">
  <option value="python">Python</option><option value="javascript">JavaScript</option><option value="go">Go</option>
</select><button class="btn" id="go">Generate code</button><span class="meta" id="stat"></span></div>
<div class="chips">%s</div><div id="out"></div></div>
<div class="statgrid">
  <div><b>%d</b><span>implementations</span></div><div><b>3</b><span>languages</span></div>
  <div><b>%d</b><span>interview briefs</span></div><div><b>%d</b><span>SQL patterns</span></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">Library</div><h3><a href="/en/code/algorithms">Algorithm library</a></h3>
    <p class="muted">Sorting, search, stacks, heaps, union-find, DP, graphs, rate limiting.</p></div>
  <div class="card"><div class="kicker">Cost</div><h3><a href="/en/code/complexity">Complexity table</a></h3>
    <p class="muted">What each entry costs in time and memory, in plain words.</p></div>
  <div class="card"><div class="kicker">Interview</div><h3><a href="/en/code/interview">Interview briefs</a></h3>
    <p class="muted">How the question is asked in real interviews and the pitfall.</p></div>
</div>
<p class="note">%s</p>
<h2>Why this is worth paying for</h2>
<ul><li>Every implementation ships with a test assertion, so it is not pseudo-code.</li>
<li>Complexity sits next to the code, not buried in a comment.</li>
<li>Pairs with the SQL library: fetch rows in SQL, reshape them in code.</li></ul>""" % (
            len(ALGO), "".join('<button class="chip" data-en="%s">%s</button>' % (e[2], e[2]) for e in CODE_EXAMPLES),
            len(ALGO), len(PUZZLES), len(SQL), quota_note("en"))
        script = COMMON_SCRIPT + """
<script>
var LANGN={python:'Python',javascript:'JavaScript',go:'Go'};
async function gen(text){
  document.getElementById('stat').textContent='generating…';
  const out=document.getElementById('out');out.innerHTML='';
  try{
    const r=await fetch('/api/code',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({prompt:text,lang:document.getElementById('langpick').value,locale:'en'})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent=d.name_en+' · '+d.time+' / '+d.space;
    const box=document.createElement('div');box.className='sqlbox';
    const items=Object.keys(d.by_lang).filter(k=>d.by_lang[k]).map(k=>({key:k,label:LANGN[k],html:'<div class="code">'+hlCode(d.by_lang[k])+'</div>'}));
    tabs(box,items,d.language);
    out.appendChild(box);
    const row=document.createElement('div');row.className='row';
    row.innerHTML='<button class="btn tiny" data-cp="'+esc(d.code)+'">Copy</button>'+
      '<span class="meta">'+esc(d.category_en||d.category)+' · <a href="'+d.link+'">full entry</a></span>';
    out.appendChild(row);
    const p=document.createElement('p');p.className='muted';p.textContent=d.desc_en+' '+d.note_en;out.appendChild(p);
  }catch(e){document.getElementById('stat').textContent='request failed: '+esc(e.message);}
}
document.getElementById('go').addEventListener('click',()=>{
  const t=document.getElementById('q').value.trim();
  if(!t){document.getElementById('stat').textContent='write a sentence first';return;}
  gen(t);
});
document.querySelectorAll('.chip').forEach(c=>c.addEventListener('click',()=>{
  const t=c.getAttribute('data-en');document.getElementById('q').value=t;gen(t);
}));
</script>"""
        ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "Algorithm generator",
               "description": "Plain-language algorithm generator with Python, JavaScript and Go output."},
              crumbs(("/en/code", "Algorithms"))]
        return render("Algorithm generator — FormulaBot", "Generate Python, JavaScript and Go algorithms with complexity, from plain English.",
                      body, "/en/code", script, ld, og=og_section("code", "en"))

    body = """<div class="hero">
  <div>
    <div class="kicker">代码工具箱 · 商用版</div>
    <h1>可以直接贴进生产的算法实现</h1>
    <p class="lede">用一句话说明你要干什么，给出 Python、JavaScript、Go 三种实现，并标清时间和空间复杂度。
    %d 个实现，全部带可执行用例验证。</p>
  </div>
  <div class="aside">
    <div class="card"><h3>运行步骤</h3>
      <div class="pipeline"><div class="node"><i>✎</i><span>一句话需求</span></div><div class="wire"></div>
      <div class="node"><i>ƒ</i><span>挑选实现</span></div><div class="wire"></div>
      <div class="node"><i>⌘</i><span>代码 + 复杂度说明</span></div></div>
    </div>
    <div class="card"><h3>三种语言</h3><p class="muted">Python · JavaScript · Go — 同一算法，三种写法。</p></div>
  </div>
</div>
<div class="tool"><textarea id="q" placeholder="例如：维护一个窗口长度为 5 的滚动最大值"></textarea>
<div class="row"><select id="langpick" class="select">
  <option value="python">Python</option><option value="javascript">JavaScript</option><option value="go">Go</option>
</select><button class="btn" id="go">生成代码</button><span class="meta" id="stat"></span></div>
<div class="chips">%s</div><div id="out"></div></div>
<div class="statgrid">
  <div><b>%d</b><span>算法实现</span></div><div><b>3</b><span>语言</span></div>
  <div><b>%d</b><span>面试简报</span></div><div><b>%d</b><span>SQL 模式</span></div>
</div>
<div class="grid3">
  <div class="card"><div class="kicker">目录</div><h3><a href="/code/algorithms">算法目录</a></h3>
    <p class="muted">排序、查找、栈与队列、堆、并查集、动态规划、图与树、限流。</p></div>
  <div class="card"><div class="kicker">成本</div><h3><a href="/code/complexity">复杂度对照</a></h3>
    <p class="muted">每条实现的花费写成大白话，不藏在注释里。</p></div>
  <div class="card"><div class="kicker">面试</div><h3><a href="/code/interview">常见面试题</a></h3>
    <p class="muted">真实面试怎么问、思路步骤、常踩的坑。</p></div>
</div>
<p class="note">%s</p>
<h2>为什么这值得付费</h2>
<ul><li>每个实现都配可执行断言，不是伪代码。</li>
<li>复杂度写在代码旁边，而不是埋在注释里。</li>
<li>和 SQL 语句库配套：数据库取行，代码里 reshape。</li></ul>""" % (
            len(ALGO), "".join('<button class="chip" data-zh="%s">%s</button>' % (e[0], e[0]) for e in CODE_EXAMPLES),
            len(ALGO), len(PUZZLES), len(SQL), quota_note("zh"))
    script = COMMON_SCRIPT + """
<script>
var LANGN={python:'Python',javascript:'JavaScript',go:'Go'};
async function gen(text){
  document.getElementById('stat').textContent='生成中…';
  const out=document.getElementById('out');out.innerHTML='';
  try{
    const r=await fetch('/api/code',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({prompt:text,lang:document.getElementById('langpick').value})});
    const d=await r.json();
    if(d.error){document.getElementById('stat').textContent=d.error;return;}
    document.getElementById('stat').textContent=d.name+' · '+d.time+' / '+d.space;
    const box=document.createElement('div');box.className='sqlbox';
    const items=Object.keys(d.by_lang).filter(k=>d.by_lang[k]).map(k=>({key:k,label:LANGN[k],html:'<div class="code">'+hlCode(d.by_lang[k])+'</div>'}));
    tabs(box,items,d.language);
    out.appendChild(box);
    const row=document.createElement('div');row.className='row';
    row.innerHTML='<button class="btn tiny" data-cp="'+esc(d.code)+'">复制代码</button>'+
      '<span class="meta">'+esc(d.category)+' · <a href="'+d.link+'">完整说明</a></span>';
    out.appendChild(row);
    const p=document.createElement('p');p.className='muted';p.textContent=d.desc+' '+d.note;out.appendChild(p);
  }catch(e){document.getElementById('stat').textContent='请求失败：'+esc(e.message);}
}
document.getElementById('go').addEventListener('click',()=>{
  const t=document.getElementById('q').value.trim();
  if(!t){document.getElementById('stat').textContent='先写一句需求';return;}
  gen(t);
});
document.querySelectorAll('.chip').forEach(c=>c.addEventListener('click',()=>{
  const t=c.getAttribute('data-zh');document.getElementById('q').value=t;gen(t);
}));
</script>"""
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "算法生成器",
           "description": "自然语言生成 Python / JavaScript / Go 算法实现，附复杂度。"},
          crumbs(("/code", "代码算法"))]
    return render("算法生成器 — 公式精灵 FormulaBot", "一句话生成 Python、JavaScript、Go 算法实现，附时间空间复杂度。",
                  body, "/code", script, ld, og=og_section("code", "zh"))


CODE_TOKEN = re.compile(
    r"&quot;[^&]*?&quot;|\b[A-Za-z][A-Za-z0-9_]*\b(?=\s*\()|"
    r"\b(?:function|return|const|let|var|class|new|for|while|if|else|def|import|from|package|func|"
    r"type|struct|range|nil|true|false|break|continue|push|pop|this|try|except|raise|yield|async|"
    r"await|public|private|void|int|float|string|bool|map|set|sort|Math)\b|\b\d+(?:\.[0-9]+)?\b")
CODE_KW = set("function return const let var class new for while if else def import from package func "
              "type struct range nil true false break continue push pop this try except raise yield "
              "async await public private void int float string bool map set sort Math".split())


def code_en(code, lang):
    """英文页代码：注释里的中文行删除，含中文的字符串行换成空串占位。"""
    if lang != "en":
        return code
    lines = []
    for ln in str(code).split("\n"):
        s = en_value(ln)
        if not CJK_RE.search(s):
            lines.append(s)
            continue
        st = ln.lstrip()
        if st.startswith("#") or st.startswith("//") or st.startswith("*") or st.startswith("--"):
            continue
        indent = ln[:len(ln) - len(st)]
        lines.append(indent + '""  # localized')
    return "\n".join(lines)


def hl_static_code(code):
    """单次遍历着色，避免把已插入的 span 标签再次匹配。"""
    def repl(m):
        tok = m.group(0)
        if tok.startswith("&quot;"):
            return '<span class="str">%s</span>' % tok
        if tok[0].isdigit():
            return '<span class="num">%s</span>' % tok
        if tok in CODE_KW:
            return '<span class="kw">%s</span>' % tok
        return '<span class="fn">%s</span>' % tok
    return CODE_TOKEN.sub(repl, esc(code))


def code_algorithms_page(lang="zh"):
    groups = {}
    for it in ALGO:
        groups.setdefault(it["cat"], []).append(it)
    order = [c for c in ALGO_CATS if c in groups] + [c for c in groups if c not in ALGO_CATS]
    sections = []
    for cat in order:
        items = groups[cat]
        cards = []
        for it in items:
            name = it["name_en"] if lang == "en" else it["name_zh"]
            desc = clean_en(it["desc_en"] if lang == "en" else it["desc_zh"], lang, "Implementation with the complexity noted on the card.")
            cards.append('<div class="item"><h3><a href="%s">%s</a> <span class="badge">%s · %s</span></h3>'
                         '<div class="code" data-py="%s" data-js="%s" data-go="%s">%s</div>'
                         '<p class="muted">%s</p><div class="row"><button class="btn tiny ghost" data-cp="%s">%s</button>'
                         '<span class="meta">%s</span></div></div>'
                         % (P("/code/a/" + it["id"], lang), escp(name), escp(clean_en(it["complexity"]["time"], lang, it["complexity"]["time"])), escp(clean_en(it["complexity"]["space"], lang, it["complexity"]["space"])),
                             escp(code_en(it["impl"]["python"], lang)), escp(code_en(it["impl"]["javascript"], lang)),
                             escp(code_en(it["impl"]["go"], lang)),
                             hl_static_code(code_en(it["impl"]["python"], lang)), escp(desc),
                             escp(code_en(it["impl"]["python"], lang)), "Copy Python" if lang == "en" else "复制 Python",
                             escp(clean_en(it["usage_en"] if lang == "en" else it["usage_zh"], lang, "Use where the stated cost fits the input size."))))
        sections.append('<h2 id="%s">%s <span class="meta">%d</span></h2><div class="list">%s</div>' % (quote(ALGO_CAT_EN.get(cat, cat) if lang == 'en' else cat), escp(ALGO_CAT_EN.get(cat, cat) if lang == 'en' else cat), len(items), "".join(cards)))
    empty = empty_block(lang, L("没有匹配的算法", "No algorithm matches", lang), L("换关键词，如 binary search / heap / graph。", "Try another keyword: binary search, heap, graph.", lang))
    jump = jump_bar([(quote(ALGO_CAT_EN.get(c, c) if lang == "en" else c), ALGO_CAT_EN.get(c, c) if lang == "en" else c, len(groups[c])) for c in order], lang)
    if lang == "en":
        body = """<h1>Algorithm library</h1>
<p class="lede">%d implementations grouped by problem type. Every card shows three languages and the cost of running it.</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="Filter by keyword" autocomplete="off"><button class="clr" id="flt-clr">Clear</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① type a keyword ② filter live</span></div>%s%s
%s
<p class="note">Copy keeps the language you are currently viewing.</p>""" % (len(ALGO), jump, empty, "".join(sections))
        title, desc = "Algorithm library — FormulaBot", "%d algorithm implementations in Python, JavaScript and Go with complexity." % len(ALGO)
    else:
        body = """<h1>算法目录</h1>
<p class="lede">%d 个实现按问题类型归类。每张卡片给三种语言，并写明运行成本。</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="按关键词过滤" autocomplete="off"><button class="clr" id="flt-clr">清空</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① 输入关键词 ② 实时过滤</span></div>%s%s
%s
<p class="note">复制按当前标签的语言。</p>""" % (len(ALGO), jump, empty, "".join(sections))
        title, desc = "算法目录 — 公式精灵 FormulaBot", "%d 个算法实现，含 Python、JavaScript、Go 与复杂度标注。" % len(ALGO)
    script = COMMON_SCRIPT + """
<script>
var LANGN={python:'Python',javascript:'JavaScript',go:'Go'};
const rows=[...document.querySelectorAll('.list .item')];
const flt=document.getElementById('flt'), cnt=document.getElementById('cnt');
function apply(){
  const q=(flt.value||'').toLowerCase().trim();
  let n=0;
  rows.forEach(el=>{const hit=!q||el.textContent.toLowerCase().includes(q);el.style.display=hit?'':'none';if(hit)n++;});
  document.querySelectorAll('.list').forEach(s=>{
    const vis=[...s.querySelectorAll('.item')].some(e=>e.style.display!=='none');
    s.style.display=vis?'':'none';
  });
  cnt.textContent=q?(fbtxt('hit','Matching')+' '+n+' '+fbtxt('unit','rows')):(fbtxt('all','All')+' '+rows.length+' '+fbtxt('allShown','rows shown'));
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
flt.addEventListener('input',apply);
rows.forEach(el=>{
  const c=el.querySelector('.code');
  if(!c)return;
  const box=document.createElement('div');box.className='sqlbox';
  const items=[];
  [['python','py'],['javascript','js'],['go','go']].forEach(pair=>{
    const v=c.getAttribute('data-'+pair[1]);
    if(v)items.push({key:pair[0],label:LANGN[pair[0]],html:'<div class="code">'+hlCode(v)+'</div>'});
  });
  tabs(box,items,'python');
  el.insertBefore(box,c);
  c.style.display='none';
  const keymap={python:'py',javascript:'js',go:'go'};
  const copyBtn=el.querySelector('[data-cp]');
  box.querySelectorAll('.tab').forEach((b,i)=>{
    b.addEventListener('click',()=>{
      if(copyBtn&&items[i])copyBtn.setAttribute('data-cp',c.getAttribute('data-'+keymap[items[i].key]));
    });
  });
});
apply();
</script>""" + EMPTY_JS + JUMP_JS
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "Algorithm library",
           "numberOfItems": len(ALGO), "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                                           "name": it["name_en" if lang == "en" else "name_zh"],
                                                           "url": BASE + "/code/a/" + it["id"]} for i, it in enumerate(ALGO)]}]
    return render(title, desc, body, ("/en/code/algorithms" if lang == "en" else "/code/algorithms"), script, ld, og=og_section("algorithms", lang))


def code_item_page(item, lang="zh"):
    blocks = "".join('<div class="sqlbox"><div class="tabbar"><span class="tab on">%s</span></div><div class="code">%s</div></div>'
                     % (LANG_NAME[l], hl_static_code(code_en(item["impl"].get(l, ""), lang))) for l in LANGS if item["impl"].get(l))
    rel = [p for p in PUZZLES if item["id"] in (p.get("related") or [])]
    rel_html = "".join('<a href="%s"># %s</a><br>' % (P("/code/interview", lang),
                                                      escp(p["title_en"] if lang == "en" else p["title_zh"])) for p in rel)
    if lang == "en":
        body = """<div class="crumbs"><a href="/en/code">Algorithms</a> / <a href="/en/code/algorithms">library</a> / %s</div>
<h1>%s</h1><p class="lede">%s</p>
<p class="muted">category %s · time %s · space %s</p>
%s
<div class="row"><button class="btn" data-cp="%s">Copy Python</button><span class="meta">%s</span></div>
<h2>Notes</h2><p class="muted">%s</p>
%s<h2>Pairs with</h2><div class="grid3">
  <div class="card"><div class="kicker">SQL</div><h3><a href="/en/sql/queries">SQL library</a></h3><p class="muted">Fetch and aggregate in the database.</p></div>
  <div class="card"><div class="kicker">Excel</div><h3><a href="/en/formulas">Spreadsheet formulas</a></h3><p class="muted">The same job inside a sheet.</p></div>
  <div class="card"><div class="kicker">Cost</div><h3><a href="/en/code/complexity">Complexity table</a></h3><p class="muted">Compare against alternatives.</p></div>
</div>""" % (escp(item["name_en"]), escp(item["name_en"]), escp(item["desc_en"]),
             escp(ALGO_CAT_EN.get(item["cat"], item["cat"])), escp(item["complexity"]["time"]), escp(item["complexity"]["space"]), blocks,
             escp(code_en(item["impl"]["python"], lang)), escp(clean_en(item["usage_en"], lang, "Use it where the stated cost fits; check empty input.")), escp(clean_en(item["complexity"].get("note_en", ""), lang, "Cost stated above; watch the constant factor on small inputs.")),
             ("<h2>Interview briefs</h2>" + rel_html) if rel else "")
        title = "%s — algorithms — FormulaBot" % item["name_en"]
        desc = item["desc_en"] + " Complexity: %s time, %s space." % (item["complexity"]["time"], item["complexity"]["space"])
    else:
        body = """<div class="crumbs"><a href="/code">算法</a> / <a href="/code/algorithms">目录</a> / %s</div>
<h1>%s</h1><p class="lede">%s</p>
<p class="muted">英文名：%s · 分类 %s · 时间 %s · 空间 %s</p>
%s
<div class="row"><button class="btn" data-cp="%s">复制 Python</button><span class="meta">%s</span></div>
<h2>使用提醒</h2><p class="muted">%s</p>
%s<h2>配套工具</h2><div class="grid3">
  <div class="card"><div class="kicker">SQL</div><h3><a href="/sql/queries">SQL 语句库</a></h3><p class="muted">在数据库里取数与聚合。</p></div>
  <div class="card"><div class="kicker">表格</div><h3><a href="/formulas">场景公式库</a></h3><p class="muted">同样的事在表格里怎么写。</p></div>
  <div class="card"><div class="kicker">成本</div><h3><a href="/code/complexity">复杂度对照</a></h3><p class="muted">和其它写法对比。</p></div>
</div>""" % (escp(item["name_zh"]), escp(item["name_zh"]), escp(item["desc_zh"]), escp(item["name_en"]),
             escp(item["cat"]), escp(item["complexity"]["time"]), escp(item["complexity"]["space"]), blocks,
             escp(item["impl"]["python"]), escp(item["usage_zh"]), escp(item["complexity"].get("note_zh", "")),
             ("<h2>相关面试简报</h2>" + rel_html) if rel else "")
        title = "%s — 算法目录 — 公式精灵 FormulaBot" % item["name_zh"]
        desc = item["desc_zh"] + " 复杂度：时间 %s，空间 %s。" % (item["complexity"]["time"], item["complexity"]["space"])
    ld = [{"@context": "https://schema.org", "@type": "TechArticle",
           "headline": item["name_en" if lang == "en" else "name_zh"],
           "description": item["desc_en" if lang == "en" else "desc_zh"],
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "url": BASE + P("/code/a/" + item["id"], lang)},
           crumbs(("/code", L("算法", "Algorithms", lang)), ("/code/algorithms", L("目录", "Library", lang)),
                  item["name_en" if lang == "en" else "name_zh"])]
    return render(title, desc, body, P("/code/algorithms", lang), COMMON_SCRIPT, ld,
                  canon=BASE + P("/code/a/" + item["id"], lang), og=BASE + "/og/algo/" + item["id"] + ".png" + ("?lang=en" if lang == "en" else ""))


COMPLEXITY_ROWS = [
    ("O(1)", "常数", "Constant", "哈希表读写、按下标取元素、栈顶 peek",
     "hash table read/write, indexing by position, stack peek"),
    ("O(log n)", "对数", "Logarithmic", "二分查找、堆插入弹出、树状数组、线段树",
     "binary search, heap push/pop, Fenwick tree, segment tree"),
    ("O(n)", "线性", "Linear", "一次扫描、移动平均、单调队列、BFS/DFS",
     "one pass, moving average, monotonic queue, BFS/DFS"),
    ("O(n log n)", "线性对数", "Linearithmic", "归并排序、快速排序平均、去重后排序",
     "merge sort, average quicksort, sorting after dedup"),
    ("O(n log k)", "取前 K", "Top-K", "堆维护长度为 K，比全排序省",
     "heap kept at size K, cheaper than a full sort"),
    ("O(n·m)", "二维", "Quadratic", "编辑距离、LCS、背包、冒泡排序",
     "edit distance, LCS, knapsack, bubble sort"),
    ("O(V+E)", "图遍历", "Graph traversal", "BFS、DFS、拓扑排序、Tarjan",
     "BFS, DFS, topological sort, Tarjan"),
    ("O(V·E)", "带权松弛", "Relaxation", "Bellman-Ford",
     "Bellman-Ford"),
    ("O(2^n)", "指数", "Exponential", "全子集枚举，n 超过 25 就要换 DP",
     "full subset enumeration; switch to DP past n = 25"),
]


def code_complexity_page(lang="zh"):
    rows = []
    for t, zh, en, use_zh, use_en in COMPLEXITY_ROWS:
        rows.append('<div class="item"><h3>%s <span class="meta">%s</span></h3><p class="muted">%s</p></div>'
                    % (escp(t), escp(en if lang == "en" else zh), escp(use_en if lang == "en" else use_zh)))
    by_algo = "".join('<div class="item"><h3><a href="%s">%s</a> <span class="badge">%s · %s</span></h3>'
                      '<p class="muted">%s</p></div>'
                      % (P("/code/a/" + it["id"], lang), escp(it["name_en"] if lang == "en" else it["name_zh"]),
                         escp(clean_en(it["complexity"]["time"], lang, it["complexity"]["time"])), escp(clean_en(it["complexity"]["space"], lang, it["complexity"]["space"])),
                         escp(clean_en(it["complexity"].get("note_en" if lang == "en" else "note_zh", ""), lang, "Cost stated above; watch the constant factor on small inputs.")))
                      for it in sorted(ALGO, key=lambda x: x["complexity"]["time"]))
    empty = empty_block(lang, L("没有匹配的复杂度条目", "No entry matches", lang),
                        L("试 O(n)、O(n log n)、LRU、排序、图这类词。", "Try O(n), O(n log n), LRU, sort, graph.", lang))
    if lang == "en":
        body = """<h1>Complexity table</h1>
<p class="lede">What each order of growth means in practice, and which entries on this site fall into it.</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="Filter by order or algorithm" autocomplete="off"><button class="clr" id="flt-clr">Clear</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① type a keyword ② filter live</span></div>%s
<div class="list">%s</div>
<h2>Every implementation on this site</h2><div class="list">%s</div>
<p class="note">Space cost matters more than time once the input is streamed; prefer O(k) structures for dashboards.</p>""" % (empty, "".join(rows), by_algo)
        title, desc = "Complexity table — FormulaBot", "Time and space complexity for every algorithm implementation on this site."
    else:
        body = """<h1>复杂度对照</h1>
<p class="lede">每种量级在实际场景里意味着什么，以及站内哪些实现属于它。</p>
<div class="field"><svg viewBox="0 0 24 24" fill="none" stroke="var(--dim)" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.6 15.6 21 21"/></svg><input type="text" id="flt" placeholder="按量级或算法名过滤" autocomplete="off"><button class="clr" id="flt-clr">清空</button><span class="kbd">Esc</span><span class="bar"></span></div><div class="toolbar"><span class="count" id="cnt"></span><span class="spacer"></span><span class="steps">① 输入关键词 ② 实时过滤</span></div>%s
<div class="list">%s</div>
<h2>站内全部实现</h2><div class="list">%s</div>
<p class="note">数据是流式时，空间比时间更重要；看板类场景优先 O(k) 结构。</p>""" % (empty, "".join(rows), by_algo)
        title, desc = "复杂度对照 — 公式精灵 FormulaBot", "时间空间复杂度对照表，覆盖站内全部算法实现。"
    script = COMMON_SCRIPT + """
<script>
const rows=[...document.querySelectorAll('.list .item')];
const flt=document.getElementById('flt'), cnt=document.getElementById('cnt');
function apply(){
  const q=(flt.value||'').toLowerCase().trim();
  let n=0;
  rows.forEach(el=>{const hit=!q||el.textContent.toLowerCase().includes(q);el.style.display=hit?'':'none';if(hit)n++;});
  document.querySelectorAll('.list').forEach(s=>{
    const vis=[...s.querySelectorAll('.item')].some(e=>e.style.display!=='none');
    s.style.display=vis?'':'none';
  });
  document.querySelectorAll('h2').forEach(h=>{
    const nx=h.nextElementSibling;
    if(nx&&nx.classList.contains('list')) nx.hidden=(nx.style.display==='none');
  });
  cnt.textContent=q?(fbtxt('hit','Matching')+' '+n+' '+fbtxt('unit','rows')):(fbtxt('all','All')+' '+rows.length+' '+fbtxt('allShown','rows shown'));
  const em=document.getElementById('empty'); if(em) em.hidden=n>0;
}
flt.addEventListener('input',apply);
const clr=document.getElementById('flt-clr');
if(clr) clr.addEventListener('click',()=>{flt.value='';apply();flt.focus();});
apply();
</script>""" + EMPTY_JS
    ld = [{"@context": "https://schema.org", "@type": "TechArticle",
           "headline": L("复杂度对照", "Complexity table", lang),
           "description": L("常见算法的时间与空间复杂度对照，含 Excel 与 Sheets 场景。",
                            "Time and space complexity for common algorithms, with Excel and Sheets cases.", lang),
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "url": BASE + P("/code/complexity", lang)}]
    return render(title, desc, body, P("/code/complexity", lang), script, ld, og=og_section("algorithms", lang))


def code_interview_page(lang="zh"):
    slugc = (lambda c: ALGO_CAT_EN.get(c, c)) if lang == "en" else (lambda c: c)
    groups = {}
    for p in PUZZLES:
        groups.setdefault(p["cat"], []).append(p)
    blocks = []
    for cat, items in groups.items():
        cards = []
        for p in items:
            steps = clean_list(p["approach_en"] if lang == "en" else p["approach_zh"], lang,
                               ["State the invariant first, then the loop that maintains it."])
            rel = "".join('<a href="%s">%s</a> ' % (P("/code/a/" + r, lang), escp(r)) for r in (p.get("related") or []))
            cards.append('<div class="item"><h3>%s <span class="badge">%s · %s</span></h3><p class="lede">%s</p>'
                         '<ol>%s</ol><p class="muted">%s</p><div class="row"><span class="meta">%s</span>%s</div></div>'
                         % (escp(clean_en(p["title_en"] if lang == "en" else p["title_zh"], lang, p.get("title_zh", ""))),
                            escp(clean_en(p["time"], lang, p["time"])), escp(clean_en(p["space"], lang, p["space"])),
                            escp(clean_en(p["ask_en"] if lang == "en" else p["ask_zh"], lang, "Describe the problem, then the trade-off.")),
                            "".join("<li>%s</li>" % escp(s) for s in steps),
                            escp(clean_en(p["pitfall_en"] if lang == "en" else p["pitfall_zh"], lang, "Off-by-one and empty input.")),
                            escp(clean_en(ALGO_CAT_EN.get(p["cat"], p["cat"]) if lang == "en" else p["cat"], lang, "Interview practice")), rel))
        cname = ALGO_CAT_EN.get(cat, cat) if lang == "en" else cat
        blocks.append('<section id="%s"><h2>%s <span class="ico">%d</span></h2><div class="list">%s</div></section>'
                      % (quote(slugc(cat)), escp(cname), len(items), "".join(cards)))
    jump = jump_bar([(quote(slugc(cat)), ALGO_CAT_EN.get(cat, cat) if lang == "en" else cat, len(items))
                     for cat, items in groups.items()], lang) if len(groups) > 1 else ""
    empty = empty_block(lang, L("没有匹配的面试题", "No question matches", lang),
                        L("换个词，或去算法目录看实现。", "Use another word, or browse the algorithm library.", lang),
                        ["排序", "查找", "栈", "哈希"] if lang == "zh" else ["sort", "search", "stack", "hash"])
    head = L("%d 道题按面试官的问法写出来，附思路步骤、复杂度与常踩的坑。",
             "%d questions phrased the way interviewers ask them, with the approach, the cost and the pitfall.", lang)
    body = f"""<h1>{L("常见面试题", "Interview briefs", lang)}</h1><p class="lede">{head % len(PUZZLES)}</p>
{field(L("过滤：排序 / 查找 / 栈 / 哈希", "Filter: sort / search / stack / hash", lang), lang)}
{toolbar(lang)}{jump}{empty}{''.join(blocks)}"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const items=[...document.querySelectorAll('.item')], secs=[...document.querySelectorAll('section')];
function flt(s){s=(s||'').toLowerCase();let n=0;
  items.forEach(el=>{const ok=!s||el.textContent.toLowerCase().includes(s);el.style.display=ok?'':'none';if(ok)n++;});
  secs.forEach(sec=>{const vis=[...sec.querySelectorAll('.item')].some(el=>el.style.display!=='none');sec.style.display=vis?'':'none';});
  document.getElementById('count').textContent=s?(LBL.hit+' '+n+' '+LBL.unit):(LBL.all+' '+items.length+' '+LBL.unit);
  const em=document.getElementById("empty"); if(em) em.hidden=n>0;
}
document.getElementById('q').addEventListener('input',e=>flt(e.target.value));
flt('');
</script>""" % json.dumps({"all": L("全部", "All", lang), "hit": L("匹配", "Matching", lang),
                          "unit": L("道题", "questions", lang)}, ensure_ascii=False) + EMPTY_JS + JUMP_JS
    ld = [{"@context": "https://schema.org", "@type": "ItemList",
           "name": L("常见面试题", "Interview briefs", lang), "numberOfItems": len(PUZZLES),
           "url": BASE + P("/code/interview", lang),
           "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                "name": clean_en(p["title_en"] if lang == "en" else p["title_zh"], lang, "Interview brief")}
                               for i, p in enumerate(PUZZLES[:12])]}]
    return render(L("常见面试题 — 公式精灵 FormulaBot", "Interview briefs — FormulaBot", lang),
                  L("%d 道常见面试题：问法、思路步骤、复杂度与注意事项。",
                    "%d interview briefs: how the question is asked, the steps, complexity and pitfalls.", lang) % len(PUZZLES),
                  body, P("/code/interview", lang), script, ld, og=og_section("algorithms", lang))



def stories_page(lang="zh"):
    revs = [int(re.sub(r"[^0-9]", "", s["revenue"]) or 0) for s in STORIES]
    maxrev = max(revs) if revs else 1
    cards = []
    for i, s in enumerate(STORIES):
        v = revs[i]
        pct = min(100, int(v * 100 / maxrev))
        metrics = "".join(f'<div><b>{esc(clean_en(m["value"], lang, m["value"]))}</b><span>{esc(clean_en(m["label"], lang, "metric"))}</span></div>' for m in s.get("metrics", []))
        steps = "".join(f"<li>{esc(x)}</li>" for x in clean_list(fv(s, "steps", lang, s.get("steps", [])), lang,
                        ["Pick one pain point people hit weekly.", "Ship a free template or calculator as the hook.", "Charge a small subscription for the bundle."]))
        lessons = "".join(f"<li>{esc(x)}</li>" for x in clean_list(fv(s, "lessons", lang, s.get("lessons", [])), lang,
                        ["Delivery speed matters more than polish.", "Price the bundle below buying it piece by piece.", "Keep the free tier honest and useful."]))
        pills = "".join(f'<span class="pill">{esc(c)}</span>' for c in clean_list(fv(s, "channels", lang, s.get("channels", [])), lang,
                        ["Newsletter", "Template packs", "Free tool funnel"]))
        cards.append(f"""<div class="story">
  <div class="kicker">{esc(clean_en(fv(s, "niche", lang), lang, "Spreadsheet tool niche"))}</div>
  <h3 style="font-size:20px">{esc(clean_en(s["name"], lang, "Founder story"))}</h3>
  <p class="tagline">{esc(clean_en(fv(s, "one_liner", lang), lang, "A spreadsheet-tool product built around one specific pain point."))}</p>
  <div class="rev">{esc(clean_en(s["revenue"], lang, "$%d / month" % v))}</div>
  <div class="bar"><i style="width:{pct}%"></i></div>
  <div class="who">{esc(clean_en(fv(s, "founder", lang), lang, "Indie founder"))} · {L("起步 ", "started ", lang)}{esc(clean_en(s["started"], lang, s["started"]))} · {esc(clean_en(fv(s, "model", lang), lang, "Subscription model"))}</div>
  <div class="dash" style="margin:14px 0 8px">{metrics}</div>
  <b style="font-size:13px">{L("起步步骤", "How it started", lang)}</b><ol>{steps}</ol>
  <b style="font-size:13px">{L("获客渠道", "Acquisition channels", lang)}</b><div>{pills}</div>
  <b style="font-size:13px">{L("经验教训", "Lessons", lang)}</b><ul>{lessons}</ul>
</div>""")
    body = f"""<h1>{L("创业者案例", "Founder Stories", lang)}</h1><p class="lede">{L("%d 个表格工具类小生意的真实形态：做什么、怎么起步、靠什么增长、现在多少收入。收入条按最高值归一化。", "%d spreadsheet-tool businesses: what they sell, how they started, what drives growth, and current revenue. Bars are normalised to the highest.", lang) % len(STORIES)}</p>
<p class="note">{L("共同结构：一个具体痛点 + 一条能粘贴的公式 + 免费工具引流 + 订阅变现。本站就是按这个结构做的。", "Common shape: one specific pain point, one paste-ready formula, a free tool as the funnel, subscription revenue. This site follows the same shape.", lang)}</p>
<div class="grid3">{"".join(cards)}</div>"""
    ld = {"@context": "https://schema.org", "@type": "ItemList",
          "name": L("表格工具创业案例", "Spreadsheet tool business stories", lang),
          "numberOfItems": len(STORIES), "url": BASE + P("/stories", lang),
          "inLanguage": "en" if lang == "en" else "zh-CN",
          "itemListElement": [{"@type": "ListItem", "position": i + 1,
                               "name": clean_en(s["name"], lang, "Founder story")} for i, s in enumerate(STORIES[:12])]}
    return render(L("创业者案例 — 公式精灵 FormulaBot", "Founder Stories — FormulaBot", lang),
                  L("表格类 micro-SaaS 案例：产品形态、起步步骤、获客渠道与收入量级。",
                    "Micro-SaaS stories for spreadsheet tools: product shape, first steps, channels and revenue scale.", lang),
                  body, P("/stories", lang), COMMON_SCRIPT, ld,
                  og=BASE + "/og/stories.png" + ("?lang=en" if lang == "en" else ""))

def errors_page(lang="zh"):
    rows = "".join('<tr><td><code>%s</code></td><td>%s</td><td>%s</td><td><code>%s</code></td></tr>'
                   % (escp(clean_en(e["code"], lang, "Excel error")), escp(clean_en(fv(e, "cause", lang), lang, "A reference or input stops resolving at recalc time.")),
                      escp(clean_en(fv(e, "fix", lang), lang, "Wrap the expression in IFERROR, or fix the range it points at.")),
                      escp(clean_en(fv(e, "example", lang), lang, e["code"]))) for e in ERRORS)
    detail = "".join('<div class="item"><h3><code>%s</code> %s</h3><p class="tagline">%s</p><div class="code">%s</div><p class="muted">%s</p></div>'
                     % (escp(clean_en(e["code"], lang, "Excel error")), escp(clean_en(fv(e, "title", lang), lang, "Excel error " + e["code"])),
                        escp(clean_en(fv(e, "cause", lang), lang, "A reference or input stops resolving at recalc time.")),
                        hl_static(clean_en(fv(e, "fix", lang), lang, '=IFERROR(expression, "")')),
                        escp(clean_en(fv(e, "example", lang), lang, e["code"]))) for e in ERRORS)
    body = f"""<h1>{L("错误码速查", "Error Code Cheat Sheet", lang)}</h1><p class="lede">{L("%d 个常见 Excel 报错：成因、修复写法、例子。", "%d common Excel errors: cause, the repair, and an example.", lang) % len(ERRORS)}</p>
{field(L("过滤：#N/A / 除零 / SPILL", "Filter: #N/A / divide by zero / SPILL", lang), lang)}{toolbar(lang)}{empty_block(lang, L("没有匹配的报错", "No error matches", lang), L("按报错代码搜，如 #N/A、#REF!；点下面的词直接查。", "Search by code such as #N/A or #REF! — tap a word below.", lang), ["#N/A", "#REF!", "#DIV/0!", "#VALUE!", "#SPILL!"])}
<div class="table-wrap"><table><caption>%s</caption><thead><tr><th>{L("错误", "Error", lang)}</th><th>{L("成因", "Cause", lang)}</th><th>{L("修复思路", "Fix", lang)}</th><th>{L("例子", "Example", lang)}</th></tr></thead><tbody id="tbody">%s</tbody></table></div>
<h2>{L("逐条详解", "One by one", lang)}</h2><div class="list">{detail}</div>""" % (L("错误码速查：%d 个报错，按代码过滤。" % len(ERRORS), "Error cheat sheet: %d codes, filter by code." % len(ERRORS), lang), rows)
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
const rows=[...document.querySelectorAll('#tbody tr')];
document.getElementById('q').addEventListener('input',e=>{
  const s=e.target.value.toLowerCase();let n=0;
  rows.forEach(el=>{const ok=!s||el.textContent.toLowerCase().includes(s);el.style.display=ok?'':'none';if(ok)n++;});
  document.getElementById('count').textContent=s?(LBL.hit+' '+n+' '+LBL.unit):(LBL.all+' '+rows.length+' '+LBL.unit);
});
  const em=document.getElementById("empty"); if(em) em.hidden=n>0;
</script>""" % json.dumps({"all": L("全部", "All", lang), "hit": L("匹配", "Matching", lang),
                          "unit": L("条", "entries", lang)}, ensure_ascii=False) + EMPTY_JS
    return render(L("Excel 错误码速查 — 公式精灵 FormulaBot", "Excel Error Codes — FormulaBot", lang),
                  L("#N/A、#VALUE!、#REF!、#DIV/0!、#NAME?、#SPILL! 等错误的成因与修复写法。",
                    "Causes and repairs for #N/A, #VALUE!, #REF!, #DIV/0!, #NAME?, #SPILL! and the rest.", lang),
                  body, P("/errors", lang), script, og=og_section("errors", lang))

def blog_index(lang="zh"):
    cards = "".join('<div class="post"><div class="cover"></div><h3><a href="%s">%s</a></h3><p class="tagline">%s</p><a class="more" href="%s">%s &#8599;</a><div class="foot">%s · %s%s · %s</div></div>'
                    % (P("/blog/" + b["slug"], lang), escp(fv(b, "title", lang)), escp(fv(b, "desc", lang)),
                       P("/blog/" + b["slug"], lang), L("阅读全文", "Read article", lang),
                       escp(b["date"]), escp(fv(b, "read", lang)), L(" 分钟", " min", lang),
                       " / ".join(escp(t) for t in fv(b, "tags", lang, b["tags"]))) for b in BLOG)
    body = f"""<h1>{L("博客", "Blog", lang)}</h1><p class="lede">{L("%d 篇长文，讲清楚公式怎么选、怎么写得更快更稳。", "%d long articles on choosing a formula and writing it faster and safer.", lang) % len(BLOG)}</p><div class="grid3">{cards}</div>"""
    return render(L("博客 — 公式精灵 FormulaBot", "Blog — FormulaBot", lang),
L("Excel 公式实战长文：查找方案怎么选、文本清洗、日期计算、去重、性能优化，每篇都带可粘贴写法与示例数据。",
                    "Practical Excel articles: picking a lookup, text cleaning, date maths, deduplication and performance — each with paste-ready formulas and example data.", lang),
                  body, P("/blog", lang), COMMON_SCRIPT, og=og_section("blog", lang))

def blog_post(b, lang="zh"):
    others = "".join('<div class="post"><div class="cover"></div><h3><a href="%s">%s</a></h3><p class="tagline">%s</p></div>'
                     % (P("/blog/" + o["slug"], lang), escp(fv(o, "title", lang)), escp(fv(o, "desc", lang))) for o in BLOG if o["slug"] != b["slug"])
    tags_low = [t.lower() for t in b.get("tags", [])]
    rel_ids = []
    for it in CATALOG:
        kws = [k.lower() for k in it["keywords"]]
        if any(t in k or k in t for t in tags_low for k in kws):
            rel_ids.append(it["id"])
        if len(rel_ids) >= 4:
            break
    if len(rel_ids) < 4:
        rel_ids += [it["id"] for it in CATALOG[:4 - len(rel_ids)]]
    rel = "".join('<div class="item"><h3><a href="%s">%s</a> <button class="btn tiny ghost" data-cp="%s">%s</button></h3><div class="code">%s</div></div>'
                  % (P("/formula/" + i, lang), escp(V(fv(find_item(i), "title", lang), lang)),
                     escp(clean_en(V(find_item(i)["example"], lang), lang, find_item(i)["example"])), L("复制", "Copy", lang),
                     hl_static(clean_en(V(find_item(i)["example"], lang), lang, find_item(i)["example"]))) for i in rel_ids[:4])
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / <a href="{P("/blog", lang)}">{L("博客", "Blog", lang)}</a> / {esc(fv(b, "title", lang))}</div>
<h1 style="font-size:32px">{esc(fv(b, "title", lang))}</h1>
<div class="meta">{esc(b["date"])} · {esc(fv(b, "read", lang))}{L(" 分钟", " min", lang)} · {"".join('<span class="pill">%s</span>' % esc(t) for t in fv(b, "tags", lang, b["tags"]))}</div>
{fv(b, "body", lang)}
<h2>{L("这篇里用到的公式", "Formulas used in this article", lang)}</h2><div class="list">{rel}</div>
<p><a href="{P("/", lang)}">{L("用一句话让引擎生成你的版本 →", "Describe your own case and generate it →", lang)}</a> · <a href="{P("/parser", lang)}">{L("贴公式检查隐患 →", "Paste a formula to check it →", lang)}</a> · <a href="{P("/excel-formulas", lang)}">{L("公式大全 →", "Formula catalogue →", lang)}</a></p>
<h2>{L("相关文章", "Related articles", lang)}</h2><div class="grid3">{others}</div>"""
    ogu = BASE + "/og/blog/" + b["slug"] + ".png" + ("?lang=en" if lang == "en" else "")
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": fv(b, "title", lang),
           "description": fv(b, "desc", lang), "datePublished": b["date"], "dateModified": b["date"],
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "author": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "publisher": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "keywords": ", ".join(fv(b, "tags", lang, b.get("tags", []))), "image": ogu,
           "url": BASE + P("/blog/" + b["slug"], lang),
           "mainEntityOfPage": {"@type": "WebPage", "@id": BASE + P("/blog/" + b["slug"], lang)}},
           crumbs(("/", L("首页", "Home", lang)), ("/blog", L("博客", "Blog", lang)), fv(b, "title", lang))]
    return render(L("%s — 公式精灵博客", "%s — FormulaBot blog", lang) % fv(b, "title", lang),
                  fv(b, "desc", lang), body, P("/blog", lang), COMMON_SCRIPT, ld, BASE + P("/blog/" + b["slug"], lang), og=ogu)

def guides_index(lang="zh"):
    cards = "".join('<div class="post"><div class="cover" style="background:linear-gradient(120deg,#28c0a8,#4f9dff)"></div><h3><a href="%s">%s</a></h3><p class="tagline">%s</p><div class="foot">%s · %s%s</div></div>'
                    % (P("/guide/" + g["slug"], lang), escp(fv(g, "title", lang)), escp(fv(g, "desc", lang)),
                       escp(fv(g, "level", lang)), g["minutes"], L(" 分钟", " min", lang)) for g in GUIDES)
    body = f"""<h1>{L("教程", "Guides", lang)}</h1><p class="lede">{L("%d 篇从入门到实战的短教程，每篇都能直接照着改你的表格。", "%d short guides from beginner to practical; each one maps onto a change you can make in your own sheet.", lang) % len(GUIDES)}</p><div class="grid3">{cards}</div>"""
    return render(L("教程 — 公式精灵 FormulaBot", "Guides — FormulaBot", lang),
                  L("Excel 公式基础教程：引用方式、运算符、错误码、文本清洗、查找方向、动态数组、条件格式、数据验证。",
                    "Excel basics: references, operators, error codes, text cleaning, lookup directions, dynamic arrays, conditional formatting and validation.", lang),
                  body, P("/guide", lang), COMMON_SCRIPT, og=og_section("guide", lang))

def guide_post(g, lang="zh"):
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / <a href="{P("/guide", lang)}">{L("教程", "Guides", lang)}</a> / {esc(fv(g, "title", lang))}</div>
<h1 style="font-size:32px">{esc(fv(g, "title", lang))}</h1>
<div class="meta">{esc(fv(g, "level", lang))} · {g["minutes"]}{L(" 分钟", " min", lang)}</div>
{fv(g, "body", lang)}"""
    ogu = BASE + "/og/guide/" + g["slug"] + ".png" + ("?lang=en" if lang == "en" else "")
    ld = [{"@context": "https://schema.org", "@type": "TechArticle", "headline": fv(g, "title", lang),
           "description": fv(g, "desc", lang), "url": BASE + P("/guide/" + g["slug"], lang), "image": ogu,
           "inLanguage": "en" if lang == "en" else "zh-CN",
           "author": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "publisher": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"},
           "isAccessibleForFree": True},
           crumbs(("/", L("首页", "Home", lang)), ("/guide", L("教程", "Guides", lang)), fv(g, "title", lang))]
    return render(L("%s — 教程", "%s — Guide", lang) % fv(g, "title", lang),
                  fv(g, "desc", lang), body, P("/guide", lang), COMMON_SCRIPT, ld, BASE + P("/guide/" + g["slug"], lang), og=ogu)

FAQ_EN = [
    ("Do I need Excel 365?", "Most formulas work in Excel 2010 and Google Sheets. Dynamic array functions such as FILTER, SORT, UNIQUE and XLOOKUP need Excel 365 or 2021; results always include an older-Excel form."),
    ("Where do A2 and A:B come from?", "The engine reads cell and column references out of your sentence (for example column A, B2). When you do not mention any, defaults are used - replace them with your real columns before pasting."),
    ("Can I paste the result straight away?", "Yes, but the ranges are defaults. Test on a small block first, then fill the column. Sheet names containing spaces need single quotes."),
    ("Can I ask several questions at once?", "Use the <a href=\"/en/batch\">batch page</a>: one request per line, up to 200 lines, exportable as CSV."),
    ("Is it a model or rules?", "The default path is a local rule engine (%d scenario templates, synonym scoring and reference extraction). Nothing leaves the server; if OPENAI_API_KEY is set the model path takes over." % len(CATALOG)),
    ("Do Excel and Google Sheets differ?", "Yes. Sheets needs ARRAYFORMULA around column arithmetic, Excel 365 spills automatically, and Sheets has REGEXMATCH and SPLIT while Excel does not. Full comparison on the <a href=\"/en/excel-vs-sheets\">Excel vs Sheets</a> page."),
    ("How do I read an error?", "Open the <a href=\"/en/errors\">error cheat sheet</a> and match #N/A, #VALUE!, #REF!, #DIV/0!, #NAME? and #SPILL! against the cause and the repair."),
    ("How do I keep a formula?", "Click Save on a result and it appears on the <a href=\"/en/saved\">most saved</a> list. Your own history stays in browser localStorage and can be cleared any time."),
    ("Is it free?", "Basic generation and the whole library are free. <a href=\"/en/pricing\">Pro</a> is $9 per month and adds batch runs, save export and cross-device sync."),
    ("Is my data uploaded?", "A generation request contains only the sentence you typed. No long-lived logs, nothing shared with third parties. See the <a href=\"/en/privacy\">privacy policy</a>."),
    ("Can I change the condition?", "Replace the criterion with your own value; comparison criteria are written like \"&gt;100\" or \"&gt;=\"&amp;DATE(2026,1,1)."),
    ("Want a new scenario?", "Write it on the <a href=\"/en/contact\">contact page</a>; we add it to the library and write a guide for it."),
]

def faq_page(lang="zh"):
    if lang == "en":
        items = FAQ_EN
    else:
        items = [
            ("需要 Excel 365 才能用吗？", "大部分公式兼容 Excel 2010 与 Google Sheets；FILTER / SORT / UNIQUE / XLOOKUP 这类动态数组函数需要 Excel 365 或 2021，结果里都会同时给旧版本写法。"),
            ("公式里的 A2、A:B 是怎么来的？", "引擎从你的描述里抓取单元格与列区域引用（比如「A 列」「B2」）。没提到时用默认位置，粘贴前换成你的真实列。"),
            ("生成的公式能直接用吗？", "可以直接粘贴，但示例区域是默认的。先在小范围试一次，再整列套用；含中文的表名要加单引号。"),
            ("一次能问多个问题吗？", "用<a href=\"/batch\">批量生成</a>，一行一句，最多 200 行，结果可导出 CSV。"),
            ("是模型还是规则？", "默认走本地规则引擎（%d 条场景模板 + 同义词打分 + 引用抽取），不联网、不上传你的数据；配了 OPENAI_API_KEY 就自动切模型。" % len(CATALOG)),
            ("Excel 和 Google Sheets 写法有区别吗？", "有。Sheets 的整列数组运算要包 ARRAYFORMULA，Excel 365 会自动溢出；Sheets 有 REGEXMATCH / SPLIT，Excel 没有。完整对照见<a href=\"/excel-vs-sheets\">Excel vs Sheets</a>。"),
            ("公式报错怎么看？", "到<a href=\"/errors\">错误码速查</a>按 #N/A、#VALUE!、#REF!、#DIV/0!、#NAME?、#SPILL! 逐条对照成因与修复写法。"),
            ("怎么把一条公式存下来？", "生成后点「收藏这条」，会进入<a href=\"/saved\">收藏榜</a>；本机历史存在浏览器 localStorage，可随时清除。"),
            ("免费吗？", "基础生成与全部资料库免费。<a href=\"/pricing\">Pro 版</a> $9/月 提供批量、收藏导出与跨设备同步。"),
            ("我的数据会被上传吗？", "生成请求只包含你输入的那句需求文本，服务端不写入长期日志，也不共享给第三方。详见<a href=\"/privacy\">隐私政策</a>。"),
            ("能改公式里的条件吗？", "把 \"条件\" 换成你的实际值即可；比较条件写成 \">100\"、\">=\"&DATE(2026,1,1) 这种形式。"),
            ("想要新的公式场景？", "在<a href=\"/contact\">联系页</a>写下场景，我们会把它加进公式库并写进教程。"),
        ]
    dl = "".join("<dt>%s</dt><dd>%s</dd>" % (escp(q), ans) for q, ans in items)
    body = f"""<h1>{L("常见问题", "FAQ", lang)}</h1><p class="lede">{L("关于兼容性、引用、收费与数据隐私，一次答完。", "Compatibility, references, pricing and data privacy, answered in one page.", lang)}</p>
<dl class="faq">{dl}</dl>
<div class="cta"><div><b>{L("还有别的问题？", "Something else?", lang)}</b><p>{L("写下你想要的公式场景，我们会加进库。", "Write the scenario you need and we will add it to the library.", lang)}</p></div><a class="btn" href="{P("/contact", lang)}">{L("联系我们", "Contact us", lang)}</a></div>"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", ans)}} for q, ans in items]},
           crumbs(("/", L("首页", "Home", lang)), ("/faq", L("常见问题", "FAQ", lang)))]
    return render(L("常见问题 — 公式精灵 FormulaBot", "FAQ — FormulaBot", lang),
                  L("Excel 公式生成器的常见问题：Excel 365 兼容性、单元格引用、批量生成、收费与数据隐私。",
                    "FormulaBot FAQ: Excel 365 compatibility, cell references, batch generation, pricing and data privacy.", lang),
                  body, P("/faq", lang), COMMON_SCRIPT, ld, BASE + P("/faq", lang), og=og_section("faq", lang))

def formulas_index_page(lang="zh"):
    groups = {}
    for it in CATALOG:
        groups.setdefault(it["category"], []).append(it)
    blocks = []
    for cat in CAT_ORDER:
        if cat not in groups:
            continue
        links = "".join('<div class="item"><h3><a href="/formula/%s">%s</a> <button class="btn tiny ghost" data-cp="%s">复制</button></h3><div class="code">%s</div><p class="tagline">%s</p></div>'
                        % (it["id"], escp(it["title"]), escp(it["example"]), hl_static(it["example"]), escp(it["explain"])) for it in groups[cat])
        blocks.append('<section><h2>%s<span class="meta"> · %d 条</span></h2><div class="list">%s</div></section>'
                      % (escp(cat), len(groups[cat]), links))
    body = f"""<h1 class="glow">Excel 公式大全</h1>
<p class="lede">{len(CATALOG)} 条按用途整理的 Excel / Google Sheets 公式，覆盖查找引用、条件求和、文本清洗、日期计算、逻辑判断、动态数组与财务函数，每条都能直接复制粘贴。</p>
<div class="dash"><div><b>{len(CATALOG)}</b><span>公式</span></div><div><b>{len(FUNCTIONS)}</b><span>函数</span></div><div><b>{len(GUIDES)}</b><span>教程</span></div><div><b>{len(BLOG)}</b><span>文章</span></div><div><b>{len(ERRORS)}</b><span>错误码</span></div><div><b>{len(TEMPLATES)}</b><span>模板表</span></div></div>
{''.join(blocks)}"""
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "Excel / Google Sheets 公式大全",
           "numberOfItems": len(CATALOG), "url": BASE + "/excel-formulas",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": it["title"], "url": BASE + "/formula/" + it["id"]}
                               for i, it in enumerate(CATALOG)]},
          crumbs(("/", "首页"), ("/excel-formulas", "公式大全"))]
    return render("Excel 公式大全（%d 条）— 公式精灵 FormulaBot" % len(CATALOG),
                  "Excel 与 Google Sheets 常用公式大全：%d 条按用途分类，查找、求和、条件统计、文本处理、日期全覆盖；每条都有可粘贴写法、解释和示例数据。" % len(CATALOG),
                  body, "/formulas", COMMON_SCRIPT, ld, BASE + "/excel-formulas", og=og_section("excel-formulas", lang))

def parser_page(lang="zh"):
    body = f"""<h1>{L("公式拆解器 + 改写建议", "Formula Parser and Rewrite Suggestions", lang)}</h1><p class="lede">{L("把一条公式贴进来：拆出函数调用树、参数、引用范围，检查常见隐患，并给出可以一键应用的改写版本（补 VLOOKUP 第四参数、整列改固定范围、包 IFERROR、Sheets 包 ARRAYFORMULA）。", "Paste one formula: it is split into a function call tree, arguments and reference ranges, checked for common problems, and rewritten into a form you can apply in one click (add the fourth VLOOKUP argument, narrow whole-column ranges, wrap in IFERROR, wrap for Sheets).", lang)}</p>
<div class="parser">
  <div class="tool">
    <textarea id="fx" placeholder="{L("例：=SUMIFS(C:C, A:A, &quot;销售&quot;, B:B, &quot;&gt;=&quot;&amp;DATE(2026,1,1))", "Example: =SUMIFS(C:C, A:A, &quot;Sales&quot;, B:B, &quot;&gt;=&quot;&amp;DATE(2026,1,1))", lang)}"></textarea>
    <div class="row"><button class="btn" id="go">{L("拆解", "Parse", lang)}</button><button class="btn ghost" id="cp">{L("复制公式", "Copy formula", lang)}</button><span class="meta" id="stat"></span></div>
    <div id="issues" class="list" style="margin-top:14px"></div>
  </div>
  <div class="tree" id="tree"><h3>{L("函数调用树", "Function call tree", lang)}</h3><div class="muted">{L("贴一条公式后点拆解。", "Paste a formula and press Parse.", lang)}</div></div>
</div>
<div class="cta"><div><b>{L("不知道怎么写？", "Not sure how to write it?", lang)}</b><p>{L("回首页用一句话生成，再回来拆解检查。", "Generate it from one sentence on the home page, then come back and parse it.", lang)}</p></div><a class="btn" href="{P("/", lang)}">{L("一句话生成", "Generate from a sentence", lang)}</a></div>"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
function parse(src){
  const funcs=[]; const refs=new Set(); const strs=[]; const nums=new Set();
  let depth=0, maxDepth=0, prevWord='';
  for(let i=0;i<src.length;i++){
    const ch=src[i];
    if(ch==='('){depth++; maxDepth=Math.max(maxDepth,depth); funcs.push(prevWord||'?'); prevWord='';}
    else if(ch===')'){depth--; prevWord='';}
    else if(ch==='"'){const j=src.indexOf('"',i+1); if(j>i){strs.push(src.slice(i+1,j)); i=j;}}
    else if(/[A-Za-z]/.test(ch)){
      let j=i; while(j<src.length && /[A-Za-z]/.test(src[j])) j++;
      const letters=src.slice(i,j);
      if(src[j]==='$'||/[0-9]/.test(src[j])){let k=j; while(k<src.length && /[$0-9]/.test(src[k])) k++; refs.add(src.slice(i,k)); i=k-1; prevWord='';}
      else if(src[j]===':'){let k=j+1; while(k<src.length && /[A-Za-z]/.test(src[k])) k++; while(k<src.length && /[$0-9]/.test(src[k])) k++; refs.add(src.slice(i,k)); i=k-1; prevWord='';}
      else{prevWord=letters; i=j-1;}
    }
    else if(/[0-9]/.test(ch)){let j=i; while(j<src.length && /[0-9.]/.test(src[j])) j++; nums.add(src.slice(i,j)); i=j-1;}
  }
  const nested=[...new Set(funcs)].map(f=>({f,count:funcs.filter(x=>x===f).length}));
  return {nested,refs:[...refs],strs,nums:[...nums],maxDepth};
}
function fixVlookup(src){
  const at=src.search(/VLOOKUP\\(/i);
  if(at<0)return src;
  let depth=0, end=-1;
  for(let i=at+8;i<src.length;i++){
    const ch=src[i];
    if(ch==='(')depth++;
    else if(ch===')'){if(depth===0){end=i;break;} depth--;}
  }
  if(end<0)return src;
  return src.slice(0,end)+', FALSE)'+src.slice(end+1);
}
function narrowRanges(src){
  return src.replace(/([A-Z]{1,2}):([A-Z]{1,2})(?!\\d)/g, (m,a,b)=>a+'2:'+b+'5000');
}
function issues(src){
  const out=[];
  const volatile=['INDIRECT','OFFSET','TODAY','NOW','RAND','RANDBETWEEN','CELL'];
  volatile.forEach(v=>{if(src.toUpperCase().includes(v+'('))out.push([LBL.vol+' '+v,LBL.volDesc,null]);});
  if(/[A-Z]{1,2}:[A-Z]{1,2}(?!\\d)/.test(src))out.push([LBL.col,LBL.colDesc,narrowRanges(src)]);
  if(/VLOOKUP\\(/.test(src)&&!/FALSE|0\\s*\\)/.test(src))out.push([LBL.v4,LBL.v4Desc,fixVlookup(src)]);
  if(/SUMIF\\([^)]*,[^)]*,[^)]*\\)/.test(src)&&/ARRAYFORMULA/.test(src))out.push([LBL.wrap,LBL.wrapDesc,src.replace(/=ARRAYFORMULA\\((.*)\\)/,'=$1')]);
  if(/\\/0\\b/.test(src))out.push([LBL.div,LBL.divDesc,'=IFERROR('+src.slice(1)+', "")']);
  if(!/^=/.test(src))out.push([LBL.noeq,LBL.noeqDesc,'='+src]);
  if(/#/.test(src))out.push([LBL.err,LBL.errDesc,null]);
  const open=(src.match(/\\(/g)||[]).length, close=(src.match(/\\)/g)||[]).length;
  if(open!==close)out.push([LBL.paren,LBL.parenA+open+LBL.parenB+close,null]);
  const q=(src.match(/"/g)||[]).length;
  if(q - Math.floor(q/2)*2 !== 0)out.push([LBL.quote,LBL.quoteDesc,null]);
  if(!out.length){
    if(/[A-Z]{1,2}\\d{0,4}:[A-Z]{1,2}\\d{0,4}\\s*[-+*/]/.test(src))out.push([LBL.clean,LBL.cleanDesc1,'=ARRAYFORMULA('+src.slice(1)+')']);
    else out.push([LBL.clean,LBL.cleanDesc2,null]);
  }
  return out;
}
function renderTree(r){
  const el=document.getElementById('tree');
  let html='<h3>'+LBL.treeHead+'</h3>';
  html+='<div class="muted">'+LBL.tmax+' '+r.maxDepth+' · '+LBL.tfuncs+' '+r.nested.length+' · '+LBL.trefs+' '+r.refs.length+'</div>';
  r.nested.forEach(n=>{html+='<div class="node">'+esc(n.f)+' × '+n.count+'</div>';});
  if(r.refs.length)html+='<div class="node deeper">'+LBL.refsLbl+' '+esc(r.refs.join(', '))+'</div>';
  if(r.strs.length)html+='<div class="node deep">'+LBL.strLbl+' '+esc(r.strs.join(' | '))+'</div>';
  if(r.nums.length)html+='<div class="node deep">'+LBL.numLbl+' '+esc(r.nums.join(', '))+'</div>';
  el.innerHTML=html;
}
let FIXES=[];
function renderIssues(list){
  FIXES=list.map(x=>x[2]);
  document.getElementById('issues').innerHTML=list.map((x,i)=>'<div class="item"><h3>'+esc(x[0])+'</h3><p class="tagline">'+esc(x[1])+'</p>'+(x[2]?'<div class="code">'+hl(x[2])+'</div><div class="row"><button class="btn tiny" data-fix="'+i+'">'+LBL.apply+'</button><button class="btn tiny ghost" data-cpf="'+i+'">'+LBL.copyFix+'</button></div>':'')+'</div>').join('');
}
document.getElementById('issues').addEventListener('click',e=>{
  const f=e.target.closest('[data-fix]');
  if(f){document.getElementById('fx').value=FIXES[+f.dataset.fix];go();toast(LBL.applied);return;}
  const c=e.target.closest('[data-cpf]');
  if(c){cp(FIXES[+c.dataset.cpf]);}
});
async function go(){
  const v=document.getElementById('fx').value.trim();
  if(!v){toast(LBL.need);return;}
  document.getElementById('stat').textContent=LBL.parsing;
  renderTree(parse(v));
  renderIssues(issues(v));
  try{
    const r=await fetch('/api/parse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({formula:v})});
    const d=await r.json();
    document.getElementById('stat').textContent=LBL.done+' '+d.functions.length+' · '+LBL.ranges+' '+d.ranges.length+(d.errors.length?(' · '+LBL.errs+' '+d.errors.length):'');
  }catch(e){document.getElementById('stat').textContent=LBL.fail;}
}
document.getElementById('go').addEventListener('click',go);
document.getElementById('cp').addEventListener('click',()=>cp(document.getElementById('fx').value));
document.getElementById('fx').addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')go();});
const pre=new URLSearchParams(location.search).get('f');
if(pre){document.getElementById('fx').value=pre;go();}
</script>""" % json.dumps({
        "vol": L("易失函数", "Volatile function", lang),
        "volDesc": L("每次任意改动都会重算，大量使用会拖慢表格；能换成静态值就换。",
                     "Recalculates on any change; heavy use slows the sheet. Replace with a static value where possible.", lang),
        "col": L("整列引用", "Whole-column reference", lang),
        "colDesc": L("整列会扫描全部行（Excel 104 万行）。改成固定范围更快。",
                     "A whole column scans every row (1,048,576 in Excel). A bounded range is faster.", lang),
        "v4": L("VLOOKUP 缺第四个参数", "VLOOKUP is missing the fourth argument", lang),
        "v4Desc": L("省略第四个参数是近似匹配，常导致取错行。补 FALSE。",
                    "Omitting the fourth argument means approximate match and often picks the wrong row. Add FALSE.", lang),
        "wrap": L("SUMIF 不需 ARRAYFORMULA", "SUMIF does not need ARRAYFORMULA", lang),
        "wrapDesc": L("Sheets 里 SUMIF/SUMIFS 本身支持区域，包 ARRAYFORMULA 反而多余。",
                      "SUMIF and SUMIFS already accept ranges in Sheets; wrapping them adds cost for nothing.", lang),
        "div": L("可能除零", "Possible division by zero", lang),
        "divDesc": L("分母可能是 0 或空。包一层 IFERROR。", "The denominator may be 0 or blank. Wrap it in IFERROR.", lang),
        "noeq": L("缺少等号", "Missing leading equals sign", lang),
        "noeqDesc": L("公式要以 = 开头才能被识别。", "A formula must start with = to be recognised.", lang),
        "err": L("含错误码", "Contains an error code", lang),
        "errDesc": L("公式里出现 # 说明引用或溢出有问题，去错误码速查对照。",
                     "A # in the formula means a reference or spill problem; match it against the error cheat sheet.", lang),
        "paren": L("括号不配对", "Unbalanced parentheses", lang),
        "parenA": L("左括号 ", "opening: ", lang), "parenB": L(" 个，右括号 ", ", closing: ", lang),
        "quote": L("引号不配对", "Unbalanced quotes", lang),
        "quoteDesc": L("字符串引号数量是奇数。", "The string literals have an odd number of quotes.", lang),
        "clean": L("没有明显隐患", "No obvious problems", lang),
        "cleanDesc1": L("写法正常。需要逐行输出时，Sheets 要包 ARRAYFORMULA。",
                        "The form is fine. For row-by-row output in Sheets, wrap it in ARRAYFORMULA.", lang),
        "cleanDesc2": L("函数配对、引号与括号都正常。", "Functions, quotes and parentheses all balance.", lang),
        "treeHead": L("函数调用树", "Function call tree", lang),
        "tmax": L("最大嵌套深度", "max depth", lang), "tfuncs": L("函数", "functions", lang),
        "trefs": L("引用", "references", lang), "refsLbl": L("引用", "References", lang),
        "strLbl": L("字符串", "Strings", lang), "numLbl": L("数字", "Numbers", lang),
        "apply": L("应用改写", "Apply rewrite", lang), "copyFix": L("复制改写版", "Copy rewrite", lang),
        "applied": L("已应用改写", "Rewrite applied.", lang), "need": L("先贴一条公式。", "Paste a formula first.", lang),
        "parsing": L("拆解中…", "Parsing…", lang), "done": L("解析完成", "Parsed", lang),
        "ranges": L("处引用", "ranges", lang), "errs": L("隐患", "issues", lang),
        "fail": L("解析请求失败", "Parse request failed", lang)}, ensure_ascii=False)
    ld = {"@context": "https://schema.org", "@type": "WebApplication",
          "name": L("公式拆解器", "Formula Parser", lang),
          "url": BASE + P("/parser", lang), "applicationCategory": "UtilityApplication", "operatingSystem": "Web",
          "inLanguage": "en" if lang == "en" else "zh-CN",
          "description": L("把 Excel 公式拆成函数调用树、参数与引用范围，并检查常见隐患",
                           "Splits an Excel formula into a function call tree, arguments and reference ranges, and checks for common problems", lang)}
    return render(L("公式拆解器与改写建议 — 检查 Excel 公式的函数树与隐患",
                    "Formula Parser and Rewrite Suggestions — check an Excel formula tree", lang),
                  L("粘贴 Excel / Google Sheets 公式，输出函数调用树、参数、引用范围，检查缺参、整列引用、易失函数、括号不配对，并给出一键可应用的改写版本。",
                    "Paste an Excel or Google Sheets formula and get the call tree, arguments and ranges, checks for missing arguments, whole-column references, volatile functions and unbalanced parentheses, plus one-click rewrites.", lang),
                  body, P("/parser", lang), script, ld, BASE + P("/parser", lang))

CAT_EN = {"查找引用": "Lookups & references", "求和统计": "Sums & counts", "文本处理": "Text handling",
          "日期时间": "Dates & times", "逻辑判断": "Logic & conditions", "数学计算": "Math & rounding",
          "数组动态": "Dynamic arrays", "财务": "Finance & loans"}
EN_NOTE = {"查找引用": "Exact-match lookup you can paste as-is. Swap the range and column index for your own sheet.",
           "求和统计": "Conditional sum or count. On large sheets use a bounded range such as B2:B5000 instead of B:B.",
           "文本处理": "Cleans, splits or reshapes text in one cell. Works in Excel and Google Sheets.",
           "日期时间": "Returns a date value or formatted text. Keep dates stored as real dates, not strings.",
           "逻辑判断": "Branches on a condition. Wrap the whole thing in IFERROR when inputs can be blank.",
           "数学计算": "Numeric calculation with rounding control. Test it on two rows before filling down.",
           "数组动态": "Needs Excel 365 or Google Sheets. Older Excel needs Ctrl+Shift+Enter or a helper column.",
           "财务": "Loan / NPV style math. Pass the rate per period (annual rate ÷ 12), not the annual rate."}

def en_title(kw):
    words = kw.split()
    return " ".join(w[:1].upper() + w[1:] for w in words[:8])

def en_index_page():
    td = today_item()
    td_kw = (EN_MAP.get(td["id"]) or [None])[0] or td["title"]
    td_note = EN_NOTE.get(td["category"], "Paste-ready formula; swap the range and arguments for your sheet.")
    en_sample = {"header": ["city", "qty", "amount"],
                 "rows": ["Beijing|120|3400", "Shanghai|90|2100", "Guangzhou|70|1500", "Shenzhen|40|980"]}
    mock = sheet_mock(en_sample["header"], en_sample["rows"], "C2", clean_en(V(td["example"], "en"), "en", td["example"]), "en", "example-sheet.xlsx")
    hotq_en = [(clean_en(w, "en", ""), c) for w, c in top_stats(8)]
    hotq_en = [(w, c) for w, c in hotq_en if w and re.match(r"^[\x20-\x7e]+$", w)]
    hot_en = "".join('<a class="line" href="/en/formula/%s">%s<span class="muted" style="margin-left:8px">%s</span></a>'
                     % (it["id"], escp((EN_MAP.get(it["id"]) or [it["id"]])[0]),
                        escp(CAT_EN.get(it["category"], "Reference"))) for it in CATALOG[:8])
    topf = [f for f in FUNCTIONS if f["name"].upper() in
            ("VLOOKUP", "XLOOKUP", "INDEX", "MATCH", "SUMIF", "SUMIFS", "COUNTIF", "COUNTIFS",
             "IF", "IFERROR", "TEXT", "TEXTJOIN", "MID", "SUBSTITUTE", "FILTER", "SORT",
             "UNIQUE", "DATEDIF", "RANK.EQ", "SUMPRODUCT")]
    funcs_en = "".join('<a class="line" href="/en/function/%s">%s<span class="muted" style="margin-left:8px">%s</span></a>'
                       % (quote(f["name"]), esc(f["name"]), escp(clean_en(f["category"], "en", "Reference"))) for f in topf[:12])
    errs_en = "".join('<a class="line" href="/en/errors"><code>%s</code> · cause and fix</a>' % esc(e["code"]) for e in ERRORS[:5])
    sql_en = "".join('<a class="line" href="/en/sql/reference"># %s<span class="muted" style="margin-left:8px">%s</span></a>'
                     % (esc(r["name"]), escp(SQLREF_CAT_EN.get(r["cat"], r["cat"]))) for r in SQL_REF[:8])
    algo_en = "".join('<a class="line" href="/en/code/a/%s">%s<span class="muted" style="margin-left:8px">%s</span></a>'
                      % (quote(a["id"]), escp(a["name_en"]), escp(clean_en(a["cat"], "en", "Category"))) for a in ALGO[:8])
    cats = sorted({it["category"] for it in CATALOG})
    ccount = {}
    for it in CATALOG:
        ccount[it["category"]] = ccount.get(it["category"], 0) + 1
    cat_cards_en = "".join(
        '<a class="cat-card" href="/en/formulas#%s"><span class="ico">%s</span><div class="cnt">%d formulas</div><h3>%s</h3><div class="sub">%s</div></a>'
        % (quote(cat), CAT_ICON.get(cat, "▤"), ccount.get(cat, 0), escp(CAT_EN.get(cat, _strip_cjk(cat))),
           escp(CAT_DESC_EN.get(cat, "Grouped by the job they do"))) for cat in cats)
    picks_en = "".join(
        '<div class="item"><h3><a href="/en/formula/%s">%s</a> %s</h3><div class="code">%s</div><p class="tagline">%s</p></div>'
        % (it["id"], escp(clean_en(fv(it, "title", "en"), "en", it["id"])),
           '<span class="pill cat">%s</span>' % escp(CAT_EN.get(it["category"], _strip_cjk(it["category"]))),
           escp(clean_en(fv(it, "example", "en"), "en", it["example"])),
           escp(clean_en(fv(it, "explain", "en"), "en", "Paste-ready formula; swap the ranges for your own columns.")))
        for it in CATALOG[:12])
    vs_rows_en = [
        ("Dynamic arrays FILTER/SORT/UNIQUE", "Excel 365 spills into cells", "works natively, no ARRAYFORMULA"),
        ("Whole-column array math", "365 spills; older builds need Ctrl+Shift+Enter", "=ARRAYFORMULA(...)"),
        ("Regex functions", "none", "REGEXMATCH / REGEXREPLACE"),
        ("Split text into columns", "Data → Text to Columns", "=SPLIT(text, delimiter)"),
        ("XLOOKUP", "365 and later", "supported"),
        ("Recalculation scope", "full-sheet recalculation is more aggressive", "recalculates by dependency"),
        ("Named ranges plus INDIRECT", "supported, volatile", "supported, volatile"),
        ("Conditional formatting by formula", "supported", "supported"),
    ]
    vs_table_en = '<div class="table-wrap"><table><thead><tr><th>Capability</th><th>Excel</th><th>Google Sheets</th></tr></thead><tbody>' + \
        "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(esc(x) for x in r) for r in vs_rows_en) + "</tbody></table></div>"
    revs = [int(re.sub(r"[^0-9]", "", s["revenue"]) or 0) for s in STORIES]
    maxrev = max(revs) if revs else 1
    story_cards_en = []
    for s in STORIES[:6]:
        v = int(re.sub(r"[^0-9]", "", s["revenue"]) or 0)
        story_cards_en.append(
            '<div class="story"><h3>%s</h3><p class="tagline">%s</p><div class="rev">%s</div>'
            '<div class="bar"><i style="width:%d%%"></i></div>'
            '<div class="who">%s · started %s · %s</div><div>%s</div></div>'
            % (escp(clean_en(s["name"], "en", "Founder story")),
               escp(clean_en(fv(s, "one_liner", "en"), "en", "A spreadsheet-tool product built around one pain point.")),
               escp(clean_en(s["revenue"], "en", "$%d / month" % v)), min(100, int(v * 100 / maxrev)),
               escp(clean_en(fv(s, "founder", "en"), "en", "Indie founder")), escp(s["started"]),
               escp(clean_en(fv(s, "niche", "en"), "en", "Spreadsheet tool niche")),
               "".join('<span class="pill">%s</span>' % escp(c) for c in clean_list(fv(s, "channels", "en", s.get("channels", [])), "en",
                         ["Newsletter", "Template packs", "Free tool funnel"])[:3])))
    post_cards_en = "".join(
        '<div class="post"><div class="cover"></div><h3><a href="/en/blog/%s">%s</a></h3><p class="tagline">%s</p><div class="foot">%s · %d min · %s</div></div>'
        % (b["slug"], escp(clean_en(fv(b, "title", "en"), "en", b["slug"])),
           escp(clean_en(fv(b, "desc", "en"), "en", "")), escp(b["date"]), b["read"],
           " / ".join(escp(t) for t in clean_list(fv(b, "tags", "en", b.get("tags", [])), "en", []))) for b in BLOG[:9])
    dash_en = ('<div class="dash reveal-stagger">'
               + "".join('<div><b data-n="%d">%d</b><span>%s</span></div>' % (n, n, s) for n, s in
                         [(len(CATALOG), "Scenario formulas"), (len(FUNCTIONS), "Function entries"),
                          (len(SQL), "SQL patterns"), (len(SQL_REF), "SQL syntax"),
                          (len(SQL_ERR), "SQL errors"), (len(ALGO), "Algorithm builds"),
                          (len(PUZZLES), "Interview briefs"), (len(GUIDES), "Guides"),
                          (len(BLOG), "Long articles"), (len(STORIES), "Founder stories"),
                          (len(ERRORS), "Excel error codes"), (len(TEMPLATES), "Sheet templates")])
               + "</div>")

    body = f"""<h1 class="glow">Excel Formula Generator</h1>
<p class="lede">Type what you need in plain English and get a paste-ready Excel or Google Sheets formula, with the reasoning, two alternative formulas and example data. {len(CATALOG)} formulas indexed, {len(FUNCTIONS)} function entries.</p>
{trust_row("en")}
<div class="hero">
  <div>
    <div class="promptbox">
      <div class="cap"><span>Describe the job in one line</span><span><span class="kbd">Ctrl</span> + <span class="kbd">Enter</span></span></div>
      <textarea id="prompt" placeholder="Example: count unique values in column A and flag duplicates" aria-label="Describe the formula you need" data-ph='["count rows where column A contains Beijing","sum column C only for values over 1000","split a full name into first and last","flag duplicate values in column B","total sales grouped by month","extract every number from a text cell"]'></textarea>
      <div class="chips" id="cands" aria-live="polite"></div>
      <div class="row">
        <button class="btn primary ripple" id="gen">Generate formula<span class="ar"> →</span></button>
        <button class="btn ghost" id="copy">Copy</button>
      </div>
      <div class="result on" id="result">
        <div class="codehead"><span class="lbl">Output</span><button class="btn tiny ghost" data-cp="{escp(clean_en(V(td["example"], "en"), "en", td["example"]))}">Copy</button></div>
        <div class="code" id="formula">{hl_static(clean_en(V(td["example"], "en"), "en", td["example"]))}</div>
        <div class="explain" id="explain">{esc(td_note)}</div>
        <div id="detail"><a href="/en/formula/{td["id"]}">Full breakdown of this formula →</a> <span class="meta">{esc(en_title(td_kw))}</span></div>
      </div>
      <div id="mockslot">{mock}</div>
      <div class="chips" id="samples" style="margin-top:14px">{"".join('<span class="chip">%s<span class="ar"> →</span></span>' % esc(s) for s in [
          "vlookup second column", "sum if text condition", "count unique values excel",
          "running total by row", "extract numbers from text", "monthly loan payment pmt"])}</div>
      <div class="asked"><span class="lbl">People ask (word counts from generation requests on this server — click to generate)</span>
        <div class="chips" id="asked">{"".join('<span class="chip" data-q="%s">%s%s</span>' % (escp(w), esc(w), (" · %d" % c) if c else "") for w, c in hotq_en)}</div>
      </div>
    </div>
    <div class="hintbar"><span><b>1 write the job</b> → <b>2 generate</b> → <b>3 paste into Excel</b> (Sheets works too)</span><span class="meta"><span class="kbd">Ctrl</span> + <span class="kbd">Enter</span> anytime · default ranges A:B / C:C — test on a small block first</span><button class="btn tiny ghost" id="demoRun">Watch demo</button></div>
    <div class="steps">
      <div class="step"><b class="n">1</b><div>Write what you need<div class="hint">One plain sentence is enough; no function names required. Unsure? Tap a sample below.</div></div></div>
      <div class="step"><b class="n">2</b><div>Get the formula and the reasoning<div class="hint">Alternatives, Sheets differences and sample data come with it; the mock sheet shows which cell it goes in.</div></div></div>
      <div class="step"><b class="n">3</b><div>Check the references before pasting<div class="hint">Swap the default range for your real columns, verify two rows, then fill down.</div></div></div>
    </div>
    {dash_en}
  </div>
  <div class="aside">
    <div class="pipeline">
      <h4>How it runs</h4>
      <div class="node"><i>✎</i><span>Your sentence</span></div>
      <div class="wire"></div>
      <div class="node pulse"><i>ƒ</i><span>Rule engine match</span><em>{len(CATALOG)} templates</em></div>
      <div class="wire"></div>
      <div class="node"><i>⌘</i><span>Paste-ready formula</span><em>Sheets notes included</em></div>
    </div>
    <div class="card"><h3>Works on both apps</h3><p class="meta">Every result states the Google Sheets difference: ARRAYFORMULA, REGEXMATCH, dynamic array spill.</p></div>
    <div class="card today"><h3>Today's formula</h3><div class="tt">{esc(en_title(td_kw))}</div><div class="code">{hl_static(clean_en(V(td["example"], "en"), "en", td["example"]))}</div>
      <div class="row"><button class="btn tiny ghost" data-cp="{escp(clean_en(V(td["example"], "en"), "en", td["example"]))}">Copy</button><a class="btn tiny ghost" href="/en/formula/{td["id"]}">Full breakdown</a></div></div>
    <div class="card"><h3>Hot formulas</h3>{hot_en}</div>
    <div class="card"><h3>Most-used functions</h3>{funcs_en}</div>
    <div class="card"><h3>Common spreadsheet errors</h3>{errs_en}</div>
    <div class="card"><h3>SQL syntax sheet</h3>{sql_en}</div>
    <div class="card"><h3>Algorithm library</h3>{algo_en}</div>
    <div class="card"><h3>Version note</h3><p class="meta">FILTER / SORT / XLOOKUP / UNIQUE need Excel 365 or Google Sheets; the older form is stated on every result.</p></div>
  </div>
</div>
<h2>Browse by job</h2>
<div class="grid reveal-stagger">{cat_cards_en}</div>
<h2>Ready-to-paste formulas</h2>
<div class="list reveal-stagger">{picks_en}</div>
<p><a href="/en/excel-formulas">All {len(CATALOG)} Excel formulas →</a> · <a href="/en/formulas">Browse by category →</a> · <a href="/en/cheatsheet">One-screen cheat sheet →</a></p>
<h2>Excel vs Google Sheets, the differences that matter</h2>
{vs_table_en}
<p><a href="/en/excel-vs-sheets">Full comparison table →</a></p>
<div class="grid3 reveal-stagger">
  <a class="cat-card" href="/en/formulas"><span class="ico">▦</span><div class="cnt">{len(CATALOG)} formulas</div><h3>Scenario library</h3><div class="sub">Grouped by job: lookups, sums, text, dates, logic, finance.</div></a>
  <a class="cat-card" href="/en/parser"><span class="ico">⇄</span><div class="cnt">free tool</div><h3>Formula parser &amp; fixer</h3><div class="sub">Paste a formula, see the call tree, missing arguments and risky ranges.</div></a>
  <a class="cat-card" href="/en/functions"><span class="ico">ƒ</span><div class="cnt">{len(FUNCTIONS)} entries</div><h3>Function manual</h3><div class="sub">Syntax, compatibility and gotchas per function.</div></a>
</div>
<h2>Database &amp; code toolbox</h2>
<div class="grid3 reveal-stagger">
  <a class="cat-card" href="/en/sql"><span class="ico">🗄</span><div class="cnt">{len(SQL)} patterns · 4 dialects</div><h3>SQL generator</h3><div class="sub">Describe the rows you want; get runnable MySQL, PostgreSQL, SQLite and SQL Server queries with the differences spelled out.</div></a>
  <a class="cat-card" href="/en/code"><span class="ico">⌘</span><div class="cnt">{len(ALGO)} implementations</div><h3>Algorithm generator</h3><div class="sub">Sorting, search, dynamic programming, graphs, rate limiting — Python, JavaScript and Go with complexity noted.</div></a>
  <a class="cat-card" href="/en/pricing"><span class="ico">$</span><div class="cnt">Pro $9 / mo</div><h3>Unlimited generation</h3><div class="sub">Free tier covers 12 generations a day. Checkout and redeem a key to remove the limit.</div></a>
</div>
<h2>Founder stories</h2>
<div class="grid3 reveal-stagger">{"".join(story_cards_en)}</div>
<p><a href="/en/stories">All {len(STORIES)} stories (revenue, channels, first steps) →</a></p>

<h2>Long articles</h2>
<div class="grid3 reveal-stagger">{post_cards_en}</div>
<p><a href="/en/blog">All {len(BLOG)} articles →</a> · <a href="/en/guide">{len(GUIDES)} guides</a></p>

<h2>Document conversion · local processing</h2>
<p class="lead">Convert between PDF, Word, Markdown, CSV, HTML and images. Files are processed on this server only - no cloud upload, no third-party calls.</p>
<div class="chips reveal-stagger">
  <a class="chip" href="/en/convert">PDF to Word<span class="ar"> →</span></a>
  <a class="chip" href="/en/convert">Word to PDF<span class="ar"> →</span></a>
  <a class="chip" href="/en/convert">Markdown to HTML<span class="ar"> →</span></a>
  <a class="chip" href="/en/convert">CSV to Excel<span class="ar"> →</span></a>
  <a class="chip" href="/en/convert">Text from images<span class="ar"> →</span></a>
  <a class="chip" href="/en/convert">HTML to Markdown<span class="ar"> →</span></a>
</div>
<p><a href="/en/convert">Open the converter (20 modes, drag several files at once) →</a></p>

<h2>Common questions</h2>
<details class="faq-item"><summary>Does formula generation upload my spreadsheet?</summary><p>No. The rule engine runs on this server; only the sentence you type leaves the browser. Results and history stay on your machine.</p></details>
<details class="faq-item"><summary>Excel and Google Sheets syntax differ - what now?</summary><p>Every result ships the Sheets difference and an alternative form; pick the target once before pasting.</p></details>
<details class="faq-item"><summary>What happens when the free quota runs out?</summary><p>SQL and code generation need a licence key; formula generation stays free with no daily cap.</p></details>
<details class="faq-item"><summary>How large can converted files be?</summary><p>Up to 20MB per file - PDF, Word and images. Page limits are stated explicitly instead of silently truncating.</p></details>

<h2>Recent generations (stored in your browser)</h2>
<div class="list" id="hist"></div>
<p class="muted"><a href="/en/saved">Server-side most-saved list</a> · <a href="/en/templates">Download sheet templates as CSV</a></p>

<div class="cta"><div><b>Written for both apps</b><p>Every result notes the Google Sheets difference: ARRAYFORMULA, REGEXMATCH, dynamic arrays.</p></div><a class="btn" href="/en/excel-vs-sheets">Excel vs Sheets</a></div>
{subcard("en", "1,240 spreadsheet users subscribed")}
{mobilebar("en")}"""
    body += "<script>const EN_NOTE=" + json.dumps({CAT_EN.get(k, _strip_cjk(k)): v for k, v in EN_NOTE.items()}, ensure_ascii=False) + ";</script>"
    script = COMMON_SCRIPT + """
<script>
function enV(s){return s;}
function readHist(){try{const h=JSON.parse(localStorage.getItem('fb_hist')||'[]');return Array.isArray(h)?h.filter(x=>x&&x.f):[];}catch(e){return [];}}
function hist(){const el=document.getElementById('hist');if(!el)return;const h=readHist();
  if(!h.length){el.innerHTML='<div class="item"><p class="muted">Nothing yet. One generation lands here, and up to 60 are kept on this device.</p></div>';return;}
  el.innerHTML=h.slice(0,10).map(x=>`<div class="item"><h3>${esc(x.p)}</h3><div class="code">${hl(x.f)}</div><p class="muted">${new Date(x.t).toLocaleString()}</p></div>`).join('');}
hist();
document.getElementById('samples').addEventListener('click',e=>{if(e.target.classList.contains('chip')){document.getElementById('prompt').value=e.target.textContent;gen();}});
const ak=document.getElementById('asked');
if(ak){ak.addEventListener('click',e=>{const c=e.target.closest('.chip');if(c){document.getElementById('prompt').value=c.dataset.q||c.textContent;gen();}});}
async function gen(){
  const p=document.getElementById('prompt').value.trim();
  if(!p){toast('Type a request first');return;}
  const res=document.getElementById('result');
  res.classList.add('on','busy');
  document.getElementById('detail').innerHTML='<span class="meta">Generating…</span>';
  try{
    const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:p,locale:'en'})});
    const d=await r.json();
    const f=enV(d.formula||'');
    res.classList.remove('busy');
    document.getElementById('formula').innerHTML=hl(f);
    document.getElementById('explain').innerHTML=esc(EN_NOTE[d.category]||'Paste-ready formula.')+` <span class="meta">${esc(d.id||'generic')} · confidence ${d.confidence}</span>`;
    document.getElementById('detail').innerHTML=(d.link?`<a href="/en${d.link}">Full breakdown of this formula →</a>`:'')+`<div class="note">Next: paste this into Excel or Google Sheets and swap A:B / C:C for your real columns. Several questions at once - use <a href="/en/batch">batch generate</a>. The result stays in your browser; save it and find it again in the <a href="/en/saved">saved list</a>.</div>`;
    document.querySelector('#result .codehead button').setAttribute('data-cp',f);
    mockUp(f);
  }catch(e){res.classList.remove('busy');document.getElementById('detail').innerHTML='<span class="err">Request failed: '+esc(e.message)+' — press Ctrl+Enter to retry</span>';}
}
function mockUp(formula){
  const fx=document.querySelector('#mockslot .fx');
  if(!fx) return;
  fx.textContent='ƒ '+formula;
  const m=formula.match(/\\b([A-Z]{1,2})(\\d{1,4})\\b/);
  document.querySelectorAll('#mockslot .cell').forEach(c=>{
    c.classList.toggle('target', !!m && c.dataset.ref===m[0]);
  });
}
document.getElementById('gen').addEventListener('click',gen);
document.getElementById('prompt').addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')gen();});
document.getElementById('copy').addEventListener('click',()=>cp(document.getElementById('formula').textContent));
const mg=document.getElementById('mgen');
if(mg){mg.addEventListener('click',()=>{gen();});}
const mc=document.getElementById('mcopy');
if(mc){mc.addEventListener('click',()=>cp(document.getElementById('formula').textContent));}
</script>""" + sub_script("en")
    ld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": "FormulaBot Excel Formula Generator",
           "url": BASE + "/en", "applicationCategory": "UtilityApplication", "operatingSystem": "Web",
           "inLanguage": "en", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
           "description": "Plain-English request to paste-ready Excel and Google Sheets formula, with alternatives and example data"},
           {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/en"},
               {"@type": "ListItem", "position": 2, "name": "English", "item": BASE + "/en"}]}]
    return render("Excel Formula Generator (English) — paste-ready Excel & Google Sheets formulas",
                  "Free Excel formula generator: describe the job in English, get a paste-ready formula with alternatives, example data and Sheets notes. %d formulas indexed." % len(CATALOG),
                  body, "/en", script, ld, BASE + "/en", nav_en_html("/en"), FOOT_EN, BASE + "/og.png?lang=en")

def en_formulas_page(lang="en"):
    groups = {}
    for it in CATALOG:
        groups.setdefault(it["category"], []).append(it)
    kw0 = {it["id"]: (EN_MAP.get(it["id"], [None])[0] or it["title"]) for it in CATALOG}
    blocks = []
    for cat in CAT_ORDER:
        if cat not in groups:
            continue
        links = "".join('<div class="item"><h3><a href="/en/formula/%s">%s</a> <button class="btn tiny ghost" data-cp="%s">Copy</button></h3><div class="code">%s</div><p class="tagline">%s</p></div>'
                        % (it["id"], esc(en_title(kw0[it["id"]])),
                           escp(clean_en(V(it["example"], "en"), "en", it["example"])),
                           hl_static(clean_en(V(it["example"], "en"), "en", it["example"])),
                           escp(EN_NOTE.get(cat, "Paste-ready formula."))) for it in groups[cat])
        blocks.append('<section><h2>%s<span class="meta"> · %d</span></h2><div class="list">%s</div></section>' % (esc(CAT_EN[cat]), len(groups[cat]), links))
    body = f"""<h1 class="glow">Excel Formula Catalogue</h1>
<p class="lede">{len(CATALOG)} paste-ready Excel and Google Sheets formulas, grouped by the job they do. Every entry shows the exact formula you can copy and links to its detail page.</p>
<div class="dash"><div><b>{len(CATALOG)}</b><span>formulas</span></div><div><b>{len(FUNCTIONS)}</b><span>functions</span></div><div><b>{len(ERRORS)}</b><span>error codes</span></div><div><b>2 apps</b><span>Excel · Sheets</span></div></div>
{''.join(blocks)}"""
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "Excel / Google Sheets formula catalogue",
           "numberOfItems": len(CATALOG), "url": BASE + "/en/excel-formulas", "inLanguage": "en",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": en_title(kw0[it["id"]]), "url": BASE + "/en/formula/" + it["id"]}
                               for i, it in enumerate(CATALOG)]},
           {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/en"},
               {"@type": "ListItem", "position": 2, "name": "English", "item": BASE + "/en"},
               {"@type": "ListItem", "position": 3, "name": "Formula catalogue", "item": BASE + "/en/excel-formulas"}]}]
    return render("Excel Formula Catalogue (English) — %d paste-ready formulas" % len(CATALOG),
                  "%d Excel and Google Sheets formulas by job: lookups, conditional sums, text, dates, logic, dynamic arrays, finance. Copy-paste ready." % len(CATALOG),
                  body, "/en/excel-formulas", COMMON_SCRIPT, ld, BASE + "/en/excel-formulas", nav_en_html("/en/excel-formulas"), FOOT_EN, og=og_section("excel-formulas", "en"))


def changelog_page(lang="zh"):
    entries = [
        ("v41 · 2026-12-23", "English algorithm requests route properly: \"group items by count\" and \"how many times does each item appear\" return the frequency counter, \"top 5 largest numbers\" returns the heap solution. SQL picks up phrasings that were missed before - \"count reviews per product\" groups by product, and \"mark the flag as done\" fills a quoted value instead of the default number. The Chinese equivalents for counting occurrences and for taking the largest five resolve the same way."),
        ("v40 · 2026-12-23", "SQL slot filling got stricter and less literal. Function-name scoring now matches whole words, so a table called orders no longer scores as the ORDER keyword. A date-window query always compares against a date column instead of whatever column the sentence mentioned. Adding a column takes the new column name from the sentence, a status change fills a quoted string instead of the default number, and a request for the latest N rows routes to the top-N sort."),
        ("v39 · 2026-12-23", "The rule engine reads English sentences properly now. \"contains Beijing\" fills the criterion instead of an empty string, the second branch label is used (show Excellent else show Pass gives both values), department is Sales resolves to a SUMIF condition. SQL intent routing stops turning \"find duplicate emails\" into a DELETE - it selects the distinct values; \"count orders per customer\" groups by customer_id; a date window gets real dates instead of a table name in the comparison. English algorithm output no longer carries Chinese docstrings or comments. Chinese samples produce the same formulas and queries as before."),
        ("v38 · 2026-12-23", "The RSS feed is bilingual now: /feed keeps the Chinese channel and /en/feed serves the same 27 articles in English, and the head link plus the footer link point at the feed for the page you are reading. llms.txt had /guides, which does not exist - it now points at /guide, and every one of the 18 links it declares returns 200."),
        ("v37 · 2026-12-23", "Sharing cards are now per page instead of one 421KB generic image: articles, guides, algorithm pages, the SQL cheat sheet, pricing and founder stories render their own card from the page title plus the first code line, and 15 section pages (blog, guides, formula catalogue, cheat sheet, templates, SQL, query library, SQL errors, code, algorithm library, complexity, interview briefs, Excel error codes, FAQ, statistics, Excel vs Sheets) got section cards in both languages. A 32-page spot check finds 32 pages carrying their own card, each 26-66KB; the generic image is only the fallback."),
        ("v36 · 2026-12-23", "Last two structured-data gaps closed: the interview briefs ItemList gained itemListElement and url, and the changelog Article gained url plus a dateModified that follows the newest entry instead of a hardcoded 2026-12-14. Audit now reports 0 problems across 47 page types. Clarification on the 404 wording: the hard error page carries noindex,follow; an unknown article or guide slug answers with the index page under status 404, canonical pointing at that index, so it stays unindexed by status code."),
        ("v35 · 2026-12-23", "Structured-data audit across 42 page types fixed 9 problems: Article and TechArticle blocks gained the url field (blog articles, SQL query pages, SQL syntax sheet, algorithm pages), ItemList blocks gained itemListElement (SQL errors, founder stories, site stats), the complexity page's block gained a description and url, and the 404 page now carries robots noindex,follow instead of index. The sitemap dropped /search (robots.txt already disallows it) and the template CSV download entries, which are files rather than pages."),
        ("v34 · 2026-12-23", "Search Console verification token loaded into GOOGLE_VERIFY, so every page head now carries the google-site-verification meta tag; the HTML-tag route verifies the URL-prefix property while the DNS TXT record verifies the domain. Verification file routes stay available as a third option."),
        ("v33 · 2026-12-23", "Verification-file routes added: /googleXXXX.html, /bingXXXX.html and /yandexXXXX.html serve whatever sits in /opt/excelbot/verify, so Search Console's HTML-file verification works without touching code again. The meta-tag slot (GOOGLE_VERIFY) was already wired and is still empty until a token is set. Every page keeps robots meta index,follow; the IndexNow key file still serves."),
        ("v32 · 2026-12-22", "Below 600px the top bar is now two rows: logo, language switch and theme button on the first row, navigation on the second. The search box is hidden there (the More menu carries Site search and Ctrl+K goes to the search page instead of focusing a box that isn't visible). Measured in a browser at 320, 360 and 380px on both languages: document scroll width equals the viewport, so no horizontal page overflow; the navigation row scrolls sideways inside itself."),
        ("v31 · 2026-12-22", "The v30 wrap rule sat in the stylesheet, where the inline layer's flex-wrap:nowrap overrode it - at 360px the bar still ran off the right edge. The wrap now lives inside the inline layer: logo, language switch and theme button on the first row, navigation on its own row, search box allowed to shrink below 130px. Checked in a browser at 360px and 380px: no horizontal overflow."),
        ("v30 · 2026-12-22", "Narrow-screen top bar fix: below 600px the bar wraps instead of forcing a horizontal page scrollbar. The search box drops its 190px minimum width, the navigation takes a row of its own, and the More menu now lists Site search so the search page stays reachable once the box shrinks. (That wrap rule was overridden by the inline nowrap layer at the time; v31 and v32 record what actually took effect.)"),
        ("v29 · 2026-12-22", "The English home page gained the sections its Chinese twin already had: Browse by job with per-category cards, Ready-to-paste formulas with twelve entries and a one-line reason, the Excel versus Google Sheets difference table, Founder stories with revenue bars, Long articles, the counters strip, and Recent generations reading local history. English home text was 0.70 times the Chinese home text; it now exceeds it."),
        ("v28 · 2026-12-22", "The remaining eight thin English article bodies were rewritten: duplicate-removal routes, the date function set, the text function set, conditional sums, unique values, a speed checklist, VLOOKUP versus INDEX+MATCH, and workbook performance. Every English article now carries at least 0.72 times its Chinese body; sixteen of them previously sat between 0.15 and 0.41."),
        ("v27 · 2026-12-22", "Eight English articles that carried about a fifth of their Chinese length were rewritten at full depth: age and tenure formulas, text cleaning, choosing between SUMIF, SUMIFS and SUMPRODUCT, fixing #N/A by cause, number formatting, deduplication, diagnosing #N/A, and the SUMIFS beginner guide. English bodies for those eight now run 3137-4373 characters against Chinese 4381-5521. Eight thin English bodies remain and are rewritten next."),
        ("v26 · 2026-12-22", "Five scenario articles added on both language sides: pivot tables and formulas (GETPIVOTDATA, calculated fields, refresh failures), cross-workbook references (three-part syntax, paste links, INDIRECT's open-only limit), #SPILL! and #CALM! with a triage order, TEXT format codes including sections and locale traps, and dates mixed with text (sorting, serial numbers, label building, silent comparison failures). The blog now carries 27 articles per language."),
        ("v25 · 2026-12-22", "The function manual gained the 27 entries it was missing: ISNA, CHAR, TRUNC, SORTBY, SCAN, TEXTSPLIT, TEXTAFTER, TEXTBEFORE, CONCAT, NUMBERVALUE, ROW, COLUMN, ADDRESS, FORMULATEXT, ISFORMULA, QUARTILE.INC, MODE.SNGL, CHOOSE, TOCOL, CHOOSECOLS, plus the Sheets-only SPLIT, REGEXMATCH, REGEXREPLACE, COUNTUNIQUE, IMPORTRANGE, ORD and MINUTE. Each entry states the syntax, every parameter, a paste-ready example and what breaks; the Sheets-only ones also say what to write in Excel instead. Both language sides now carry 159 entries."),
        ("v24 · 2026-12-20", "Two guides still shorter than their Chinese twins were extended: mixed references in a two-dimensional block, workbook versus sheet scope and the real cost of a reference; a worked weighted total, array IF length mismatches, TEXTJOIN across a range and what a legacy brace means. A Chinese format-code example inside the English text-to-number guide became a description, so English guide pages carry no CJK characters apart from the language switcher."),
        ("v23 · 2026-12-20", "English guides rewritten at full length. All ten now carry the same depth as their Chinese twins: reference forms, operator precedence, every error code, text-to-number conversion, lookup direction, the two dynamic-array failures, conditional-format anchoring, dropdown source limits, structured and three-dimensional references, and legacy array formulas. The English bodies used to be about half the Chinese ones."),
        ("v22 · 2026-12-20", "Markdown twins extended and the llms.txt claim made true: articles, guides, the SQL syntax sheet and the catalogue pages now serve a .md version at the same path (only formula, function and SQL query pages had one before), and a trailing slash on a page path no longer lands on the error page, so /en/ renders the English home page. llms.txt now lists exactly which paths have a Markdown twin."),
        ("v21 · 2026-12-20", "English pages stopped carrying Chinese fragments: the formula samples on the catalogue, article pages, the saved list and the English home page now go through the same word-swap plus residual-Chinese strip that every other English string uses, the SQL syntax sheet renders its signature in English (WHERE condition), and the algorithm category that only had a Chinese label got an English name (Searching & lookup). English pages carry the language switcher only."),
        ("v20 · 2026-12-18", "SUMIF and SUMIFS now have their own function pages: the manual had no entry for them even though the articles kept linking there. Forty-two links in the older articles pointed at /formulas/name, which is not a route; they were rewritten to /formula/id, and the Excel-versus-Sheets comparison now points at /excel-vs-sheets. The scenario articles were stored as one JSON object per line, which the loader cannot read, so they are a single JSON array now — six scenario articles plus twenty-two English mirrors render, and every internal link in articles, guides and page markup resolves."),
        ("v19 · 2026-12-18", "Consistency pass across components: one radius scale, one hairline colour, chip / tab / pill sizes aligned, card titles and table headers on the same monospace scale, table rows and footer columns re-spaced. The leftover scroll-progress element, the drifting full-screen glow layer, view-transition and looping animations are deleted from the template and stylesheet, and the /diag diagnostics page is removed entirely. Six scenario articles added with English mirrors: conditional formatting driven by formulas, data-validation dropdowns and cascading lists, cross-sheet totals, ranks with ties, filtering versus FILTER versus SUBTOTAL, and running totals with rolling windows. After a formula is generated the result states the next step (swap A:B / C:C for your columns, batch generate, find it again in the saved list), and the batch page and the redeem page point at each other. Phone widths get a compact header."),
        ("v18 · 2026-12-15", "Templates and interview pages got the same treatment as the other catalogues: a filter box, a category jump bar, a live count and a real empty state with clickable suggestions; interview questions are grouped by category instead of one long list. The English interview page was leaking a Chinese category name (Interview practice was missing from the category map), now fixed. Two invalid escape sequences in embedded JavaScript were corrected, so the service compiles warning-free."),
        ("v17 · 2026-12-15", "Page-bottom clean-up: the footer on the Chinese home page had been replaced by a bare image URL because of a misplaced argument, now it shows the six link columns and the closing line again; the category-jump script was inserted without a script tag and printed as raw text below the footer, now it is properly wrapped. Script tags balance on every page checked."),
        ("v16 · 2026-12-15", "Header navigation is one line again on both languages: the top bar no longer wraps, and the Chinese labels were shortened to two to four characters (Home / Formulas / Functions / Cheat sheet / Parser / SQL / Algorithms / More) so they sit on the same row as the language switch, search box and theme button. Narrow windows shrink the nav instead of wrapping it."),
        ("v15 · 2026-12-15", "Every custom scrolling mechanism was removed: the Lenis smooth-scroll library is no longer loaded, the wheel interception script is gone, the fixed scroll-progress bar and its script are gone, the data-scroll state listener is gone, and the forced scroll-to-top on the sample buttons is gone. Scrolling is plain browser scrolling again. Page content, layout, tools and the conversion block are untouched."),
        ("v14 · 2026-12-15", "Wheel scrolling is now driven directly: the page intercepts wheel events and moves at least 120px per notch, so a mouse or touchpad configured with tiny scroll deltas still moves. Smooth scrolling is removed from the stylesheet itself, the sticky side rail no longer pins to the top (it scrolls with the page so movement is visible), and a diagnostics page at /diag shows scroll height, window height, scroll position and the wheel values your browser reports. The home page gained a document-conversion block and a four-question FAQ so it is longer and more usable."),
        ("v13 · 2026-12-15", "Scroll fixes moved into an inline layer inside every page, so they apply even if the stylesheet is cached: no smooth scrolling, scroll anchoring disabled (the page no longer drifts on its own), the full-screen gradient layer is gone, entry animations and scroll-driven view() animations are off, topbar blur is off, and card/table containers use layout containment so scrolling repaints only what changed. Refresh once (Ctrl+Shift+R) and the wheel moves normally."),
        ("v12 · 2026-12-15", "Scroll behaviour fixed: no global smooth scrolling, the full-screen drifting gradient and backdrop blur are gone, entry animations fade without shifting position, and the scroll-progress bar uses a transform instead of resizing; hidden blocks now really stay hidden (empty states, conversion progress and result cards were visible before); the English home page gained the same side rail as the Chinese page (today formula, hot formulas, functions, errors, SQL syntax, algorithms, version note) and carries no Chinese text; typing in the request box shows live template candidates you can click, and a Watch demo button types a real sentence and generates it; the placeholder ticker stopped redrawing every 60ms, word counters persist, chips are keyboard-operable."),
        ("v11 · 2026-12-14", "SQL syntax sheet and the complexity table filter live now, with a jump-to-category bar and a real empty state that only appears when nothing matches; word-frequency counters survive restarts and group whole phrases instead of fragments; the toolkit subscribe hands you download links on the spot instead of promising an email; sparkline bars rescaled so a thin sample still reads as a shape."),
        ("v10 · 2026-12-14", "Conversion line widened to twenty directions (Word to Markdown, HTML to Markdown, Excel to Markdown, JSON to CSV, EPUB to Markdown, ZIP batch), drag-and-drop upload with a four-stage progress bar and a text preview of the result, sample files on the page; a visible system state everywhere (busy sweep, sticky table headers, zebra rows, category jump bar, empty states with clickable suggestions, Excel-style mock sheet on the home page), contrast raised to WCAG AA and keyboard focus rings; public /stats page with no cookies, PWA manifest, llms.txt now lists every conversion mode, 404 page rebuilt as an Excel #ERROR! cell, toolkit subscribe card, hardening headers (nosniff, frame same-origin, referrer policy, permissions policy)."),
        ("v9 · 2026-12-09", "Encyclopaedia plus commercial layer: SQL generator (52 patterns × four dialect rewrites, slot filling), SQL library / syntax sheet / error guide, algorithm generator (54 implementations × Python, JavaScript and Go, all with runnable cases), complexity table, interview briefs; Chinese/English switcher in the header, whole English page set added; /checkout and /redeem, daily free quota and unlock, order and revenue records."),
        ("v8 · 2026-12-09", "Indexing fixes: zh/en hreflang with x-default, xhtml:alternate and real lastmod in the sitemap, robots blocks /search and test scripts, robots meta in head, favicon, RSS self link, Search Console verification slot reserved."),
        ("v7 · 2026-12-09", "Site-wide HTTPS: Let's Encrypt certificate registered on the 443 SNI split, port 80 redirects with HSTS; canonical, og:image, sitemap and robots moved to https; today-formula line breaks."),
        ("v6 · 2026-12-08", "Bug-fix release: home page Sheets target and generate/copy/save buttons, batch page limited to 20 lines by rate limiting, CSV escaping, parser VLOOKUP argument insertion position, blank error page, cache and store caps, scoring word-boundary mismatches, light pricing page, toast colour, saved-list CSV."),
        ("v5 · 2026-12-08", "Light theme, English keywords, English catalogue page, parser upgraded to rewrite suggestions, " + "what people ask" + " stats, six long articles, brighter art and today formula."),
        ("v4 · 2026-12-07", "Footer alignment, two-column FAQ, single-row header, tighter spacing; engine condition slots and rate/loan cases fixed."),
        ("v3 · 2026-12-06", "Content expansion: 10 guides, 10 articles, 86 formulas, template CSVs, batch generation, saved list, error cheat sheet."),
        ("v2 · 2026-12-05", "First screen rebuilt: tool panel, syntax colouring, category cards, story revenue bars."),
        ("v1 · 2026-12-04", "Launch: one sentence to an Excel formula, rule engine + JSON-LD + sitemap."),
    ] if lang == "en" else [
        ("v41 · 2026-12-23", "英文算法请求现在能正确命中：group items by count 和 how many times does each item appear 返回频次统计，top 5 largest numbers 返回堆实现。SQL 补上之前漏掉的表达——count reviews per product 按 product 分组，mark the flag as done 填带引号的值而不是默认数字。中文的统计每个城市出现的次数、最大 5 个数同样解析到同一算法。"),
        ("v40 · 2026-12-23", "SQL 槽位填充更严格、不再照字面填。函数名改成整词匹配，表名 orders 不会再被当成 ORDER 关键词；日期范围查询一律比较日期列，而不是句子里提到的任意列；加列时新列名从句子里取；把状态改成已发货填带引号的字符串而不是默认数字；最近 10 条走取前排序。"),
        ("v39 · 2026-12-23", "规则引擎能正确读英文句子了：contains Beijing 会把条件填进去而不是空字符串，第二个分支标签也用上（show Excellent else show Pass 两个值都在），department is Sales 解析成 SUMIF 条件。SQL 意图不再把 find duplicate emails 变成 DELETE——改成查去重值；count orders per customer 按 customer_id 分组；日期范围用真实日期而不是把表名填进比较里。英文算法输出不再带中文 docstring 和注释。中文样本的公式与查询和之前一致。"),
        ("v38 · 2026-12-23", "RSS 分成双语：/feed 保持中文频道，/en/feed 用同样 27 篇文章出英文版，页头和页脚的 RSS 链接跟着你正在看的语言走。llms.txt 里写了不存在的 /guides，现在改成 /guide，它声明的 18 个链接实测全部返回 200。"),
        ("v37 · 2026-12-23", "分享卡片改成一页一图，不再共用那张 421KB 的通用图：文章、教程、算法页、SQL 语法速查、定价和创业者案例都用本页标题加第一行代码生成自己的卡片，15 个栏目页（博客、教程、公式大全、速查表、模板表、SQL、语句库、SQL 报错、代码、算法目录、复杂度、面试题、Excel 错误码、FAQ、站点统计、Excel vs Sheets）也中英各配一张。抽查 32 个页面全部带自己的卡片，每张 26-66KB，通用图只作兜底。"),
        ("v36 · 2026-12-23", "最后两处结构化数据缺口补上：面试题列表的 ItemList 补了 itemListElement 与 url，更新记录页的 Article 补了 url，dateModified 跟着最新一条而不是写死的 2026-12-14。47 类页面体检现在 0 问题。把 404 的措辞说清楚：硬错误页带 noindex,follow；不存在的文章或教程 slug 会用索引页内容配 404 状态返回，canonical 指向那个索引页，靠状态码保持不被索引。"),
        ("v35 · 2026-12-23", "结构化数据体检修掉 9 处：Article 与 TechArticle 补 url（文章、SQL 语句页、SQL 语法速查、算法页），ItemList 补 itemListElement（SQL 报错、创业者案例、站点统计），复杂度对照页补 description 与 url，404 页的 robots 从 index 改成 noindex,follow。sitemap 去掉 /search（robots.txt 本来就禁止）和模板 CSV 下载条目——那些是文件不是页面。"),
        ("v34 · 2026-12-23", "Search Console 的验证 token 已写入 GOOGLE_VERIFY，每个页面 head 现在都带 google-site-verification meta 标签：meta 路线用于验证「网址前缀」资源，DNS TXT 路线用于验证「域名」资源，验证文件路由作为第三种可选方式仍然可用。"),
        ("v33 · 2026-12-23", "新增验证文件路由：/googleXXXX.html、/bingXXXX.html、/yandexXXXX.html 直接读 /opt/excelbot/verify 里的文件，Search Console 用「HTML 文件验证」时不用再改代码。meta 标签槽位（GOOGLE_VERIFY）早就接好，没填 token 之前是空的。每个页面 robots meta 仍是 index,follow，IndexNow 的 key 文件照常可访问。"),
        ("v32 · 2026-12-22", "600px 以下顶栏改成两行：第一行 logo、语言切换、主题按钮，第二行导航。窄屏隐藏搜索框（更多菜单里有「站内搜索」，Ctrl+K 直接跳搜索页而不是去聚焦一个看不见的框）。用浏览器在中英两版的 320、360、380px 实测：文档 scrollWidth 等于视口宽，页面没有横向溢出；导航那一行在自己内部横向滑动。"),
        ("v31 · 2026-12-22", "v30 的换行规则写在样式表里，被内联层的 flex-wrap:nowrap 覆盖——360px 下顶栏仍然被撑出右边缘。换行规则改到内联层里：logo、语言切换、主题按钮第一行，导航单独一行，搜索框可以缩到 130px 以下。用浏览器在 360px 与 380px 截图核对：不再有横向溢出。"),
        ("v30 · 2026-12-22", "极窄屏顶栏修复：600px 以下顶栏改为可换行，不再把整页撑出横向滚动条；搜索框去掉 190px 最小宽度，导航单独占一行，更多菜单里加了「站内搜索」，搜索框缩小时搜索页依然可达。600px 以上仍是一行。（这条换行当时被内联层的 nowrap 覆盖，真正生效见 v31 与 v32。）"),
        ("v29 · 2026-12-22", "英文首页补上中文版早就有的区块：按用途进入（分类卡片）、拿来就能用的公式（12 条带公式与一句话理由）、Excel 与 Google Sheets 差异对照表、创业者案例（带收入条）、深度文章、数字统计条、最近生成（读本机历史）。英文首页正文之前是中文的 0.70 倍，现在已经超过中文。"),
        ("v28 · 2026-12-22", "剩下八篇偏薄的英文正文重写完成：去重的多条路径、日期函数全家、文本函数全家、条件求和、唯一值、提速清单、VLOOKUP 对比 INDEX+MATCH、工作簿性能。每篇英文正文现在不低于中文正文的 0.72 倍——此前十六篇落在 0.15 到 0.41 之间。"),
        ("v27 · 2026-12-22", "八篇英文正文只有中文五分之一的文章重写到位：年龄与工龄公式、文本清洗、SUMIF/SUMIFS/SUMPRODUCT 的选用、按成因修 #N/A、数字格式化、去重、#N/A 诊断、SUMIFS 入门。这批英文正文现在 3137-4373 字符，对应中文 4381-5521。还剩八篇偏薄的英文正文，下一步重写。"),
        ("v26 · 2026-12-22", "两边各加五篇场景长文：透视表与公式的配合（GETPIVOTDATA、计算字段、刷新断链）、跨工作簿引用（三层写法、粘贴链接、INDIRECT 只在打开时生效）、#SPILL! 与 #CALM! 的成因和排查顺序、TEXT 格式代码的分段写法与区域坑、日期与文本混排（排序、序列号、标签生成、静默错判）。每种语言现在 27 篇。"),
        ("v25 · 2026-12-22", "函数手册补上缺的 27 条：ISNA、CHAR、TRUNC、SORTBY、SCAN、TEXTSPLIT、TEXTAFTER、TEXTBEFORE、CONCAT、NUMBERVALUE、ROW、COLUMN、ADDRESS、FORMULATEXT、ISFORMULA、QUARTILE.INC、MODE.SNGL、CHOOSE、TOCOL、CHOOSECOLS，加上 Sheets 独有的 SPLIT、REGEXMATCH、REGEXREPLACE、COUNTUNIQUE、IMPORTRANGE、ORD、MINUTE。每条都有语法、逐个参数、可直接粘贴的示例和会踩的坑；Sheets 独有的还写明 Excel 里该写什么。两边现在都是 159 条。"),
        ("v24 · 2026-12-20", "两篇仍比中文短的教程补到位：二维区块里的混合引用、工作簿级与表级命名范围、引用的真实开销；加权合计实例、数组 IF 的长度不匹配、TEXTJOIN 跨列拼接、旧版大括号的含义。英文文本转数字教程里那条中文格式码举例改成文字描述，除语言切换器外英文教程页不再出现汉字。"),
        ("v23 · 2026-12-20", "英文教程正文重写到位：十篇都与中文原版同等深度——引用形态、运算符优先级、全部错误码、文本转数字、查找方向、动态数组的两种失败、条件格式锚点、下拉来源限制、结构化与三维引用、旧版数组公式。此前英文正文只有中文的一半左右。"),
        ("v22 · 2026-12-20", "补齐 Markdown 双胞胎，并让 llms.txt 的说法兑现：文章、教程、SQL 语法速查和目录页现在同路径加 .md 就有 Markdown 版（之前只有公式、函数、SQL 语句页有）；页面路径结尾多一个斜杠不再落到错误页，/en/ 就是英文首页。llms.txt 改成只写实际支持的 .md 路径。"),
        ("v21 · 2026-12-20", "英文页不再出现中文片段：目录页、文章页、收藏榜和英文首页的公式示例都走同一套词表替换加残留中文剥离，SQL 语法速查的签名改成英文写法（WHERE condition），算法目录里只有中文标签的那个分类补了英文名（Searching & lookup）。英文页现在只剩语言切换器里有中文。"),
        ("v20 · 2026-12-18", "补上 SUMIF 与 SUMIFS 函数页：手册里原本没有这两条，但文章一直在链它们。较早文章里 42 个链接写成 /formulas/名称，这不是路由，全部改回 /formula/条目号，Excel 与 Sheets 对照改指 /excel-vs-sheets。场景长文原本一行存一个 JSON 对象，加载器读不出来，现在改成一个 JSON 数组——6 篇场景长文与 22 条英文镜像这才真正显示；文章、教程和页面标记里的站内链接全部核对过，没有断链。"),
        ("v19 · 2026-12-18", "组件口径统一：圆角分三档、描边统一到 hairline、chip / 标签页 / pill 的字号与内边距对齐、卡片标题和表头走同一等宽口径、表格行与页脚列间距重排。模板里的滚动进度条元素、全屏漂移动画层、视图过渡和循环动画全部删掉，/diag 诊断页整页删除。新增 6 篇场景长文（中英镜像）：条件格式用公式、数据验证下拉与级联、跨工作表汇总、并列与分组排名、筛选与 FILTER / SUBTOTAL、累计求和与滚动窗口。生成公式之后结果里直接写下一步（把 A:B / C:C 换成你的真实列、用批量生成、在收藏榜找回），批量生成页和卡密激活页互相指路。手机宽度顶栏压缩成一列小按钮。"),
        ("v18 · 2026-12-15", "模板表和面试题页补齐了和其他目录页一样的东西：过滤框、分类跳转条、实时计数和真正的空状态（带可点击的建议）；面试题按分类分组，不再是一条长列表。英文面试题页之前漏了一个中文分类名（分类映射里缺 Interview practice），已修。嵌入 JS 里两处无效转义已改正，服务编译不再报警告。"),
        ("v17 · 2026-12-15", "页面底部清理：中文首页页脚之前被一个传错位置的参数替换成一行裸图片地址，现在恢复成六列链接加收尾说明；分类跳转脚本之前没有用 script 标签包裹，整段代码以纯文本显示在页脚下方，现在已正确包裹。检查过的每个页面 script 标签开闭数量一致。"),
        ("v16 · 2026-12-15", "顶栏导航恢复一行：顶栏不再换行，中文标签缩到两到四个汉字（首页 / 公式 / 函数 / 速查 / 拆解 / SQL / 算法 / 更多），和语言切换、搜索框、主题按钮同一行；窗口变窄时导航缩小而不是换行。"),
        ("v15 · 2026-12-15", "删掉所有自加的滚动机制：不再加载 Lenis 平滑滚动库、删掉滚轮接管脚本、删掉顶部固定滚动进度条及其脚本、删掉 data-scroll 监听、删掉示例按钮点击后的强制回到顶部。滚动恢复为浏览器原生滚动。页面内容、布局、工具和文档转换区都不动。"),
        ("v14 · 2026-12-15", "滚轮改为直接驱动：页面接管滚轮事件，每一格至少滚 120px，鼠标或触控板即使每格数值很小也能明显移动；样式表里的平滑滚动彻底删除；右侧栏不再钉在顶部（跟页面一起滚，移动看得见）。新增 /diag 诊断页，显示内容高度、窗口高度、当前滚动位置和浏览器上报的滚轮数值。首页加了文档转换区和四条常见问题，页面更长更好用。"),
        ("v13 · 2026-12-15", "滚动修复写进每个页面的内联样式，样式表被缓存时也会生效：关闭平滑滚动、关闭 scroll anchoring（页面不再自己往下漂）、去掉全屏渐变层、关掉入场动画和滚动驱动动画、顶栏去模糊，卡片和表格容器加布局隔离，滚动时只重绘局部。刷新一次（Ctrl+Shift+R）后滚轮正常。"),
        ("v12 · 2026-12-15", "修掉滚动问题：去掉全局平滑滚动、全屏漂移动画和顶栏模糊，入场动画只淡入不再位移，滚动进度条改用 transform；带 hidden 的块真正隐藏（之前空状态、转换进度和结果框一直显示）。英文首页补齐和中文一样的右侧栏（今日公式、热门公式、函数、报错、SQL 语法、算法、版本提醒），页面内无汉字。输入框边打字边给候选模板，点一下直接生成；新增「看演示」按钮自动输入一句话并生成。输入框占位提示不再每 60ms 重绘，词频计数重启保留，建议词支持键盘操作。"),
        ("v11 · 2026-12-14", "SQL 语法速查和复杂度对照改成实时过滤，带分类跳转条；空状态只在真的没有命中时出现。词频计数重启后保留，中文按整句归并而不是碎片词。订阅成功后当场给下载链接，不再承诺邮件。统计柱状重新缩放，流量不足时标注为示例词。"),
        ("v10 · 2026-12-14", "文档转换扩到 20 个方向（Word→Markdown、HTML→Markdown、Excel→Markdown、JSON→CSV、EPUB→Markdown、ZIP 批量）；转换页改成拖拽上传 + 四阶段真实进度条 + 结果文本预览，页面提供示例文件。全站观感层重做：对比度提到 WCAG AA、键盘焦点环、表头吸顶与斑马纹、分类跳转条、空状态带可点建议词、首页加 Excel 仿真表格（公式栏 + 高亮目标单元格）；新增无 cookie 的公开统计页 /stats、PWA manifest、llms.txt 列出全部转换方向、404 页换成 Excel 的 #ERROR! 单元格样式、免费工具包订阅卡、加固响应头（nosniff、同源 framed、referrer、permissions）。"),
        ("v9 · 2026-12-09", "百科全书化 + 商用化：新增 SQL 生成器（52 条模式 × 四种方言改写、槽位自动填充）、SQL 语句库/语法速查/报错排查、算法生成器（54 个实现 × Python/JavaScript/Go，全部带可执行用例）、复杂度对照、常见面试题；顶栏加中文/English 切换器，新增整块英文页面；下单开通 /checkout 与卡密激活 /redeem、每日免费额度与解锁、订单与收入记录。"),
        ("v8 · 2026-12-09", "收录（SEO）补强：中英 hreflang 互链（含 x-default）、sitemap 加 xhtml:alternate 与真实 lastmod、robots 屏蔽 /search 与测试脚本、head 加 robots meta、favicon、RSS 自引用 atom:link、预留 Search Console 验证位。"),
        ("v7 · 2026-12-09", "全站 HTTPS：启用 Let's Encrypt 证书并在 443 的 SNI 分流里登记本站，80 端口 308 跳转，加 HSTS；canonical、og:image、sitemap、robots 全部改 https；今日公式代码换行。浏览器不再提示「连接不安全」。"),
        ("v6 · 2026-12-08", "修 bug 专版：首页「目标：Google Sheets」以及生成/复制/收藏按钮失效（内联 JS 少一个括号）、批量页整页失效且只能跑 20 行（限流）、CSV 导出转义、拆解器补 VLOOKUP 参数插错括号、空白错误页、缓存与存储上限、评分词边界误配、定价页改亮色并换成内联邮箱输入、提示条亮色、收藏榜导出 CSV。"),
        ("v5 · 2026-12-08", "亮色重做、英文关键词与英文目录页 /en、公式拆解器升级为改写建议、运营统计「大家在问」、6 篇 SEO 长文、更亮的美术与今日公式。"),
        ("v4 · 2026-12-07", "页脚对齐、FAQ 双列、顶栏不换行、空白收紧；生成引擎条件槽与利率/贷款用例修正。"),
        ("v3 · 2026-12-06", "内容站扩展：教程 10 篇、博客 10 篇、公式库 86 条、模板表 CSV、批量生成、收藏榜、错误码速查。"),
        ("v2 · 2026-12-05", "首屏重做：工具面板、语法着色、分类卡、案例收入条、数据条。"),
        ("v1 · 2026-12-04", "上线：一句话生成 Excel 公式，规则引擎 + JSON-LD + sitemap。"),
    ]
    dl = "".join('<div class="item"><h3>%s</h3><p class="tagline">%s</p></div>' % (escp(d), escp(t)) for d, t in entries)
    body = f"""<h1>{L("更新记录", "Changelog", lang)}</h1><p class="lede">{L("这个站的每次改动都留痕，方便回溯；数据与代码都在本机版本目录里保存。", "Every change is recorded so it can be traced back; data and code are kept in local version folders.", lang)}</p>
<div class="list">{dl}</div>
<div class="cta"><div><b>{L("想要新功能？", "Want a new feature?", lang)}</b><p>{L("写下场景，我们会加进公式库并写成教程。", "Write the scenario you need and we add it to the library and write a guide for it.", lang)}</p></div><a class="btn" href="{P("/contact", lang)}">{L("提需求", "Request it", lang)}</a></div>"""
    ld = [{"@context": "https://schema.org", "@type": "Article",
           "headline": L("更新记录", "Changelog", lang),
           "description": L("公式精灵 FormulaBot 的版本更新记录", "FormulaBot version history", lang),
           "dateModified": time.strftime("%Y-%m-%d"), "inLanguage": "en" if lang == "en" else "zh-CN",
           "url": BASE + P("/changelog", lang),
           "author": {"@type": "Organization", "name": "公式精灵 FormulaBot" if lang == "zh" else "FormulaBot"}},
           crumbs(("/", L("首页", "Home", lang)), ("/changelog", L("更新记录", "Changelog", lang)))]
    return render(L("更新记录 — 公式精灵 FormulaBot", "Changelog — FormulaBot", lang),
L("公式精灵每次版本改动都留痕：设计、内容、引擎与稳定性按时间倒序排列，出问题能回溯到具体版本。",
                    "Every version change on FormulaBot is recorded — design, content, engine and stability, newest first, so problems trace back to a version.", lang),
                  body, P("/changelog", lang), COMMON_SCRIPT, ld, BASE + P("/changelog", lang))
def stats_page(lang="zh"):
    """公开统计页：无 cookie、无第三方脚本，只展示聚合计数。"""
    words = top_stats(12)
    if lang == "en":
        words = [(clean_en(w, "en", ""), c) for w, c in words]
        words = [(w, c) for w, c in words if w and re.match(r"^[\x20-\x7e]+$", w)][:8]
    mx = max((c for _, c in words), default=1) or 1
    bars = "".join('<i style="height:%d%%" data-l="%s" title="%s"></i>' % (
        (max(18, int(round((c ** 0.5 / mx ** 0.5) * 100))) if c else (26 + i * 6)),
        esc(w), esc(w) + (" ×%d" % c if c else L(" · 示例词", " · sample word", lang)))
        for i, (w, c) in enumerate(words))
    saved = load_store("saved.json")
    subs = load_store("subscriptions.json")
    msgs = load_store("messages.json")
    rows = [
        (L("场景公式", "Scenario formulas", lang), len(CATALOG), L("每条都有可粘贴写法与详情页", "Each has a paste-ready formula and a detail page", lang)),
        (L("函数手册", "Function manual", lang), len(FUNCTIONS), L("语法、示例、兼容性", "Syntax, examples and compatibility", lang)),
        (L("SQL 语句模式", "SQL query patterns", lang), len(SQL), L("四种方言改写", "Rewritten for four dialects", lang)),
        (L("SQL 语法条目", "SQL syntax entries", lang), len(SQL_REF), L("建表到窗口函数", "From DDL to window functions", lang)),
        (L("SQL 报错排查", "SQL error fixes", lang), len(SQL_ERR), L("报错原文 + 修法", "Error text plus the fix", lang)),
        (L("算法实现", "Algorithm implementations", lang), len(ALGO), L("Python / JavaScript / Go", "Python / JavaScript / Go", lang)),
        (L("面试简报", "Interview briefs", lang), len(PUZZLES), L("思路 + 复杂度", "Approach plus complexity", lang)),
        (L("教程长文", "Long guides", lang), len(GUIDES), L("从入门到生产", "Beginner to production", lang)),
        (L("深度文章", "Deep articles", lang), len(BLOG), L("含双语英文版", "With English versions", lang)),
        (L("Excel 错误码", "Excel error codes", lang), len(ERRORS), L("成因与修复写法", "Cause and repair recipe", lang)),
        (L("模板表", "Template sheets", lang), len(TEMPLATES), L("CSV 直接下载", "Downloaded straight as CSV", lang)),
        (L("文档转换方向", "Conversion directions", lang), len(CONV_KINDS), L("PDF / Word / Excel / Markdown / 图片 / EPUB / ZIP", "PDF / Word / Excel / Markdown / images / EPUB / ZIP", lang)),
    ]
    table = '<div class="table-wrap"><table><caption>%s</caption><thead><tr><th>%s</th><th class="num">%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div>' % (
        esc(L("站点内容计数（服务器实时数据）", "Site content counts (live from the server)", lang)),
        esc(L("板块", "Section", lang)), esc(L("条目数", "Entries", lang)), esc(L("说明", "Notes", lang)),
        "".join("<tr><td>%s</td><td class=\"num\">%d</td><td>%s</td></tr>" % (esc(a), b, esc(c)) for a, b, c in rows))
    body = f"""<div class="bread"><a href="{P("/", lang)}">{L("首页", "Home", lang)}</a> / {L("站点统计", "Site stats", lang)}</div>
<h1>{L("这个站在跑什么，一眼看完", "What this site actually runs, at a glance", lang)}</h1>
<p class="lede">{L("没有 cookie、没有第三方分析脚本。这里只有聚合计数：内容条目数、大家在搜什么、收藏与订阅总量。", "No cookies, no third-party analytics. Just aggregate counts: content entries, what people search for, and totals of saves and subscriptions.", lang)}</p>
<div class="trust">{trust_row(lang)}</div>
<h2>{L("大家在搜什么", "What people are asking for", lang)}</h2>
<div class="spark">{bars}</div>
<p class="muted" style="margin-top:18px">{L("统计来自本机的生成请求词频（最多 200 个词，不存原文）；真实请求还不够多时，柱子里放的是常见词示例。", "Counts come from word frequencies of generation requests on this server (up to 200 words; raw prompts are not stored). When real traffic is thin, the bars show common words as a sample.", lang)}</p>
<h2>{L("内容计数", "Content counts", lang)}</h2>
{table}
<h2>{L("用户侧数据", "User-side totals", lang)}</h2>
<div class="grid">
  <div class="card"><h3>{L("收藏公式", "Saved formulas", lang)}</h3><div class="cnt">{len(saved)}</div><p class="muted">{L("服务端收藏榜，首页热门来自它。", "Server-side save list; the home page hot list uses it.", lang)}</p></div>
  <div class="card"><h3>{L("订阅工具包", "Toolkit subscribers", lang)}</h3><div class="cnt">{len(subs)}</div><p class="muted">{L("只存邮箱与时间，用于发工具包。", "Email and timestamp only, used to send the toolkit.", lang)}</p></div>
  <div class="card"><h3>{L("收到的需求", "Requests received", lang)}</h3><div class="cnt">{len(msgs)}</div><p class="muted">{L("来自联系页，最长 2000 字。", "From the contact page, capped at 2000 characters.", lang)}</p></div>
</div>
<div class="cta"><div><b>{L("给 AI 读的版本", "The AI-readable version", lang)}</b>
  <p>{L("每个页面在同路径加 .md 就是 Markdown；整站索引在 /llms.txt 与 /llms.full.txt。", "Add .md to any path for a Markdown version; the whole site index lives in /llms.txt and /llms.full.txt.", lang)}</p></div>
  <a class="btn" href="/llms.txt">llms.txt</a></div>
{subcard(lang)}"""
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": L("站点内容计数", "Site content counts", lang),
          "numberOfItems": len(CATALOG) + len(FUNCTIONS) + len(SQL) + len(ALGO) + len(GUIDES) + len(BLOG),
          "url": BASE + P("/stats", lang),
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n}
                               for i, n in enumerate([L("场景公式", "Scenario formulas", lang),
                                                      L("函数条目", "Function entries", lang),
                                                      L("SQL 语句模式", "SQL query patterns", lang),
                                                      L("SQL 语法", "SQL syntax", lang),
                                                      L("SQL 报错", "SQL error notes", lang),
                                                      L("算法实现", "Algorithm implementations", lang),
                                                      L("教程长文", "Guides", lang),
                                                      L("深度文章", "Long articles", lang),
                                                      L("创业者案例", "Founder stories", lang),
                                                      L("模板表", "Sheet templates", lang)])]}
    return render(L("站点统计 — 公式精灵 FormulaBot", "Site Stats — FormulaBot", lang),
                  L("公式、函数、SQL、算法、教程、模板与文档转换的实时条目数，以及大家在搜什么；无 cookie。",
                    "Live counts of formulas, functions, SQL, algorithms, guides, templates and conversions, plus what people search for — no cookies.", lang),
                  body, P("/stats", lang), COMMON_SCRIPT + sub_script(lang), ld, og=og_section("stats", lang))


def about_page(lang="zh"):
    body = f"""<h1>{L("关于本站", "About", lang)}</h1>
<p>{L("公式精灵是一个表格公式工具站：把自然语言需求变成可直接粘贴的 Excel / Google Sheets 公式，并逐句解释。", "FormulaBot turns a plain-language request into a paste-ready Excel or Google Sheets formula and explains it line by line.", lang)}</p>
<p>{L("全部内容由本地数据与规则引擎驱动：%d 条场景公式、%d 个函数条目、%d 篇教程、%d 篇深度文章、%d 个创业案例、%d 个错误码、%d 个模板表。服务器只用 Python 标准库 + nginx，没有外部依赖与追踪脚本。", "Everything is driven by local data and a rule engine: %d scenario formulas, %d function entries, %d guides, %d long articles, %d founder stories, %d error codes, %d templates. The server uses the Python standard library and nginx only, with no external dependencies or trackers.", lang) % (len(CATALOG), len(FUNCTIONS), len(GUIDES), len(BLOG), len(STORIES), len(ERRORS), len(TEMPLATES))}</p>
<h2>{L("为什么是这个形态", "Why this shape", lang)}</h2>
<p>{L("这类工具成本极低：一个规则引擎就能覆盖日常大部分公式提问，剩下的交给模型；免费工具引流，批量与收藏变现。同类项目在独立开发者圈子里被反复验证过。", "These tools are cheap to run: a rule engine covers most everyday formula questions and the model handles the rest. A free tool brings traffic, batch and saving monetise it. Indie developers have validated this shape repeatedly.", lang)}</p>
<h2>{L("能做什么", "What you can do", lang)}</h2>
<ul><li>{L("一句话生成公式：", "One sentence to a formula: ", lang)}<a href="{P("/", lang)}">{L("首页", "Home", lang)}</a></li>
<li>{L("批量回答多个提问：", "Answer many questions at once: ", lang)}<a href="{P("/batch", lang)}">{L("批量生成", "Batch", lang)}</a></li>
<li>{L("按用途查公式：", "Browse formulas by job: ", lang)}<a href="{P("/formulas", lang)}">{L("公式库", "Library", lang)}</a></li>
<li>{L("查函数语法：", "Look up function syntax: ", lang)}<a href="{P("/functions", lang)}">{L("函数手册", "Function manual", lang)}</a></li>
<li>{L("一屏速查：", "One-screen reference: ", lang)}<a href="{P("/cheatsheet", lang)}">{L("速查表", "Cheat sheet", lang)}</a></li>
<li>{L("排查错误：", "Debug errors: ", lang)}<a href="{P("/errors", lang)}">{L("错误码", "Error codes", lang)}</a></li>
<li>{L("跨平台差异：", "Cross-platform differences: ", lang)}<a href="{P("/excel-vs-sheets", lang)}">Excel vs Sheets</a></li></ul>
<h2>{L("数据与隐私", "Data and privacy", lang)}</h2>
<p>{L("生成请求只在服务端处理并返回，不写个人信息日志；订阅、联系与收藏数据存在服务器本地文件，可随时删除。", "Generation requests are processed and returned server-side with no personal logs; subscription, contact and save data live in local server files and can be deleted any time.", lang)}</p>"""
    return render(L("关于 — 公式精灵 FormulaBot", "About — FormulaBot", lang),
L("公式精灵的技术构成、内容规模与定价说明：本地数据加规则引擎，无外部依赖与追踪脚本；免费额度与 Pro 的区别写得很直白。",
                    "How FormulaBot is built, its content scale and pricing: local data plus a rule engine, no external dependencies or trackers, free quota vs Pro spelled out.", lang),
                  body, P("/about", lang), COMMON_SCRIPT)

def contact_page(lang="zh"):
    body = f"""<h1>{L("联系", "Contact", lang)}</h1><p class="lede">{L("问题、纠错、想要的公式场景，都写在这里。", "Questions, corrections and the formula scenarios you want - write them here.", lang)}</p>
<div class="tool">
  <input type="text" id="email" placeholder="{L("你的邮箱", "Your email", lang)}">
  <textarea id="msg" placeholder="{L("想说的内容（例如：希望支持按季度分组统计）", "What you want to say (for example: support grouping by quarter)", lang)}" style="margin-top:12px"></textarea>
  <div class="row"><button class="btn" id="send">{L("发送", "Send", lang)}</button><span class="meta" id="stat"></span></div>
</div>"""
    script = COMMON_SCRIPT + """
<script>
const LBL=%s;
async function send(){
  const email=document.getElementById('email').value.trim(), msg=document.getElementById('msg').value.trim();
  if(!email||!msg){document.getElementById('stat').textContent=LBL.both;return;}
  const r=await fetch('/api/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,msg})});
  const d=await r.json();
  document.getElementById('stat').textContent=d.ok?(LBL.got+d.count+LBL.unit):(LBL.en?LBL.failed:d.error);
  if(d.ok){document.getElementById('email').value='';document.getElementById('msg').value='';}
}
document.getElementById('send').addEventListener('click',send);
</script>""" % json.dumps({"en": lang == "en", "both": L("邮箱和内容都要填", "Fill in both email and message", lang),
                          "got": L("已收到，共 ", "Received, total ", lang), "unit": L(" 条", " messages", lang),
                          "failed": L("Request failed", "Request failed", lang)}, ensure_ascii=False)
    return render(L("联系 — 公式精灵 FormulaBot", "Contact — FormulaBot", lang),
                  L("反馈公式纠错、功能需求与合作。", "Send corrections, feature requests and partnership ideas.", lang),
                  body, P("/contact", lang), script)

def privacy_page(lang="zh"):
    body = f"""<h1>{L("隐私政策", "Privacy Policy", lang)}</h1>
<p>{L("本站收集的个人信息限于：订阅邮箱、联系表单邮箱与内容、收藏记录。数据保存在本站服务器本地文件，不与第三方共享，无广告追踪脚本。", "Personal information collected is limited to: subscription email, contact form email and message, and save records. Data is stored in local files on this server, never shared with third parties, and there are no advertising trackers.", lang)}</p>
<p>{L("公式生成请求只用于返回结果，不写入长期日志。浏览器本地历史存在你自己的 localStorage 中，可随时清除。", "Generation requests are used only to return the result and are not written to long-lived logs. Your browser history stays in your own localStorage and can be cleared any time.", lang)}</p>
<p>{L("要求删除数据：在联系页写明邮箱，7 天内处理。", "To have data deleted: state your email on the contact page; handled within 7 days.", lang)}</p>"""
    return render(L("隐私政策 — 公式精灵 FormulaBot", "Privacy Policy — FormulaBot", lang),
                  L("仅收集订阅与联系邮箱，数据存本地，不共享第三方。",
                    "Only subscription and contact emails are collected; data stays local and is not shared.", lang),
                  body, P("/privacy", lang))

def terms_page(lang="zh"):
    body = f"""<h1>{L("使用条款", "Terms of Use", lang)}</h1>
<p>{L("公式结果按现状提供，适用于常见的 Excel 2010+ 与 Google Sheets；在正式报表、财务或生产数据中使用时请自行核对。", "Formulas are provided as-is and target common Excel 2010+ and Google Sheets; verify them yourself before using in formal reports, finance or production data.", lang)}</p>
<p>{L("订阅按期计费，可随时停止；首次订阅 7 天内可全额退款。收藏内容归用户所有，本站仅代为存储。", "Subscriptions are billed per period and can be stopped any time; the first subscription is fully refundable within 7 days. Saved content belongs to you; this site only stores it.", lang)}</p>
<p>{L("本站内容不构成投资建议或法律意见。", "Nothing here is investment or legal advice.", lang)}</p>"""
    return render(L("使用条款 — 公式精灵 FormulaBot", "Terms of Use — FormulaBot", lang),
                  L("公式结果按现状提供；订阅可随时停止，7 天内可退款。",
                    "Formulas are provided as-is; subscriptions can stop any time and are refundable within 7 days.", lang),
                  body, P("/terms", lang))

def search_page(q, lang="zh"):
    ql = (q or "").lower()
    cats = [it for it in CATALOG if ql and (ql in " ".join(it["keywords"]).lower() or ql in it["title"].lower()
                                            or ql in it["explain"].lower() or ql in fv(it, "title", lang).lower())][:30]
    funcs = [f for f in FUNCTIONS if ql and (ql in f["name"].lower() or ql in f["syntax"].lower() or ql in f["note"].lower()
                                             or ql in fv(f, "note", lang).lower())][:30]
    posts = [b for b in BLOG if ql and (ql in b["title"].lower() or ql in b["desc"].lower() or ql in b["body"].lower()
                                        or ql in fv(b, "title", lang).lower() or ql in fv(b, "desc", lang).lower())][:15]
    guides = [g for g in GUIDES if ql and (ql in g["title"].lower() or ql in g["desc"].lower() or ql in g["body"].lower()
                                           or ql in fv(g, "title", lang).lower() or ql in fv(g, "desc", lang).lower())][:15]
    errs = [e for e in ERRORS if ql and (ql in e["code"].lower() or ql in e.get("cause", "").lower()
                                         or ql in fv(e, "title", lang).lower() or ql in fv(e, "cause", lang).lower())][:10]
    sq = [it for it in SQL if ql and (ql in " ".join(it.get("keywords_zh", []) + it.get("keywords_en", [])).lower()
                                      or ql in it["title_zh"].lower() or ql in it["title_en"].lower() or ql in it["sql"].lower())][:20]
    ag = [it for it in ALGO if ql and (ql in " ".join(it.get("keywords_zh", []) + it.get("keywords_en", [])).lower()
                                       or ql in it["name_zh"].lower() or ql in it["name_en"].lower())][:20]
    pz = [p for p in PUZZLES if ql and (ql in p["title_zh"].lower() or ql in p["title_en"].lower() or ql in p["ask_zh"].lower())][:12]
    se = [e for e in SQL_ERR if ql and (ql in e["code"].lower() or ql in e["title_zh"].lower() or ql in e["cause_zh"].lower())][:10]

    def block(title, links):
        if not links:
            return ""
        return '<h2>%s<span class="meta"> · %d</span></h2><div class="list">%s</div>' % (escp(title), len(links), "".join(links))
    c_links = ['<div class="item"><h3><a href="%s">%s</a> <span class="pill cat">%s</span></h3><div class="code">%s</div></div>'
               % (P("/formula/" + it["id"], lang), escp(clean_en(V(fv(it, "title", lang), lang), lang, it["id"].replace("-", " ").title())), escp(CAT_EN.get(it["category"], clean_en(V(it["category"], lang), lang, "Formula"))),
                  hl_static(clean_en(V(it["example"], lang), lang, it["example"]))) for it in cats]
    f_links = ['<div class="item"><h3><a href="%s">%s</a> %s</h3><div class="code">%s</div></div>'
               % (P("/function/" + quote(f["name"]), lang), escp(f["name"]), compat_badge(f["compat"], lang),
                  escp(f["syntax"])) for f in funcs]
    b_links = ['<div class="item"><h3><a href="%s">%s</a></h3><p class="tagline">%s</p><p class="muted">%s · %s%s</p></div>'
               % (P("/blog/" + b["slug"], lang), escp(clean_en(fv(b, "title", lang), lang, "Article")), escp(clean_en(fv(b, "desc", lang), lang, "Article summary")),
                  escp(b["date"]), escp(fv(b, "read", lang)), L(" 分钟", " min", lang)) for b in posts]
    g_links = ['<div class="item"><h3><a href="%s">%s</a></h3><p class="tagline">%s</p><p class="muted">%s · %s%s</p></div>'
               % (P("/guide/" + g["slug"], lang), escp(clean_en(fv(g, "title", lang), lang, "Guide")), escp(clean_en(fv(g, "desc", lang), lang, "Guide summary")),
                  escp(clean_en(fv(g, "level", lang), lang, LEVEL_EN.get(g.get("level", ""), ""))), g["minutes"], L(" 分钟", " min", lang)) for g in guides]
    e_links = ['<div class="item"><h3><code>%s</code> %s</h3><p class="tagline">%s</p></div>'
               % (escp(clean_en(e["code"], lang, "Excel error")), escp(clean_en(fv(e, "title", lang), lang, "Excel error")), escp(clean_en(fv(e, "cause", lang), lang, "A reference or input stops resolving at recalc time."))) for e in errs]
    s_links = ['<div class="item"><h3><a href="%s">%s</a> <span class="pill cat">%s</span></h3><div class="code">%s</div></div>'
               % (P("/sql/q/" + it["id"], lang), escp(clean_en(it["title_en"] if lang == "en" else it["title_zh"], lang, "SQL pattern")),
                  escp(SQL_CAT_EN.get(it["cat"], clean_en(V(it["cat"], lang), lang, "SQL"))), hl_static_sql(it["sql"])) for it in sq]
    a_links = ['<div class="item"><h3><a href="%s">%s</a> <span class="badge">%s · %s</span></h3><div class="code">%s</div></div>'
               % (P("/code/a/" + it["id"], lang), escp(clean_en(it["name_en"] if lang == "en" else it["name_zh"], lang, "Algorithm")),
                  escp(clean_en(V(it["complexity"]["time"], lang), lang, it["complexity"]["time"])), escp(clean_en(V(it["complexity"]["space"], lang), lang, it["complexity"]["space"])),
                  hl_static_code(code_en(it["impl"]["python"], lang))) for it in ag]
    p_links = ['<div class="item"><h3><a href="%s">%s</a></h3><p class="tagline">%s</p></div>'
               % (P("/code/interview", lang), escp(clean_en(p["title_en"] if lang == "en" else p["title_zh"], lang, "Interview brief")),
                  escp(clean_en(p["ask_en"] if lang == "en" else p["ask_zh"], lang, "Describe the problem, then the trade-off."))) for p in pz]
    se_links = ['<div class="item"><h3><code>%s</code> %s</h3><p class="tagline">%s</p></div>'
                % (escp(clean_en(e["code"], lang, "SQL error")), escp(clean_en(e.get("title_en", e["title_zh"]), lang, "SQL error")), escp(clean_en(e.get("cause_en", e["cause_zh"]), lang, "Why the statement fails."))) for e in se]
    total = len(cats) + len(funcs) + len(posts) + len(guides) + len(errs) + len(sq) + len(ag) + len(pz) + len(se)
    no_hit = empty_block(lang, L("这个词没有命中", "Nothing matched that keyword", lang),
                         L("换短一点的词，或点下面的常用词。", "Use a shorter keyword, or pick one of the words below.", lang),
                         (EMPTY_SUGG if lang == "zh" else EMPTY_SUGG_EN) +
                         (["分组", "二分", "LRU", "限流"] if lang == "zh" else ["group by", "binary search", "LRU", "rate limit"]))
    body = f"""<h1>{L("站内搜索", "Site search", lang)}</h1><p class="lede">{L("关键词「%s」命中 %d 条。", "Keyword “%s” matched %d entries.", lang) % (esc(q), total)}</p>
{field(L("改关键词", "Change keyword", lang), lang, "q2")}<div class="row"><button class="btn ghost" id="go">{L("重新搜索", "Search again", lang)}</button></div>
{block(L("场景公式", "Scenario formulas", lang), c_links)}{block(L("函数", "Functions", lang), f_links)}{block(L("SQL 语句", "SQL patterns", lang), s_links)}{block(L("SQL 语法", "SQL syntax", lang), se_links)}{block(L("算法实现", "Algorithm implementations", lang), a_links)}{block(L("面试简报", "Interview briefs", lang), p_links)}{block(L("文章", "Articles", lang), b_links)}{block(L("教程", "Guides", lang), g_links)}{block(L("Excel 错误码", "Excel error codes", lang), e_links)}
{no_hit if not total else ""}"""
    script = COMMON_SCRIPT + """
<script>
document.getElementById('go').addEventListener('click',()=>{location='%s?q='+encodeURIComponent(document.getElementById('q2').value);});
document.getElementById('q2').addEventListener('keydown',e=>{if(e.key==='Enter')document.getElementById('go').click();});
</script>""" % P("/search", lang) + EMPTY_JS
    return render(L("搜索：%s — 公式精灵 FormulaBot", "Search: %s — FormulaBot", lang) % esc(q),
                  L("站内搜索场景公式、函数、文章、教程与错误码。",
                    "Search the formula library, function manual, articles, guides and error codes.", lang),
                  body, P("/search", lang), script)

def feed_xml(lang="zh"):
    en = lang == "en"
    items = []
    for b in BLOG:
        title = fv(b, "title", lang)
        desc = fv(b, "desc", lang)
        link = BASE + ("/en/blog/" if en else "/blog/") + b["slug"]
        tags = clean_list(fv(b, "tags", lang, b.get("tags", [])), lang, [])
        items.append("<item><title>%s</title><link>%s</link><guid>%s</guid><pubDate>%s 09:00:00 +0800</pubDate>"
                     "<category>%s</category><description>%s</description></item>"
                     % (escp(clean_en(title, lang, b["slug"])), link, link, b["date"],
                        escp(" / ".join(tags)), escp(clean_en(desc, lang, ""))))
    latest = BLOG[0]["date"] if BLOG else "2026-12-01"
    head = ("<title>FormulaBot</title><link>%s</link><description>One sentence in, a paste-ready Excel or Google Sheets formula out</description>\n"
            "<language>en</language>\n"
            '<atom:link href="%s/en/feed" rel="self" type="application/rss+xml"/>\n'
            % (BASE, BASE)) if en else (
            "<title>公式精灵 FormulaBot</title><link>%s</link><description>一句话生成 Excel / Google Sheets 公式</description>\n"
            "<language>zh-CN</language>\n"
            '<atom:link href="%s/feed" rel="self" type="application/rss+xml"/>\n'
            % (BASE, BASE))
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
            + head + "<lastBuildDate>%s 09:00:00 +0800</lastBuildDate>\n%s\n</channel></rss>" % (latest, "".join(items)))

def sitemap_alt(u):
    en, zh = en_of(u), zh_of(u)
    if en == u and zh == u:
        return ""
    return ('<xhtml:link rel="alternate" hreflang="zh-CN" href="%s%s"/>'
            '<xhtml:link rel="alternate" hreflang="en" href="%s%s"/>'
            '<xhtml:link rel="alternate" hreflang="x-default" href="%s%s"/>' % (BASE, zh, BASE, en, BASE, zh))

def sitemap_xml():
    zh_static = [("/", "daily", "0.9"), ("/excel-formulas", "weekly", "0.9"), ("/formulas", "weekly", "0.8"),
                 ("/functions", "weekly", "0.8"), ("/cheatsheet", "monthly", "0.7"), ("/parser", "monthly", "0.7"),
                 ("/sql", "weekly", "0.9"), ("/sql/queries", "weekly", "0.8"),
                 ("/sql/reference", "monthly", "0.7"), ("/sql/errors", "monthly", "0.7"),
                 ("/code", "weekly", "0.9"), ("/code/algorithms", "weekly", "0.8"),
                 ("/code/complexity", "monthly", "0.7"), ("/code/interview", "monthly", "0.7"),
                 ("/checkout", "monthly", "0.6"), ("/redeem", "monthly", "0.5"),
                 ("/guide", "weekly", "0.7"), ("/blog", "weekly", "0.7"), ("/stories", "monthly", "0.6"),
                 ("/errors", "monthly", "0.6"), ("/batch", "monthly", "0.6"), ("/saved", "daily", "0.4"),
                 ("/faq", "monthly", "0.6"), ("/excel-vs-sheets", "monthly", "0.6"), ("/templates", "monthly", "0.5"),
                 ("/changelog", "monthly", "0.4"), ("/pricing", "monthly", "0.5"),
                 ("/about", "monthly", "0.3"), ("/contact", "monthly", "0.3"),
                 ("/privacy", "yearly", "0.2"), ("/terms", "yearly", "0.2"), ("/convert", "weekly", "0.8"), ("/stats", "monthly", "0.4")]
    parts = []
    today = time.strftime("%Y-%m-%d")
    seen = set()
    for u, freq, pri in zh_static:
        for v in (u, en_of(u)):
            if v in seen:
                continue
            seen.add(v)
            p = pri if v == u else "%.1f" % (float(pri) * 0.9)
            parts.append("<url><loc>%s%s</loc>%s<changefreq>%s</changefreq><priority>%s</priority><lastmod>%s</lastmod></url>"
                         % (BASE, v, sitemap_alt(v), freq, p, today))
    for it in CATALOG:
        alt = sitemap_alt("/formula/" + it["id"])
        parts.append("<url><loc>%s/formula/%s</loc>%s<changefreq>monthly</changefreq><priority>0.7</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
        parts.append("<url><loc>%s/en/formula/%s</loc>%s<changefreq>monthly</changefreq><priority>0.6</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
    for f in FUNCTIONS:
        alt = sitemap_alt("/function/" + quote(f["name"]))
        parts.append("<url><loc>%s/function/%s</loc>%s<changefreq>monthly</changefreq><priority>0.6</priority><lastmod>%s</lastmod></url>" % (BASE, quote(f["name"]), alt, today))
        parts.append("<url><loc>%s/en/function/%s</loc>%s<changefreq>monthly</changefreq><priority>0.5</priority><lastmod>%s</lastmod></url>" % (BASE, quote(f["name"]), alt, today))
    for it in SQL:
        alt = sitemap_alt("/sql/q/" + it["id"])
        parts.append("<url><loc>%s/sql/q/%s</loc>%s<changefreq>monthly</changefreq><priority>0.7</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
        parts.append("<url><loc>%s/en/sql/q/%s</loc>%s<changefreq>monthly</changefreq><priority>0.6</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
    for it in ALGO:
        alt = sitemap_alt("/code/a/" + it["id"])
        parts.append("<url><loc>%s/code/a/%s</loc>%s<changefreq>monthly</changefreq><priority>0.7</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
        parts.append("<url><loc>%s/en/code/a/%s</loc>%s<changefreq>monthly</changefreq><priority>0.6</priority><lastmod>%s</lastmod></url>" % (BASE, it["id"], alt, today))
    for b in BLOG:
        alt = sitemap_alt("/blog/" + b["slug"])
        parts.append("<url><loc>%s/blog/%s</loc>%s<changefreq>monthly</changefreq><priority>0.6</priority><lastmod>%s</lastmod></url>" % (BASE, b["slug"], alt, b["date"]))
        parts.append("<url><loc>%s/en/blog/%s</loc>%s<changefreq>monthly</changefreq><priority>0.5</priority><lastmod>%s</lastmod></url>" % (BASE, b["slug"], alt, b["date"]))
    for g in GUIDES:
        alt = sitemap_alt("/guide/" + g["slug"])
        parts.append("<url><loc>%s/guide/%s</loc>%s<changefreq>monthly</changefreq><priority>0.5</priority><lastmod>%s</lastmod></url>" % (BASE, g["slug"], alt, today))
        parts.append("<url><loc>%s/en/guide/%s</loc>%s<changefreq>monthly</changefreq><priority>0.4</priority><lastmod>%s</lastmod></url>" % (BASE, g["slug"], alt, today))
    # template CSV files are downloads, not indexable pages; the /templates page carries them
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            + "\n".join(parts) + "\n</urlset>")

MIME = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".png": "image/png", ".svg": "image/svg+xml", ".json": "application/json; charset=utf-8",
        ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8",
         ".md": "text/markdown; charset=utf-8", ".csv": "text/csv; charset=utf-8",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".zip": "application/zip", ".woff2": "font/woff2", ".woff": "font/woff",
         ".jpg": "image/jpeg", ".webp": "image/webp", ".mp4": "video/mp4"}

def error_page(lang="zh"):
    links = "".join('<div class="item"><h3><a href="%s">%s</a></h3><p class="tagline">%s</p></div>'
                    % (P(p, lang), esc(t), esc(d)) for p, t, d in [
                        ("/", L("一句话生成公式", "One sentence to a formula", lang),
                         L("输入需求直接出公式", "Type a request and get the formula", lang)),
                        ("/excel-formulas", "Excel " + L("公式大全", "formula catalogue", lang),
                         L("%d 条按用途分类", "%d entries grouped by job", lang) % len(CATALOG)),
                        ("/functions", L("函数手册", "Function manual", lang),
                         L("%d 个函数语法与兼容性", "%d functions with syntax and compatibility", lang) % len(FUNCTIONS)),
                        ("/errors", L("错误码速查", "Error cheat sheet", lang),
                         L("%d 个常见报错的修法", "%d common errors with fixes", lang) % len(ERRORS))])
    rec = "".join('<a class="btn tiny ghost" href="%s">%s</a>' % (P(p, lang), esc(t)) for p, t in [
        ("/", L("回首页", "Home", lang)), ("/excel-formulas", L("公式大全", "Catalogue", lang)),
        ("/functions", L("函数手册", "Functions", lang)), ("/convert", L("文档转换", "Converter", lang))])
    body = ('<div class="errsheet"><div class="cell">#ERROR!</div><div class="rec">%s</div></div>'
            '<h1>%s</h1><p class="lede">%s</p><div class="list">%s</div>') % (
        rec,
        escp(L("页面暂时不可用", "Page unavailable", lang)),
        escp(L("这条页面加载失败，其它入口正常。稍后重试或从下面继续。",
               "This page failed to load; other entries work. Retry later or continue from the list below.", lang)), links)
    return render(L("页面暂时不可用 — 公式精灵 FormulaBot", "Page unavailable — FormulaBot", lang),
                  L("页面加载失败，可从首页、公式大全、函数手册或错误码继续。",
                    "The page failed to load; continue from the home page, catalogue, function manual or error codes.", lang),
                  body, P("/", lang), COMMON_SCRIPT, robots="noindex, follow")

PAGES = {"/formulas": formulas_page, "/excel-formulas": formulas_index_page, "/changelog": changelog_page,
         "/faq": faq_page, "/parser": parser_page, "/functions": functions_page, "/cheatsheet": cheatsheet_page,
         "/excel-vs-sheets": excel_vs_sheets_page, "/templates": templates_page, "/blog": blog_index,
         "/guide": guides_index, "/stories": stories_page, "/errors": errors_page, "/batch": batch_page,
         "/about": about_page, "/contact": contact_page, "/privacy": privacy_page,
         "/terms": terms_page, "/convert": convert_page, "/stats": stats_page}
PAGES_EN = {"/excel-formulas": en_formulas_page}

class Handler(BaseHTTPRequestHandler):
    server_version = "FormulaBot/5.0"
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            BaseHTTPRequestHandler.handle(self)
        except (ConnectionResetError, BrokenPipeError, TimeoutError):
            pass

    def _static(self, path):
        name = path[len("/static/"):].replace("..", "")
        fp = os.path.normpath(os.path.join(STATIC, name))
        if not fp.startswith(STATIC):
            return None, 403
        if os.path.isfile(fp):
            return fp, 200
        return None, 404

    def do_HEAD(self):
        path = self.path.split("?")[0]
        if path.startswith("/static/"):
            fp, code = self._static(path)
            self.send_response(code)
            self.send_header("Content-Type", MIME.get(os.path.splitext(path)[1], "text/html; charset=utf-8"))
            if code == 200:
                st = os.stat(fp)
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("ETag", '"%d-%d"' % (st.st_mtime, st.st_size))
            else:
                self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", "0")
            self.end_headers()

    def _send(self, code, body, ctype="text/html; charset=utf-8", cache="no-cache", etag=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        headers = {"Content-Type": ctype, "X-Content-Type-Options": "nosniff",
                   "Cache-Control": cache, "Vary": "Accept-Encoding",
                   "Referrer-Policy": "strict-origin-when-cross-origin",
                   "X-Frame-Options": "SAMEORIGIN",
                   "Permissions-Policy": "camera=(), microphone=(), geolocation=()"}
        if etag:
            headers["ETag"] = etag
        enc = self.headers.get("Accept-Encoding") or ""
        if "gzip" in enc and len(data) > 900 and not ctype.startswith("image"):
            data = gzip_bytes(data)
            headers["Content-Encoding"] = "gzip"
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj, cache="no-store"):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8", cache)

    def _cached(self, key, fn):
        with _LOCK:
            hit = _CACHE.get(key)
            if hit is not None:
                _CACHE[key] = _CACHE.pop(key)          # 移到末尾，保留最近用到的
                return hit
        out = fn()
        with _LOCK:
            while len(_CACHE) > 320:
                _CACHE.pop(next(iter(_CACHE)))         # 淘汰最久未用的一条，不整体清空
            _CACHE[key] = out
        return out

    def _handle_convert(self):
        ip = client_ip(self)
        loc = "en" if (self.headers.get("X-Locale") or "") == "en" else "zh"
        if not quota_take("conv", ip, CONV_FREE):
            self._json(402, {"ok": False,
                             "error": L("今日转换额度已用完，激活卡密后不限次数",
                                        "Daily conversion limit reached - activate a license key for unlimited use", loc),
                             "upgrade": P("/pricing", loc)})
            return
        mode = (self.headers.get("X-Mode") or "pdf-docx").strip()
        if mode not in CONV_OUT_EXT:
            self._json(400, {"ok": False, "error": L("不支持的转换模式", "Unsupported conversion mode", loc)})
            return
        fname = unquote(self.headers.get("X-Filename") or "file")
        fname = re.sub(r"[^0-9A-Za-z_.\u4e00-\u9fff-]+", "_", fname)[:80]
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > CONV_MAX:
            self._json(413, {"ok": False,
                             "error": L("文件大小需在 20 MB 以内", "Files must be between 1 byte and 20 MB", loc)})
            return
        _conv_gc()
        os.makedirs(CONV_DIR, exist_ok=True)
        token = "%d-%s" % (int(time.time()), os.urandom(6).hex())
        inp = os.path.join(CONV_DIR, token + "-in")
        outp = os.path.join(CONV_DIR, token + "-out")
        try:
            with open(inp, "wb") as f:
                f.write(self.rfile.read(n))
        except OSError:
            self._json(500, {"ok": False, "error": L("上传写入失败", "Could not store the upload", loc)})
            return
        import subprocess
        t0 = time.time()
        try:
            proc = subprocess.run([PYVENV, CONV_TOOL, mode, inp, outp],
                                  capture_output=True, text=True, timeout=150)
            out = (proc.stdout or "").strip().splitlines()
            payload = json.loads(out[-1]) if out else {}
            if proc.returncode == 0 and payload.get("ok"):
                ext = payload.get("ext") or CONV_OUT_EXT[mode]
                stem = fname.rsplit(".", 1)[0] if "." in fname else fname
                newp = os.path.join(CONV_DIR, token + "." + ext)
                try:
                    os.rename(outp, newp)
                except OSError:
                    pass
                os.remove(inp)
                self._json(200, {"ok": True, "url": "/dl/" + token,
                                 "name": stem + "." + ext,
                                 "size": int(payload.get("size") or os.path.getsize(newp)),
                                 "ms": int((time.time() - t0) * 1000),
                                 "note": payload.get("note") or "", "mode": mode}, "no-store")
                return
            err = payload.get("error") or (proc.stderr or "").strip()[-220:] or L("转换失败", "Conversion failed", loc)
            for p in (inp, outp):
                try:
                    os.remove(p)
                except OSError:
                    pass
            self._json(400, {"ok": False, "error": err, "mode": mode}, "no-store")
        except Exception as e:
            for p in (inp, outp):
                try:
                    os.remove(p)
                except OSError:
                    pass
            self._json(500, {"ok": False,
                             "error": L("转换超时或引擎异常", "Conversion timed out or the engine failed", loc) + ": " + str(e)[:160]},
                       "no-store")

    def _rate_ok(self, limit=20, window=60):
        ip = self.client_address[0]
        now = time.time()
        with _LOCK:
            stamps = [t for t in _RATE.get(ip, []) if now - t < window]
            if len(stamps) >= limit:
                _RATE[ip] = stamps
                return False
            stamps.append(now)
            _RATE[ip] = stamps
            if len(_RATE) > 4000:                      # 防止 IP 记录无限增长
                for k in sorted(_RATE, key=lambda x: _RATE[x][-1])[:1000]:
                    _RATE.pop(k, None)
            return True

    def do_GET(self):
        _REQ[0] += 1
        path, _, query = self.path.partition("?")
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")
        try:
            if path in ("/", "/index.html"):
                self._send(200, self._cached("home", home_body))
            elif path == "/en":
                self._send(200, self._cached("en", en_index_page))
            elif path in ("/llms.txt", "/en/llms.txt", "/llms.full.txt"):
                lang = "en" if path.startswith("/en/") else "zh"
                self._send(200, self._cached("llms:%s:%s" % (lang, path), lambda: llms_txt(lang, path == "/llms.full.txt")),
                           "text/plain; charset=utf-8", "public, max-age=300")
            elif path == "/og.png" or path.startswith("/og/"):
                tail = "" if path == "/og.png" else path[len("/og/"):].lstrip("/")
                lang = "en" if parse_qs(query).get("lang", [""])[0] == "en" else "zh"
                if tail == "":
                    kind, ident = "site", ""
                elif "/" in tail:
                    kind, _, ident = tail.partition("/")
                    ident = ident[:-4] if ident.endswith(".png") else ident
                else:
                    kind = tail[:-4] if tail.endswith(".png") else tail
                    ident = ""
                data = og_png(kind, ident, lang)
                if data:
                    self._send(200, data, "image/png", "public, max-age=600")
                else:
                    self._send(404, error_page(lang))
            elif path.endswith(".md"):
                base = path[:-3]
                lang = lang_of(base)
                sent = False
                if base.startswith("/formula/") or base.startswith("/en/formula/"):
                    it = find_item(base[len("/en/formula/"):] if lang == "en" else base[len("/formula/"):])
                    if it:
                        self._send(200, formula_md(it, lang), "text/markdown; charset=utf-8", "public, max-age=600")
                        sent = True
                elif base.startswith("/function/") or base.startswith("/en/function/"):
                    f = find_func(unquote(base[len("/en/function/"):] if lang == "en" else base[len("/function/"):]))
                    if f:
                        self._send(200, function_md(f, lang), "text/markdown; charset=utf-8", "public, max-age=600")
                        sent = True
                elif base.startswith("/sql/q/") or base.startswith("/en/sql/q/"):
                    it = next((x for x in SQL if x["id"] == (base[len("/en/sql/q/"):] if lang == "en" else base[len("/sql/q/"):])), None)
                    if it:
                        self._send(200, sql_md(it, lang), "text/markdown; charset=utf-8", "public, max-age=600")
                        sent = True
                elif base.startswith("/blog/") or base.startswith("/en/blog/"):
                    slug = base[len("/en/blog/"):] if lang == "en" else base[len("/blog/"):]
                    b = next((x for x in BLOG if x["slug"] == slug), None)
                    if b:
                        txt = "# " + fv(b, "title", lang) + "\n\n" + clean_en(fv(b, "desc", lang), lang, "") + "\n\n" + html_to_md(fv(b, "body", lang))
                        self._send(200, txt, "text/markdown; charset=utf-8", "public, max-age=600")
                        sent = True
                elif base.startswith("/guide/") or base.startswith("/en/guide/"):
                    slug = base[len("/en/guide/"):] if lang == "en" else base[len("/guide/"):]
                    g = next((x for x in GUIDES if x["slug"] == slug), None)
                    if g:
                        txt = "# " + fv(g, "title", lang) + "\n\n" + html_to_md(fv(g, "body", lang))
                        self._send(200, txt, "text/markdown; charset=utf-8", "public, max-age=600")
                        sent = True
                elif base in ("/sql/reference", "/en/sql/reference"):
                    lines = ["# SQL syntax sheet" if lang == "en" else "# SQL 语法速查", ""]
                    for r in SQL_REF:
                        cat = SQLREF_CAT_EN.get(r["cat"], r["cat"]) if lang == "en" else r["cat"]
                        lines.append("## %s — %s" % (clean_en(r["name"], lang, r["name"]), cat))
                        lines.append("`" + clean_en(r["sig"], lang, r["sig"]) + "`")
                        lines.append(clean_en(r["note_en"] if lang == "en" else r["note_zh"], lang, ""))
                        lines.append("")
                    self._send(200, "\n".join(lines), "text/markdown; charset=utf-8", "public, max-age=600")
                    sent = True
                elif base in ("/formulas", "/en/formulas"):
                    lines = ["# Scenario formula library" if lang == "en" else "# 场景公式库", ""]
                    for it in CATALOG:
                        lines.append("- [%s](%s%s): `%s`" % (clean_en(fv(it, "title", lang), lang, it["id"]),
                                                             BASE + ("/en" if lang == "en" else ""), "/formula/" + it["id"],
                                                             clean_en(fv(it, "example", lang), lang, it["example"])))
                    self._send(200, "\n".join(lines), "text/markdown; charset=utf-8", "public, max-age=600")
                    sent = True
                elif base in ("/blog", "/en/blog"):
                    lines = ["# Articles" if lang == "en" else "# 文章列表", ""]
                    for b in BLOG:
                        lines.append("- [%s](%s%s)" % (clean_en(fv(b, "title", lang), lang, b["slug"]),
                                                       BASE + ("/en" if lang == "en" else ""), "/blog/" + b["slug"]))
                    self._send(200, "\n".join(lines), "text/markdown; charset=utf-8", "public, max-age=600")
                    sent = True
                elif base in ("/guide", "/en/guide"):
                    lines = ["# Guides" if lang == "en" else "# 教程列表", ""]
                    for g in GUIDES:
                        lines.append("- [%s](%s%s)" % (clean_en(fv(g, "title", lang), lang, g["slug"]),
                                                       BASE + ("/en" if lang == "en" else ""), "/guide/" + g["slug"]))
                    self._send(200, "\n".join(lines), "text/markdown; charset=utf-8", "public, max-age=600")
                    sent = True
                if not sent:
                    self._send(404, error_page(lang))
            elif path.startswith("/formula/") or path.startswith("/en/formula/"):
                lang = "en" if path.startswith("/en/") else "zh"
                it = find_item(path[len("/en/formula/"):] if lang == "en" else path[len("/formula/"):])
                if it:
                    self._send(200, self._cached("f:%s:%s" % (lang, it["id"]), lambda: formula_page(it, lang)))
                else:
                    self._send(404, formulas_page(lang))
            elif path.startswith("/function/") or path.startswith("/en/function/"):
                lang = "en" if path.startswith("/en/") else "zh"
                f = find_func(unquote(path[len("/en/function/"):] if lang == "en" else path[len("/function/"):]))
                if f:
                    self._send(200, self._cached("fn:%s:%s" % (lang, f["name"]), lambda: function_page(f, lang)))
                else:
                    self._send(404, functions_page(lang))
            elif path.startswith("/templates/") or path.startswith("/en/templates/"):
                lang = "en" if path.startswith("/en/") else "zh"
                tail = path[len("/en/templates/"):] if lang == "en" else path[len("/templates/"):]
                if tail.endswith(".csv"):
                    csv = template_csv(tail[:-4], lang)
                    if csv:
                        self._send(200, csv, "text/csv; charset=utf-8", "public, max-age=300")
                    else:
                        self._send(404, templates_page(lang))
                else:
                    self._send(404, templates_page(lang))
            elif path.startswith("/blog/") or path.startswith("/en/blog/"):
                lang = "en" if path.startswith("/en/") else "zh"
                slug = path[len("/en/blog/"):] if lang == "en" else path[len("/blog/"):]
                b = next((x for x in BLOG if x["slug"] == slug), None)
                if b:
                    self._send(200, self._cached("b:%s:%s" % (lang, b["slug"]), lambda: blog_post(b, lang)))
                else:
                    self._send(404, blog_index(lang))
            elif path.startswith("/guide/") or path.startswith("/en/guide/"):
                lang = "en" if path.startswith("/en/") else "zh"
                slug = path[len("/en/guide/"):] if lang == "en" else path[len("/guide/"):]
                g = next((x for x in GUIDES if x["slug"] == slug), None)
                if g:
                    self._send(200, self._cached("g:%s:%s" % (lang, g["slug"]), lambda: guide_post(g, lang)))
                else:
                    self._send(404, guides_index(lang))
            elif path in ("/search", "/en/search"):
                q = parse_qs(query).get("q", [""])[0][:60]
                self._send(200, search_page(q, lang_of(path)), cache="public, max-age=120")
            elif path in ("/saved", "/en/saved"):
                self._send(200, saved_page(lang_of(path)), cache="public, max-age=30")
            elif zh_of(path) in PAGES:
                lang = lang_of(path)
                base = zh_of(path)
                fn = PAGES_EN.get(base, PAGES[base]) if lang == "en" else PAGES[base]
                self._send(200, self._cached("pg:%s:%s" % (base, lang), lambda: fn(lang)))
            elif path == "/pricing":
                self._send(200, self._cached("pricing", lambda: pricing_page("zh")))
            elif path == "/en/pricing":
                self._send(200, self._cached("pricingen", lambda: pricing_page("en")))
            elif path == "/checkout":
                self._send(200, self._cached("checkout", lambda: checkout_page("zh")))
            elif path == "/en/checkout":
                self._send(200, self._cached("checkouten", lambda: checkout_page("en")))
            elif path == "/redeem":
                self._send(200, self._cached("redeem", lambda: redeem_page("zh")))
            elif path == "/en/redeem":
                self._send(200, self._cached("redeemen", lambda: redeem_page("en")))
            elif path == "/sql":
                self._send(200, self._cached("sql", lambda: sql_page("zh")))
            elif path == "/en/sql":
                self._send(200, self._cached("sqlen", lambda: sql_page("en")))
            elif path == "/sql/queries":
                self._send(200, self._cached("sqlq-all", lambda: sql_queries_page("zh")))
            elif path == "/en/sql/queries":
                self._send(200, self._cached("sqlq-all-en", lambda: sql_queries_page("en")))
            elif path.startswith("/sql/q/") or path.startswith("/en/sql/q/"):
                tail = path[len("/en/sql/q/"):] if path.startswith("/en/") else path[len("/sql/q/"):]
                it = next((x for x in SQL if x["id"] == tail), None)
                if it:
                    lang = "en" if path.startswith("/en/") else "zh"
                    self._send(200, self._cached("sqlq:%s:%s" % (lang, it["id"]), lambda: sql_item_page(it, lang)))
                else:
                    self._send(404, sql_queries_page("en" if path.startswith("/en/") else "zh"))
            elif path == "/sql/reference":
                self._send(200, self._cached("sqlref", lambda: sql_reference_page("zh")))
            elif path == "/en/sql/reference":
                self._send(200, self._cached("sqlref-en", lambda: sql_reference_page("en")))
            elif path == "/sql/errors":
                self._send(200, self._cached("sqlerr", lambda: sql_errors_page("zh")))
            elif path == "/en/sql/errors":
                self._send(200, self._cached("sqlerr-en", lambda: sql_errors_page("en")))
            elif path == "/code":
                self._send(200, self._cached("code", lambda: code_page("zh")))
            elif path == "/en/code":
                self._send(200, self._cached("codeen", lambda: code_page("en")))
            elif path == "/code/algorithms":
                self._send(200, self._cached("algo-all", lambda: code_algorithms_page("zh")))
            elif path == "/en/code/algorithms":
                self._send(200, self._cached("algo-all-en", lambda: code_algorithms_page("en")))
            elif path.startswith("/code/a/") or path.startswith("/en/code/a/"):
                tail = path[len("/en/code/a/"):] if path.startswith("/en/") else path[len("/code/a/"):]
                it = next((x for x in ALGO if x["id"] == tail), None)
                if it:
                    lang = "en" if path.startswith("/en/") else "zh"
                    self._send(200, self._cached("algo:%s:%s" % (lang, it["id"]), lambda: code_item_page(it, lang)))
                else:
                    self._send(404, code_algorithms_page("en" if path.startswith("/en/") else "zh"))
            elif path == "/code/complexity":
                self._send(200, self._cached("cplx", lambda: code_complexity_page("zh")))
            elif path == "/en/code/complexity":
                self._send(200, self._cached("cplx-en", lambda: code_complexity_page("en")))
            elif path == "/code/interview":
                self._send(200, self._cached("intv", lambda: code_interview_page("zh")))
            elif path == "/en/code/interview":
                self._send(200, self._cached("intv-en", lambda: code_interview_page("en")))
            elif path == "/about":
                self._send(200, self._cached("about", about_page))
            elif path == "/contact":
                self._send(200, self._cached("contact", contact_page))
            elif path == "/privacy":
                self._send(200, self._cached("privacy", privacy_page))
            elif path == "/terms":
                self._send(200, self._cached("terms", terms_page))
            elif path in ("/feed", "/en/feed"):
                self._send(200, feed_xml("en" if path == "/en/feed" else "zh"),
                           "application/rss+xml; charset=utf-8", "public, max-age=300")
            elif path == "/sitemap.xml":
                self._send(200, sitemap_xml(), "application/xml; charset=utf-8", "public, max-age=300")
            elif path == "/robots.txt":
                self._send(200, "User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /search\nDisallow: /static/engine.test.js\n\nUser-agent: GPTBot\nAllow: /\nDisallow: /api/\n\nUser-agent: ClaudeBot\nAllow: /\nDisallow: /api/\n\nUser-agent: Google-Extended\nAllow: /\nDisallow: /api/\n\n# AI-readable index\nllms: %s/llms.txt\nllms-full: %s/llms.full.txt\nSitemap: %s/sitemap.xml\n" % (BASE, BASE, BASE),
                           "text/plain; charset=utf-8", "public, max-age=600")
            elif INDEXNOW_KEY and path == "/" + INDEXNOW_KEY + ".txt":
                self._send(200, INDEXNOW_KEY, "text/plain; charset=utf-8", "public, max-age=600")
            elif VERIFY_RE.match(path):
                name = path[1:]
                fp = os.path.join(ROOT, "verify", name)
                if os.path.isfile(fp):
                    with open(fp, "rb") as f:
                        self._send(200, f.read(), "text/html; charset=utf-8", "no-cache")
                else:
                    self._send(404, "verification file not present", "text/plain; charset=utf-8")
            elif path.startswith("/static/"):
                fp, code = self._static(path)
                if code == 200:
                    st = os.stat(fp)
                    etag = '"%d-%d"' % (st.st_mtime, st.st_size)
                    if self.headers.get("If-None-Match") == etag:
                        self.send_response(304)
                        self.send_header("ETag", etag)
                        self.send_header("Cache-Control", "public, max-age=86400")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    with open(fp, "rb") as f:
                        self._send(200, f.read(), MIME.get(os.path.splitext(path)[1], "application/octet-stream"),
                                   "public, max-age=86400", etag)
                else:
                    self._send(code, formulas_page(lang_of(path)))
            elif path.startswith("/dl/"):
                tok = path[len("/dl/"):]
                if not re.match(r"^\d+-[0-9a-f]{12}$", tok):
                    self._send(404, error_page(lang_of(path)))
                    return
                fp = None
                try:
                    for name in os.listdir(CONV_DIR):
                        if name.startswith(tok + "."):
                            fp = os.path.join(CONV_DIR, name)
                            break
                except OSError:
                    fp = None
                if not fp or time.time() - os.path.getmtime(fp) > 1800:
                    self._send(404, error_page(lang_of(path)))
                    return
                try:
                    with open(fp, "rb") as fh:
                        data = fh.read()
                except OSError:
                    self._send(404, error_page(lang_of(path)))
                    return
                self.send_response(200)
                self.send_header("Content-Type", MIME.get(os.path.splitext(fp)[1], "application/octet-stream"))
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % quote(os.path.basename(fp)))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(data)
            elif path == "/api/convert-quota":
                ip = client_ip(self)
                left = quota_left("conv", ip, CONV_FREE)
                self._json(200, {"ok": True, "left": left, "unlocked": left < 0, "limit": CONV_FREE}, "no-store")
            elif path == "/api/quota":
                ip = client_ip(self)
                self._json(200, {"ok": True, "sql_left": quota_left("sql", ip),
                                 "code_left": quota_left("code", ip), "limit": FREE_QUOTA}, "no-store")
            elif path == "/api/suggest":
                loc = self.headers.get("X-Locale", "zh")
                q = parse_qs(query).get("q", [""])[0][:40].lower()
                items = []
                if q:
                    for it in CATALOG:
                        if q in " ".join(it["keywords"]).lower() or q in it["title"].lower() or q in fv(it, "title", loc).lower():
                            items.append({"id": it["id"],
                                          "title": clean_en(fv(it, "title", loc), loc, it["id"].replace("-", " ").title()),
                                          "formula": clean_en(V(it["example"], loc), loc, it["example"])})
                        if len(items) >= 5:
                            break
                self._json(200, {"ok": True, "items": items}, "no-store")
            elif path == "/api/catalog":
                self._json(200, {"catalog": CATALOG, "functions": len(FUNCTIONS), "blog": len(BLOG),
                                 "guides": len(GUIDES), "stories": len(STORIES), "errors": len(ERRORS)}, "public, max-age=60")
            elif path == "/api/search":
                q = parse_qs(query).get("q", [""])[0][:60].lower()
                hits = [{"id": it["id"], "title": it["title"], "category": it["category"], "formula": it["example"]}
                        for it in CATALOG if q and (q in " ".join(it["keywords"]).lower() or q in it["title"].lower() or q in it["explain"].lower())][:20]
                fhits = [{"name": f["name"], "syntax": f["syntax"]} for f in FUNCTIONS if q and q in f["name"].lower()][:10]
                self._json(200, {"q": q, "hits": hits, "functions": fhits}, "public, max-age=60")
            elif path == "/health":
                self._json(200, {"ok": True, "engine": "rule", "catalog": len(CATALOG), "functions": len(FUNCTIONS),
                                 "blog": len(BLOG), "guides": len(GUIDES), "stories": len(STORIES), "errors": len(ERRORS),
                                 "sql": len(SQL), "sql_errors": len(SQL_ERR), "sql_ref": len(SQL_REF),
                                 "algorithms": len(ALGO), "puzzles": len(PUZZLES),
                                 "templates": len(TEMPLATES), "subs": len(load_store("subscriptions.json")),
                                 "messages": len(load_store("messages.json")), "saved": len(load_store("saved.json")),
                                 "orders": order_count(), "revenue": revenue_total(),
                                 "licenses_free": sum(1 for x in load_store("licenses.json") if not x.get("used")),
                                 "quota": {"limit": FREE_QUOTA, "sql_left": quota_left("sql", client_ip(self)),
                                            "code_left": quota_left("code", client_ip(self))},
                                 "requests": _REQ[0], "cache": len(_CACHE),
                                 "asked": top_stats(6),
                                 "uptime": int(time.time() - START_TS), "ts": int(time.time())}, "no-store")
            else:
                self._send(404, error_page(lang_of(path)))
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._send(500, error_page(lang_of(path)), cache="no-store")

    def do_POST(self):
        _REQ[0] += 1
        path = self.path.split("?")[0]
        api_limit = 30 if path == "/api/batch" else (40 if path in ("/api/sql", "/api/code", "/api/checkout", "/api/redeem", "/api/license/new") else 20)
        if path == "/api/convert":
            if not self._rate_ok(8, 60):
                self._json(429, {"ok": False, "error": L("转换太快，请 1 分钟后再试", "Too many conversions - try again in a minute", "en" if (self.headers.get("X-Locale") or "") == "en" else "zh")})
                return
            self._handle_convert()
            return
        if not self._rate_ok(api_limit, 60):
            self._json(429, {"ok": False, "error": "请求太快，请 1 分钟后再试"})
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > 200000:
            self._json(413, {"ok": False, "error": "内容过大"})
            return
        raw = self.rfile.read(n).decode("utf-8", "ignore")
        try:
            body = json.loads(raw or "{}")
        except Exception:
            body = {"prompt": raw}
        if isinstance(body.get("hp"), str) and body.get("hp"):
            self._json(200, {"ok": True, "message": "已收到"})
            return
        try:
            if path == "/api/generate":
                prompt = (body.get("prompt") or "")[:600]
                loc = "en" if (body.get("locale") or "zh") == "en" else "zh"
                record_prompt(prompt)
                out = llm_generate(prompt) or generate(prompt)
                target = (body.get("target") or "excel").lower()
                if target == "sheets":
                    f = out.get("formula", "")
                    hint = ""
                    if re.search(r"FILTER|SORT|UNIQUE|XLOOKUP|SEQUENCE|TEXTJOIN|LET|LAMBDA|TAKE|RANK\.EQ|MAXIFS|MINIFS", f, re.I):
                        hint = "Google Sheets already supports this function; on older Excel use the alternative shown in the result." if loc == "en" else "Google Sheets 已支持这个函数；如果目标表是旧 Excel，用结果里的替代写法。"
                    elif re.search(r"[A-Z]{1,2}\d{0,4}:[A-Z]{1,2}\d{0,4}\s*[-+*/]", f):
                        hint = "In Sheets wrap range arithmetic in =ARRAYFORMULA(...); Excel 365 spills automatically." if loc == "en" else "Sheets 里区域算术要包 =ARRAYFORMULA(...)（Excel 365 会自动溢出）。"
                    elif re.search(r"[A-Z]{1,2}:[A-Z]{1,2}", f):
                        hint = "Whole-column references scan every row in Sheets; use =A2:A5000 on big tables. Per-row output needs ARRAYFORMULA." if loc == "en" else "Sheets 的整列引用会扫全部行，大表改成 =A2:A5000 这类固定范围；逐行输出才需要 ARRAYFORMULA。"
                    if hint:
                        out["sheets_hint"] = hint
                if loc == "en":
                    out["formula"] = clean_en(out.get("formula", ""), "en", out.get("formula", ""))
                    out["explain"] = clean_en(out.get("explain", ""), "en", "Paste-ready formula; swap the ranges and column indexes.")
                    out["category"] = CAT_EN.get(out.get("category", ""), clean_en(out.get("category", ""), "en", "Lookups"))
                self._json(200, out)
            elif path == "/api/batch":
                lines = body.get("lines") or []
                if not isinstance(lines, list):
                    self._json(400, {"ok": False, "error": "lines 需要是数组"})
                    return
                rows = [str(l)[:600] for l in lines if isinstance(l, str) and str(l).strip()][:200]
                results = []
                for l in rows:
                    record_prompt(l)
                    out = generate(l)
                    out["prompt"] = l
                    results.append(out)
                self._json(200, {"count": len(rows), "results": results})
            elif path == "/api/sql":
                prompt = (body.get("prompt") or "")[:600]
                dialect = (body.get("dialect") or "mysql").lower()
                locale = "en" if (body.get("locale") or "zh") == "en" else "zh"
                ip = client_ip(self)
                if not quota_take("sql", ip):
                    self._json(402, {"ok": False,
                                     "error": "Daily free quota used up. Upgrade to Pro to remove the limit." if locale == "en"
                                              else "今日免费额度已用完，升级 Pro 解除限制",
                                     "upgrade": P("/pricing", locale), "quota": FREE_QUOTA})
                    return
                record_prompt(prompt)
                out = sql_generate(prompt, dialect, locale)
                if out.get("error"):
                    self._json(400, out)
                    return
                by_d = {}
                for d in DIALECTS:
                    by_d[d], _ = sql_adapt(out["raw"], d, locale)
                out["by_dialect"] = by_d
                out["quota_left"] = quota_left("sql", ip)
                self._json(200, out)
            elif path == "/api/code":
                prompt = (body.get("prompt") or "")[:600]
                want = (body.get("lang") or "").lower()
                locale = "en" if (body.get("locale") or "zh") == "en" else "zh"
                ip = client_ip(self)
                if not quota_take("code", ip):
                    self._json(402, {"ok": False,
                                     "error": "Daily free quota used up. Upgrade to Pro to remove the limit." if locale == "en"
                                              else "今日免费额度已用完，升级 Pro 解除限制",
                                     "upgrade": P("/pricing", locale), "quota": FREE_QUOTA})
                    return
                record_prompt(prompt)
                out = algo_generate(prompt, locale)
                if out.get("error"):
                    self._json(400, out)
                    return
                if want in LANGS and out["all_languages"].get(want):
                    out["language"] = want
                    out["code"] = out["all_languages"][want]
                out["by_lang"] = out["all_languages"]
                out["quota_left"] = quota_left("code", ip)
                self._json(200, out)
            elif path == "/api/checkout":
                email = (body.get("email") or "").strip()
                plan = body.get("plan") or "pro"
                if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                    self._json(400, {"ok": False, "error": "邮箱格式不正确"})
                    return
                if plan not in PRICE_TABLE:
                    self._json(400, {"ok": False, "error": "套餐不存在"})
                    return
                oid = "ORD-%d-%s" % (int(time.time()), "%03d" % (order_count() + 1))
                append_store("orders.json", {"id": oid, "email": email, "plan": plan,
                                             "amount": PRICE_TABLE[plan], "status": "pending", "ts": int(time.time())})
                append_store("subscriptions.json", {"email": email, "plan": plan, "ts": int(time.time())})
                msg = ("订单已创建。支付后回复订单号，我们发放卡密。" if not STRIPE_LINK
                       else "订单已创建，点开支付链接完成付款后发放卡密。")
                self._json(200, {"ok": True, "order_id": oid, "plan": plan, "amount": PRICE_TABLE[plan],
                                 "pay_url": (STRIPE_LINK + "?plan=" + plan) if STRIPE_LINK else "",
                                 "message": msg})
            elif path == "/api/redeem":
                code = (body.get("code") or "").strip()
                email = (body.get("email") or "").strip()
                if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                    self._json(400, {"ok": False, "error": "邮箱格式不正确"})
                    return
                ip = client_ip(self)
                out = redeem_license(code, email, ip)
                self._json(200 if out.get("ok") else 400, out)
            elif path == "/api/license/new":
                token = (body.get("token") or "").strip()
                if not ADMIN_TOKEN or token != ADMIN_TOKEN:
                    self._json(403, {"ok": False, "error": "管理令牌不正确"})
                    return
                plan = body.get("plan") or "pro"
                if plan not in PRICE_TABLE:
                    plan = "pro"
                code = gen_license(plan)
                self._json(200, {"ok": True, "code": code, "plan": plan})
            elif path == "/api/quota":
                ip = client_ip(self)
                self._json(200, {"ok": True, "sql_left": quota_left("sql", ip),
                                 "code_left": quota_left("code", ip), "limit": FREE_QUOTA}, "no-store")
            elif path == "/api/subscribe":
                loc = "en" if (self.headers.get("X-Locale") or "") == "en" else "zh"
                email = (body.get("email") or "").strip()
                plan = body.get("plan") or "toolkit"
                if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                    self._json(400, {"ok": False,
                                     "error": L("邮箱格式不正确", "That email address is not valid", loc)})
                    return
                count = append_store("subscriptions.json", {"email": email, "plan": plan, "ts": int(time.time())})
                self._json(200, {"ok": True, "plan": plan, "count": count,
                                 "message": L("已登记；模板表和拆解文档就在模板表页，下载即用",
                                              "Registered - the template sheets and walkthroughs are on the templates page", loc)})
            elif path == "/api/contact":
                email = (body.get("email") or "").strip()
                msg = (body.get("msg") or "").strip()
                if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or not msg:
                    self._json(400, {"ok": False, "error": "邮箱或内容不合法"})
                    return
                count = append_store("messages.json", {"email": email, "msg": msg[:2000], "ts": int(time.time())})
                self._json(200, {"ok": True, "count": count, "message": "已收到"})
            elif path == "/api/save":
                it = find_item(body.get("id") or "")
                if not it:
                    self._json(400, {"ok": False, "error": "公式不存在"})
                    return
                count = append_store("saved.json", {"id": it["id"], "email": (body.get("email") or "").strip(), "ts": int(time.time())})
                self._json(200, {"ok": True, "count": count, "title": it["title"]})
            else:
                self._json(404, {"ok": False, "error": "unknown endpoint"})
        except Exception:
            import traceback
            traceback.print_exc()
            self._json(500, {"ok": False, "error": "服务端错误"})

    def log_message(self, fmt, *args):
        pass

if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("FormulaBot listening on 127.0.0.1:%d (%d catalog / %d functions / %d blog / %d guides / %d stories / %d templates)"
          % (PORT, len(CATALOG), len(FUNCTIONS), len(BLOG), len(GUIDES), len(STORIES), len(TEMPLATES)), flush=True)
    srv.serve_forever()

