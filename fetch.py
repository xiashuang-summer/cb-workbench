# -*- coding: utf-8 -*-
"""
可转债工作台 · 每日抓取脚本 v13（GitHub Actions 每个交易日约 08:30 北京时间运行）
1) 东方财富 ulist 接口 → 清单转债 + 正股 的最新价/涨跌幅/成交额（失败自动切腾讯行情）
2) 东方财富公告接口 → 正股+转债 近 14 天的 赎回/下修/回售/评级/兑付 等公告
3) 转股价值/溢价率一律自算：转股价(条款快照 CP_SNAPSHOT) × 正股价 → 转股价值 → 溢价率；算不出就不写（页面保留快照值）
5) v3.5：腾讯备用通道同步抓正股价；自算结果带 selfcalc 标记；彻底移除数据中心溢价脏字段回退（"溢价100%"污染源头）
4) v3 新增：data.json 写入每只正股最新价 stockPrice 与 stk 表 → 页面「正股价」列每日自动更新
v4 新增：
  6) 公告检索升级为 正股+转债 双代码检索（转债专属公告不再漏抓），并自动分类 type（下修/赎回/回售/评级/兑付）
  7) 公告双源：主公告接口整体返回 0 条（海外 IP 常被拦截）时，自动切换东财站内搜索接口兜底
v5 新增（v8 包）：
  8) PENDING 待生效登记：下修/除权公告一出即登记（新转股价+生效日），云端每天检查，
     到期生效日自动把 CP_SNAPSHOT 切到新价（计算口径与市场一致）；pending 原样写入
     data.json，页面下修表自动显示「⏳待生效」备注、生效日起自动切换转股价/触发价并重算溢价
v6 新增（v9 包）：
  9)  下修计数进度 revise_count：抓正股近 30 个交易日未复权日线，统计收盘价低于修正触发价
      （转股价×条款比例）的天数 → data.json，页面显示 N/15
  10) 条款比例表 TRIG_RATIO（聚源 2026-12-01 核对）：温氏90%、中特/希望2/牧原/帝欧80%、其余85%；计数均 15/30
  11) convStart 转股起始日（数据中心多字段候选）、cpCloud 数据中心转股价（页面漂移警示）、
      last_revise PENDING 生效当日自动记录
v9 新增（v15 包）：清单外置——同目录 bonds.json 存在且非空时，BONDS/CP_SNAPSHOT/TRIG_RATIO 全部以它为准
  （页面「＋添加/删除 → 同步到云端」自动维护），读不到才用内置快照
v8 新增（v11 包）：kline 同一次抓取附带强赎计数 over（≥转股价×130% 天数），供强赎监控页使用
v7 新增（v10 包）：
  12) 剩余规模 remainSize：数据中心 REMAIN_SIZE 多候选字段抓取，自动归一为亿元写入 data.json，
      页面临期页「剩余规模」列显示并标注「云」（转股会导致存量减少，每日跟踪有意义）
v11 新增（v18/v19 包）：转股价自动对账
  13) cp_drift：每日比对 bonds.json 的 cp 与东财 CONV_PRICE。仅在「近 14 天该券有下修类公告」时
      才自动采信云端新价参与溢价/触发价计算；无公告只登记漂移，避免东财脏值污染条款
  14) pending_hints：近 14 天下修类公告整理成待核对清单，标题含「调整为/修正为 X 元」的直接给建议新价
v12 新增（v19.1 包）：条款自动解析，用户不用手抄
  15) expire 到期日：东财 EXPIRE_DATE（多候选+模糊兜底）→ 页面剩余年限/临期天数自动补齐并参与排序
  16) ratingCloud 债项评级：东财 RATING → 页面只补「待核/空白」，已按聚源核对的评级不覆盖（显示带「云」角标）
  17) issueSize 发行规模：REMAIN_SIZE 为空的券用 ISSUE_SIZE 兜底（口径为发行量，未扣已转股，页面标「发」）
  18) terms_fields：把东财行里含 DATE/RATING 的字段名与样本值写进 data.json，接口改名时可立刻定位
v13 新增（v19.7 包）：行情与正股代码解耦 + 成交额 + 下一付息日
  19) ★修根因★ 正股代码为空的券不再被整只剔除。v12 的 load_bonds_cfg 用 `if code and sc` 过滤，
      bonds.json 里缺正股代码的券（三房/三角/宏图/绿茵/晶能/长海/新乳）根本没进 BONDS，
      云端一行数据都不产出 → 页面「待核·无行情」的真因。现在：只要 code 就进清单，
      转债行情（价/涨跌幅/成交额）照抓；只有依赖正股的三件事降级跳过：
        · 公告检索（改用转债单代码，仍能抓转债自身公告）
        · K线下修/强赎计数（没有正股收盘价可数）
        · 溢价自算（没有正股价 → 不写 selfcalc，页面保留快照值，不编数）
      缺失正股代码的券会在日志里逐只列出，方便回页面「🔍 补全缺失条款」或发助手用聚源补
  20) amount 成交额：ulist 的 f6（元）/ 腾讯的 a[37]（万元）统一归一为亿元写 cb[].amount
      → 页面「成交额」列不再显示 0.00，首页成交额合计也更接近真实
  21) np 下一付息日：直接用 em_premium 已经拉到的 RPT_BOND_CB_LIST 行解析（不额外请求），
      多候选字段 + 关键字模糊兜底，规整为「今天之后最近一个付息日」，最后一年与到期合并的用到期日
      → 写 cb[].np（YYYY-MM-DD）；页面取值优先级 聚源核 > 本字段(云) > 规则推算(推)，
        两者不一致时页面标 ⚠云 供人工复核。抓不到就整个字段不写，绝不编数
  22) np_fields / np_field 探针：把东财行里含 PAY/INTEREST/COUPON/DIVIDEND 的字段名+样本值
      与实际命中的字段名写进 data.json，接口改名时可立刻定位（同 v12 的 terms_fields 思路）
输出 data.json，页面打开时自动加载。
"""
import io, re, json, time, datetime, requests

