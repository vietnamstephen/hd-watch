# -*- coding: utf-8 -*-
"""
NVDA 动态数据抓取：行情（基准=纳斯达克综合指数）/ SEC 监管文件 / 新闻
三条通道互相独立，失败写进 errors，不用占位数字。
"""
import os, re, json, urllib.request
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import yfinance as yf

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
UA = "Mozilla/5.0"
TICKER = "NVDA"
BENCH = "^IXIC"          # 纳斯达克综合指数
CIK = "0001045810"


def now_cn():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")


def save(name, obj):
    os.makedirs(DATA_DIR, exist_ok=True)
    p = os.path.join(DATA_DIR, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return p


def _f(x):
    try:
        v = float(x)
        return None if (v != v or v in (float("inf"), float("-inf"))) else v
    except (TypeError, ValueError):
        return None


def _pct(a, b):
    if _f(a) is None or _f(b) in (None, 0):
        return None
    return round((a / b - 1.0) * 100.0, 2)


def _series_metrics(close, tag):
    c = close.dropna(); n = len(c)
    if n < 30:
        return {"key": tag, "error": "样本不足"}
    last = _f(c.iloc[-1])
    m = {"key": tag, "last": round(last, 2), "last_date": str(c.index[-1])[:10], "bars": n,
         "chg_1w": _pct(last, _f(c.iloc[-6])) if n > 6 else None,
         "chg_1m": _pct(last, _f(c.iloc[-22])) if n > 22 else None,
         "chg_3m": _pct(last, _f(c.iloc[-64])) if n > 64 else None,
         "chg_6m": _pct(last, _f(c.iloc[-127])) if n > 127 else None,
         "chg_1y": _pct(last, _f(c.iloc[-253])) if n > 253 else None}
    tail = c.tail(252); hi, lo = _f(tail.max()), _f(tail.min())
    m.update({"hi52": round(hi, 2), "lo52": round(lo, 2),
              "from_hi52": _pct(last, hi), "from_lo52": _pct(last, lo)})
    r = c.pct_change().dropna()
    if len(r) > 60:
        m["vol_1y"] = round(_f(r.tail(252).std()) * np.sqrt(252) * 100, 1)
        m["vol_60d"] = round(_f(r.tail(60).std()) * np.sqrt(252) * 100, 1)
    peak = tail.cummax(); dd = (tail / peak - 1.0)
    m["mdd_1y"] = round(_f(dd.min()) * 100, 2)
    m["ma20"] = round(_f(tail.tail(20).mean()), 2) if len(tail) >= 20 else None
    m["ma60"] = round(_f(tail.tail(60).mean()), 2) if len(tail) >= 60 else None
    m["ma200"] = round(_f(tail.mean()), 2) if len(tail) >= 200 else None
    if m.get("ma20"): m["vs_ma20"] = _pct(last, m["ma20"])
    if m.get("ma60"): m["vs_ma60"] = _pct(last, m["ma60"])
    if m.get("ma200"): m["vs_ma200"] = _pct(last, m["ma200"])
    return m


def fetch_quote():
    out = {"asof": now_cn(), "ticker": TICKER, "benchmark": BENCH, "errors": []}
    try:
        h = yf.Ticker(TICKER).history(period="2y", auto_adjust=False)
        if h is None or len(h) == 0:
            raise RuntimeError("NVDA 无数据")
        c = h["Close"].dropna()
        m = _series_metrics(c, TICKER)
        m["dates"] = [str(d)[:10] for d in c.index]
        m["close"] = [round(_f(v), 2) for v in c.values]
        out["price"] = m
        # 基本面
        info = yf.Ticker(TICKER).info or {}
        out["fundamentals"] = {k: info.get(k) for k in [
            "shortName", "longName", "sector", "industry", "marketCap", "currentPrice",
            "trailingPE", "forwardPE", "dividendYield", "fiftyTwoWeekHigh", "fiftyTwoWeekLow",
            "targetMeanPrice", "fullTimeEmployees", "beta", "totalRevenue", "grossMargins",
            "operatingMargins", "profitMargins", "revenueGrowth", "earningsGrowth",
            "recommendationKey", "numberOfAnalystOpinions", "fiftyDayAverage",
            "twoHundredDayAverage", "sharesOutstanding"]}
    except Exception as e:
        out["errors"].append("NVDA 行情失败：%s" % e)
    # 基准：纳斯达克
    try:
        hb = yf.Ticker(BENCH).history(period="2y", auto_adjust=False)
        cb = hb["Close"].dropna()
        mb = _series_metrics(cb, BENCH)
        mb["dates"] = [str(d)[:10] for d in cb.index]
        mb["close"] = [round(_f(v), 2) for v in cb.values]
        out["bench"] = mb
    except Exception as e:
        out["errors"].append("纳斯达克基准失败：%s" % e)
    save("nvda_quote.json", out)
    return out


def fetch_peers():
    out = {"asof": "", "errors": [], "series": {}}
    for sym in ["NVDA", "AMD", "AVGO", "INTC", "TSM", "SOXX", "ANT"]:
        try:
            h = yf.Ticker(sym).history(period="5y", auto_adjust=False)
            c = h["Close"].dropna()
            if len(c) == 0:
                continue
            out["series"][sym] = {"dates": [str(d)[:10] for d in c.index],
                                  "close": [round(_f(v), 2) for v in c.values]}
        except Exception as e:
            out["errors"].append("%s 失败：%s" % (sym, e))
    save("nvda_peers.json", out)
    return out


def fetch_history5y():
    out = {"asof": "", "errors": [], "dates": [], "close": []}
    try:
        h = yf.Ticker(TICKER).history(period="5y", auto_adjust=False)
        c = h["Close"].dropna()
        out["asof"] = str(c.index[-1])[:10]
        out["dates"] = [str(d)[:10] for d in c.index]
        out["close"] = [round(_f(v), 2) for v in c.values]
    except Exception as e:
        out["errors"].append("五年行情失败：%s" % e)
    save("nvda_history5y.json", out)
    return out


def fetch_filings():
    out = {"asof": now_cn(), "errors": [], "items": []}
    try:
        req = urllib.request.Request(
            "https://data.sec.gov/submissions/CIK%s.json" % CIK,
            headers={"User-Agent": "research-dashboard contact@example.com"})
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read().decode("utf-8"))
        rec = d.get("filings", {}).get("recent", {})
        forms = rec.get("form", []); dates = rec.get("filingDate", [])
        accs = rec.get("accessionNumber", []); docs = rec.get("primaryDocument", [])
        pds = rec.get("reportDate", [])
        keep = {"10-K", "10-Q", "8-K", "DEF 14A"}
        for i, f in enumerate(forms):
            if f in keep:
                acc = accs[i].replace("-", "")
                url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (
                    int(CIK), acc, docs[i])
                out["items"].append({"form": f, "filed": dates[i], "period": pds[i],
                                     "url": url, "accession": accs[i]})
            if len(out["items"]) >= 24:
                break
    except Exception as e:
        out["errors"].append("SEC 文件失败：%s" % e)
    save("nvda_filings.json", out)
    return out


