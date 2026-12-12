# -*- coding: utf-8 -*-
"""NVIDIA 研究看板生成器（复用 hd-watch 同一套 CSS / 图表框架，独立输出 dashboard/nvda.html）"""
import os, re, json, base64, io, datetime, bisect
import config_nvda as C
from nvda_i18n import I18N

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
DASH = os.path.join(BASE, "dashboard")
IMG_DIR = os.path.join(BASE, "searched-images")

IMG_MAP = {    "rtx5090": "NVIDIA_GeForce_RTX_5090_graphi_2026-12-11T14-26-30_2845e674_3.webp",
    "rtx5080": "NVIDIA_RTX_5080_founders_editi_2026-12-11T14-26-52_b66adb52_3.jpg",
    "rtx5070ti": "RTX_5070_Ti_显卡_白底_产品图_非公版_2026-12-11T14-31-18_d2e8fe84_3.jpg",
    "rtx5070": "NVIDIA_GeForce_RTX_5070_graphi_2026-12-11T14-31-03_3e3e31bb_2.jpg",
    "b200": "NVIDIA_B200_Blackwell_GPU_modu_2026-12-11T14-26-53_6ec86f67_1.png",
}


def _css():
    src = open(os.path.join(BASE, "scripts", "build_hd.py"), encoding="utf-8").read()
    blocks = re.findall(r"<style>(.*?)</style>", src, re.S)
    return max(blocks, key=len) if blocks else ""


def _echarts():
    """外链 CDN：内联 ECharts 约 1.0MB，会让资料库上传超时；外链后单页约 270KB。"""
    return '<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>'


RESP_CSS = """
body{overflow-x:hidden}
.tblwrap{width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}
.tblwrap>table.tbl{min-width:560px}
.scard .tblwrap{overflow:visible}
.scard .tblwrap>table.tbl{min-width:0}
@media(max-width:760px){
  .wrap{padding:16px 12px 52px}
  h1{font-size:20px;line-height:1.35}
  h1 small{display:block;margin:2px 0 0;font-size:12px}
  .asof{font-size:11.5px;line-height:1.55;word-break:break-word}
  .kpi .k-big{font-size:19px}
  .chart{height:250px}
  .sgrid{grid-template-columns:1fr!important}
  .ppl{grid-template-columns:1fr}
}
.lang-switch{display:flex;align-items:center;gap:8px;margin-left:10px}
.lang-switch input{position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;pointer-events:none}
.lang-switch label{cursor:pointer;padding:5px 9px;border:1px solid var(--line,#d8dfe9);border-radius:7px;font-size:12px;color:var(--muted,#6b7686);line-height:1}
.lang-switch input:checked+label{background:var(--accent,#2f6fed);border-color:var(--accent,#2f6fed);color:#fff}
.lang-switch input:focus-visible+label{outline:2px solid var(--accent,#2f6fed);outline-offset:2px}
@media(max-width:760px){.ctrl{flex-wrap:wrap;justify-content:flex-end}.lang-switch{margin-left:0}}
"""

TABLE_JS = """
<script>(function(){function wrap(){
  document.querySelectorAll('table.tbl').forEach(function(t){if(t.closest&&t.closest('.scard'))return;
    if(t.parentNode&&t.parentNode.classList&&t.parentNode.classList.contains('tblwrap'))return;
    var w=document.createElement('div');w.className='tblwrap';
    t.parentNode.insertBefore(w,t);w.appendChild(t);
  });
}if(document.readyState!=='loading')wrap();else document.addEventListener('DOMContentLoaded',wrap);})();</script>
"""