TZ = datetime.timezone(datetime.timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
      "Referer": "https://quote.eastmoney.com/"}

# (转债代码, 转债名, 正股代码, 正股名)
BONDS = [
    ("118077", "莱特转债", "688150", "莱特光电"),
    ("127056", "中特转债", "000708", "中信特钢"),
    ("127040", "国泰转债", "002091", "江苏国泰"),
    ("127049", "希望转2", "000876", "新希望"),
    ("127047", "帝欧转债", "002798", "帝欧水华"),
    ("127050", "麒麟转债", "002984", "森麒麟"),
    ("127045", "牧原转债", "002714", "牧原股份"),
    ("113691", "和邦转债", "603077", "和邦生物"),
    ("123107", "温氏转债", "300498", "温氏股份"),
    ("118076", "先锋转债", "688605", "先锋精科"),
    ("113058", "友发转债", "601686", "友发集团"),
    ("127061", "美锦转债", "000723", "美锦能源"),
    ("118070", "南芯转债", "688484", "南芯科技"),
    ("113701", "祥和转债", "603500", "祥和实业"),   # v14：2026-12-01 应要求纳入，聚源核对
]
# v3.5 转股价条款快照（2026-11-27 核对 / 11-30 补温氏 16.09）：自算溢价优先用它，防数据中心过期转股价
CP_SNAPSHOT = {
    "118077": 44.62, "127056": 13.69, "127040": 7.15, "127049": 10.13,
    "127047": 5.10,  "127050": 13.32, "127045": 43.32, "113691": 2.00,
    "123107": 16.09, "118076": 86.40, "113058": 4.48,  "127061": 3.47,
    "118070": 43.71, "113701": 13.37,
}

# v8 待生效登记：下修/除权调息公告一出即在此登记，生效日前溢价仍按旧价算（与市场口径一致），
# 到 from 日起本脚本与页面自动切换新转股价。登记由助手维护（核对公告原文+聚源后写入）。
# 示例（南芯若公告下修至 37.20、12-10 生效、修正触发价按 85% 条款 31.62）：
#   PENDING = {"118070": {"cp": 37.20, "trigger": 31.62, "from": "2026-12-10", "note": "12-05 公告下修"}}
PENDING = {}

# v6 下修条款（聚源 2026-12-01 逐只核对）：修正触发比例（未列出者 85%）；计数机制全部 15/30
TRIG_RATIO = {"127056": 0.80, "127049": 0.80, "127045": 0.80, "127047": 0.80, "123107": 0.90}

NOSC = []   # v13：正股代码缺失的券（只抓转债行情，公告/计数/自算溢价降级跳过），main 结束时打印

