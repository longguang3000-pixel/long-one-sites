/* excelbot/static/engine.js
 * 本站公式生成规则引擎的浏览器移植（逐条移植自 excelbot/app.py 的「生成引擎」段：
 * CELL_RE / RANGE_RE / NUMCMP_RE / VALUE_RE / FIELD_RE / FIELD_WORDS / BAD_VALUE_WORDS /
 * NOISE_RX / STRIP_RX / CELL_SLOTS / RANGE_SLOTS / NUM_SLOTS / RESULT_RE / RESULT_EN_RE /
 * FIELD_EN_RE / EN_QUOTE_RE / EN_WORD_RE / EN_STOP / EN_CMP_RE /
 * clean_value / clean_en_value / extract_value / extract_nums / fmt_num / num_for /
 * extract_cmp / fill / score / generate / hl_static）。
 *
 * 英文语义（与 app.py 同步）：score 增加英文 token 重叠评分、扩充函数名正则（arrayformula /
 * npmt / ipmt / ppmt / networkdays / edate / regexmatch / split）、利率贷款正则补英文并含
 * loan_interest_split、唯一值计数意图、英文条件判断意图；extract_value 在无中文时走
 * FIELD_EN_RE / EN_QUOTE_RE / 单词兜底；extract_nums 单位补 months|years|weeks|days|terms|payments；
 * fill 补英文比较式与 RESULT_EN_RE（取值取最后一个捕获）。
 * catalog 的合并（catalog.json + catalog_extra.json + catalog_en.json 追加英文关键词）由调用方完成，
 * 引擎只接收已合并的 catalog。
 *
 * 纯 ES2020：无模块、无外部依赖、无 fetch、无 DOM。highlight 只返回字符串。
 * 全局暴露：window.FormulaEngine（Node 下同时挂到 globalThis.FormulaEngine，便于自检）。
 *
 * 边界说明：Python 的 \b 把汉字当作 word 字符（"汉".isalnum() 为 True），而 JS 的 \b 只看
 * [A-Za-z0-9_]。为保持与 Python 完全一致（例如「结果A」不被当作文本中的单元格引用），
 * 所有引用类正则统一用 (?<![\p{L}\p{N}_]) / (?![\p{L}\p{N}_]) 代替 \b，并带 u 标志。
 */
