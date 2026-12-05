"""Read a local Taleb Access snapshot and reconcile its opening inventory."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from .db import audit
from .operations import money, post

SIZES = ("M","L","XL","XXL")
REQUIRED = {"Account","Table1","Table2","Table3","Table4","Table6",
            "TBarcod1","TCurrency","TDesignGroup"}


def read_access(source):
    root = (Path(sys.executable).parent if getattr(sys,"frozen",False) else
            Path(__file__).resolve().parent.parent)
    bundle = Path(os.environ.get("CANIVRO_ACCESS_READER",root/"access-reader"))
    java = bundle/"runtime"/"bin"/"java.exe"
    if not java.is_file():
        if getattr(sys,"frozen",False):
            raise ValueError("The bundled Access reader is missing. Extract the whole Windows ZIP.")
        java = "java"
    classpath = os.pathsep.join([str(bundle),str(bundle/"*")])
    try:
        result = subprocess.run([str(java),"-Xmx512m","-cp",classpath,"CanivroAccess",str(source)],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45,check=True,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        tables = json.loads(result.stdout,parse_float=Decimal)
    except (OSError,subprocess.SubprocessError,ValueError) as error:
        raise ValueError("Could not read this Access database. Select the Taleb data back end (.mdb).") from error
    if not isinstance(tables,dict) or not REQUIRED.issubset(tables):
        raise ValueError("Select the Taleb data back end, typically EstTaleb26T.mdb.")
    return tables


def records(tables,name):
    table = tables[name]
    return [dict(zip(table["columns"],row,strict=True)) for row in table["rows"]]


def scalar(value):
    return str(value).strip() if value is not None else ""


def opening(tables):
    groups = {r["DesignGroupNumber"]:scalar(r["DesignGroupName"]) for r in records(tables,"TDesignGroup")}
    known = {"usd":"USD","ll":"LBP","lbp":"LBP","eur":"EUR"}
    currencies = {r["NumberCurrency"]:known.get(scalar(r["NameCurrency"]).casefold())
                  for r in records(tables,"TCurrency")}
    totals = defaultdict(Counter)
    for table,sign in (("Table3",1),("Table4",-1)):
        for r in records(tables,table):
            color = r["color"] if table=="Table3" else r["COLOR"]
            for size in SIZES:
                totals[color][size] += sign*(r[size] or 0)
    links = records(tables,"Table6")
    if len({r["Color"] for r in links}) != len(links) or len({r["Design"] for r in links}) != len(links):
        raise ValueError("A legacy color or design has multiple stock mappings. Review the source before posting opening stock.")
    if any(color not in {r["Color"] for r in links} and any(totals[color].values()) for color in totals):
        raise ValueError("The archive has stock in a color that is missing its design mapping.")
    colors = {r["Design"]:r["Color"] for r in links}
    labels = defaultdict(set)
    for r in records(tables,"TBarcod1"):
        code = scalar(r["Barcod1"])
        if code:
            labels[(scalar(r["DesignName1"]).casefold(),scalar(r["Size1"]).upper())].add(code)
    variants=[]
    for r in records(tables,"Table1"):
        ident,design = r["Design"], scalar(r["Name_Design"])
        color = colors.get(ident)
        currency = currencies.get(r["Currency"])
        if not design or not currency or color is None:
            raise ValueError("A legacy design is missing its name, stock mapping or supported currency.")
        if r["Price0"] is None or r["Price1"] is None:
            raise ValueError("A legacy design is missing one of its two price components.")
        price = money(Decimal(r["Price0"])+Decimal(r["Price1"]))
        for size in SIZES:
            qty = totals[color][size]
            if qty<0:
                raise ValueError("Review negative legacy stock before posting opening inventory.")
            barcodes = sorted(labels[(design.casefold(),size)])
            variants.append((f"{ident}-{color}-{size}",design,str(color),size,scalar(r["TextilesType"]),
                             groups.get(r["DesignGroupNumber"]),barcodes,price,currency,qty))
    contacts=[]
    for r in records(tables,"Account"):
        code,name=scalar(r["Account_digit"]),scalar(r["AccountName"])
        if not code or not name:
            raise ValueError("A legacy account is missing its code or name.")
        contacts.append((code,name,scalar(r["Telephone"]) or scalar(r["TelMobFax"]),scalar(r["Address"])))
    return variants,contacts,sorted({v for v in groups.values() if v})


def summary(tables, data, mapped=None, problem=None):
    result = {"sha256":sha256(data).hexdigest(),"tables":len(tables),
              "rows":sum(len(t["rows"]) for t in tables.values()),"opening_error":problem}
    if mapped:
        variants,contacts,categories=mapped
        result.update(variants=len(variants),contacts=len(contacts),categories=len(categories),
                      units=sum(row[-1] for row in variants))
    return result


def save(db, actor, name, data, tables, review, mapped=None):
    if db.execute("SELECT 1 FROM access_source").fetchone():
        raise ValueError("A legacy archive is already retained in this Canivro database.")
    if mapped and db.execute("""SELECT EXISTS(SELECT 1 FROM items) OR EXISTS(SELECT 1 FROM parties)
                               OR EXISTS(SELECT 1 FROM documents)""").fetchone()[0]:
        raise ValueError("Opening import requires a new database with no catalog, contacts or transactions.")
    db.execute("INSERT INTO access_source(id,filename,fingerprint,data,summary) VALUES(1,?,?,?,?)",
               (name,review["sha256"],data,json.dumps(review)))
    db.executemany("INSERT INTO access_tables VALUES(?,?,?,?)",
                   [(key,json.dumps(value["columns"],ensure_ascii=False),
                     json.dumps(value["rows"],ensure_ascii=False,default=str),len(value["rows"]))
                    for key,value in tables.items()])
    if mapped:
        variants,contacts,categories=mapped
        db.executemany("INSERT OR IGNORE INTO categories(name) VALUES(?)",[(name,) for name in categories])
        db.executemany("INSERT INTO parties(code,name,kind,phone,address) VALUES(?,?,'Both',?,?)",contacts)
        active=[]
        for sku,design,color,size,textile,category,aliases,price,currency,qty in variants:
            group = db.execute("SELECT id FROM categories WHERE name=?",(category,)).fetchone() if category else None
            item=db.execute("""INSERT INTO items(sku,design,color,size,textile,category_id,barcode,price,currency)
                             VALUES(?,?,?,?,?,?,?,?,?)""",
                            (sku,design,color,size,textile,group[0] if group else None,
                             aliases[0] if aliases else "",price,currency)).lastrowid
            db.executemany("INSERT INTO barcode_aliases VALUES(?,?)",[(code,item) for code in aliases])
            if qty:
                active.append({"item":item,"qty":qty})
        today=date.today().isoformat()
        for index in range(0,len(active),200):
            post(db,actor,{"kind":"receipt","reference":str(uuid4()),"business_date":today,"currency":"USD",
                           "location":1,"memo":"Opening stock from Taleb Access", "lines":active[index:index+200]})
    audit(db,actor["id"],"legacy opening import" if mapped else "legacy archive retained",review["sha256"])


def saved_labels(tables,profile,page=None):
    if profile=="group":
        return [{"design":r["DesignGroupName"]} for r in records(tables,"TDesignGrouplabel")
                if page is None or str(r["pageNumber"])==page]
    source,count=("TBarcod4",4) if profile=="four" else ("TBarcod",3)
    result=[]
    for row in sorted(records(tables,source),key=lambda r:r["Item0"]):
        for n in range(1,count+1):
            code=scalar(row[f"Barcod{n}"])
            result.append({"barcode":code,"design":scalar(row[f"DesignName{n}"]),
                           "size":scalar(row[f"Size{n}"]),"textile":scalar(row[f"TextilesType{n}"])} if code else None)
    return result
