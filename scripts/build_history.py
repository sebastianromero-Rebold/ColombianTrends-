"""Regenera data/index.json, history.json, timeline.json y accounts.json a partir de data/reports y data/raw.

history.json es la vista compacta que usa el dashboard para los rankings por semana, mes y año
(y que el agente consulta para reutilizar ids). timeline.json trae una fila por día del calendario para
la línea de tiempo; accounts.json, el histórico de las cuentas de config/cuentas.json."""
import json
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "data" / "reports"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_report import validate  # noqa: E402

RAW = ROOT / "data" / "raw"
KINDS = ("national_trends", "homecenter_trends", "products", "white_goods")
SAMPLE = ("mentions", "authors", "potential_reach")


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def count_sources(day):
    """Cuántas señales recogió el radar ese día por fuente; None si el archivo de esa fuente no existe."""
    signals, chrome, accounts = (load(RAW / day / f"{n}.json") for n in ("signals", "chrome", "accounts"))
    out = {}
    for name in ("TikTok", "Instagram", "Facebook"):
        out[name] = None if chrome is None else sum(p.get("platform") == name for p in chrome.get("posts") or [])
    out["YouTube"] = None if signals is None else len(
        {v.get("url") for vs in (signals.get("youtube") or {}).values()
         if isinstance(vs, list) for v in vs})  # una búsqueda fallida llega como {"error": …}
    out["Google Trends"] = None if signals is None else len(signals.get("google_trends") or [])
    out["X"] = None if signals is None else len(signals.get("x_trends") or [])
    out["Cuentas seguidas"] = None if accounts is None else len(accounts.get("posts") or [])
    return out


def build_timeline(reports):
    """Una fila por día del calendario. `repeated` marca los días en que el reporte arrastró las cifras del
    anterior (mismos totales o ninguna publicación nueva): no son una medición nueva."""
    if not reports:
        return []
    rows, seen, prev = [], set(), None
    day, last = date.fromisoformat(min(reports)), date.fromisoformat(max(reports))
    while day <= last:
        d = day.isoformat()
        day += timedelta(days=1)
        row = {"date": d, "report": d in reports, "sources": count_sources(d)}
        rows.append(row)
        if d not in reports:
            continue
        report = reports[d]
        items = [(k, it) for k in KINDS for it in report.get(k) or []]
        for f in SAMPLE:
            vals = [v for _, it in items if isinstance(v := (it.get("metrics") or {}).get(f), (int, float))]
            row[f] = sum(vals) if vals else None
        urls = {e["url"] for _, it in items for e in it.get("examples") or []}
        row["posts"], row["new_posts"] = len(urls), len(urls - seen)
        totals = tuple(row[f] for f in SAMPLE)
        row["repeated"] = bool(prev) and (row["new_posts"] == 0 or (totals == prev and totals[0] is not None))
        seen |= urls
        prev = totals
        row["nacional"], row["homecenter"] = {}, {}
        for k, it in items:
            scope, g = ("nacional", it.get("topic")) if k == "national_trends" else ("homecenter", it.get("subcategory"))
            row[scope][g or "otro"] = row[scope].get(g or "otro", 0) + it["strength"]
        row["headline"] = report.get("headline", "")
    return rows


def build_accounts():
    cfg = load(ROOT / "config" / "cuentas.json") or {}
    acc = {a["id"]: {**a, "followers": [], "posts": {}} for a in cfg.get("accounts") or []}
    latest = None
    for path in sorted(RAW.glob("*/accounts.json")):
        snap = load(path)
        if not snap:
            continue
        latest = d = path.parent.name
        for a in snap.get("accounts") or []:
            if a.get("id") in acc and a.get("followers") is not None:
                acc[a["id"]]["followers"].append([d, a["followers"]])
        for p in snap.get("posts") or []:
            if p.get("account") in acc and p.get("url"):
                posts = acc[p["account"]]["posts"]
                first = posts.get(p["url"], {}).get("first_seen", d)
                posts[p["url"]] = {**{k: v for k, v in p.items() if k != "account"}, "first_seen": first, "last_seen": d}
    for a in acc.values():
        posts = sorted(a["posts"].values(), key=lambda p: p.get("date") or "", reverse=True)
        likes = [p["likes"] for p in posts if p.get("likes")]
        base = statistics.median(likes) if len(likes) >= 5 else None  # con menos no hay "normal" contra qué comparar
        for p in posts:
            p["vs_median"] = round(p["likes"] / base, 1) if base and p.get("likes") else None
        a["posts"] = posts[:30]
    return {"updated": latest, "accounts": list(acc.values()), "tools": cfg.get("tools") or []}


def main():
    reports = {}
    dates, trends, products = [], [], []
    for path in sorted(REPORTS.glob("*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        errors = validate(report)
        if errors:
            print(f"Omitiendo {path.name}: {len(errors)} errores ({errors[0]})")
            continue
        d = report["date"]
        reports[d] = report
        dates.append({"date": d, "headline": report.get("headline", ""),
                      "counts": {k: len(report.get(k) or []) for k in
                                 ("national_trends", "homecenter_trends", "products", "white_goods",
                                  "recommendations")}})
        for kind, scope in (("national_trends", "nacional"), ("homecenter_trends", "homecenter")):
            for t in report.get(kind) or []:
                trends.append({"date": d, "id": t["id"], "scope": scope, "title": t["title"],
                               "group": t.get("subcategory") if scope == "homecenter" else t.get("topic"),
                               "strength": t["strength"], "momentum": t["momentum"],
                               "platforms": t.get("platforms") or []})
        for kind, line in (("products", "productos"), ("white_goods", "línea blanca")):
            for p in report.get(kind) or []:
                products.append({"date": d, "id": p["id"], "name": p["name"], "group": p.get("subcategory"),
                                 "line": line, "signal": p.get("signal"), "strength": p["strength"],
                                 "momentum": p["momentum"],
                                 "intent": (p.get("purchase_intent") or {}).get("level")})
    out = ROOT / "data"
    (out / "index.json").write_text(json.dumps({"reports": dates[::-1]}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "history.json").write_text(json.dumps({"trends": trends, "products": products}, ensure_ascii=False),
                                      encoding="utf-8")
    timeline = build_timeline(reports)
    (out / "timeline.json").write_text(json.dumps({"days": timeline}, ensure_ascii=False), encoding="utf-8")
    (out / "accounts.json").write_text(json.dumps(build_accounts(), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(timeline)} días en la línea de tiempo, {sum(bool(r.get('repeated')) for r in timeline)} con cifras repetidas")
    print(f"{len(dates)} reportes, {len(trends)} registros de tendencias, {len(products)} de productos")


if __name__ == "__main__":
    main()