(function () {
  "use strict";

  // ---------------- 正则（与 app.py 同构） ----------------

  var CELL_RE = /(?<![\p{L}\p{N}_])([A-Z]{1,2}\d{1,4})(?![\p{L}\p{N}_])/gu;
  var RANGE_RE = /(?<![\p{L}\p{N}_])([A-Z]{1,2}):([A-Z]{1,2})(?![\p{L}\p{N}_])/gu;
  var NUMCMP_RE = /(大于等于|不小于|大于|超过|高于|多于|小于等于|不大于|小于|低于|少于)\s*([0-9]+(?:\.[0-9]+)?)/gu;
  var VALUE_RE = [
    /["'“『]([^"'”』]{1,14})["'”』]/gu,
    /[等于为]\s*([\u4e00-\u9fa5A-Za-z0-9]{2,12})/gu,
    /出现的\s*([\u4e00-\u9fa5]{2,8})/gu,
    /标(?:记)?(?:成|为)?\s*[「"']?([\u4e00-\u9fa5A-Za-z]{2,12})/gu
  ];
  var FIELD_RE = /(部门|地区|城市|状态|类型|类别|品类|产品|品牌|渠道|科目|班级|年级|门店|项目|负责人)\s*[是为:]\s*([\u4e00-\u9fa5A-Za-z0-9]{2,10})/gu;
  var FIELD_WORDS = ["部门", "地区", "城市", "状态", "类型", "类别", "品类", "产品", "品牌", "渠道",
    "科目", "班级", "年级", "门店", "项目", "负责人"];
  var BAD_VALUE_WORDS = ["加", "和", "与", "的", "多少", "求和", "统计", "整行", "出现"];
  var STRIP_RX = /(多少|几行|行数|次数|有多少|出现|统计|求和|合计|金额|的|有|行|次|个|条|列|标记|标|首次|重复|显示|格|为|等于|和|与|按)/gu;
  var NOISE_RX = /(的整行|整行|的行|多少行|多少个人|人数|个数|次数|的数量|那一行|的列|的格子)/gu;
  var BLOCK_RE = /[\u4e00-\u9fa5]{2,8}/gu;
  var RESULT_RE = /(显示|标记成|标成|则为|就为|输出)\s*[「"']?([\u4e00-\u9fa5A-Za-z]{2,6})/gu;
  // app.py RESULT_EN_RE（re.I）：display / show / returns? / output / label [as] / mark [as] + 英文结果词。
  var RESULT_EN_RE = /(?:display|show|returns?|output|label(?:\s+as)?|mark(?:\s+as)?)\s+["']?([A-Za-z][A-Za-z0-9]{1,12})/giu;
  // 单位：中文在前（避免部分匹配），英文带 \b。与 app.py unit_rx 同构。
  var NUM_RE = /(\d+(?:\.\d+)?)(\s*[%％万千]?)(\s*(期|个月|月|年|天|次|months?\b|years?\b|weeks?\b|days?\b|terms?\b|payments?\b))?/gu;
  var SLOT_RE = /\{([a-z0-9_]+)\}/gu;
  var FN_TOKEN_RE = /(vlookup|xlookup|index|match|sumif|sumifs|countif|countifs|iferror|filter|sort|unique|sequence|rank|round|text|mid|left|right|len|substitute|trim|clean|datedif|today|eomonth|rand|hyperlink|transpose|subtotal|sumproduct|pmt|npv|irr|percentile|median|indirect|lookup|concat|textjoin|ifs|arrayformula|npmt|ipmt|ppmt|networkdays|edate|regexmatch|split)/gu;
  var TITLE_WORD_RE = /[a-z]{4,}/gu;
  var LOAN_RE = /利率|月供|贷款|本金|期数|分期|interest rate|loan|payment|principal|mortgage|monthly payment|annual rate/u;
  var UNIQUE_RE = /唯一|去重计数|不重复个数|unique count|count unique|distinct count|count distinct|number of unique/u;
  // app.py \bif\b：Python 把汉字当 word 字符，故用 (?<!…)/(?!…) 代替（与本文件的 \b 处理一致）。
  var IF_INTENT_RE = /(?<![\p{L}\p{N}_])if(?![\p{L}\p{N}_]).{0,40}(greater|less|above|below|>=|<=|>|<)|显示|否则|如果/u;
  var PROMPT_TOK_RE = /[a-z]{2,}/gu;
  var KW_SPLIT_RE = /\s+/u;
  var EN_WORD_RE = /[A-Za-z][A-Za-z0-9]{1,14}/gu;
  var EN_LOWER_WORD_RE = /[a-z]+/gu;
  var HAN_RE = /[\u4e00-\u9fa5]/gu;
  var FIELD_EN_RE = /(?:where|if|when|contains|equals?|=)\s+([A-Za-z][A-Za-z0-9]{1,16})/giu;
  var EN_QUOTE_RE = /["']([A-Za-z][A-Za-z0-9 ]{0,18})["']/gu;
  var EN_CMP_RE = /(?:greater than|above|>|>=|less than|below|<|<=)\s*([0-9]+(?:\.[0-9]+)?)/gu;
  // app.py re.match(r"[A-Z]{1,2}\d", cmp_expr)：只看开头，无边界断言。
  var LEAD_CELL_RE = /^[A-Z]{1,2}\d/u;

  var EN_STOP = {
    the: 1, and: 1, for: 1, with: 1, from: 1, cells: 1, column: 1, columns: 1, rows: 1, sum: 1,
    count: 1, value: 1, where: 1, when: 1, that: 1, this: 1, each: 1, all: 1, formula: 1,
    excel: 1, sheets: 1, range: 1, unique: 1, duplicate: 1, first: 1, last: 1, total: 1
  };

  var CELL_SLOTS = { key: 1, cell: 1, cell1: 1, cell2: 1, value_col: 1, cond_range2: 1 };
  var RANGE_SLOTS = { range: 1, cond_range: 1, sum_range: 1, col1: 1, col2: 1, key_col1: 1, cashflows: 1 };
  var NUM_SLOTS = { rate: 1, nper: 1, pv: 1, initial: 1, n: 1 };

  var CELL_DEFAULTS = { key: "A2", cell: "A2", cell1: "A2", cell2: "B2", value_col: "C:C", cond_range2: "B:B" };
  var RANGE_DEFAULTS = { col1: "A:A", col2: "B:B", cond_range: "A:A", sum_range: "B:B", key_col1: "A:A", range: "A:B", cashflows: "B2:B10" };
  var NUM_DEFAULTS = { rate: "0.06", nper: "12", pv: "100000", initial: "-50000", n: "1" };

  var MULTI_FIELD_IDS = ["sumifs", "lookup_two_criteria", "sumproduct", "countifs"];
  var SINGLE_FIELD_IDS = ["sumif", "countif", "countifs", "filter", "sum_distinct", "dedupe_flag"];
  var LOAN_IDS = ["pmt_loan", "npv_irr", "loan_interest_split"];

  // ---------------- 小工具 ----------------

  // Python re.search：取第一个匹配（带 g 的正则每次调用前重置 lastIndex，避免状态泄漏）。
  function search(re, s) {
    re.lastIndex = 0;
    return re.exec(s);
  }

  // Python re.findall：非重叠扫描，返回快照数组。
  function findAll(re, s) {
    re.lastIndex = 0;
    var out = [];
    var m;
    while ((m = re.exec(s)) !== null) {
      out.push(m);
      if (m.index === re.lastIndex) re.lastIndex += 1;
    }
    return out;
  }

  // Python str.replace：替换全部出现（ES2020 无 replaceAll，用 split/join 保证字面量语义）。
  function replaceAllLit(s, needle, val) {
    return s.split(needle).join(val);
  }

  function includesAny(s, words) {
    for (var i = 0; i < words.length; i++) {
      if (s.indexOf(words[i]) >= 0) return true;
    }
    return false;
  }

  // Python round(x, 2)；本引擎的分数增量都是 0.2 的倍数，不会出现半值 tie。
  function round2(v) {
    return Number(v.toFixed(2));
  }

  // ---------------- clean_value ----------------

  function cleanValue(s) {
    if (includesAny(s, BAD_VALUE_WORDS) || FIELD_WORDS.indexOf(s) >= 0) return null;
    s = s.trim().replace(STRIP_RX, "");
    if (s.length < 2 || s.length > 6) return null;
    if (includesAny(s, BAD_VALUE_WORDS) || FIELD_WORDS.indexOf(s) >= 0) return null;
    return s;
  }

  // ---------------- clean_en_value ----------------

  function cleanEnValue(s) {
    s = String(s).trim();
    if (s.length < 1 || s.length > 20) return null;
    var words = findAll(EN_LOWER_WORD_RE, s.toLowerCase()).map(function (m) { return m[0]; });
    if (!words.length) return null;
    for (var i = 0; i < words.length; i++) {
      if (!Object.prototype.hasOwnProperty.call(EN_STOP, words[i])) return s;
    }
    return null;
  }

  // ---------------- extract_value ----------------

  function extractValue(text) {
    var t = text.replace(NOISE_RX, "");
    var m = search(FIELD_RE, t);
    if (m) {
      var v = cleanValue(m[2]);
      if (v) return v;
    }
    for (var i = 0; i < VALUE_RE.length; i++) {
      var mm = search(VALUE_RE[i], t);
      if (mm) {
        var vv = cleanValue(mm[1]);
        if (vv) return vv;
      }
    }
    // app.py：文本不含汉字时走英文分支（字段式 → 引号 → 单词兜底，仅 1 个候选才返回）。
    if (!search(HAN_RE, text)) {
      var em = search(FIELD_EN_RE, t);
      if (em) {
        var ev = cleanEnValue(em[1]);
        if (ev) return ev;
      }
      var qm = search(EN_QUOTE_RE, t);
      if (qm) {
        var qv = cleanEnValue(qm[1]);
        if (qv) return qv;
      }
      var words = findAll(EN_WORD_RE, t).map(function (m) { return m[0]; });
      var ecand = [];
      for (var w = 0; w < words.length; w++) {
        var cv = cleanEnValue(words[w]);
        if (cv) ecand.push(cv);
      }
      if (ecand.length === 1) return ecand[0];
    }
    var blocks = findAll(BLOCK_RE, t);
    var cand = [];
    for (var j = 0; j < blocks.length; j++) {
      var b = cleanValue(blocks[j][0]);
      if (b && cand.indexOf(b) < 0) cand.push(b);
    }
    if (cand.length === 1) return cand[0];
    return null;
  }

  // ---------------- extract_nums ----------------

  function extractNums(text) {
    var t = text.replace(RANGE_RE, " ");
    t = t.replace(CELL_RE, " ");
    var out = [];
    var ms = findAll(NUM_RE, t);
    for (var i = 0; i < ms.length; i++) {
      var m = ms[i];
      var v = parseFloat(m[1]);
      var suf = m[2] || "";
      if (suf.indexOf("%") >= 0 || suf.indexOf("％") >= 0) {
        v /= 100;
      } else if (suf.indexOf("万") >= 0) {
        v *= 10000;
      } else if (suf.indexOf("千") >= 0) {
        v *= 1000;
      }
      out.push([v, m[3] || ""]);
    }
    return out;
  }

  // ---------------- fmt_num ----------------

  function fmtNum(v) {
    if (v === Math.trunc(v)) return String(Math.trunc(v));
    return v.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
  }

  // ---------------- num_for ----------------

  function numFor(slot, nums) {
    if (!nums.length) return NUM_DEFAULTS[slot];
    if (slot === "rate") {
      var small = [];
      for (var i = 0; i < nums.length; i++) {
        if (nums[i][0] > 0 && nums[i][0] < 1) small.push(nums[i][0]);
      }
      return fmtNum(small.length ? small[0] : nums[0][0]);
    }
    if (slot === "nper") {
      var periods = [];
      var ints = [];
      for (var j = 0; j < nums.length; j++) {
        if (nums[j][1]) periods.push(nums[j][0]);
        if (nums[j][0] === Math.trunc(nums[j][0]) && nums[j][0] >= 2) ints.push(nums[j][0]);
      }
      if (periods.length) return fmtNum(periods[0]);
      if (ints.length) return fmtNum(ints[0]);
      return fmtNum(nums[0][0]);
    }
    if (slot === "pv") {
      var mx = nums[0][0];
      for (var k = 0; k < nums.length; k++) if (nums[k][0] > mx) mx = nums[k][0];
      return fmtNum(mx);
    }
    if (slot === "initial") {
      var mx2 = nums[0][0];
      for (var l = 0; l < nums.length; l++) if (nums[l][0] > mx2) mx2 = nums[l][0];
      return "-" + fmtNum(mx2);
    }
    // n（以及其它 NUM_SLOTS 的兜底分支）
    var ints2 = [];
    for (var n = 0; n < nums.length; n++) {
      if (nums[n][0] === Math.trunc(nums[n][0])) ints2.push(nums[n][0]);
    }
    return fmtNum(ints2.length ? ints2[0] : nums[0][0]);
  }

  // ---------------- extract_cmp ----------------

  function extractCmp(text) {
    var m = search(NUMCMP_RE, text);
    if (!m) return null;
    var op = m[1];
    var num = m[2];
    if (op === "大于等于" || op === "不小于") return ">=" + num;
    if (op === "小于等于" || op === "不大于") return "<=" + num;
    if (op === "小于" || op === "低于" || op === "少于") return "<" + num;
    return ">" + num;
  }

  // ---------------- fill ----------------

  function fill(formula, text) {
    var up = String(text).toUpperCase();
    var cells = findAll(CELL_RE, up).map(function (m) { return m[1]; });
    var ranges = findAll(RANGE_RE, up).map(function (m) { return [m[1], m[2]]; });
    var nums = extractNums(text);
    var cond = extractValue(text);
    var cmpExpr = extractCmp(text);
    if (!cmpExpr) {
      var ec = search(EN_CMP_RE, text);
      if (ec) {
        var raw = ec[0];
        var op = raw.indexOf(">=") >= 0 ? ">="
          : (raw.indexOf("<=") >= 0 ? "<="
            : ((raw.toLowerCase().indexOf("less than") >= 0 || raw.indexOf("<") >= 0) ? "<" : ">"));
        cmpExpr = (cells.length ? cells[0] : "A2") + op + ec[1];
      }
    }
    if (cmpExpr && !LEAD_CELL_RE.test(cmpExpr)) {
      cmpExpr = (cells.length ? cells[0] : "A2") + cmpExpr;
    }
    var result = search(RESULT_RE, text) || search(RESULT_EN_RE, text);
    var out = String(formula);
    if (cond) {
      out = replaceAllLit(out, '"条件1"', '"' + cond + '"');
      out = replaceAllLit(out, '"条件2"', '"' + cond + '"');
      out = replaceAllLit(out, '"条件"', '"' + cond + '"');
    }
    if (result) {
      // Python result.groups()[-1]：取最后一个捕获组。
      out = replaceAllLit(out, '"结果A"', '"' + result[result.length - 1] + '"');
    }
    out = replaceAllLit(out, "{cond}", cmpExpr || "A2>0");
    var used = [];
    var ci = 0;
    var slots = findAll(SLOT_RE, out).map(function (m) { return m[1]; });
    for (var i = 0; i < slots.length; i++) {
      var slot = slots[i];
      var val;
      if (CELL_SLOTS[slot]) {
        if (ci < cells.length) {
          val = cells[ci];
          ci += 1;
        } else {
          val = CELL_DEFAULTS[slot] !== undefined ? CELL_DEFAULTS[slot] : "A2";
        }
        used.push(val);
      } else if (RANGE_SLOTS[slot]) {
        if (ranges.length) {
          val = ranges[0][0] + ":" + ranges[0][1];
        } else if (cells.length) {
          var col = cells[0].match(/^[A-Z]{1,2}/)[0];
          val = col + ":" + (col.length === 1 ? String.fromCharCode(col.charCodeAt(0) + 1) : col);
        } else {
          val = RANGE_DEFAULTS[slot] !== undefined ? RANGE_DEFAULTS[slot] : "A:B";
        }
      } else if (NUM_SLOTS[slot]) {
        val = numFor(slot, nums);
        if (slot === "initial" && val.indexOf("-") === 0) {
          out = replaceAllLit(out, "+ {initial}", "- {initial}");
          val = val.slice(1);
        }
      } else {
        val = "A2";
      }
      out = replaceAllLit(out, "{" + slot + "}", val);
    }
    return [out, used];
  }

  // ---------------- score ----------------

  function score(text, item) {
    var low = String(text).toLowerCase();
    var s = 0;
    var keywords = item.keywords || [];
    for (var i = 0; i < keywords.length; i++) {
      var k = String(keywords[i]).toLowerCase();
      if (low.indexOf(k) >= 0) s += k.length >= 4 ? 2.2 : 1.6;
    }
    // app.py：英文 token 重叠评分。prompt 拆成 [a-z]{2,} 词集；对未整体命中的 keyword 拆长>2 的词，
    // 取最大重叠比例 r；r >= 0.5 时 s += 2.6 * r。
    var toks = {};
    var ptoks = findAll(PROMPT_TOK_RE, low);
    if (ptoks.length) {
      for (var p = 0; p < ptoks.length; p++) toks[ptoks[p][0]] = 1;
      var ov = 0;
      for (var o = 0; o < keywords.length; o++) {
        var kj = String(keywords[o]).toLowerCase();
        if (low.indexOf(kj) >= 0) continue;
        var parts = kj.split(KW_SPLIT_RE);
        var tk = [];
        for (var q = 0; q < parts.length; q++) {
          if (parts[q].length > 2) tk.push(parts[q]);
        }
        if (!tk.length) continue;
        var hit = 0;
        for (var r = 0; r < tk.length; r++) {
          if (Object.prototype.hasOwnProperty.call(toks, tk[r])) hit += 1;
        }
        var rr = hit / tk.length;
        if (rr > ov) ov = rr;
      }
      if (ov >= 0.5) s += 2.6 * ov;
    }
    var kwJoin = keywords.join(" ").toLowerCase();
    var relJoin = (item.related || []).join(" ").toLowerCase();
    var fns = findAll(FN_TOKEN_RE, low).map(function (m) { return m[0]; });
    for (var j = 0; j < fns.length; j++) {
      var fn = fns[j];
      if (kwJoin.indexOf(fn) >= 0 || relJoin.indexOf(fn.toLowerCase()) >= 0) s += 2.6;
    }
    var titleParts = findAll(TITLE_WORD_RE, String(item.title || "").toLowerCase()).map(function (m) { return m[0]; });
    for (var t = 0; t < titleParts.length; t++) {
      if (low.indexOf(titleParts[t]) >= 0) s += 1.2;
    }
    var fields = 0;
    for (var f = 0; f < FIELD_WORDS.length; f++) {
      if (text.indexOf(FIELD_WORDS[f]) >= 0) fields += 1;
    }
    if (fields >= 2 && MULTI_FIELD_IDS.indexOf(item.id) >= 0) {
      s += 6.0;
    } else if (fields >= 1 && SINGLE_FIELD_IDS.indexOf(item.id) >= 0) {
      s += 2.4;
    }
    if (LOAN_RE.test(low) && LOAN_IDS.indexOf(item.id) >= 0) s += 3.0;
    if (UNIQUE_RE.test(low) && item.id === "unique_count") s += 3.4;
    if (IF_INTENT_RE.test(low) && item.id === "if") s += 3.0;
    return s;
  }

  // ---------------- generate ----------------

  function generate(catalog, prompt) {
    var p = String(prompt == null ? "" : prompt).trim();
    if (!p) return { error: "请输入需求描述" };
    var list = Array.isArray(catalog) ? catalog.slice() : [];
    var ranked = list.map(function (it) { return [score(p, it), it]; });
    ranked.sort(function (a, b) { return b[0] - a[0]; });
    var best = ranked.length ? ranked[0] : null;
    if (!best || best[0] <= 0) {
      return {
        formula: "=IF(条件, \"结果A\", \"结果B\")",
        explanation: "没识别到明确意图，先试通用条件判断；换成「查找 / 求和 / 去重 / 日期 / 排名」再试。",
        id: null,
        confidence: 0.2,
        cells: [],
        alternatives: [],
        engine: "rule"
      };
    }
    var bestScore = best[0];
    var item = best[1];
    var filled = fill(item.formula, p);
    var alts = (item.alternatives || []).map(function (a) {
      return { formula: fill(a.formula, p)[0], note: a.note || "" };
    });
    var cells = Array.from(new Set(filled[1])).sort();
    return {
      formula: filled[0],
      explanation: item.explain,
      id: item.id,
      title: item.title,
      category: item.category,
      confidence: round2(Math.min(0.95, 0.35 + bestScore / 6)),
      cells: cells,
      alternatives: alts,
      link: "/formula/" + item.id,
      engine: "rule"
    };
  }

  // ---------------- highlight（移植 hl_static，顺序：str → fn → cell → num） ----------------

  function esc(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function highlight(formula) {
    var s = esc(formula);
    s = s.replace(/&quot;([^&]*?)&quot;/gu, function (_m, g1) {
      return '<span class="str">"' + g1 + '"</span>';
    });
    s = s.replace(/(?<![\p{L}\p{N}_])([A-Za-z][A-Za-z0-9.]*)\(/gu, function (_m, g1) {
      return '<span class="fn">' + g1 + '</span>' + '(';
    });
    s = s.replace(/(?<![\p{L}\p{N}_])([A-Z]{1,2})(\d{1,5})(?![\p{L}\p{N}_])/gu, function (_m, g1, g2) {
      return '<span class="cell">' + g1 + g2 + '</span>';
    });
    s = s.replace(/(?<![\p{L}\p{N}_])([0-9]+(?:\.[0-9]+)?)(?![\p{L}\p{N}_])/gu, function (_m, g1) {
      return '<span class="num">' + g1 + '</span>';
    });
    return s;
  }

  var FormulaEngine = {
    cleanValue: cleanValue,
    cleanEnValue: cleanEnValue,
    extractValue: extractValue,
    extractNums: extractNums,
    fmtNum: fmtNum,
    numFor: numFor,
    extractCmp: extractCmp,
    fill: fill,
    score: score,
    generate: generate,
    highlight: highlight,
    FIELD_WORDS: FIELD_WORDS,
    BAD_VALUE_WORDS: BAD_VALUE_WORDS
  };

  if (typeof window !== "undefined") window.FormulaEngine = FormulaEngine;
  if (typeof globalThis !== "undefined") globalThis.FormulaEngine = FormulaEngine;
})();

