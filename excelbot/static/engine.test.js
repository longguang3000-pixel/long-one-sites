/* excelbot/static/engine.test.js
 * engine.js 自检脚本（CommonJS，可直接用 node 跑）：
 *   node.exe excelbot/static/engine.test.js
 * catalog 按 app.py 的方式合并：catalog.json + catalog_extra.json，再把 catalog_en.json 里同 id
 * 的英文关键词追加进去（去重），读取时剥离 UTF-8 BOM（对应 Python 的 encoding="utf-8-sig"）。
 * 8 条中文需求断言输出与 excelbot/app.py 的 Python 引擎一致（期望值按 app.py 逐条推演），
 * 另有 6 条附加覆盖覆盖 initial 变号、通用 IF 兜底、highlight 着色顺序与中文紧邻引用。
 * 新增「英文需求」8 条与「英文单元覆盖」19 条，对应 app.py 升级的英文语义：
 * token 重叠评分、函数名正则扩充（arrayformula/npmt/ipmt/ppmt/networkdays/edate/regexmatch/split）、
 * 利率贷款英文正则（含 loan_interest_split）、唯一值计数意图、英文条件判断意图、
 * extract_value 英文分支、英文单位、英文比较式与 RESULT_EN_RE。
 */
"use strict";

const fs = require("fs");
const path = require("path");

const HERE = __dirname;
const DATA_DIR = path.join(HERE, "..", "data");
const ENGINE_PATH = path.join(HERE, "engine.js");

// 与 app.py load() 同构：文件不存在 → []，解析失败 → []，并剥离 UTF-8 BOM。
function readJson(name) {
  const p = path.join(DATA_DIR, name);
  if (!fs.existsSync(p)) return [];
  let raw = fs.readFileSync(p, "utf8");
  if (raw.charCodeAt(0) === 0xfeff) raw = raw.slice(1);
  try {
    return JSON.parse(raw);
  } catch (e) {
    return [];
  }
}

// 与 app.py 的 catalog 合并同构：catalog + catalog_extra，再按 id 追加英文关键词（去重）。
const catalog = readJson("catalog.json").concat(readJson("catalog_extra.json"));
const enList = readJson("catalog_en.json");
const enMap = {};
for (const e of enList) {
  if (e && typeof e === "object" && e.id) enMap[e.id] = e.keywords || [];
}
for (const it of catalog) {
  const kws = (it.keywords || []).slice();
  for (const k of enMap[it.id] || []) {
    if (kws.indexOf(k) < 0) kws.push(k);
  }
  it.keywords = kws;
}

function itemById(id) {
  for (const it of catalog) if (it.id === id) return it;
  return null;
}

// 分数增量都是 0.2/0.6 级别，浮点尾差用 3 位舍入消除。
function scoreOf(prompt, item) {
  return Math.round(Engine.score(prompt, item) * 1000) / 1000;
}

const engineSrc = fs.readFileSync(ENGINE_PATH, "utf8");

globalThis.window = globalThis;
// engine.js 无模块，用 Function 执行一次即可拿到全局暴露。
new Function(engineSrc)();
const Engine = globalThis.FormulaEngine;

if (!Engine || typeof Engine.generate !== "function") {
  console.log("FAIL: engine.js 未暴露 FormulaEngine（window.FormulaEngine）");
  process.exit(1);
}