def load_bonds_cfg():
    """v9：监控清单以仓库 bonds.json 为准（页面自助增删+同步维护）；读不到/为空则用内置快照
       v13：过滤条件由 `code and sc` 改为 `code` —— 缺正股代码不再整只剔除，改为只跳过依赖正股的环节"""
    global BONDS, CP_SNAPSHOT, TRIG_RATIO, NOSC
    try:
        with io.open("bonds.json", encoding="utf-8") as fh: cfg = json.load(fh)
    except FileNotFoundError:
        print("bonds.json not found -> 内置清单"); return
    except Exception as e:
        print("bonds.json parse fail: %s -> 内置清单" % e); return
    bs = cfg.get("bonds") or []
    nb = [(str(b.get("code")), b.get("name") or "", str(b.get("sc") or ""), b.get("sn") or "")
          for b in bs if b.get("code")]
    if not nb:
        print("bonds.json empty -> 内置清单"); return
    BONDS = nb
    CP_SNAPSHOT = {str(b["code"]): float(b["cp"]) for b in bs if b.get("cp")}
    TRIG_RATIO = {str(b["code"]): float(b["trig"]) for b in bs if b.get("trig")}
    NOSC = [b[0] for b in nb if not b[2]]
    print("bonds.json loaded: %d 只（其中正股代码缺失 %d 只）" % (len(BONDS), len(NOSC)))
    if NOSC:
        print("⚠ 缺正股代码，本轮仅抓转债行情（公告/溢价/计数跳过）：%s" % " ".join(NOSC))

load_bonds_cfg()
REVISE_REQ, REVISE_WIN = 15, 30

ANN_KW = re.compile(r"赎回|下修|向下修正|价格修正|转股价|回售|评级|付息|兑付|到期|摘牌|募集资金改变用途")
ANN_DAYS = 14
# v4 公告类型分类（顺序即优先级；"不赎回"归赎回类，否定语义由页面端识别）
ANN_TYPES = [
    ("下修", re.compile(r"下修|向下修正|转股价格修正|修正转股价格")),
    ("赎回", re.compile(r"赎回")),
    ("回售", re.compile(r"回售")),
    ("评级", re.compile(r"评级|跟踪")),
]
def ann_type(title):
    for name, pat in ANN_TYPES:
        if pat.search(title):
            return name
    return "兑付"

def b_secid(code):  return ("1." if code.startswith(("11", "13")) else "0.") + code
def s_secid(code):  return ("1." if code[0] == "6" else "0.") + code

def em_quotes():
    """v13：secids = 全部转债 + 有正股代码的正股；fields 增加 f6（成交额，单位元）"""
    ids = [b_secid(b[0]) for b in BONDS] + [s_secid(b[2]) for b in BONDS if b[2]]
    url = "https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&fields=f2,f3,f6,f12&secids=" + ",".join(ids)
    j = requests.get(url, headers=UA, timeout=15).json()
    diff = (j.get("data") or {}).get("diff") or []
    if isinstance(diff, dict): diff = list(diff.values())
    out = {}
    for o in diff:
        try:
            p, g = float(o["f2"]), float(o["f3"])
        except (TypeError, ValueError, KeyError):
            continue
        amt = None   # v13：成交额 元 → 亿元
        try:
            a = float(o.get("f6"))
            if a > 0: amt = round(a / 1e8, 4)
        except (TypeError, ValueError):
            pass
        out[str(o["f12"])] = {"p": p, "chg": g, "amt": amt}
    if not out: raise RuntimeError("em empty")
    return out

def tx_quotes():
    qs = ",".join([("sh" if b[0].startswith("11") else "sz") + b[0] for b in BONDS] +
                  [("sh" if b[2][0] == "6" else "sz") + b[2] for b in BONDS if b[2]])   # v13：跳过空正股代码
    r = requests.get("https://qt.gtimg.cn/q=" + qs, headers=UA, timeout=15)
    r.encoding = "gbk"
    out = {}
    for m in re.finditer(r'v_(?:sh|sz)(\d{6})="([^"]*)"', r.text):
        a = m.group(2).split("~")
        try:
            rec = {"p": float(a[3]), "chg": float(a[32]), "amt": None}
            amt = float(a[37]) if len(a) > 37 else 0.0        # v13：腾讯成交额单位=万元 → 亿元
            if amt > 0: rec["amt"] = round(amt / 1e4, 4)
            out[m.group(1)] = rec
        except (ValueError, IndexError): pass
    if not out: raise RuntimeError("tx empty")
    return out

