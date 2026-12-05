"""Load explicitly reconciled opening data into a new Canivro database."""
import argparse
import csv
from datetime import date
import sqlite3
from pathlib import Path
from uuid import uuid4

from .db import Store, audit
from .operations import CURRENCIES, day, integer, money, post, word


def source(path, required):
    if not path:
        return
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream)
        if not set(required).issubset(reader.fieldnames or []):
            raise ValueError(f"{path.name} needs these headers: {', '.join(required)}.")
        yield from reader


def load(store, variants, contacts, opening, opened_on, commit):
    counts={"variants":0,"contacts":0,"opening_rows":0}
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            if db.execute("""SELECT EXISTS(SELECT 1 FROM items) OR EXISTS(SELECT 1 FROM parties)
                OR EXISTS(SELECT 1 FROM documents)""").fetchone()[0]:
                raise ValueError("Opening import requires an unused catalog and transaction database.")
            actor=db.execute("SELECT id,role FROM users WHERE role='admin' AND active=1 ORDER BY id LIMIT 1").fetchone()
            if not actor:
                raise ValueError("Create the administrator before importing.")
            for entry in source(variants,("sku","design","color","size","category","barcode","price","currency")):
                label=word(entry["category"],"category",120,True)
                category=None
                if label:
                    db.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)",(label,))
                    category=db.execute("SELECT id FROM categories WHERE name=?",(label,)).fetchone()[0]
                currency=entry["currency"]
                if currency not in CURRENCIES:
                    raise ValueError("Translate legacy currency names to USD, LBP or EUR in the approved export.")
                db.execute("""INSERT INTO items(sku,design,color,size,textile,category_id,barcode,price,currency)
                    VALUES(?,?,?,?,?,?,?,?,?)""",(word(entry["sku"],"SKU",60),word(entry["design"],"design"),
                    word(entry["color"],"color",60),word(entry["size"],"size",30),word(entry.get("textile",""),"textile",80,True),
                    category,word(entry["barcode"],"barcode",60,True),money(entry["price"]),currency))
                counts["variants"]+=1
            for entry in source(contacts,("code","name","kind")):
                db.execute("INSERT INTO parties(code,name,kind,phone,address) VALUES(?,?,?,?,?)",
                           (word(entry["code"],"contact code",40),word(entry["name"],"contact name"),entry["kind"],
                            word(entry.get("phone",""),"phone",60,True),word(entry.get("address",""),"address",250,True)))
                counts["contacts"]+=1
            seen=set()
            for entry in source(opening,("sku","location","qty")):
                sku, location=word(entry["sku"],"SKU",60),word(entry["location"],"location")
                key=sku.casefold(),location.casefold()
                if key in seen:
                    raise ValueError(f"Duplicate opening quantity for {sku} at {location}.")
                seen.add(key)
                variant=db.execute("SELECT id,currency FROM items WHERE sku=?",(sku,)).fetchone()
                if not variant:
                    raise ValueError(f"Opening stock has an unknown SKU: {sku}.")
                qty=integer(entry["qty"],minimum=0)
                if qty:
                    db.execute("INSERT OR IGNORE INTO locations(name) VALUES(?)",(location,))
                    place=db.execute("SELECT id FROM locations WHERE name=?",(location,)).fetchone()[0]
                    post(db,actor,{"kind":"receipt","reference":str(uuid4()),"business_date":opened_on,
                                   "currency":variant["currency"],"location":place,"memo":"Reconciled opening stock",
                                   "lines":[{"item":variant["id"],"qty":qty}]})
                counts["opening_rows"]+=1
            audit(db,actor["id"],"opening import",counts)
            if commit:
                db.commit()
            else:
                db.rollback()
        except Exception:
            db.rollback()
            raise
    return counts


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--variants",type=Path,required=True)
    parser.add_argument("--contacts",type=Path)
    parser.add_argument("--opening",type=Path)
    parser.add_argument("--date",default=date.today().isoformat())
    parser.add_argument("--commit",action="store_true")
    args=parser.parse_args()
    store=Store(args.data/"canivro.sqlite3")
    if not store.path.is_file():
        parser.error("Run first-time setup against this data directory before importing.")
    try:
        print(load(store,args.variants,args.contacts,args.opening,day(args.date),args.commit))
        print("Import committed." if args.commit else "Validation only. Changes rolled back.")
    except (OSError,ValueError,sqlite3.Error) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
