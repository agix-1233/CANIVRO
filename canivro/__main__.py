import argparse
from datetime import date, datetime, timedelta
from getpass import getpass
import os
from pathlib import Path
import secrets
from threading import Event, Thread, Timer
from uuid import uuid4
import webbrowser

from waitress import serve
from werkzeug.security import generate_password_hash

from . import create_app, password_hash
from .operations import post


def demo_data(store):
    with store.connect(write=True) as db:
        if db.execute("SELECT 1 FROM users").fetchone():
            return
        admin = db.execute("INSERT INTO users(username,password,role) VALUES(?,?,'admin')",
                           ("demo",generate_password_hash("Canivro-Demo-2026"))).lastrowid
        db.executemany("INSERT INTO categories(name) VALUES(?)",[(x,) for x in ("Shirts","Tailoring","Trousers","Knitwear")])
        db.execute("INSERT INTO locations(name) VALUES('Wholesale showroom')")
        db.executemany("INSERT INTO parties(code,name,kind,phone) VALUES(?,?,?,?)",[
            ("C-001","Cedar Menswear","Customer",""),("S-001","Northline Textiles","Supplier",""),
            ("C-002","Maison Modern","Customer",""),("C-003","West End Clothiers","Customer","")])
        designs=[("Oxford Shirt","Ivory","M","Cotton",1,4200,126),("Oxford Shirt","Ivory","L","Cotton",1,4200,92),
                 ("Tailored Blazer","Charcoal","XL","Wool blend",2,9100,14),("Straight Chino","Stone","L","Cotton twill",3,4900,63),
                 ("Fine Knit Polo","Navy","M","Cotton knit",4,3800,9),("Classic Trousers","Black","XXL","Wool blend",3,6400,37)]
        for index,(design,color,size,textile,category,price,qty) in enumerate(designs,1):
            item=db.execute("""INSERT INTO items(sku,design,color,size,textile,category_id,barcode,price)
                VALUES(?,?,?,?,?,?,?,?)""",(f"CV-{100+index}",design,color,size,textile,category,str(310000+category),price)).lastrowid
            post(db,{"id":admin,"role":"admin"},{"kind":"receipt","reference":str(uuid4()),"business_date":date.today().isoformat(),
                  "currency":"USD","location":1,"lines":[{"item":item,"qty":qty}]})
        for count,party in [(8,1),(5,3),(3,4)]:
            post(db,{"id":admin,"role":"admin"},{"kind":"sale","reference":str(uuid4()),"business_date":date.today().isoformat(),
                  "currency":"USD","location":1,"party":party,"lines":[{"item":1,"qty":count,"price":"42"}]})


def backup_loop(store, hour):
    pause=Event()
    while not pause.wait(60):
        now=datetime.now().astimezone()
        if now.hour != hour:
            continue
        try:
            with store.connect() as db:
                saved=db.execute("SELECT value FROM settings WHERE key='backup_date'").fetchone()
            if saved and saved[0]==now.date().isoformat():
                continue
            result=store.backup()
            with store.connect(write=True) as db:
                db.execute("INSERT OR REPLACE INTO settings VALUES('backup_date',?)",(now.date().isoformat(),))
            print(f"Verified backup: {result}",flush=True)
        except Exception as error:
            print(f"Backup will retry in one minute: {error}",flush=True)


def main():
    local=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".local"/"share")))/"Canivro"
    parser=argparse.ArgumentParser(description="Canivro wholesale software")
    parser.add_argument("--data",type=Path,default=local)
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=5174)
    parser.add_argument("--behind-https",action="store_true")
    parser.add_argument("--allow-lan-http",action="store_true")
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--open",action="store_true")
    parser.add_argument("--backup-now",action="store_true")
    parser.add_argument("--backup-hour",type=int,choices=range(24),default=23)
    args=parser.parse_args()
    if args.host not in ("127.0.0.1","::1","localhost") and not (args.behind_https or args.allow_lan_http):
        parser.error("Configure an HTTPS reverse proxy or explicitly enable plain HTTP on an isolated LAN.")
    if args.demo and args.data == local:
        parser.error("Choose a separate --data directory for the demo.")
    app=create_app(args.data,args.behind_https,args.demo)
    store=app.extensions["store"]
    if args.backup_now:
        print(store.backup())
        return
    if args.demo:
        demo_data(store)
    with store.connect() as db:
        initialized=db.execute("SELECT 1 FROM users WHERE active=1 AND role='admin'").fetchone()
    if not initialized:
        print("Create your Canivro administrator account.",flush=True)
        username=input("Username [ALI]: ").strip() or "ALI"
        if len(username)>64:
            parser.error("Enter a username up to 64 characters.")
        while True:
            visible=input("Show password while typing? [y/N]: ").strip().lower() == "y"
            read=input if visible else getpass
            try:
                password=read("Password (at least 12 characters): ")
                if password != read("Confirm password: "):
                    print("Passwords did not match. Please try again.",flush=True)
                    continue
                hashed=password_hash(password)
                break
            except ValueError as error:
                print(str(error),flush=True)
        with store.connect(write=True) as db:
            if db.execute("SELECT 1 FROM users WHERE active=1 AND role='admin'").fetchone():
                parser.error("An administrator has already been created.")
            db.execute("INSERT INTO users(username,password,role) VALUES(?,?,'admin')",(username,hashed))
    url=f"http://127.0.0.1:{args.port}"
    if args.open:
        Timer(1,lambda:webbrowser.open(url)).start()
    Thread(target=backup_loop,args=(store,args.backup_hour),daemon=True).start()
    print(f"Canivro listening at {url}. Data: {store.path}",flush=True)
    serve(app,host=args.host,port=args.port,threads=8,clear_untrusted_proxy_headers=True)


if __name__=="__main__":
    main()