def em_kline_below(secid, trig, trig130=None):
    """v6：近 REVISE_WIN 个交易日正股未复权收盘价低于修正触发价的天数（失败返回 None）
    v8：trig130 传入时同时统计 收盘价≥转股价×130% 的天数 → over 字段（强赎计数）"""
    try:
        url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
        params = {"secid": secid, "klt": "101", "fqt": "0", "lmt": str(REVISE_WIN + 5),
                  "end": "20500101", "fields1": "f1,f2,f3,f4,f5", "fields2": "f51,f53"}
        j = requests.get(url, params=params, headers=UA, timeout=15).json()
        kl = ((j.get("data") or {}).get("klines")) or []
        closes = []
        for it in kl:
            try: closes.append(float(it.split(",")[1]))
            except (ValueError, IndexError): pass
        if not closes: return None
        closes = closes[-REVISE_WIN:]
        out = {"d": sum(1 for c in closes if c < trig), "n": len(closes),
               "req": REVISE_REQ, "win": REVISE_WIN}
        if trig130:
            out["over"] = sum(1 for c in closes if c >= trig130)   # v8：强赎计数（≥130%触发价天数）
        return out
    except Exception as e:
        print("kline fail %s: %s" % (secid, e))
        return None

DATE_RE = re.compile(r"^20\d{2}-\d{2}-\d{2}")
RATE_RE = re.compile(r"^[A-C]{1,3}[+-]?$")
TERMS_PROBE = {}   # v12：把东财行里所有含 DATE/RATING 的字段名+样本值记进 data.json，字段改名时一眼可见
NP_PROBE = {}      # v13：把东财行里含 PAY/INTEREST/COUPON/DIVIDEND 的字段名+样本值记进 data.json
NP_HITS = set()    # v13：本轮实际用来取到付息日的字段名
NP_SUSPECT = {}    # v13：字段有值但与到期日同月同日对不上 → 判为可疑（如 PAY_DAY 实为缴款日），不写入、只记进 data.json
# v13 下一付息日候选字段（东财各版本报表字段名不统一，逐个试；值必须形如 YYYY-MM-DD 才采纳）
NP_DATE_KEYS = ("NEXT_INTEREST_DATE", "NEXT_PAY_DATE", "INTEREST_PAY_DATE", "PAY_DATE",
                "PAY_DAY", "INTEREST_DATE", "ASSIGN_DATE", "NEXT_DIVIDEND_DATE",
                "INT_PAY_DATE", "PLAN_PAY_DATE", "PAY_INTEREST_DATE")
NP_FUZZY = re.compile(r"PAY|INTEREST|INTENREST|INTEN|COUPON|DIVIDEND|ASSIGN")

def next_payday(val, expire=None, today=None):
    """v13：把东财给的付息日规整为「今天之后最近一个」。
       · 东财部分字段给的是本年度付息日（可能已过）→ 按同月同日逐年向后滚动
       · 滚动结果超过到期日 → 用到期日（最后一年付息与到期赎回合并支付，与聚源口径一致）
       · 无法解析 / 无未来付息日 → None（不编数）"""
    m = str(val or "")[:10]
    if not DATE_RE.match(m): return None
    today = today or datetime.datetime.now(TZ).date()
    mmdd, y = m[5:], int(m[:4])
    if expire and not DATE_RE.match(str(expire)[:10]): expire = None
    exp = str(expire)[:10] if expire else None
    for k in range(y - 10, y + 2):
        cand = "%04d-%s" % (k, mmdd)
        try:
            d = datetime.date.fromisoformat(cand)      # 挡掉 02-30 这类非法日期
        except ValueError:
            continue
        if d >= today:
            if exp and cand > exp:
                return exp if exp >= today.isoformat() else None
            return cand
    return None

def _d(s):  return datetime.date.fromisoformat(s)