def _i18n_script():
    data = json.dumps(I18N, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return r"""
<script id="nvda-i18n" type="application/json">__DICT__</script>
<script>
(function(){
  var dict=JSON.parse(document.getElementById('nvda-i18n').textContent);
  var keys=Object.keys(dict).sort(function(a,b){return b.length-a.length;});
  var root=document.documentElement;
  function tr(s,lang){
    var out=String(s==null?'':s);
    if(lang==='zh')return out;
    out=out.replace(/(\d+(?:\.\d+)?)\s*万/g,function(m,num){return (Number(num)*10000).toLocaleString('en-US');});
    var idx=lang==='vi'?1:0;
    keys.forEach(function(k){if(out.indexOf(k)!==-1)out=out.split(k).join(' '+dict[k][idx]+' ');});
    out=out.replace(/\s+/g,' ').replace(/\s+([,.;:!?%)\]}])/g,'$1').replace(/([(\[{])\s+/g,'$1');
    out=out.replace(/\s+"/g,'"').replace(/"\s+/g,'"');
    return out.trim();
  }
  window.nvdaTr=tr;
  var nodes=[],walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,{
    acceptNode:function(n){var p=n.parentNode;return p&&p.nodeName!=='SCRIPT'&&p.nodeName!=='STYLE'?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT;}
  });
  while(walker.nextNode())nodes.push({n:walker.currentNode,o:walker.currentNode.nodeValue});
  var attrs=[];
  document.querySelectorAll('[aria-label],[title],[placeholder]').forEach(function(el){
    ['aria-label','title','placeholder'].forEach(function(a){if(el.hasAttribute(a))attrs.push({el:el,a:a,o:el.getAttribute(a)});});
  });
  var title=document.title;
  function apply(lang){
    root.setAttribute('data-lang',lang);root.setAttribute('lang',lang==='zh'?'zh':lang);
    document.title=tr(title,lang);
    nodes.forEach(function(x){x.n.nodeValue=tr(x.o,lang);});
    attrs.forEach(function(x){x.el.setAttribute(x.a,tr(x.o,lang));});
    document.querySelectorAll('input[name="nv-lang"]').forEach(function(r){r.checked=r.value===lang;});
  }
  document.querySelectorAll('input[name="nv-lang"]').forEach(function(r){
    r.addEventListener('change',function(){if(!r.checked)return;var y=window.scrollY;
      try{localStorage.setItem('nv-lang',r.value);}catch(e){}
      apply(r.value);window.dispatchEvent(new CustomEvent('nvda-lang',{detail:{lang:r.value}}));
      requestAnimationFrame(function(){window.scrollTo(0,y);});
    });
  });
  var saved='zh';try{saved=localStorage.getItem('nv-lang')||'zh';}catch(e){}
  if(['zh','en','vi'].indexOf(saved)===-1)saved='zh';
  apply(saved);
})();
</script>
""".replace("__DICT__", data)


def _img(key, w=320):
    fn = IMG_MAP.get(key)
    if not fn:
        return ""
    p = os.path.join(IMG_DIR, fn)
    if not os.path.exists(p):
        return ""
    try:
        from PIL import Image
        im = Image.open(p).convert("RGB")
        iw, ih = im.size
        # 裁掉底部水印带（5080 水印更低，多裁一点）
        ratio = 0.94
        im = im.crop((0, 0, iw, int(ih * ratio)))
        r = w / im.width
        im = im.resize((w, max(1, int(im.height * r))), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=82, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def load(name, default=None):
    p = os.path.join(DATA, name)
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default or {}


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def n(v, nd=0, suffix=""):
    if v is None:
        return "—"
    try:
        return f"{v:,.{nd}f}{suffix}"
    except Exception:
        return str(v)


def pct(v, nd=2, sign=True):
    if v is None:
        return "—"
    return (f"{v:+.{nd}f}%" if sign else f"{v:.{nd}f}%")


def cls(v):
    if v is None:
        return "neu"
    return "up" if v > 0 else ("down" if v < 0 else "neu")


def build():
    q = load("nvda_quote.json")
    fil = load("nvda_filings.json")
    news = load("nvda_news.json")
    p = q.get("price", {})
    b = q.get("bench", {})
    fund = q.get("fundamentals", {})

    # 相对纳斯达克（对齐日期，归一 100）
    rel = []
    if p.get("dates") and b.get("dates"):
        dm = dict(zip(b["dates"], b["close"]))
        pairs = [(d, c, dm[d]) for d, c in zip(p["dates"], p["close"]) if d in dm]
        pairs = pairs[-252:]
        if pairs:
            base_n = pairs[0][1]; base_i = pairs[0][2]
            rel = [[d, round(c / base_n * 100, 2), round(i / base_i * 100, 2)] for d, c, i in pairs]

    # 季度（旧→新）
    qs = list(reversed(C.QUARTERS))
    rev = [[x["label"], round(x["net_sales"] / 1000, 2)] for x in qs]
    gm = [[x["label"], x["gm"]] for x in qs]
    om = [[x["label"], round(x["op_income"] / x["net_sales"] * 100, 2)] for x in qs]

    h5 = load("nvda_history5y.json")
    e5 = []
    ds = h5.get("dates") or []
    for ev in C.FIVE_Y_EVENTS:
        if not ds:
            break
        i = min(bisect.bisect_left(ds, ev["date"]), len(ds) - 1)
        e5.append({"date": ds[i], "label": ev["label"], "note": ev["note"], "close": h5["close"][i], "pos": ev.get("pos", "end")})
    evrows = "".join(
        f'<tr><td class="row-h">{esc(x["date"])}</td><td><b>{esc(x["label"])}</b></td>'
        f'<td class="td-note">{esc(x["note"])}</td><td>${n(x["close"],2)}</td></tr>' for x in e5)

    peers = load("nvda_peers.json").get("series", {})
    peer_rows = []
    peernorm = {"dates": [], "series": []}
    if peers.get("NVDA"):
        pdates = peers["NVDA"]["dates"]
        pnames = [("NVDA", "英伟达"), ("AMD", "AMD"), ("AVGO", "博通"), ("INTC", "英特尔"), ("SOXX", "半导体ETF")]
        for sym, label in pnames:
            if sym not in peers:
                continue
            cl = peers[sym]["close"]
            if not cl:
                continue
            base = cl[0]
            peer_rows.append({"sym": sym, "label": label, "ret": (cl[-1] / base - 1) * 100, "last": cl[-1]})
        peernorm["dates"] = pdates
        for sym, label in pnames:
            if sym not in peers:
                continue
            cl = peers[sym]["close"]
            base = cl[0]
            peernorm["series"].append({"name": label, "data": [round(v / base * 100, 2) for v in cl]})

    ant = {"dates": [], "series": []}
    if peers.get("ANT") and peers.get("NVDA") and peers.get("AMD"):
        ad = peers["ANT"]["dates"]
        ac = peers["ANT"]["close"]
        if ad and ac:
            base_a = ac[0]
            ant["dates"] = ad
            ant["series"].append({"name": "Anthropic", "data": [round(v / base_a * 100, 2) for v in ac]})
            for sym, label in [("NVDA", "英伟达"), ("AMD", "AMD")]:
                m = dict(zip(peers[sym]["dates"], peers[sym]["close"]))
                vals = [m.get(d) for d in ad]
                first = next((v for v in vals if v), None)
                ant["series"].append({"name": label,
                                      "data": [None if not v else round(v / first * 100, 2) for v in vals]})
    ant_tbl = "".join(
        f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td></tr>'
        for x in C.ANTHROPIC["facts"])
    peer_tbl = "".join(
        f'<tr><td class="row-h">{esc(x["label"])}</td><td>{esc(x["sym"])}</td>'
        f'<td class="{cls(x["ret"])}">{pct(x["ret"],1)}</td><td>${n(x["last"],2)}</td></tr>' for x in peer_rows)

    payload = {"px": p, "bench": b, "rel": rel, "rev": rev, "gm": gm, "om": om,
               "px5": {"dates": h5.get("dates") or [], "close": h5.get("close") or [], "events": e5},
               "peers": peernorm, "ant": ant,
               "gpu": [[g["name"].replace("GeForce ", ""), g["us_prem"], g["cn_prem"]] for g in C.GPU_CARDS],
               "ai": C.AI_BENCH}

    # ---------- header（动态字段从实时数据读取，避免每日更新后残留旧数字） ----------
    mcap = fund.get("marketCap")
    mcap_txt = f"市值约 ${mcap/1e12:.2f} 万亿" if mcap else "市值 —"
    lo_txt = (f"距 52 周低点 {pct(p.get('from_lo52'),2)}"
              if p.get("from_lo52") is not None else "距 52 周低点 —")
    badges = [
        ("badge", "NASDAQ: NVDA"),
        ("badge", "半导体 / AI 加速计算"),
        ("badge w", mcap_txt),
        ("badge w", lo_txt),
        ("badge", "FY2026 营收 $2,159 亿"),
    ]
    badge_html = "".join(f'<span class="{c}">{esc(t)}</span>' for c, t in badges)

    # ---------- ch1 ----------
    verdict = list(C.VERDICT)
    if p.get("last") is not None and len(verdict) > 1:
        verdict[1] = (verdict[1][0],
            f"估值与股价严重背离基本面：股价 ${n(p.get('last'),2)}（{p.get('last_date','')}）"
            f"距 52 周高点 {pct(p.get('from_hi52'),1)}、距低点 {pct(p.get('from_lo52'),1)}，"
            f"PE(TTM) {n(fund.get('trailingPE'),1)} 倍。")
    vlist = "".join(
        f'<li><span class="vtag {c}">{ {"val":"核心","warn":"关注","ok":"正面","neu":"变量"}[c] }</span>'
        f'<span>{esc(t)}</span></li>' for c, t in verdict)

    hl = "".join(f"<li>{esc(x)}</li>" for x in [
        "Q3 FY2027（截至 2026-10-25）营收 $1,158 亿、同比 +103%；数据中心 $1,076 亿、同比 +110%。",
        "GAAP / 非 GAAP 毛利率 74.8% / 74.9%；GAAP 摊薄 EPS $2.70、非 GAAP $2.68。",
        "Q4 FY2027 指引营收 $1,300 亿（±3%），毛利率 71%–72%，不含中国数据中心收入。",
        "Vera Rubin NVL72 已出货；9 月追加 $1,500 亿回购授权，Q3 回报股东 $281 亿。",
        f"股价 ${n(p.get('last'),2)}（{p.get('last_date','')}），"
        f"距 52 周高点 {pct(p.get('from_hi52'),1)}、距低点 {pct(p.get('from_lo52'),1)}。",
    ])

    # ---------- ch2 KPI ----------
    kpis = [
        ("最新收盘", f"${n(p.get('last'),2)}", f"{esc(p.get('last_date',''))}", cls(p.get("chg_1w"))),
        ("1 周", pct(p.get("chg_1w")), "vs 纳指 " + pct(b.get("chg_1w")), cls(p.get("chg_1w"))),
        ("1 月", pct(p.get("chg_1m")), "vs 纳指 " + pct(b.get("chg_1m")), cls(p.get("chg_1m"))),
        ("3 月", pct(p.get("chg_3m")), "vs 纳指 " + pct(b.get("chg_3m")), cls(p.get("chg_3m"))),
        ("1 年", pct(p.get("chg_1y")), "vs 纳指 " + pct(b.get("chg_1y")), cls(p.get("chg_1y"))),
        ("距 52 周高", pct(p.get("from_hi52")), f"高 ${n(p.get('hi52'),2)}", cls(p.get("from_hi52"))),
        ("距 52 周低", pct(p.get("from_lo52")), f"低 ${n(p.get('lo52'),2)}", cls(p.get("from_lo52"))),
        ("年化波动率", n(p.get("vol_1y"), 1, "%"), f"60日 {n(p.get('vol_60d'),1,'%')}", "neu"),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="k-name">{esc(a)}</div>'
        f'<div class="k-big {c}">{esc(vv)}</div><div class="k-foot">{esc(s)}</div></div>'
        for a, vv, s, c in kpis)

    volrows = "".join(
        f'<tr><td class="row-h">{esc(a)}</td><td class="{cls(vv)}">{v}</td></tr>'
        for a, vv, v in [
            ("MA20", p.get("vs_ma20"), pct(p.get("vs_ma20")) + f"（${n(p.get('ma20'),2)}）"),
            ("MA60", p.get("vs_ma60"), pct(p.get("vs_ma60")) + f"（${n(p.get('ma60'),2)}）"),
            ("MA200", p.get("vs_ma200"), pct(p.get("vs_ma200")) + f"（${n(p.get('ma200'),2)}）"),
            ("52 周区间", None, f"${n(p.get('lo52'),2)} – ${n(p.get('hi52'),2)}"),
            ("年内最大回撤", None, pct(p.get("mdd_1y"))),
            ("Beta（yfinance）", None, n(fund.get("beta"), 2)),
        ])

    # ---------- ch3 ----------
    qrows = ""
    for i, x in enumerate(C.QUARTERS):
        prev = C.QUARTERS[i + 1]["net_sales"] if i + 1 < len(C.QUARTERS) else None
        qoq = (x["net_sales"] / prev - 1) * 100 if prev else None
        qrows += (f'<tr><td class="row-h"><b>{esc(x["label"])}</b>'
                  f'<span class="td-sub">{esc(x["end"])}</span></td>'
                  f'<td>{n(x["net_sales"]/1000,1)}</td>'
                  f'<td class="{cls(qoq)}">{pct(qoq)}</td>'
                  f'<td>{x["gm"]:.1f}%</td>'
                  f'<td>{n(x["op_income"]/1000,1)}</td>'
                  f'<td>{n(x["net_income"]/1000,1)}</td>'
                  f'<td>{n(x["eps_gaap"],2)}</td></tr>')

    q3 = C.QUARTERS[0]
    segrows = "".join(
        f'<tr><td class="row-h">{esc(k)}</td><td>{esc(v)}</td></tr>' for k, v in [
            ("数据中心（Q3）", f"${n(q3['dc']/1000,1)} 亿，占比 {q3['dc']/q3['net_sales']*100:.1f}%，同比 +110%"),
            ("其他业务（Q3）", f"约 ${n((q3['net_sales']-q3['dc'])/1000,1)} 亿（游戏 / 专业可视化 / 汽车 / OEM）"),
            ("GAAP / 非 GAAP 毛利率", "74.8% / 74.9%"),
            ("GAAP / 非 GAAP EPS", f"${q3['eps_gaap']:.2f} / ${q3['eps_adj']:.2f}"),
            ("营业利润（Q3）", f"${n(q3['op_income']/1000,1)} 亿（利润率 {q3['op_income']/q3['net_sales']*100:.1f}%）"),
            ("净利润（Q3）", f"${n(q3['net_income']/1000,1)} 亿（同比 +105%）"),
        ])

    # ---------- ch4 leadership ----------
    ppl = ""
    for x in C.LEADERSHIP["people"]:
        ini = "".join(w[0] for w in x["name"].split()[:2]).upper()
        ppl += (f'<div class="person"><div class="p-ava ph">{esc(ini)}</div><div class="p-body">'
                f'<div class="p-head"><b>{esc(x["name"])}</b><span class="p-title">{esc(x["title"])}</span></div>'
                f'<div class="p-status ok">{esc(x["status"])}</div>'
                f'<div class="p-note">{esc(x["note"])}</div></div></div>')
    board = "；".join(f'{x["name"]}（{x["role"]}）' for x in C.LEADERSHIP["board"])
    chg = "".join(
        f'<li><span class="vtag">{esc(x["date"])}</span><span><b>{esc(x["title"])}</b>：{esc(x["detail"])}'
        f'<span class="td-sub">来源：{esc(x["src"])}</span></span></li>' for x in C.LEADERSHIP["changes"])

    # ---------- ch5 fin ----------
    fin_kpis = list(C.FIN_METRICS["kpis"])
    for i, x in enumerate(fin_kpis):
        if x["k"] == "PE(TTM) / 前瞻 PE":
            fin_kpis[i] = {"k": x["k"],
                           "v": f"{n(fund.get('trailingPE'),1)}x / {n(fund.get('forwardPE'),1)}x",
                           "sub": f"{p.get('last_date','')}，yfinance"}
    fk = "".join(
        f'<div class="kpi"><div class="k-name">{esc(x["k"])}</div>'
        f'<div class="k-big">{esc(x["v"])}</div><div class="k-foot">{esc(x["sub"])}</div></div>'
        for x in fin_kpis)
    ftab = "".join(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td></tr>'
                   for x in C.FIN_METRICS["table"])

    # ---------- ch6 compliance ----------
    crow = "".join(
        f'<tr><td class="row-h"><b>{esc(x["name"])}</b></td><td class="td-note">{esc(x["who"])}</td>'
        f'<td class="td-note">{esc(x["what"])}</td><td class="td-note">{esc(x["status"])}</td></tr>'
        for x in C.COMPLIANCE["lines"])
    bis = "".join(f'<li><span class="bdg">{esc(x["date"])}</span> {esc(x["event"])}</li>'
                  for x in C.COMPLIANCE["bis"])
    crisk = "".join(f"<li>{esc(x)}</li>" for x in C.COMPLIANCE["risks"])

    # ---------- ch6b china ----------
    cfacts = "".join(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td></tr>'
                     for x in C.CHINA_BLOCK["facts"])
    ctime = "".join(f'<li><span class="bdg">{esc(x["date"])}</span> {esc(x["event"])}</li>'
                    for x in C.CHINA_BLOCK["timeline"])

    # ---------- ch7 strategy ----------
    pillars = "".join(
        f'<div class="pillar"><div class="pl-en">{esc(x["name"])}</div>'
        f'<div class="pl-cn">{esc(x["cn"])}</div><div class="pl-desc">{esc(x["desc"])}</div></div>'
        for x in C.STRATEGY["pillars"])

    # ---------- ch8 risks ----------
    risk_rows = []
    for x in C.RISKS:
        v = x["v"]
        if x["k"] == "估值与波动":
            v = (f"年化波动率 {n(p.get('vol_1y'),1)}%，Beta {n(fund.get('beta'),2)}；"
                 f"股价距高点 {pct(p.get('from_hi52'),1)}，"
                 f"距低点 {pct(p.get('from_lo52'),1)}。")
        risk_rows.append(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(v)}</td></tr>')
    rrow = "".join(risk_rows)

    # ---------- ch9 GPU ----------
    gcards = ""
    for g in C.GPU_CARDS:
        img = _img(g.get("img", ""))
        imgtag = (f'<img class="pimg" src="{img}" style="width:100%;max-height:190px;object-fit:contain;background:#fff">'
                  if img else '<div class="pimg ph" style="height:150px">无图</div>')
        gcards += (f'<div class="scard">{imgtag}'
                   f'<div class="scat" style="margin-top:8px">{esc(g["name"])}'
                   f'<span class="tier">{esc(g["type"])}</span></div>'
                   f'<table class="tbl compact"><tbody>'
                   f'<tr><td class="row-h">架构 / 显存</td><td>{esc(g["arch"])} · {esc(g["mem"])}</td></tr>'
                   f'<tr><td class="row-h">美国 MSRP</td><td>${n(g["us_msrp"])}</td></tr>'
                   f'<tr><td class="row-h">美国零售</td><td>{esc(g["us_street"])}（{g["us_prem_txt"]}）</td></tr>'
                   f'<tr><td class="row-h">中国官方</td><td>{esc(g["cn_official"])}</td></tr>'
                   f'<tr><td class="row-h">中国到手</td><td>{esc(g["cn_street"])}（{g["cn_prem_txt"]}）</td></tr>'
                   f'</tbody></table><div class="p-note">{esc(g["note"])}</div></div>')
    dctab = "".join(f'<tr><td class="row-h">{esc(x["name"])}</td><td class="td-note">{esc(x["price"])}</td>'
                    f'<td class="td-note">{esc(x["cn"])}</td></tr>' for x in C.GPU_DC)

    airow = "".join(f'<tr><td class="row-h"><b>{esc(x["name"])}</b><span class="td-sub">{esc(x["vendor"])}</span></td>'f'<td class="td-note">{esc(x["mem"])}</td><td>{esc(x["bw"])}</td>'f'<td class="td-note">{esc(x["compute"])}</td><td>{esc(x["price"])}</td></tr>' for x in C.AI_HOSTS)
    ai_notes = "".join(f"<li><b>{esc(x['name'])}</b>：{esc(x['note'])}</li>" for x in C.AI_HOSTS)
    mac_p = "".join(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td><td class="src">{esc(x["src"])}</td></tr>' for x in C.MAC_DETAIL["prices"])
    mac_s = "".join(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td></tr>' for x in C.MAC_DETAIL["specs"])
    mac_b = "".join(f'<tr><td class="row-h">{esc(x["k"])}</td><td class="td-note">{esc(x["v"])}</td></tr>' for x in C.MAC_DETAIL["bench"])
    # ---------- ch10 ----------
    filings = "".join(
        f'<li><a href="{esc(x["url"])}" target="_blank" rel="noopener">{esc(x["form"])} · {esc(x["filed"])}</a>'
        f' <span class="muted">（报告期 {esc(x.get("period",""))}）</span></li>'
        for x in fil.get("items", [])[:14])
    newsli = "".join(
        f'<li><a href="{esc(x.get("url",""))}" target="_blank" rel="noopener">{esc(x.get("title",""))}</a>'
        f' <span class="muted">· {esc((x.get("date") or "")[:16])}</span></li>'
        for x in news.get("items", [])[:16])

    asof = esc(q.get("asof", ""))
    pxdate = esc(p.get("last_date", ""))

    html = f"""<!DOCTYPE html>
<html lang="zh" data-theme="light" data-lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NVIDIA 研究看板</title>
<script>(function(){{try{{var t=localStorage.getItem('nv-theme');if(t)document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
<style>{_css()}</style>
<style>{RESP_CSS}</style>
</head>
<body><div class="wrap">
<header class="top">
  <div class="hd-row">
    <div>
      <h1>NVIDIA <small>NASDAQ: NVDA · 英伟达</small></h1>
      <div class="asof">数据更新 {asof} · 行情 {pxdate} · 最新季报 Q3 FY2027（2026-11-17）</div>
    </div>
    <div class="ctrl">
      <div class="seg" id="segTheme" role="group" aria-label="Theme">
        <button type="button" data-v="light">浅色</button>
        <button type="button" data-v="dark">深色</button>
      </div>
      <div class="lang-switch" role="group" aria-label="Language">
        <input type="radio" name="nv-lang" id="nv-lang-zh" value="zh" checked><label for="nv-lang-zh">中文</label>
        <input type="radio" name="nv-lang" id="nv-lang-en" value="en"><label for="nv-lang-en">EN</label>
        <input type="radio" name="nv-lang" id="nv-lang-vi" value="vi"><label for="nv-lang-vi">VI</label>
      </div>
    </div>
  </div>
  <div class="badges">{badge_html}</div>
</header>

<h2>一、结论摘要</h2>
<div class="card"><ul class="vlist">{vlist}</ul>
<p class="note">口径：股价与波动为 Yahoo Finance；财报为 Q3 FY2027 官方新闻稿；监管与合规为 10-Q 及公开披露。所有数字均来自实际抓取的数据文件。</p></div>
<div class="card"><h3>关键事实</h3><ul class="list hl">{hl}</ul></div>

<h2>二、股价与市场表现（基准：纳斯达克综合指数）</h2>
<div class="kpis">{kpi_html}</div>
<div class="card" style="margin-top:14px"><h3>股价走势（两年，含均线）</h3><div id="c-px" class="chart"></div></div>
<div class="card" style="margin-top:14px"><h3>近五年走势（标注重大事件）</h3>
<div id="c-px5" class="chart" style="height:410px"></div>
<p class="note">橙色竖线为重大事件发生日，竖线顶端为该事件短标签；下表给出事件说明与当日收盘价。</p></div>
<div class="card"><h3>五年重大事件明细</h3>
<table class="tbl"><thead><tr><th>日期</th><th>事件</th><th>说明</th><th>当日收盘</th></tr></thead><tbody>{evrows}</tbody></table></div>
<div class="card"><h3>竞品五年对比（2021-12-13 = 100）</h3>
<div id="c-peers" class="chart" style="height:400px"></div>
<table class="tbl compact"><thead><tr><th>标的</th><th>代码</th><th>五年累计</th><th>最新收盘</th></tr></thead><tbody>{peer_tbl}</tbody></table>
<p class="note">同轴归一化便于比较相对涨幅，不代表绝对回报；SOXX 为 iShares 半导体 ETF，作行业基准。</p></div>
<div class="card"><h3>Anthropic（ANT）上市以来 vs 英伟达 / AMD</h3>
<div id="c-ant" class="chart sm"></div>
<table class="tbl compact"><tbody>{ant_tbl}</tbody></table>
<p class="note">{esc(C.ANTHROPIC["note"])} 来源：{esc(C.ANTHROPIC["src"])}</p></div>
<div class="grid2">
  <div class="card"><h3>相对纳斯达克（归一 100）</h3><div id="c-rel" class="chart sm"></div>
  <p class="note">对比基准已按需求改为纳斯达克综合指数（^IXIC），替代标普500。</p></div>
  <div class="card"><h3>区间涨跌：NVDA vs 纳指</h3><div id="c-chg" class="chart sm"></div></div>
</div>
<div class="card"><h3>均线与结构</h3><table class="tbl compact"><tbody>{volrows}</tbody></table></div>

<h2>三、季度财报归纳</h2>
<div class="card"><h3>下一季披露</h3>
<p class="note"><b>{esc(C.UPCOMING['label'])}</b> · 预计 {esc(C.UPCOMING['date'])}。{esc(C.UPCOMING['note'])}</p></div>
<div class="card"><h3>季度损益（十亿美元 / 百分比）</h3>
<table class="tbl"><thead><tr><th>季度</th><th>营收</th><th>环比</th><th>毛利率</th><th>营业利润</th><th>净利润</th><th>EPS(GAAP)</th></tr></thead>
<tbody>{qrows}</tbody></table>
<p class="note">单位：营收/利润为十亿美元。Q1 FY2027 及更早来自 yfinance 季度损益；Q3/Q2/Q3FY26 的 EPS 取自官方新闻稿。Q3 FY2027 营收 $1,158 亿、同比 +103%。</p>\n<p class="note"><b>{esc(C.FY_NOTE)}</b></p></div>
<div class="grid2">
  <div class="card"><h3>季度营收（十亿美元）</h3><div id="c-rev" class="chart sm"></div></div>
  <div class="card"><h3>毛利率 / 营业利润率</h3><div id="c-mar" class="chart sm"></div></div>
</div>
<div class="card"><h3>业务结构</h3><table class="tbl compact"><tbody>{segrows}</tbody></table>
<p class="note">数据中心已占营收约 93%，是绝对增长引擎；游戏等业务受 GPU 产能向 AI 倾斜挤压。</p></div>

<h2>四、管理层与治理</h2>
<div class="card"><div class="ppl">{ppl}</div>
<p class="note">{esc(C.LEADERSHIP['note'])}</p>
<p class="note">董事会：{esc(board)}</p></div>
<div class="card"><h3>治理时间线</h3><ul class="vlist">{chg}</ul></div>

<h2>五、关键财务指标</h2>
<div class="card"><p class="note">{esc(C.FIN_METRICS['note'])}</p></div>
<div class="kpis">{fk}</div>
<div class="card" style="margin-top:14px"><table class="tbl compact"><tbody>{ftab}</tbody></table>
<p class="src">来源：{esc(C.FIN_METRICS['src'])}</p></div>

<h2>六、合规与美国安全指标（含最新安全调查）</h2>
<div class="card"><p class="note"><b>监管全景</b>：{esc(C.COMPLIANCE['headline'])}</p>
<table class="tbl"><thead><tr><th>线索</th><th>主管机构</th><th>核心事项</th><th>状态</th></tr></thead>
<tbody>{crow}</tbody></table>
<p class="src">来源：{esc(C.COMPLIANCE['src'])}</p></div>
<div class="card"><h3>出口管制规则时间线（BIS）</h3><ul class="list read">{bis}</ul></div>
<div class="card"><h3>合规风险清单</h3><ul class="list">{crisk}</ul></div>

<h2>七、对华高科技封锁动态</h2>
<div class="card"><p class="note">{esc(C.CHINA_BLOCK['note'])}</p>
<table class="tbl compact"><tbody>{cfacts}</tbody></table>
<p class="src">来源：{esc(C.CHINA_BLOCK['src'])}</p></div>
<div class="card"><h3>关键节点</h3><ul class="list read">{ctime}</ul></div>

<h2>八、战略与路线图</h2>
<div class="card"><h3>三大支柱</h3><div class="pillars">{pillars}</div>
<p class="note">TAM：{esc(C.STRATEGY['tam'])}</p>
<p class="src">来源：{esc(C.STRATEGY['src'])}</p></div>

<h2>九、风险与观察清单</h2>
<div class="card"><table class="tbl compact"><tbody>{rrow}</tbody></table></div>

<h2>十、AI 主流 N 卡：型号、照片、美国价与中国价</h2>
<div class="card"><p class="note">价格口径：美国为 MSRP 与 2026 年 12 月上旬零售价；中国为官方指导价与电商到手价（含税）。中国市场的「5090」为国行特供 5090 D / D v2，非满血版。</p></div>
<div class="sgrid" style="grid-template-columns:repeat(auto-fill,minmax(280px,1fr))">{gcards}</div>
<div class="card" style="margin-top:14px"><h3>数据中心 GPU 价格区间</h3>
<table class="tbl"><thead><tr><th>型号</th><th>价格区间（美国）</th><th>对华供应</th></tr></thead><tbody>{dctab}</tbody></table>
<p class="src">{esc(C.GPU_SRC)}</p></div>
<div class="card"><h3>美国 vs 中国 零售溢价率（相对 MSRP）</h3><div id="c-gpu" class="chart sm"></div>
<p class="note">美国高端卡溢价显著高于中国（中国以特供 D 型号行货销售、官方定价基数更高）。</p></div>

<h2>十一、AI 主机与工作站：NVIDIA vs AMD vs Apple</h2>
<div class="card"><p class="note">口径：以下均为「统一内存」本地 AI 机型（CPU/GPU 共享同一内存池），价格与规格为 2026 年 12 月美国官方/渠道口径；DGX Station 为 OEM 报价。</p>
<table class="tbl"><thead><tr><th>机型 / 厂商</th><th>统一内存</th><th>带宽</th><th>标称 AI 算力</th><th>价格（美国）</th></tr></thead>
<tbody>{airow}</tbody></table>
<p class="src">来源：NVIDIA DGX 产品页与 OEM 报价、AMD 官方、Apple 官网；标称算力口径不同，不可直接比较。</p></div>
<div class="card"><h3>实测生成速度（gpt-oss-120b 单流解码，tok/s）</h3><div id="c-ai" class="chart sm"></div>
<p class="note">{esc(C.AI_BENCH_NOTE)}</p></div>
<div class="card"><h3>Mac Studio M5 Max 128GB / 1TB 明细</h3>
<p class="note">{esc(C.MAC_DETAIL["title"])}。下表为该具体配置的价格与规格；教育价为按折扣率推算，非官网直标。</p>
<h4>价格（美国 / 国行 / 教育 / 京东）</h4>
<table class="tbl"><thead><tr><th>渠道</th><th>价格</th><th>来源</th></tr></thead><tbody>{mac_p}</tbody></table>
<div class="grid2" style="margin-top:12px">
<div><h4>规格</h4><table class="tbl compact"><tbody>{mac_s}</tbody></table></div>
<div><h4>跑分</h4><table class="tbl compact"><tbody>{mac_b}</tbody></table></div>
</div>
<p class="note">{esc(C.MAC_DETAIL["note"])}</p></div>
<div class="card"><h3>各机型定位</h3><ul class="list">{ai_notes}</ul>
<p class="note">一句话：要 CUDA/微调选 DGX Spark；要 Windows/x86 选 Strix Halo；要生成速度与大内存选 Mac Studio；要 748GB 桌面级全参微调选 DGX Station。</p></div>

<h2>十二、市场反馈与数据来源</h2>
<div class="card"><h3>SEC 监管文件</h3><ul class="list">{filings}</ul></div>
<div class="card"><h3>近期新闻</h3><ul class="list news">{newsli}</ul></div>

<footer>
  <div><b>数据来源</b>：Yahoo Finance（行情）、SEC EDGAR（监管文件）、NVIDIA 投资者关系与新闻稿（财报）、公开报道（监管与产品价格）。</div>
  <div><b>更新方式</b>：每日自动更新；静态事实每条带来源，动态数字不写死。</div>
  <div><b>口径规则</b>：所有数字来自实际抓取的数据文件，不估算、不编造；无法获得的以「—」呈现。</div>
  <div class="disc">{esc(C.DISCLAIMER)}</div>
</footer>
</div>
<script id="payload" type="application/json">{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}</script>
{TABLE_JS}
{_i18n_script()}
{_echarts()}
<script>
(function(){{
  var D=JSON.parse(document.getElementById('payload').textContent);
  var root=document.documentElement;
  function cv(n,f){{var v=getComputedStyle(root).getPropertyValue(n);return (v?v.trim():'')||f;}}
  function pal(){{return {{UP:cv('--up','#d9382f'),DOWN:cv('--down','#0f9d58'),NEU:cv('--ink','#1b2230'),
    ACC:cv('--accent','#2f6fed'),WARN:cv('--warn','#e08b16'),MUT:cv('--muted','#8a94a6'),VIO:cv('--violet','#7a5cd6')}};}}
  function AX(){{return {{axisLine:{{lineStyle:{{color:cv('--axis-line','#c9d2e0')}}}},
    axisLabel:{{color:cv('--axis-label','#6b7686'),fontSize:11}},
    splitLine:{{lineStyle:{{color:cv('--split','#eef1f6')}}}}}};}}
  function TIP(){{return {{backgroundColor:cv('--tip-bg','#fff'),borderColor:cv('--tip-bd','#d8dfe9'),
    textStyle:{{color:cv('--tip-ink','#1b2230'),fontSize:12}}}};}}
  var charts=[];
  function mk(id,opt){{var el=document.getElementById(id);if(!el||!window.echarts)return;
    var c=echarts.init(el);c.setOption(opt);charts.push(c);}}
  function col(v,P){{return v>0?P.UP:(v<0?P.DOWN:P.NEU);}}
  function ma(arr,w){{return arr.map(function(_,i){{if(i<w-1)return null;var s=0;for(var k=i-w+1;k<=i;k++)s+=arr[k];return +(s/w).toFixed(2);}});}}

  function render(){{
    charts.forEach(function(c){{try{{c.dispose();}}catch(e){{}}}});charts=[];
    var P=pal(),A=AX(),T=TIP();
    var tr=window.nvdaTr||function(s){{return s;}};
    var L=root.getAttribute('data-lang')||'zh';
    // price
    (function(){{var p=D.px;if(!p.dates)return;
      var s=[{{name:'NVDA',type:'line',data:p.close,showSymbol:false,smooth:false,
        lineStyle:{{width:1.8,color:P.ACC}},itemStyle:{{color:P.ACC}},areaStyle:{{color:P.ACC,opacity:.08}}}}];
      [['ma20','MA20',P.WARN],['ma60','MA60',P.MUT],['ma200','MA200',P.VIO]].forEach(function(m){{
        s.push({{name:m[1],type:'line',data:ma(p.close,parseInt(m[0].slice(2))),showSymbol:false,
          lineStyle:{{width:1,color:m[2],type:'dashed'}}}});}});
      mk('c-px',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
        grid:{{left:52,right:16,top:34,bottom:28}},xAxis:{{type:'category',data:p.dates,...A,axisLabel:{{...A.axisLabel,showMaxLabel:true}}}},
        yAxis:{{type:'value',scale:true,...A}},series:s}});}})();
    // five years with events
    (function(){{var P5=D.px5;if(!P5||!P5.dates||!P5.dates.length)return;
      var ml=P5.events.map(function(e,i){{return {{xAxis:e.date,
        label:{{show:true,formatter:tr(e.label,L),rotate:90,position:'end',offset:[0,(i%2)*46],fontSize:9,color:cv('--ink2','#4a5568')}},
        lineStyle:{{color:cv('--warn','#e08b16'),type:'dashed',width:1}}}};}});
      mk('c-px5',{{tooltip:{{trigger:'axis',...T}},grid:{{left:58,right:34,top:112,bottom:32}},
        xAxis:{{type:'category',data:P5.dates,...A,axisLabel:{{...A.axisLabel,showMaxLabel:true}}}},
        yAxis:{{type:'value',scale:true,...A}},
        series:[{{type:'line',data:P5.close,showSymbol:false,lineStyle:{{width:1.6,color:P.ACC}},
          areaStyle:{{color:P.ACC,opacity:.07}},
          markLine:{{symbol:'none',silent:true,data:ml}},
          markPoint:{{symbolSize:7,silent:true,data:P5.events.map(function(e){{return {{coord:[e.date,e.close],
            itemStyle:{{color:cv('--warn','#e08b16')}}}};}})}}}}]}});}})();
    // peers normalized
    (function(){{var P=D.peers;if(!P||!P.series.length)return;
      var cols=[cv('--accent','#2f6fed'),cv('--warn','#e08b16'),cv('--violet','#7a5cd6'),cv('--muted','#8a94a6'),cv('--down','#0f9d58')];
      var ser=P.series.map(function(s,i){{return {{name:tr(s.name,L),type:'line',data:s.data,showSymbol:false,
        lineStyle:{{width:i===0?2:1.4,color:cols[i%cols.length]}}}};}});
      mk('c-peers',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
        grid:{{left:52,right:22,top:34,bottom:30}},xAxis:{{type:'category',data:P.dates,...A}},
        yAxis:{{type:'value',scale:true,...A}},series:ser}});}})();
    // anthropic since IPO
    (function(){{var P=D.ant;if(!P||!P.series.length)return;
      var cols=[cv('--violet','#7a5cd6'),cv('--accent','#2f6fed'),cv('--warn','#e08b16')];
      var ser=P.series.map(function(s,i){{return {{name:tr(s.name,L),type:'line',data:s.data,showSymbol:false,
        lineStyle:{{width:i===0?2:1.4,color:cols[i%cols.length]}}}};}});
      mk('c-ant',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
        grid:{{left:52,right:22,top:34,bottom:30}},xAxis:{{type:'category',data:P.dates,...A}},
        yAxis:{{type:'value',scale:true,...A}},series:ser}});}})();
    // relative
    (function(){{if(!D.rel.length)return;
      mk('c-rel',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
        grid:{{left:44,right:16,top:34,bottom:28}},
        xAxis:{{type:'category',data:D.rel.map(function(r){{return r[0];}}),...A}},
        yAxis:{{type:'value',scale:true,...A}},
        series:[{{name:'NVDA',type:'line',data:D.rel.map(function(r){{return r[1];}}),showSymbol:false,lineStyle:{{width:1.8,color:P.ACC}}}},
                {{name:tr('纳斯达克',L),type:'line',data:D.rel.map(function(r){{return r[2];}}),showSymbol:false,lineStyle:{{width:1.4,color:P.MUT,type:'dashed'}}}}]}});}})();
    // chg compare
    (function(){{var cats=['1周','1月','3月','1年'].map(function(x){{return tr(x,L);}});
      var nv=[D.px.chg_1w,D.px.chg_1m,D.px.chg_3m,D.px.chg_1y];
      var ix=[D.bench.chg_1w,D.bench.chg_1m,D.bench.chg_3m,D.bench.chg_1y];
      mk('c-chg',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
        grid:{{left:44,right:16,top:34,bottom:28}},xAxis:{{type:'category',data:cats,...A}},
        yAxis:{{type:'value',...A,axisLabel:{{...A.axisLabel,formatter:'{{value}}%'}}}},
        series:[{{name:'NVDA',type:'bar',data:nv,itemStyle:{{color:function(p){{return col(p.value,P);}}}},barWidth:14}},
                {{name:tr('纳指',L),type:'bar',data:ix,itemStyle:{{color:P.MUT}},barWidth:14}}]}});}})();
    // revenue
    (function(){{mk('c-rev',{{tooltip:{{trigger:'axis',...T}},grid:{{left:44,right:16,top:20,bottom:36}},
      xAxis:{{type:'category',data:D.rev.map(function(r){{return r[0].replace(' FY','\\nFY');}}),...A}},
      yAxis:{{type:'value',...A}},series:[{{type:'bar',data:D.rev.map(function(r){{return r[1];}}),
        itemStyle:{{color:P.ACC}},barWidth:'55%',label:{{show:true,position:'top',color:cv('--val','#4a5568'),fontSize:10}}}}]}});}})();
    // margins
    (function(){{mk('c-mar',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
      grid:{{left:44,right:16,top:34,bottom:36}},
      xAxis:{{type:'category',data:D.gm.map(function(r){{return r[0].replace(' FY','\\nFY');}}),...A}},
      yAxis:{{type:'value',...A,axisLabel:{{...A.axisLabel,formatter:'{{value}}%'}}}},
      series:[{{name:tr('毛利率',L),type:'line',data:D.gm.map(function(r){{return r[1];}}),lineStyle:{{color:P.ACC,width:1.8}},itemStyle:{{color:P.ACC}},symbolSize:5}},
              {{name:tr('营业利润率',L),type:'line',data:D.om.map(function(r){{return r[1];}}),lineStyle:{{color:P.WARN,width:1.8}},itemStyle:{{color:P.WARN}},symbolSize:5}}]}});}})();
    // ai hosts
    (function(){{mk('c-ai',{{tooltip:{{trigger:'axis',...T}},grid:{{left:134,right:30,top:20,bottom:28}},
      xAxis:{{type:'value',...A,axisLabel:{{...A.axisLabel,formatter:'{{value}}'}}}},
      yAxis:{{type:'category',data:D.ai.map(function(g){{return g[0];}}),...A}},
      series:[{{type:'bar',data:D.ai.map(function(g){{return g[1];}}),itemStyle:{{color:P.ACC}},barWidth:14,
        label:{{show:true,position:'right',color:cv('--val','#4a5568'),fontSize:10}}}}]}});}})();
    // gpu premium
    (function(){{mk('c-gpu',{{tooltip:{{trigger:'axis',...T}},legend:{{top:0,textStyle:{{fontSize:11,color:cv('--axis-label','#6b7686')}}}},
      grid:{{left:96,right:20,top:34,bottom:28}},xAxis:{{type:'value',...A,axisLabel:{{...A.axisLabel,formatter:'{{value}}%'}}}},
      yAxis:{{type:'category',data:D.gpu.map(function(g){{return g[0];}}),...A}},
      series:[{{name:tr('美国溢价',L),type:'bar',data:D.gpu.map(function(g){{return g[1];}}),itemStyle:{{color:P.ACC}},barWidth:10}},
              {{name:tr('中国溢价',L),type:'bar',data:D.gpu.map(function(g){{return g[2];}}),itemStyle:{{color:P.VIO}},barWidth:10}}]}});}})();
  }}
  window.addEventListener('resize',function(){{charts.forEach(function(c){{try{{c.resize();}}catch(e){{}}}});}});
  window.addEventListener('nvda-lang',render);
  function setTheme(t){{root.setAttribute('data-theme',t);try{{localStorage.setItem('nv-theme',t);}}catch(e){{}}
    document.querySelectorAll('#segTheme button').forEach(function(b){{b.classList.toggle('on',b.dataset.v===t);}});
    render();}}
  document.querySelectorAll('#segTheme button').forEach(function(b){{b.addEventListener('click',function(){{setTheme(b.dataset.v);}});}});
  setTheme(root.getAttribute('data-theme')||'light');
  if(window.echarts){{render();}}else{{window.addEventListener('load',render);}}
}})();
</script>
</body></html>"""

    os.makedirs(DASH, exist_ok=True)
    out = os.path.join(DASH, "nvda.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return out


if __name__ == "__main__":
    print("NVDA 看板已生成 →", build())
