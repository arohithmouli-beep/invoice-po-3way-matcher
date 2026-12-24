import argparse, csv, html, os, sys
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
if os.name == "nt": os.system("")
G, R, Y, C, B, X = "\033[92m", "\033[91m", "\033[93m", "\033[96m", "\033[1m", "\033[0m"
D = lambda v: Decimal(str(v)).quantize(Decimal("0.01"), ROUND_HALF_UP)

def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {r["sku"].strip(): {"v": r.get("vendor","").strip(), "q": Decimal(str(r["qty"])), "p": D(r.get("unit_price","0"))} for r in csv.DictReader(f)}

def match(po, grn, inv, ptol=Decimal("2.0"), qtol=Decimal("0")):
    rows, fails, billed, allowed, over = [], 0, D(0), D(0), D(0)
    print(f"\n{B}{C}SKU        Vendor             PO   GRN   INV     PO Rs    Inv Rs     Var Rs  Status Notes{X}\n" + "-"*98)
    for sku in sorted(set(po)|set(grn)|set(inv)):
        p, g, i, iss = po.get(sku), grn.get(sku), inv.get(sku), []
        ven = (p or i or g or {}).get("v", "Unknown")
        if not p: iss.append("Missing on PO")
        if not g: iss.append("Missing on GRN")
        if not i: iss.append("Missing on Invoice")
        iv = D(i["q"]*i["p"]) if i else D(0); av = va = D(0)
        if p and g and i:
            av = D(min(p["q"], g["q"]) * p["p"]); va = D(iv - av)
            if p["v"] and i["v"] and p["v"].lower() != i["v"].lower(): iss.append(f"Vendor mismatch")
            if i["q"] - g["q"] > qtol: iss.append(f"Over-billed vs GRN ({i['q']-g['q']:+})")
            if i["q"] - p["q"] > qtol: iss.append(f"Over-billed vs PO ({i['q']-p['q']:+})")
            if p["p"] > 0 and abs((i["p"]-p["p"])/p["p"]*100) > ptol: iss.append(f"Price var {((i['p']-p['p'])/p['p']*100):+.2f}%")
            elif p["p"] == 0 and i["p"] != 0: iss.append("Price mismatch")
        st = "PASS" if not iss else "FAIL"
        if st == "FAIL":
            fails += 1
            if va > 0: over += va
        billed += iv; allowed += av
        pq, gq, iq = (f"{p['q']}" if p else "-"), (f"{g['q']}" if g else "-"), (f"{i['q']}" if i else "-")
        pp, ip, vas, nt = (f"{p['p']}" if p else "-"), (f"{i['p']}" if i else "-"), (f"{va:+,.2f}" if p and g and i else "-"), ("; ".join(iss) or "OK")
        print(f"{sku:<10} {ven[:16]:<16} {pq:>4} {gq:>5} {iq:>5} {pp:>9} {ip:>9} {vas:>10}  {(G if st=='PASS' else R)}{B}{st:<6}{X} {nt}")
        rows.append(dict(sku=sku,vendor=ven,po_qty=pq,grn_qty=gq,inv_qty=iq,po_price=pp,inv_price=ip,var_inr=f"{va:.2f}",status=st,notes=nt))
    ok = len(rows)-fails; rate = (ok/len(rows)*100) if rows else 0
    print("-"*98 + f"\n{B}Summary:{X} {G}{ok} PASS{X} | {R}{fails} FAIL{X} ({rate:.0f}%) | Billed: ₹{billed:,.2f} | {Y}Overbilled Caught: ₹{over:,.2f}{X}")
    with open("match_report.csv","w",newline="",encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open("dispute_emails.txt","w",encoding="utf-8") as f:
        for r in [x for x in rows if x["status"]=="FAIL"]:
            f.write(f"Subject: Hold - {r['sku']} ({r['vendor']})\nIssue: {r['notes']} | PO/GRN/Inv: {r['po_qty']}/{r['grn_qty']}/{r['inv_qty']} | Var: Rs.{r['var_inr']}\n\n")
    tr = "".join(f"<tr><td><b>{html.escape(r['sku'])}</b></td><td>{html.escape(r['vendor'])}</td><td>{r['po_qty']}</td><td>{r['grn_qty']}</td><td>{r['inv_qty']}</td><td>₹{r['po_price']}</td><td>₹{r['inv_price']}</td><td>₹{r['var_inr']}</td><td><span class='{r['status'].lower()}'>{r['status']}</span></td><td>{html.escape(r['notes'])}</td></tr>" for r in rows)
    doc = f"""<!doctype html><html><head><meta charset=utf-8><title>3-Way Match Report</title><style>
body{{font-family:Segoe UI,Arial;background:#f4f6f9;padding:28px;color:#0f172a}}.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0}}
.c{{background:#fff;padding:18px;border-radius:10px;box-shadow:0 2px 8px #0001}}.l{{font-size:11px;color:#64748b;text-transform:uppercase}}.v{{font-size:24px;font-weight:700;margin-top:4px}}
table{{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px #0001;font-size:13px}}
th,td{{padding:11px 12px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#f8fafc;color:#475569;font-size:11px;text-transform:uppercase}}
.pass{{background:#dcfce7;color:#166534;padding:3px 9px;border-radius:99px;font-weight:700}}.fail{{background:#fee2e2;color:#991b1b;padding:3px 9px;border-radius:99px;font-weight:700}}
button{{background:#0f172a;color:#fff;border:0;padding:8px 14px;border-radius:6px;cursor:pointer;float:right}}@media print{{button{{display:none}}}}
</style></head><body><button onclick="print()">Print / PDF</button><h2>Invoice &amp; PO 3-Way Match Report</h2><small>{datetime.now():%d %b %Y, %I:%M %p} | Price Tol: {ptol}%</small>
<div class=kpis><div class=c><div class=l>Line Items</div><div class=v>{len(rows)}</div></div><div class=c><div class=l>Approved</div><div class=v style="color:#15803d">{ok} ({rate:.0f}%)</div></div>
<div class=c><div class=l>Blocked</div><div class=v style="color:#b91c1c">{fails}</div></div><div class=c><div class=l>Overbilling Caught</div><div class=v style="color:#b45309">₹{over:,.2f}</div></div></div>
<table><thead><tr><th>SKU</th><th>Vendor</th><th>PO</th><th>GRN</th><th>Inv</th><th>PO ₹</th><th>Inv ₹</th><th>Var ₹</th><th>Status</th><th>Notes</th></tr></thead><tbody>{tr}</tbody></table></body></html>"""
    with open("match_report.html","w",encoding="utf-8") as f: f.write(doc)
    print(f"{C}Saved:{X} match_report.html | match_report.csv | dispute_emails.txt\n")
    return 1 if fails else 0

ap = argparse.ArgumentParser()
ap.add_argument("--po"); ap.add_argument("--grn"); ap.add_argument("--inv")
ap.add_argument("--price-tol", type=Decimal, default=Decimal("2.0"))
ap.add_argument("--qty-tol", type=Decimal, default=Decimal("0"))
a = ap.parse_args()
sys.exit(match(load(a.po), load(a.grn), load(a.inv), a.price_tol, a.qty_tol) if a.po and a.grn and a.inv else match({"SKU-101":{"v":"Sri Sai","q":Decimal(20),"p":D(150)},"SKU-102":{"v":"Sri Sai","q":Decimal(10),"p":D(500)}},{"SKU-101":{"v":"Sri Sai","q":Decimal(20),"p":D(0)},"SKU-102":{"v":"Sri Sai","q":Decimal(8),"p":D(0)}},{"SKU-101":{"v":"Sri Sai","q":Decimal(20),"p":D(150)},"SKU-102":{"v":"Sri Sai","q":Decimal(10),"p":D(520)}}, a.price_tol, a.qty_tol))