def fetch_news(limit=20):
    out = {"asof": now_cn(), "errors": [], "items": []}
    # 1) yfinance news
    try:
        n = yf.Ticker(TICKER).news or []
        for x in n:
            c = x.get("content", x)
            out["items"].append({"title": c.get("title") or x.get("title"),
                                 "url": (c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else (x.get("link") or ""),
                                 "publisher": (c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else "",
                                 "date": c.get("pubDate") or ""})
    except Exception as e:
        out["errors"].append("yfinance 新闻失败：%s" % e)
    # 2) Yahoo RSS 回退
    if len(out["items"]) < 5:
        try:
            import xml.etree.ElementTree as ET
            req = urllib.request.Request(
                "https://feeds.finance.yahoo.com/rss/2.0/headline?s=NVDA&region=US&lang=en-US",
                headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                root = ET.fromstring(r.read())
            for it in root.iter("item"):
                t = it.findtext("title"); l = it.findtext("link"); d = it.findtext("pubDate")
                if t:
                    out["items"].append({"title": t, "url": l or "", "publisher": "Yahoo", "date": d or ""})
        except Exception as e:
            out["errors"].append("RSS 回退失败：%s" % e)
    # 去重 + 截断
    seen = set(); items = []
    for x in out["items"]:
        k = (x.get("title") or "").strip().lower()
        if not k or k in seen:
            continue
        seen.add(k); items.append(x)
        if len(items) >= limit:
            break
    out["items"] = items; out["count"] = len(items)
    save("nvda_news.json", out)
    return out


def run():
    r = {}
    r["quote"] = fetch_quote()
    r["history5y"] = fetch_history5y()
    r["peers"] = fetch_peers()
    r["filings"] = fetch_filings()
    r["news"] = fetch_news()
    errs = sum(len(v.get("errors", [])) for v in r.values())
    print("NVDA 抓取完成，错误 %d 条" % errs)
    return r


if __name__ == "__main__":
    run()
