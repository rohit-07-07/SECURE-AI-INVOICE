import re, unicodedata
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


Text = Annotated[str, Field(min_length=1, max_length=300)]
Money = Annotated[str, Field(pattern=r"^[0-9]{1,10}(\.[0-9]{1,2})?$")]


class Line(Strict):
    description: Text
    hsn: Text
    quantity: Money
    price: Money
    amount: Money


class Bill(Strict):
    supplier: Text
    address: Text
    gstin: Text
    number: Text
    date: Text
    lines: list[Line] = Field(min_length=1, max_length=100)
    cgst: Money
    sgst: Money
    igst: Money
    total: Money


class Reading(Strict):
    bill: Bill
    confidence: dict[str, Annotated[float, Field(ge=0, le=1)]]
    suspicious: bool
    destination: Literal["ABSENT", "UNVERIFIED", "SIM-PRIMARY", "SIM-RESERVE"] = (
        "ABSENT"
    )


class OrderLine(Strict):
    description: Text
    price: Money
    ordered: Money


COMPANY_WORDS = {"pvt", "private", "ltd", "limited", "llp", "co", "company", "ms"}


def plain(value):
    """Compare names without punctuation, case or common company suffixes."""
    value = unicodedata.normalize("NFKC", value).casefold().replace("m/s", " ")
    value = "".join(" " if unicodedata.category(c)[0] in "PSZC" else c for c in value)
    return " ".join(w for w in value.split() if w not in COMPANY_WORDS)


def valid_gstin(value):
    if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", value):
        return False
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    checksum = 0
    for i, c in enumerate(value[:-1]):
        a, b = divmod(alphabet.index(c) * (1 + i % 2), 36)
        checksum += a + b
    return alphabet[-checksum % 36] == value[-1] and 1 <= int(value[:2]) <= 38


def validate(bill, state):
    problems = []
    if not valid_gstin(bill.gstin):
        problems.append("Invalid GSTIN or checksum")
    try:
        date.fromisoformat(bill.date)
    except ValueError:
        problems.append("Invalid invoice date")
    subtotal = Decimal(0)
    for i, line in enumerate(bill.lines, 1):
        if not Decimal(line.quantity) or (
            Decimal(line.quantity) * Decimal(line.price)
        ).quantize(Decimal(".01"), ROUND_HALF_UP) != Decimal(line.amount):
            problems.append(f"Line {i} quantity or amount mismatch")
        subtotal += Decimal(line.amount)
    c, s, g, total = map(Decimal, (bill.cgst, bill.sgst, bill.igst, bill.total))
    if (bill.gstin[:2] == state and (g or c != s)) or (
        bill.gstin[:2] != state and (c or s)
    ):
        problems.append("Tax split conflicts with supplier and buyer states")
    if subtotal + c + s + g != total or total <= 0:
        problems.append("Total differs from subtotal plus taxes or is zero")
    return problems


def approve(row, user):
    if user.role != "approver" or user.pk in row.makers or user.pk in row.approvals:
        raise PermissionError
    if (
        row.status != "Pending"
        or row.issues
        or validate(Bill.model_validate(row.data["bill"]), user.state)
    ):
        raise ValueError
    row.approvals.append(user.pk)
    if len(row.approvals) >= 1 + int(Decimal(row.data["bill"]["total"]) > 100000):
        row.status = "Approved"