def pick_np(row, expire):
    """v13：从 RPT_BOND_CB_LIST 行里取下一付息日 → (日期 or None, 命中字段名)
       防脏字段：可转债合同付息日＝起息日每年对应日，而到期日＝起息日＋整年，
       所以「付息日与到期日必然同月同日」（已用清单内 11 只聚源已核券回测 11/11 一致）。
       东财 PAY_DAY 一类字段存在「缴款日」歧义，故：解析出的日期必须与「到期日同月同日」基准
       相差 ≤3 天（容忍节假日顺延）才采纳；对不上只记入 np_suspect 供人工核对，不写 data.json。"""
    ref = next_payday(expire, expire) if expire else None     # 基准：到期日同月同日滚动到今日之后
    cands = []
    for k in NP_DATE_KEYS:
        v = row.get(k)
        if v not in (None, "", "--"): cands.append((k, str(v)))
    for k, v in row.items():                                   # 模糊兜底：字段名含付息语义 + 值是日期
        if k in dict(cands) or not isinstance(v, str): continue
        if not DATE_RE.match(v[:10]): continue
        if not NP_FUZZY.search(k.upper()): continue
        cands.append((k, v))
    for k, v in cands:
        got = next_payday(v, expire)
        if not got: continue
        if ref is None:
            return got, k + "(无到期日校验)"                    # 清单没到期日时只能按字段采信，字段名会带标记
        if abs((_d(got) - _d(ref)).days) <= 3:
            return got, k
        NP_SUSPECT.setdefault(str(row.get("SECURITY_CODE", "")), []).append(
            {"field": k, "raw": str(v)[:22], "rolled": got, "ref": ref})
    return None, ""

def parse_terms(row):
    """v12 条款解析：到期日 + 债项评级。字段名多候选，再用关键字模糊兜底（东财报表字段偶有改名）
       注意 DELIST_DATE 是摘牌日（≈到期日），只作最后兜底"""
    ex = None
    for k in ("EXPIRE_DATE", "EXPIRY_DATE", "MATURITY_DATE", "DATE_END", "EXPIRE_TIME", "DELIST_DATE"):
        v = row.get(k)
        if v and DATE_RE.match(str(v)): ex = str(v)[:10]; break
    if ex is None:
        for k, v in row.items():
            if isinstance(v, str) and DATE_RE.match(v) and re.search(r"EXPIRE|MATUR|DEADLINE|END_DATE", k):
                ex = v[:10]; break
    rt = None
    for k in ("RATING", "BOND_RATING", "CREDIT_RATING", "BOND_CREDIT_RATING", "ISSUER_RATING"):
        v = row.get(k)
        if isinstance(v, str) and RATE_RE.match(v.strip()): rt = v.strip(); break
    if rt is None:
        for k, v in row.items():
            if "RATING" in k and isinstance(v, str) and RATE_RE.match(v.strip()): rt = v.strip(); break
    return ex, rt

def em_premium():
    """数据中心可转债表：转股价 + （备用）转股价值/溢价率，字段名多候选防御"""
    codes = ",".join('"%s"' % b[0] for b in BONDS)
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    params = {"reportName": "RPT_BOND_CB_LIST", "columns": "ALL",
              "pageSize": "500", "pageNumber": "1", "source": "WEB", "client": "WEB",
              "filter": '(SECURITY_CODE in (%s))' % codes}
    j = requests.get(url, params=params, headers=UA, timeout=20).json()
    rows = ((j.get("result") or {}).get("data")) or []
    out = {}
    for row in rows:
        code = str(row.get("SECURITY_CODE", ""))
        def pick(*keys):
            for k in keys:
                v = row.get(k)
                if v is not None:
                    try: return float(v)
                    except (TypeError, ValueError): pass
            return None
        cp = pick("CONV_PRICE", "TRANSFER_PRICE", "CONVERT_PRICE")
        cv = pick("TRANSFER_VALUE", "CONV_VALUE", "TRANSFER_VALUE_NEW")
        pr = pick("CONV_PREMIUM_RATIO", "TRANSFER_PREMIUM_RATIO", "CONVERT_PREMIUM_RATIO", "PREMIUM_RATIO")
        bp = pick("PURE_BOND_PREMIUM_RATIO", "PURE_BOND_PREMIUM", "PURE_DEBT_PREMIUM_RATIO", "BOND_PREMIUM_RATIO")
        cs = None
        for k in ("CONV_START_DATE", "CONVERT_START_DATE", "START_CONV_DATE", "CONVERT_DATE", "TRANSFER_START_DATE"):
            v = row.get(k)
            if v:
                cs = str(v)[:10]; break
        rs = None   # v10：剩余规模，单位自适应（元/万元/亿），异常值丢弃
        for k in ("REMAIN_SIZE", "RESIDUAL_SIZE", "REST_SIZE", "REMAIN_SCALE"):
            v = row.get(k)
            if v is None: continue
            try: rs = float(v)
            except (TypeError, ValueError): continue
            if rs > 1e8: rs = rs / 1e8
            elif rs > 1e4: rs = rs / 1e4
            rs = round(rs, 4) if 0 < rs < 2000 else None
            break
        ish = None   # v12b：发行规模兜底。东财 REMAIN_SIZE 对部分券为空，先用发行规模顶上（页面标「发」，未扣已转股）
        for k in ("ISSUE_SIZE", "ISSUE_AMOUNT", "REAL_ISSUE_SIZE", "ACT_ISSUE_SIZE"):
            v = row.get(k)
            if v is None: continue
            try: ish = float(v)
            except (TypeError, ValueError): continue
            if ish > 1e8: ish = ish / 1e8
            elif ish > 1e4: ish = ish / 1e4
            ish = round(ish, 4) if 0 < ish < 2000 else None
            break
        if pr is not None and not (-90 <= pr <= 500): pr = None   # 明显异常值丢弃
        if bp is not None and not (-90 <= bp <= 900): bp = None
        ex, rt = parse_terms(row)                                # v12：到期日 / 评级（补 bonds.json 缺项）
        npx, npk = pick_np(row, ex)                              # v13：下一付息日（复用同一行，不额外请求）
        if npk: NP_HITS.add(npk)
        if not TERMS_PROBE and row:
            TERMS_PROBE.update({k: str(v)[:22] for k, v in sorted(row.items())
                                if re.search(r"DATE|RATING|EXPIRE|MATUR", k)})
        if not NP_PROBE and row:                                 # v13：付息日字段探针
            NP_PROBE.update({k: str(v)[:22] for k, v in sorted(row.items())
                             if NP_FUZZY.search(k.upper())})
        if code and (cp is not None or cv is not None or pr is not None or bp is not None or cs is not None
                     or rs is not None or ex or rt or npx):
            out[code] = {"convPrice": cp, "convValue": cv, "premium": pr, "bp": bp, "convStart": cs,
                         "remainSize": rs, "issueSize": ish, "expire": ex, "rating": rt, "np": npx}
    return out

