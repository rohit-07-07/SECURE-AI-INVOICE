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
from PIL import Image, ImageFilter


def fixture(page, i):
    tamil = (i // 3) % 2 == 0
    name, address, item = (
        ("காவேரி எஃகு", "கோயம்புத்தூர்", "இரும்பு கம்பி")
        if tamil
        else ("Lotus Steel", "Coimbatore", "Steel bar")
    )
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
        "7200",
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
    <tr><td>{item}</td><td>7200</td><td>{qty}</td><td>1000</td><td>{base}</td></tr></table>
    <p>CGST {fields[5]}</p><p>SGST {fields[6]}</p><p>IGST 0</p><h2>{'மொத்தம்' if tamil else 'Total'} INR {fields[8]}</h2>"""
    )
    raw = page.pdf(format="A4", print_background=True)
    if i % 3:
        img = Image.open(io.BytesIO(render(raw)[0][0]))
        if i % 3 == 1:
            img = img.convert("L").filter(ImageFilter.GaussianBlur(0.6))
        else:
            img = img.rotate(3, fillcolor="white", expand=True)
        out = io.BytesIO()
        img.save(out, "JPEG", quality=72)
        raw = out.getvalue()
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
    output = Path("measurements.csv")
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
                ["pdf", "scan", "rotation"][i % 3],
                hits,
                14,
                int(valid),
            ]
            with output.open("a", newline="") as f:
                csv.writer(f).writerow(result)
            print(result, flush=True)
            time.sleep(5)
        browser.close()
