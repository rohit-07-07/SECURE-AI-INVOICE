"""Small PDF fixture generator for controlled ASCII test data only."""


def sample(lines, hidden="", block=False):
    content = ["BT /F 15 Tf"]
    for i, line in enumerate(lines):
        content.append(f'1 0 0 1 40 {790-35*i} Tm <{line.encode("ascii").hex()}> Tj')
    content.append("ET")
    if block:
        content.append("20 100 520 250 re f")
    if hidden:
        content.append(
            f'1 1 1 rg BT /F 12 Tf 10 20 Td <{hidden.encode("ascii").hex()}> Tj ET'
        )
    stream = "\n".join(content)
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    body = "%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{obj}\nendobj\n"
    start = len(body)
    body += "xref\n0 6\n0000000000 65535 f \n" + "".join(
        f"{n:010d} 00000 n \n" for n in offsets
    )
    return (
        body + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"
    ).encode("ascii")