def em_ann():
    out, seen = [], set()
    today = datetime.datetime.now(TZ).date()
    for bcode, bname, scode, sname in BONDS:
        try:
            lst = ",".join([x for x in (scode, bcode) if x])   # v13：无正股代码时只用转债代码，不再拼出 ",110092"
            j = requests.get("https://np-anotice-stock.eastmoney.com/api/security/ann",
                             params={"sr": "-1", "page_size": "50", "page_index": "1",
                                     "ann_type": "A", "client_source": "web",
                                     "stock_list": lst,         # v4 双代码
                                     "f_node": "0", "s_node": "0"},
                             headers=UA, timeout=15).json()
            items = (j.get("data") or {}).get("list") or []
            for it in items:
                title = (it.get("title") or "").strip()
                if not title or not ANN_KW.search(title): continue
                d = (it.get("notice_date") or it.get("showtime") or "")[:10]
                try: dt = datetime.date.fromisoformat(d)
                except ValueError: continue
                if (today - dt).days > ANN_DAYS: continue
                art = it.get("art_code") or ""
                key = art or title
                if key in seen: continue
                seen.add(key)
                out.append({"code": bcode, "bond": bname, "stock": sname,
                            "title": title, "date": d, "type": ann_type(title),
                            "url": "https://data.eastmoney.com/notices/detail/%s/%s.html" % (bcode, art)})
            if not items: print("ann empty %s/%s" % (scode, bcode))   # v4：空返回日志，定位 IP 拦截
        except Exception as e:
            print("ann fail %s: %s" % (scode, e))
        time.sleep(0.4)
    out.sort(key=lambda x: x["date"], reverse=True)
    return out[:40]

def em_ann_search():
    """v4 兜底：东财站内搜索接口（CDN 分发，Actions 海外 IP 通常可用），按转债名精确匹配"""
    out, seen = [], set()
    today = datetime.datetime.now(TZ).date()
    for bcode, bname, scode, sname in BONDS:
        try:
            param = {"uid": "", "keyword": '"%s"' % bname, "type": ["cmsArticleWebOld"],
                     "client": "web", "clientType": "web", "clientVersion": "curr",
                     "param": {"cmsArticleWebOld": {"searchScope": "default", "sort": "time",
                                                    "pageIndex": 1, "pageSize": 20}}}
            j = requests.get("https://search-api-web.eastmoney.com/search/jsonp",
                             params={"cb": "", "param": json.dumps(param, ensure_ascii=False),
                                     "_": int(time.time() * 1000)},
                             headers=UA, timeout=15).json()
            for a in (j.get("result") or {}).get("cmsArticleWebOld") or []:
                title = re.sub(r"<[^>]*>", "", a.get("title") or "").strip()
                if not title or bname not in title: continue
                if not ANN_KW.search(title): continue
                d = (a.get("date") or "")[:10]
                try: dt = datetime.date.fromisoformat(d)
                except ValueError: continue
                if (today - dt).days > ANN_DAYS: continue
                key = title + d
                if key in seen: continue
                seen.add(key)
                out.append({"code": bcode, "bond": bname, "stock": sname,
                            "title": title, "date": d, "type": ann_type(title),
                            "url": a.get("url") or ("https://so.eastmoney.com/web/s?keyword=" + title)})
        except Exception as e:
            print("ann-search fail %s: %s" % (bname, e))
        time.sleep(0.3)
    out.sort(key=lambda x: x["date"], reverse=True)
    return out[:40]

