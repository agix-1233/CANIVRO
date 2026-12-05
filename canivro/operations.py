from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

from .db import audit

STOCK = {"receipt": 1, "issue": -1, "transfer": -1, "sale": -1, "purchase": 1,
         "sale-return": 1, "purchase-return": -1}
COMMERCIAL = {
    "sale": ("1100", "4000"), "purchase": ("5000", "2000"),
    "sale-return": ("4010", "1100"), "purchase-return": ("2000", "5010"),
}
SETTLEMENT = {
    "receive": ("1000", "1100"), "pay": ("2000", "1000"),
    "cheque-in": ("1020", "1100"), "cheque-out": ("2000", "2010"),
}
RETURN = {"sale-return": "sale", "purchase-return": "purchase"}
CURRENCIES = ("USD", "LBP", "EUR")


def integer(value, minimum=1, maximum=1_000_000):
    try:
        number = int(str(value))
    except (ValueError, TypeError):
        raise ValueError("Enter a whole number.") from None
    if not minimum <= number <= maximum:
        raise ValueError("A numeric field is outside the permitted range.")
    return number


def money(value):
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 <= amount <= 1_000_000_000 and amount == amount.quantize(Decimal(".01")):
            return int(amount * 100)
    except (InvalidOperation, TypeError, ValueError):
        pass
    raise ValueError("Enter a nonnegative amount with at most two decimal places.")


def word(value, label, maximum=120, optional=False):
    if not isinstance(value, str):
        raise ValueError(f"Enter {label}.")
    value = value.strip()
    if (not optional and not value) or len(value) > maximum:
        raise ValueError(f"Check {label} (up to {maximum} characters).")
    return value


def day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValueError("Choose a valid date.") from None


def move(db, item, location, delta):
    db.execute("INSERT OR IGNORE INTO balances VALUES(?,?,0)", (item, location))
    changed = db.execute("""UPDATE balances SET qty=qty+?
        WHERE item_id=? AND location_id=? AND qty+?>=0""", (delta,item,location,delta))
    if not changed.rowcount:
        raise ValueError("Insufficient stock at the selected location.")


