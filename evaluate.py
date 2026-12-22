"""Evaluate synthetic fixtures locally. Each fixture consumes one Gemini call."""

from pathlib import Path
import csv, sys, io, uuid, time
from urllib.error import HTTPError
from types import SimpleNamespace
from decimal import Decimal
from playwright.sync_api import sync_playwright
from core.wsgi import application
from django.conf import settings
from ledger.documents import render, store, extract, scan, local
from ledger.finance import validate
from ledger.imaging import cv2, np, decode, jpeg


def fixture(page, i):
    tamil = (i // 3) % 2 == 0
    name, address, item = (
        ("காவேரி எஃகு", "கோயம்புத்தூர்", "இரும்பு கம்பி")
        if tamil
        else ("Lotus Steel", "Coimbatore", "Steel bar")
    )
    layout = i // 6
    vendors = [
        [
            ("Lotus Steel", "Coimbatore", "Steel bar"),
            ("காவேரி எஃகு", "கோயம்புத்தூர்", "இரும்பு கம்பி"),
        ],
        [
            ("Delta Hardware", "Chennai", "Steel bolts"),
            ("தாமரை கருவிகள்", "சென்னை", "எஃகு திருகுகள்"),
        ],
        [
            ("Green Paper", "Salem", "Paper roll"),
            ("பசுமை காகிதம்", "சேலம்", "காகித சுருள்"),
        ],
        [
            ("Ocean Cotton", "Erode", "Cotton yarn"),
            ("கடல் பருத்தி", "ஈரோடு", "பருத்தி நூல்"),
        ],
        [
            ("Sun Tools", "Madurai", "Hand drill"),
            ("சூரியன் கருவிகள்", "மதுரை", "கை துரப்பணம்"),
        ],
    ]
    name, address, item = vendors[layout][int(tamil)]
    hsn = ["7200", "7318", "4802", "5205", "8467"][layout]
    qty = i + 1
    base = 1000 * qty
    fields = [
        name,
        address,
        "33AAPFU0939F1Z2",
        f"INV-{i+100}",
        "2026-12-12",
        str(base * 9 // 100),
        str(base * 9 // 100),
        "0",
        str(base * 118 // 100),
        item,
        hsn,
        str(qty),
        "1000",
        str(base),
    ]
    page.set_content(
        f"""<meta charset="utf-8"><style>body{{font:18px 'Nirmala UI',sans-serif;margin:42px}}h1{{color:#264260}}
    table{{width:100%;border-collapse:collapse}}td,th{{padding:8px;border:1px solid #889;text-align:left}}</style>
    <h1>{name}</h1><p>{address}</p>GSTIN 33AAPFU0939F1Z2
    <h2>{'வரி விலைப்பட்டியல்' if tamil else 'Tax invoice'} {fields[3]}</h2>
    <p>{'தேதி' if tamil else 'Date'} 2026-12-12</p><table>
    <tr><th>{'பொருள்' if tamil else 'Item'}</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>
    <tr><td>{item}</td><td>{hsn}</td><td>{qty}</td><td>1000</td><td>{base}</td></tr></table>
    <p>CGST {fields[5]}</p><p>SGST {fields[6]}</p><p>IGST 0</p><h2>{'மொத்தம்' if tamil else 'Total'} INR {fields[8]}</h2>"""
    )
    styles = [
        "",
        "h1{text-align:right;border-bottom:4px solid #753}th{background:#dedede}p{text-align:right}",
        "body{margin:80px;font-size:16px;border:2px solid #444;padding:16px}th,td{border:0;border-bottom:1px solid #ccc}",
        "h1{background:#144435;color:white;padding:20px}table{margin-top:60px}h2{text-align:right}",
        "body{width:500px;margin:auto;font-size:16px}h1,h2{text-align:center}table{border:2px dashed black}",
    ]
    page.add_style_tag(content=styles[layout] or "body{}")
    if layout == 2:
        page.evaluate(
            "document.querySelector('h1').before(document.querySelector('h2'))"
        )
    if layout == 4:
        page.evaluate(
            "document.querySelectorAll('tr').forEach(r=>r.prepend(r.lastElementChild))"
        )
    raw = page.pdf(format="A4", print_background=True, landscape=layout == 1)
    if i % 3:
        img = decode(render(raw)[0][0])
        rng = np.random.default_rng(i)
        if i % 3 == 1:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            img = cv2.GaussianBlur(img, (3, 3), 0.75)
            img = np.clip(
                img.astype(float) + rng.normal(0, 3, img.shape), 0, 255
            ).astype(np.uint8)
        else:
            h, w = img.shape[:2]
            src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
            dst = np.float32(
                [
                    [0.07 * w, 0.05 * h],
                    [0.93 * w, 0.015 * h],
                    [0.99 * w, 0.97 * h],
                    [0.02 * w, 0.93 * h],
                ]
            )
            img = cv2.warpPerspective(
                img,
                cv2.getPerspectiveTransform(src, dst),
                (w, h),
                borderValue=(74, 85, 101),
            )
            img = np.clip(
                img * np.linspace(0.7, 1.08, w)[None, :, None], 0, 255
            ).astype(np.uint8)
        raw = jpeg(img, quality=78)
    return raw, fields, "ta" if tamil else "en"


def same(a, b):
    if a == b:
        return True
    try:
        return Decimal(a) == Decimal(b)
    except ArithmeticError:
        return False


if __name__ == "__main__":
    assert local()
    output = Path("diverse.csv")
    start = len(output.read_text().splitlines()) if output.exists() else 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        page = browser.new_page()
        for i in range(start, min(int(sys.argv[1]), 30)):
            raw, truth, language = fixture(page, i)
            scan(raw)
            pages, hidden = render(raw)
            assert not hidden
            row = SimpleNamespace(id=uuid.uuid4(), data={"pages": len(pages)})
            store(row, pages)
            try:
                reading = extract(row)
                bill = reading.bill
                actual = [
                    getattr(bill, k)
                    for k in (
                        "supplier",
                        "address",
                        "gstin",
                        "number",
                        "date",
                        "cgst",
                        "sgst",
                        "igst",
                        "total",
                    )
                ]
                actual.extend(bill.lines[0].model_dump().values())
                hits = sum(same(a, b) for a, b in zip(actual, truth))
                valid = (
                    not reading.suspicious
                    and len(bill.lines) == 1
                    and not validate(bill, "33")
                )
            except HTTPError as exc:
                print("HTTP", exc.code, flush=True)
                break
            except TimeoutError:
                print("Timeout", flush=True)
                break
            except ValueError:
                hits, valid = 0, False
            result = [
                i,
                language,
                ["pdf", "scan", "camera"][i % 3],
                hits,
                14,
                int(valid),
            ]
            with output.open("a", newline="") as f:
                csv.writer(f).writerow(result)
            print(result, flush=True)
            time.sleep(3)
        browser.close()