DRIFT = {}   # v11：转股价漂移台账（清单价 vs 云端价）
REV_NUM = re.compile(r"(?:调整为|修正为|下调至|调整至|变更为|下修至)\s*([0-9]+\.?[0-9]*)\s*元")

def pick_cp(code, snap, cloud, anns):
    """v11 转股价裁决：
       · 云端没抓到 -> 用清单快照
       · 清单没核对(cp=0) -> 用云端（东财）价，页面标「待核」
       · 两边一致(≤0.5%) -> 用清单快照（防东财脏值）
       · 两边不一致：近 14 天该券有「下修/修正转股价」公告 -> 采信云端新价（这才是刚下修的情形）
                     没有公告 -> 保留清单价，只登记漂移，等人工核对"""
    if not cloud: return snap
    if not snap: return cloud
    if abs(float(cloud) - float(snap)) / float(snap) <= 0.005: return snap
    hit = [a for a in (anns or []) if str(a.get("code")) == str(code) and a.get("type") == "下修"]
    if hit:
        DRIFT[str(code)] = {"from": float(snap), "to": float(cloud),
                            "why": "近14天有下修公告，计算已自动采信云端新价",
                            "ann": (hit[0].get("title") or "")[:70], "date": hit[0].get("date")}
        return cloud
    DRIFT[str(code)] = {"from": float(snap), "to": float(cloud),
                        "why": "云端价≠清单价，但近14天未见下修公告，暂按清单价计算",
                        "ann": "", "date": ""}
    return snap

def pending_hints(anns):
    """v11：把近 14 天「下修」类公告整理成待核对清单；标题里带明确新价的直接给建议值"""
    out = {}
    for a in anns or []:
        if a.get("type") != "下修": continue
        m = REV_NUM.search(a.get("title") or "")
        code = str(a.get("code"))
        if code in out and not m: continue
        out[code] = {"bond": a.get("bond"), "date": a.get("date"),
                     "title": (a.get("title") or "")[:90],
                     "cp_guess": (float(m.group(1)) if m else None), "url": a.get("url")}
    return out