def post(db, actor, data):
    kind = data.get("kind")
    if not isinstance(kind,str) or kind not in STOCK.keys() | SETTLEMENT.keys() | {"voucher", "cheque-clear", "cheque-return"}:
        raise ValueError("Choose a valid document type.")
    role = actor["role"]
    if role != "admin" and ((role == "stock") != (kind in {"receipt","issue","transfer"})):
        raise PermissionError("Your role cannot post this document.")

    try:
        reference = str(UUID(str(data.get("reference"))))
    except ValueError:
        raise ValueError("Reload the entry form before posting.") from None
    previous = db.execute("SELECT id,user_id FROM documents WHERE reference=?", (reference,)).fetchone()
    if previous:
        if previous["user_id"] != actor["id"]:
            raise PermissionError("This document reference belongs to another user.")
        return previous["id"]

    currency = data.get("currency")
    if currency not in CURRENCIES:
        raise ValueError("Choose USD, LBP or EUR.")
    business_date = day(data.get("business_date"))
    memo = word(data.get("memo", ""), "memo", 300, optional=True)
    party = location = destination = original = None
    lines, journal = [], []
    cheque = None
    if kind in COMMERCIAL or kind in SETTLEMENT:
        party = integer(data.get("party"), maximum=2_000_000_000)
        contact = db.execute("SELECT kind FROM parties WHERE id=?", (party,)).fetchone()
        required = "Supplier" if kind in ("purchase","purchase-return","pay","cheque-out") else "Customer"
        if not contact or contact["kind"] not in (required,"Both"):
            raise ValueError(f"Select a {required.lower()} for this document.")

    if kind in STOCK:
        location = integer(data.get("location"))
        if kind == "transfer":
            destination = integer(data.get("destination"))
            if destination == location:
                raise ValueError("Choose a different destination.")
        if kind in RETURN:
            original = integer(data.get("original"), maximum=2_000_000_000)
            source = db.execute("SELECT * FROM documents WHERE id=?", (original,)).fetchone()
            if not source or (source["kind"],source["party_id"],source["currency"]) != (RETURN[kind],party,currency):
                raise ValueError("The original document must match the return, contact, and currency.")
        submitted = data.get("lines")
        if not isinstance(submitted,list) or not 1 <= len(submitted) <= 200:
            raise ValueError("Enter between 1 and 200 document lines.")
        consumed = {}
        for entry in submitted:
            if not isinstance(entry,dict):
                raise ValueError("Check the document lines.")
            item = integer(entry.get("item"), maximum=2_000_000_000)
            qty = integer(entry.get("qty"))
            variant = db.execute("SELECT * FROM items WHERE id=?", (item,)).fetchone()
            if not variant:
                raise ValueError("An item no longer exists.")
            link = None
            price = money(entry.get("price")) if kind in ("sale","purchase") else 0
            if original:
                link = integer(entry.get("original_line"), maximum=2_000_000_000)
                old = db.execute("""SELECT *, (SELECT coalesce(sum(qty),0) FROM lines
                    WHERE original_line=l.id) AS returned FROM lines l WHERE l.id=? AND document_id=? AND item_id=?""",
                    (link,original,item)).fetchone()
                consumed[link] = consumed.get(link,0) + qty
                if not old or old["returned"] + consumed[link] > old["qty"]:
                    raise ValueError("The return exceeds the remaining original quantity.")
                price = old["price"]
            lines.append((item,qty,price,link,variant["sku"]," / ".join(variant[key] for key in ("design","color","size"))))
        total = sum(line[1]*line[2] for line in lines)
        if kind in COMMERCIAL:
            journal = pair(*COMMERCIAL[kind],total)
    elif kind in {"cheque-clear","cheque-return"}:
        cheque = integer(data.get("cheque"), maximum=2_000_000_000)
        old = db.execute("""SELECT d.* FROM cheques c JOIN documents d ON d.id=c.document_id
            WHERE c.id=? AND NOT EXISTS (SELECT 1 FROM cheque_events WHERE cheque_id=c.id)""", (cheque,)).fetchone()
        if not old:
            raise ValueError("Select a pending cheque.")
        original, party, currency, total = (old[key] for key in ("id","party_id","currency","total"))
        incoming = old["kind"] == "cheque-in"
        debit, credit = (("1010","1020") if incoming else ("2010","1010")) if kind == "cheque-clear" else (
            ("1100","1020") if incoming else ("2010","2000"))
        journal = pair(debit,credit,total)
    else:
        total = money(data.get("amount"))
        if not total:
            raise ValueError("Enter an amount greater than zero.")
        if kind == "voucher":
            debit, credit = data.get("debit"),data.get("credit")
            if not isinstance(debit,str) or not isinstance(credit,str) or debit == credit:
                raise ValueError("Select two different ledger accounts.")
            journal = pair(debit,credit,total)
        else:
            journal = pair(*SETTLEMENT[kind],total)

    result = db.execute("""INSERT INTO documents(reference,kind,business_date,party_id,location_id,
        destination_id,original_id,currency,memo,total,user_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (reference,kind,business_date,party,location,destination,original,currency,memo,total,actor["id"]))
    document = result.lastrowid
    for item,qty,price,link,sku,description in lines:
        move(db,item,location,qty*STOCK[kind])
        if destination:
            move(db,item,destination,qty)
        db.execute("INSERT INTO lines(document_id,item_id,qty,price,original_line,sku,description) VALUES(?,?,?,?,?,?,?)",
                   (document,item,qty,price,link,sku,description))
    db.executemany("INSERT INTO journal(document_id,account,debit,credit) VALUES(?,?,?,?)",
                   [(document,account,debit,credit) for account,debit,credit in journal])
    if kind in ("cheque-in","cheque-out"):
        db.execute("INSERT INTO cheques(document_id,bank,number,due) VALUES(?,?,?,?)",
                   (document,word(data.get("bank"),"bank"),word(data.get("number"),"cheque number",60),day(data.get("due"))))
    if cheque:
        db.execute("INSERT INTO cheque_events(cheque_id,document_id,status) VALUES(?,?,?)",
                   (cheque,document,"Cleared" if kind == "cheque-clear" else "Returned"))
    audit(db,actor["id"],kind,document)
    return document


def pair(debit, credit, amount):
    return [(debit,amount,0),(credit,0,amount)] if amount else []
