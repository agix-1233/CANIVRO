from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4
import sqlite3

from canivro import create_app
from canivro.__main__ import demo_data
from canivro.import_csv import load


class ApplicationTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app=create_app(self.temp.name)
        self.app.testing=True
        self.store=self.app.extensions["store"]
        demo_data(self.store)
        self.client=self.app.test_client()
        token=self.client.get("/api/session").json["csrf"]
        result=self.client.post("/api/login",json={"username":"demo","password":"Canivro-Demo-2026"},headers={"X-CSRF-Token":token})
        self.assertEqual(result.status_code,200)
        self.token=result.json["csrf"]

    def request(self,path,data):
        return self.client.post(path,json=data,headers={"X-CSRF-Token":self.token})

    def document(self,kind,**data):
        return {"kind":kind,"reference":str(uuid4()),"business_date":"2026-12-05","currency":"USD",**data}

    def test_sale_return_posts_stock_and_balanced_journal(self):
        data=self.document("sale",location=1,party=1,lines=[{"item":1,"qty":2,"price":"42.25"}])
        result=self.request("/api/documents",data)
        self.assertEqual(result.status_code,200,result.json)
        ident=result.json["id"]
        self.assertEqual(self.request("/api/documents",data).json["id"],ident)
        detail=self.client.get(f"/api/documents/{ident}").json
        self.assertEqual(detail["document"]["total"],8450)
        self.assertEqual(sum(x["debit"]-x["credit"] for x in detail["journal"]),0)
        line={"item":1,"qty":1,"original_line":detail["lines"][0]["id"]}
        refund=self.document("sale-return",location=1,party=1,original=ident,lines=[line])
        self.assertEqual(self.request("/api/documents",refund).status_code,200)
        refund={**refund,"reference":str(uuid4()),"lines":[{**line,"qty":2}]}
        self.assertEqual(self.request("/api/documents",refund).status_code,400)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT qty FROM balances WHERE item_id=1 AND location_id=1").fetchone()[0],109)

    def test_failed_transfer_rolls_back_and_backup_is_valid(self):
        result=self.request("/api/documents",self.document("transfer",location=1,destination=2,
            lines=[{"item":1,"qty":2},{"item":2,"qty":9999}]))
        self.assertEqual(result.status_code,400)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT qty FROM balances WHERE item_id=1 AND location_id=1").fetchone()[0],110)
        backup=self.request("/api/backup",{})
        self.assertEqual(backup.status_code,200)
        with closing(sqlite3.connect(Path(self.temp.name)/"backups"/backup.json["file"])) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_cheques_printing_and_access_controls(self):
        payment=self.request("/api/documents",self.document("cheque-in",party=1,amount="42",bank="Demo bank",
            number="00123",due="2026-12-05"))
        self.assertEqual(payment.status_code,200)
        cheque=self.client.get("/api/accounts").json["cheques"][0]
        clear=self.request("/api/documents",self.document("cheque-clear",cheque=cheque["id"]))
        self.assertEqual(clear.status_code,200)
        self.assertEqual(self.client.get("/api/accounts").json["cheques"][0]["status"],"Cleared")
        pdf=self.request("/api/labels",{"items":[1,2],"copies":2,"height":26,"profile":"four"})
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        pdf.close()
        self.assertEqual(self.client.post("/api/backup",json={}).status_code,403)
        self.assertEqual(self.request("/api/setup",{"kind":"users","username":"staff","role":"stock",
                         "password":"Stock-user-2026"}).status_code,200)
        self.request("/api/logout",{})
        token=self.client.get("/api/session").json["csrf"]
        self.token=self.client.post("/api/login",json={"username":"staff","password":"Stock-user-2026"},
                                    headers={"X-CSRF-Token":token}).json["csrf"]
        self.assertEqual(self.client.get("/api/ledger").status_code,403)
        self.assertEqual(self.request("/api/documents",self.document("sale",location=1,party=1,lines=[])).status_code,403)

    def test_opening_import_dry_run_then_commit(self):
        new=create_app(Path(self.temp.name)/"import")
        store=new.extensions["store"]
        with store.connect(write=True) as db:
            db.execute("INSERT INTO users(username,password,role) VALUES('tester','unused','admin')")
        variants=Path(self.temp.name)/"variants.csv"
        variants.write_text("sku,design,color,size,category,barcode,price,currency\nS1,Oxford,White,L,Shirts,001234,42,USD\n")
        levels=Path(self.temp.name)/"opening.csv"
        levels.write_text("sku,location,qty\nS1,Factory,12\n")
        self.assertEqual(load(store,variants,None,levels,"2026-12-05",False)["variants"],1)
        with store.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM items").fetchone()[0],0)
        load(store,variants,None,levels,"2026-12-05",True)
        with store.connect() as db:
            self.assertEqual(db.execute("SELECT barcode FROM items").fetchone()[0],"001234")
            self.assertEqual(db.execute("SELECT qty FROM balances").fetchone()[0],12)