def main():
    now = datetime.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    today = datetime.datetime.now(TZ).date()
    quotes, src = {}, ""
    try:
        quotes = em_quotes(); src = "东方财富"
    except Exception as e:
        print("EM quotes fail: %s, fallback tencent" % e)
        try:
            quotes = tx_quotes(); src = "腾讯行情(转债+正股)"
        except Exception as e2:
            print("TX quotes fail: %s" % e2)
    prem = {}
    try:
        prem = em_premium()
    except Exception as e:
        print("premium fail: %s" % e)
    try:
        ann = em_ann()
    except Exception as e:
        print("ann fail: %s" % e); ann = []
    if not ann:   # v4：主接口整体空（海外 IP 拦截典型症状）→ 搜索接口兜底
        print("ann main empty, fallback search api")
        try: ann = em_ann_search()
        except Exception as e: print("ann search fail: %s" % e)

    cb, stk, trigs, trigs130, last_rev = [], {}, {}, {}, {}   # v8：trigs130=强赎触发价表
    for bcode, bname, scode, sname in BONDS:
        row = {"code": bcode}
        q = quotes.get(bcode)
        if q:
            row["price"], row["chg"] = q["p"], q["chg"]
            if q.get("amt"): row["amount"] = q["amt"]              # v13：成交额(亿)→页面「成交额」列
        sq = quotes.get(scode) if scode else None                  # v13：无正股代码不查正股行情
        if sq:
            row["stockChg"] = sq["chg"]
            if sq["p"] > 0:
                row["stockPrice"] = sq["p"]
                stk[scode] = {"p": sq["p"], "chg": sq["chg"], "bond": bname}
        p = prem.get(bcode) or {}
        cp = pick_cp(bcode, CP_SNAPSHOT.get(bcode), p.get("convPrice"), ann)   # v11：漂移裁决（有下修公告才采信云端新价）
        pd_ = PENDING.get(bcode)                            # v5/v8：待生效新转股价，到生效日自动切换
        if pd_:
            try:
                if today >= datetime.date.fromisoformat(pd_["from"]) and pd_.get("cp"):
                    cp = float(pd_["cp"])
            except (ValueError, TypeError, KeyError):
                pass
        if pd_:   # v6：生效当日记录 last_revise（供页面「最近一次调整」列）
            try:
                if today >= datetime.date.fromisoformat(pd_["from"]) and pd_.get("cp"):
                    last_rev[bcode] = "%s 自动切换 %s" % (pd_["from"], pd_["cp"])
            except (ValueError, TypeError, KeyError):
                pass
        if cp: trigs[bcode] = round(float(cp) * TRIG_RATIO.get(bcode, 0.85), 2)   # v6：修正触发价
        if cp: trigs130[bcode] = round(float(cp) * 1.3, 2)                        # v8：强赎触发价（13只条款均130%，聚源12-01核对）
        sp, price = row.get("stockPrice"), row.get("price")
        if cp and sp and price:
            cv = 100.0 / cp * sp                      # 自算转股价值 → 溢价率
            row["convValue"] = round(cv, 2)
            row["premium"] = round((price / cv - 1) * 100, 2)
            row["selfcalc"] = 1                       # v3.5：自算标记，页面认此标记才采用
            row["cpUsed"] = round(float(cp), 4)   # v11：本行溢价到底用了哪个转股价，页面可复核
        # v3.5：自算失败时不再回退数据中心溢价字段（"溢价100%"脏值来源），留空由页面保留快照值
        if p.get("bp") is not None: row["bondPrem"] = p["bp"]     # 纯债溢价率（东财估值口径，抓到才写）
        if p.get("convStart"): row["convStart"] = p["convStart"]  # v9：转股起始日（云）
        if p.get("convPrice"): row["cpCloud"] = p["convPrice"]    # v9：数据中心转股价→页面漂移警示
        if p.get("remainSize"): row["remainSize"] = p["remainSize"]   # v10：剩余规模(亿)→临期页
        if p.get("issueSize"): row["issueSize"] = p["issueSize"]  # v12b：发行规模兜底（页面标「发」）
        if p.get("expire"): row["expire"] = p["expire"]                  # v12：到期日→页面剩余天数/临期排序
        if p.get("rating"): row["ratingCloud"] = p["rating"]             # v12：东财债项评级→只补清单空位
        if p.get("np"): row["np"] = p["np"]                              # v13：下一付息日→页面（标「云」，聚源核优先）
        cb.append(row)

    revise_count = {}   # v9：下修计数进度（单只失败不影响整体；v8 起附带 over=强赎计数天数）
    for bcode, bname, scode, sname in BONDS:
        if bcode in trigs and scode:            # v13：缺正股代码无法计数，跳过（不是失败）
            rc = em_kline_below(s_secid(scode), trigs[bcode], trigs130.get(bcode))
            if rc: revise_count[bcode] = rc
        time.sleep(0.15)

    data = {"generated": now, "quote_src": src, "cb": cb, "stk": stk, "ann": ann,
            "event_base": "2026-11-27", "pending": PENDING,
            "revise_count": revise_count, "last_revise": last_rev,
            "cp_drift": DRIFT, "pending_hints": pending_hints(ann),
            "terms_fields": TERMS_PROBE,
            "np_fields": NP_PROBE, "np_field": sorted(NP_HITS), "np_suspect": NP_SUSPECT, "nosc": NOSC}   # v13 探针
    json.dump(data, io.open("data.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    n_amt = sum(1 for r in cb if r.get("amount"))
    n_np = sum(1 for r in cb if r.get("np"))
    print("OK v13 src=%s quotes=%d cb=%d(amt %d) prem=%d np=%d stk=%d ann=%d rc=%d lr=%d nosc=%d%s"
          % (src, len(quotes), len(cb), n_amt, len(prem), n_np, len(stk), len(ann),
             len(revise_count), len(last_rev), len(NOSC),
             (" np_field=" + ",".join(sorted(NP_HITS))) if NP_HITS else " np_field=未命中(看 np_fields)"))

if __name__ == "__main__":
    main()