// 期望值：逐条按 app.py 的 score/fill 逻辑推演得到。
const CASES = [
  {
    name: "用 vlookup 查 A2 返回第 3 列",
    prompt: "用 vlookup 查 A2 返回第 3 列",
    expect: {
      formula: "=VLOOKUP(A2, A:B, 2, FALSE)",
      id: "vlookup",
      title: "VLOOKUP 精确查找",
      category: "查找引用",
      confidence: 0.95,
      cells: ["A2"],
      link: "/formula/vlookup",
      engine: "rule",
      alternativesLen: 3,
      alternatives0: "=XLOOKUP(E2, A:A, C:C)"
    }
  },
  {
    name: "按部门加地区求和（BAD_VALUE_WORDS 把「加」判为坏值，条件不替换；cond_range2 属 CELL_SLOTS，默认值计入 cells）",
    prompt: "按部门加地区求和",
    expect: {
      formula: "=SUMIFS(B:B, A:A, \"条件1\", B:B, \"条件2\")",
      id: "sumifs",
      title: "SUMIFS 多条件求和",
      category: "求和统计",
      confidence: 0.95,
      cells: ["B:B"],
      link: "/formula/sumifs",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=SUMPRODUCT((A:A=\"销售\")*(D:D=\"华北\")*(C:C))"
    }
  },
  {
    name: "贷款月供 利率4.5% 24期 20万（% / 万 换算 + 期 单位）",
    prompt: "贷款月供 利率4.5% 24期 20万",
    expect: {
      formula: "=PMT(0.045/12, 24, -200000)",
      id: "pmt_loan",
      title: "贷款月供 / PMT",
      category: "财务",
      confidence: 0.95,
      cells: [],
      link: "/formula/pmt_loan",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=IPMT(0.045/12, 1, 24, -200000)"
    }
  },
  {
    name: "筛选部门是销售的整行（NOISE_RX 剥掉「的整行」后 FIELD_RE 命中）",
    prompt: "筛选部门是销售的整行",
    expect: {
      formula: "=FILTER(A:B, A:A=\"销售\")",
      id: "filter",
      title: "FILTER 动态筛选",
      category: "数组动态",
      confidence: 0.95,
      cells: [],
      link: "/formula/filter",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=FILTER(A2:C100, (A2:A100=\"销售\")*(C2:C100>1000))"
    }
  },
  {
    name: "统计 A 列里出现的北京有多少行（NOISE_RX + VALUE_RE「出现的…」）",
    prompt: "统计 A 列里出现的北京有多少行",
    expect: {
      formula: "=COUNTIF(A:B, \"北京\")",
      id: "countif",
      title: "COUNTIF 条件计数",
      category: "求和统计",
      confidence: 0.62,
      cells: [],
      link: "/formula/countif",
      engine: "rule",
      alternativesLen: 3,
      alternatives0: "=COUNTIF(A:A,\"*京*\")"
    }
  },
  {
    name: "把 B2 日期转成中文星期（CELL 槽位按出现顺序消耗）",
    prompt: "把 B2 日期转成中文星期",
    expect: {
      formula: "=TEXT(B2, \"aaaa\")",
      id: "weekday",
      title: "日期转星期（中文）",
      category: "日期时间",
      confidence: 0.95,
      cells: ["B2"],
      link: "/formula/weekday",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=IF(OR(WEEKDAY(B2,2)=6,WEEKDAY(B2,2)=7),\"休息\",\"上班\")"
    }
  },
  {
    name: "累计求和（公式无槽位，原样返回）",
    prompt: "累计求和",
    expect: {
      formula: "=SUM(B$2:B2)",
      id: "running_total",
      title: "累计求和（逐行递增）",
      category: "求和统计",
      confidence: 0.95,
      cells: [],
      link: "/formula/running_total",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=SUM(B$2:B2)/SUM(B:B)"
    }
  },
  {
    name: "去掉多余空格（blocks 兜底，仅 1 个候选）",
    prompt: "去掉多余空格",
    expect: {
      formula: "=TRIM(CLEAN(A2))",
      id: "trim_clean",
      title: "清除空格与不可见字符",
      category: "文本处理",
      confidence: 0.88,
      cells: ["A2"],
      link: "/formula/trim_clean",
      engine: "rule",
      alternativesLen: 2,
      alternatives0: "=SUBSTITUTE(A2,CHAR(12288),\"\")"
    }
  }
];

// 附加覆盖：initial 的 "+ {initial}" → "- {initial}"、通用 IF 兜底、highlight 顺序。
const EXTRA = [
  {
    name: "净现值 npv 现金流 利率8% 初始投入 10万（initial 变号）",
    prompt: "净现值 npv 现金流 利率8% 初始投入 10万",
    expect: {
      formula: "=NPV(0.08, B2:B10) - 100000",
      id: "npv_irr",
      confidence: 0.95,
      cells: []
    }
  },
  {
    name: "兜底：无命中时返回通用 IF",
    prompt: "帮我做个东西",
    expect: {
      formula: "=IF(条件, \"结果A\", \"结果B\")",
      id: null,
      confidence: 0.2,
      cells: [],
      alternativesLen: 0,
      engine: "rule",
      title: undefined,
      category: undefined,
      link: undefined
    }
  },
  {
    name: "highlight 着色顺序 str → fn → cell → num",
    highlight: "=IF(B2>100, \"通过\", \"未过\")",
    expect: {
      html: "=<span class=\"fn\">IF</span>(<span class=\"cell\">B2</span>&gt;<span class=\"num\">100</span>, <span class=\"str\">\"通过\"</span>, <span class=\"str\">\"未过\"</span>)"
    }
  },
  {
    name: "highlight 转义后含实体的字符串不被着色（与 hl_static 的 [^&]*? 一致）",
    highlight: "=SUMIF(A:A,\"销售\",B:B)",
    expect: {
      html: "=<span class=\"fn\">SUMIF</span>(A:A,<span class=\"str\">\"销售\"</span>,B:B)"
    }
  },
  {
    name: "highlight 中文紧邻引用不着色（Python 的 \\b 把汉字当 word 字符）",
    highlight: "=IF(值B2, 1)",
    expect: {
      html: "=<span class=\"fn\">IF</span>(值B2, <span class=\"num\">1</span>)"
    }
  },
  {
    name: "fill 中文紧邻引用不算单元格（走 CELL_SLOTS 默认值）",
    fillFormula: "=TEXT({cell}, \"aaaa\")",
    fillText: "值B2 转星期",
    expect: {
      formula: "=TEXT(A2, \"aaaa\")",
      cells: ["A2"]
    }
  }
];

let failed = 0;
let passed = 0;
let caseFailed = 0;

function check(label, expected, actual) {
  const e = JSON.stringify(expected);
  const a = JSON.stringify(actual);
  if (e === a) {
    passed += 1;
    return true;
  }
  failed += 1;
  caseFailed += 1;
  console.log("  ✗ " + label);
  console.log("    期望: " + e);
  console.log("    实际: " + a);
  return false;
}

function finishCase(got) {
  if (caseFailed === 0) console.log("  ✓ " + got);
  caseFailed = 0;
}

console.log("catalog 条数: " + catalog.length);
console.log("\n=== 8 条中文需求 ===");
for (const c of CASES) {
  const got = Engine.generate(catalog, c.prompt);
  console.log("\n[" + c.name + "] → " + JSON.stringify(c.prompt));
  check("formula", c.expect.formula, got.formula);
  check("id", c.expect.id, got.id);
  check("title", c.expect.title, got.title);
  check("category", c.expect.category, got.category);
  check("confidence", c.expect.confidence, got.confidence);
  check("cells", c.expect.cells, got.cells);
  check("link", c.expect.link, got.link);
  check("engine", c.expect.engine, got.engine);
  check("alternatives.length", c.expect.alternativesLen, got.alternatives.length);
  check("alternatives[0].formula", c.expect.alternatives0, got.alternatives[0] && got.alternatives[0].formula);
  finishCase(got.formula);
}

console.log("\n=== 附加覆盖 ===");
for (const c of EXTRA) {
  if (c.highlight !== undefined) {
    console.log("\n[" + c.name + "] → " + JSON.stringify(c.highlight));
    check("html", c.expect.html, Engine.highlight(c.highlight));
    finishCase(Engine.highlight(c.highlight));
  } else if (c.fillFormula !== undefined) {
    console.log("\n[" + c.name + "] → " + JSON.stringify(c.fillFormula) + " × " + JSON.stringify(c.fillText));
    const filled = Engine.fill(c.fillFormula, c.fillText);
    check("formula", c.expect.formula, filled[0]);
    check("used", c.expect.cells, filled[1]);
    finishCase(filled[0]);
  } else {
    const got = Engine.generate(catalog, c.prompt);
    console.log("\n[" + c.name + "] → " + JSON.stringify(c.prompt));
    check("formula", c.expect.formula, got.formula);
    if (c.expect.id !== undefined) check("id", c.expect.id, got.id);
    if (c.expect.confidence !== undefined) check("confidence", c.expect.confidence, got.confidence);
    if (c.expect.cells !== undefined) check("cells", c.expect.cells, got.cells);
    if (c.expect.alternativesLen !== undefined) check("alternatives.length", c.expect.alternativesLen, got.alternatives.length);
    if (c.expect.engine !== undefined) check("engine", c.expect.engine, got.engine);
    if (c.expect.title !== undefined) check("title(不存在)", c.expect.title, got.title);
    if (c.expect.category !== undefined) check("category(不存在)", c.expect.category, got.category);
    if (c.expect.link !== undefined) check("link(不存在)", c.expect.link, got.link);
    finishCase(got.formula);
  }
}

// ---------------- 英文需求（app.py 升级语义） ----------------
// 期望值按 app.py 逐条推演：token 重叠（只算长度>2 的词）、函数名正则、英文利率/唯一/条件意图、
// extract_value 英文分支、英文单位、英文比较式、RESULT_EN_RE。
const ENGLISH = [
  {
    name: "count unique values in column A（英文 token 重叠 + 唯一值计数意图 +3.4）",
    prompt: "count unique values in column A",
    expect: {
      id: "unique_count",
      formula: "=SUMPRODUCT((A:B<>\"\")/COUNTIF(A:B, A:B&\"\"))",
      confidence: 0.95,
      cells: []
    }
  },
  {
    name: "sum if department is sales（FIELD_EN_RE 取到 department）",
    prompt: "sum if department is sales",
    expect: {
      id: "sumif",
      formula: "=SUMIF(A:A, \"department\", B:B)",
      confidence: 0.93
    }
  },
  {
    name: "extract numbers from text excel（英文 keyword 整体命中 + 重叠 0.75 + FN text）",
    prompt: "extract numbers from text excel",
    expect: {
      id: "extract_number",
      formula: "=VALUE(MID(A2, FIND(\" \", A2) + 1, LEN(A2)))",
      cells: ["A2"]
    }
  },
  {
    name: "running total excel（英文 keyword 整体命中 + 重叠 2/3）",
    prompt: "running total excel",
    expect: {
      id: "running_total",
      formula: "=SUM(B$2:B2)",
      confidence: 0.95
    }
  },
  {
    name: "monthly loan payment rate 4.5% 24 months 200000（英文利率/贷款 +3.0、months 单位、% 换算）",
    prompt: "monthly loan payment rate 4.5% 24 months 200000",
    expect: {
      id: "pmt_loan",
      formula: "=PMT(0.045/12, 24, -200000)",
      confidence: 0.95,
      cells: []
    }
  },
  {
    name: "vlookup second column（catalog_en 追加关键词带来重叠 0.75）",
    prompt: "vlookup second column",
    expect: {
      id: "vlookup",
      formula: "=VLOOKUP(A2, A:B, 2, FALSE)",
      cells: ["A2"],
      confidence: 0.95
    }
  },
  {
    name: "display Excellent if score greater than 90（英文条件判断意图 +3.0 + RESULT_EN_RE）",
    prompt: "display Excellent if score greater than 90",
    expect: {
      id: "if",
      formula: "=IF(A2>90, \"Excellent\", \"结果B\")",
      confidence: 0.95
    }
  },
  {
    name: "中英混合 按部门求和 department is sales（含中文，走中文分支；id 属 sumif/sumifs）",
    prompt: "按部门求和 department is sales",
    expect: {
      idAny: ["sumif", "sumifs"],
      formula: "=SUMIF(A:A, \"条件\", B:B)"
    }
  }
];

console.log("\n=== 英文需求 ===");
for (const c of ENGLISH) {
  const got = Engine.generate(catalog, c.prompt);
  console.log("\n[" + c.name + "] → " + JSON.stringify(c.prompt));
  if (c.expect.idAny !== undefined) {
    check("id ∈ " + JSON.stringify(c.expect.idAny), true, c.expect.idAny.indexOf(got.id) >= 0);
  } else {
    check("id", c.expect.id, got.id);
  }
  if (c.expect.formula !== undefined) check("formula", c.expect.formula, got.formula);
  if (c.expect.confidence !== undefined) check("confidence", c.expect.confidence, got.confidence);
  if (c.expect.cells !== undefined) check("cells", c.expect.cells, got.cells);
  finishCase(got.formula);
}

// ---------------- 英文单元覆盖 ----------------
console.log("\n=== 英文单元覆盖 ===");
const units = [
  ["extractNums 英文单位 weeks/years", [[12, "weeks"], [3, "years"]], Engine.extractNums("12 weeks 3 years")],
  ["extractNums 英文单位 months/terms（无单位数字保留空串）", [[24, "months"], [6, "terms"], [200000, ""]], Engine.extractNums("24 months 6 terms 200000")],
  ["extractNums 中文单位在前不被英文部分匹配", [[24, "期"], [200000, ""], [0.045, ""]], Engine.extractNums("24期 20万 利率4.5%")],
  ["extractValue FIELD_EN_RE（where/if/when/contains/equals/=）", "Status", Engine.extractValue("where Status is Active")],
  ["extractValue FIELD_EN_RE 先于 EN_QUOTE_RE", "done", Engine.extractValue("mark \"Excellent\" when done")],
  ["extractValue 单词兜底（仅 1 个非停用词候选）", "of", Engine.extractValue("sum of all rows")],
  ["cleanEnValue 全停用词 → null", null, Engine.cleanEnValue("count columns")],
  ["cleanEnValue 非停用词 → 原值", "sales", Engine.cleanEnValue("sales")],
  ["cleanEnValue 长度 > 20 → null", null, Engine.cleanEnValue("abcdefghijklmnopqrstu")],
  ["fill 英文比较 above → >（前缀取 A2）", "=IF(A2>100, 1, 0)", Engine.fill("=IF({cond}, 1, 0)", "score above 100")[0]],
  ["fill 英文比较 less than → <", "=IF(A2<100, 1, 0)", Engine.fill("=IF({cond}, 1, 0)", "score less than 100")[0]],
  ["fill 英文比较 >= → >=", "=IF(A2>=100, 1, 0)", Engine.fill("=IF({cond}, 1, 0)", "score >= 100")[0]],
  ["fill 英文比较已有单元格引用不再加前缀", "=IF(B2>90, 1, 0)", Engine.fill("=IF({cond}, 1, 0)", "B2 greater than 90")[0]],
  ["fill RESULT_EN_RE 取最后一个捕获", "=IF(A2>0, \"Excellent\", \"结果B\")", Engine.fill("=IF({cond}, \"结果A\", \"结果B\")", "mark as Excellent")[0]],
  ["fill 中文比较仍加单元格前缀（原语义不变）", "=SUMIF(A:A, A2>100, B:B)", Engine.fill("=SUMIF(A:A, {cond}, B:B)", "大于100")[0]],
  ["fill 中文 RESULT_RE 优先于 RESULT_EN_RE", "=IF(A2>80, \"优秀\", \"结果B\")", Engine.fill("=IF({cond}, \"结果A\", \"结果B\")", "显示 优秀 score greater than 80")[0]],
  ["score 函数名扩充 ppmt（关键词 2.2 + 重叠 0.5×2.6 + FN 2.6 + 贷款 3.0）", 9.1, scoreOf("ppmt 月供拆分", itemById("loan_interest_split"))],
  ["score 函数名扩充 networkdays（关键词 2.2 + related 命中 2.6）", 4.8, scoreOf("networkdays 到期提醒", itemById("overdue_flag"))],
  ["score 函数名扩充 edate（关键词 2.2 + related 命中 2.6）", 4.8, scoreOf("edate 本月比上月", itemById("month_over_month"))],
  ["score 函数名扩充 npmt（重叠 0.5×2.6 + FN 2.6）", 3.9, scoreOf("npmt 期数", { id: "x", title: "", keywords: ["npmt excel"] })],
  ["score 函数名扩充 regexmatch（重叠 0.5×2.6 + FN 2.6）", 3.9, scoreOf("regexmatch 提取", { id: "x", title: "", keywords: ["regexmatch sheets"] })],
  ["score 函数名扩充 split（重叠 <0.5 不计，FN 2.6）", 2.6, scoreOf("split text into columns", { id: "x", title: "", keywords: ["split function sheets"] })],
  ["generate 函数名扩充 arrayformula（命中 ARRAYFORMULA 条目）", "array_mult_sheets", Engine.generate(catalog, "arrayformula multiply two columns").id]
];
for (const u of units) {
  check(u[0], u[1], u[2]);
}
finishCase("英文单元覆盖");

console.log("\n合计: 通过 " + passed + " 项，失败 " + failed + " 项");
process.exit(failed ? 1 : 0);

