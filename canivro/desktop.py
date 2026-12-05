"""Native desktop interface. Business routes are called in-process, with no HTTP server."""
import argparse
import csv
from datetime import date
from io import BytesIO
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from threading import Thread
from urllib.parse import urlencode
from uuid import uuid4

from . import create_app, password_hash
from .__main__ import backup_loop
from .db import audit
from .operations import word, STOCK, SETTLEMENT, RETURN, COMMERCIAL

try:
    from PIL import Image, ImageEnhance, ImageOps, ImageTk
except ImportError:  # pragma: no cover - the Windows package includes Pillow
    Image = ImageEnhance = ImageOps = ImageTk = None

CUR = ("USD", "LBP", "EUR")
TODAY = lambda: date.today().isoformat()


class Service:
    def __init__(self, root):
        self.app = create_app(root)
        self.store = self.app.extensions["store"]
        self.client = self.app.test_client()
        self.csrf = self.client.get("/api/session").get_json()["csrf"]

    def request(self, path, body=None, form=None, query=None, binary=False):
        if query:
            path += "?" + urlencode({k:v for k,v in query.items() if v not in ("", None)})
        if body is None and form is None:
            response = self.client.get(path)
        else:
            response = self.client.post(path, json=body, data=form, headers={"X-CSRF-Token":self.csrf})
        try:
            if response.status_code >= 400:
                raise ValueError((response.get_json(silent=True) or {}).get("error","Operation failed."))
            if binary:
                return response.get_data()
            data=response.get_json()
            if isinstance(data,dict) and data.get("csrf"):
                self.csrf=data["csrf"]
            return data
        finally:
            response.close()

    def needs_admin(self):
        with self.store.connect() as db:
            return not db.execute("SELECT 1 FROM users WHERE active=1 AND role='admin'").fetchone()

    def bootstrap(self,name,password):
        name=word(name,"username",64)
        hashed=password_hash(password)
        with self.store.connect(write=True) as db:
            if db.execute("SELECT 1 FROM users WHERE active=1 AND role='admin'").fetchone():
                raise ValueError("An administrator already exists.")
            ident=db.execute("INSERT INTO users(username,password,role) VALUES(?,?,'admin')",(name,hashed)).lastrowid
            audit(db,ident,"setup","initial administrator")


def f(key,label,default="",options=None):
    return key,label,default,options


def options(values):
    return [(str(v),v) for v in values]


def picks(records,label="name",key="id",blank=False):
    return ([("—","")] if blank else [])+[(f"{r[key]} | {r[label]}",r[key]) for r in records]


def ask(parent,title,fields,save,secret=()):
    win=tk.Toplevel(parent);win.title(title);win.transient(parent);win.resizable(False,True)
    panel=ttk.Frame(win,padding=18);panel.pack(fill="both",expand=True)
    variables={};maps={};entries={}
    for i,(key,label,default,choices) in enumerate(fields):
        ttk.Label(panel,text=label).grid(row=i,column=0,sticky="w",padx=(0,14),pady=4)
        var=tk.StringVar(value=str(default if default is not None else ""));variables[key]=var
        if choices is None:
            widget=ttk.Entry(panel,textvariable=var,width=52,show="*" if key in secret else "")
        else:
            maps[key]=dict(choices)
            var.set(next((name for name,val in choices if str(val)==str(default)),""))
            widget=ttk.Combobox(panel,textvariable=var,values=list(maps[key]),state="readonly",width=49)
        widget.grid(row=i,column=1,sticky="ew",pady=4);entries[key]=widget
    if secret:
        show=tk.BooleanVar()
        ttk.Checkbutton(panel,text="Show password",variable=show,command=lambda:[entries[k].configure(show="" if show.get() else "*") for k in secret]).grid(row=len(fields),column=1,sticky="w")
    def submit(event=None):
        data={k:maps[k].get(v.get(),"") if k in maps else v.get() for k,v in variables.items()}
        try:
            result=save(data)
        except Exception as exc:
            messagebox.showerror("CANIVRO",str(exc),parent=win)
            return
        if result is False:
            return
        win.destroy()
    bar=ttk.Frame(panel);bar.grid(row=len(fields)+1,columnspan=2,sticky="e",pady=12)
    ttk.Button(bar,text="Cancel",command=win.destroy).pack(side="right",padx=4)
    ttk.Button(bar,text="Continue / Save",command=submit).pack(side="right",padx=4)
    win.bind("<Return>",submit)
    if fields:entries[fields[0][0]].focus_set()
    win.grab_set()
    return win


class Grid(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent);self.records=[];self.cols=[]
        self.view=ttk.Treeview(self,show="headings",selectmode="extended")
        y=ttk.Scrollbar(self,orient="vertical",command=self.view.yview)
        x=ttk.Scrollbar(self,orient="horizontal",command=self.view.xview)
        self.view.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        self.view.grid(row=0,column=0,sticky="nsew");y.grid(row=0,column=1,sticky="ns");x.grid(row=1,column=0,sticky="ew")
        self.columnconfigure(0,weight=1);self.rowconfigure(0,weight=1)

    def load(self,records,cols=None):
        self.records=list(records);self.cols=list(cols if cols is not None else (self.records[0].keys() if self.records else self.cols))
        self.view.delete(*self.view.get_children());self.view["columns"]=self.cols
        for c in self.cols:
            self.view.heading(c,text=c.replace("_"," ").title(),command=lambda k=c:self.load(sorted(self.records,key=lambda r:str(r.get(k,"")).casefold()),self.cols))
            self.view.column(c,width=130,minwidth=65)
        for i,r in enumerate(self.records):
            self.view.insert("","end",iid=str(i),values=[r.get(c,"") if r.get(c) is not None else "" for c in self.cols])

    def selected(self):
        return [self.records[int(i)] for i in self.view.selection()]

    def one(self):
        rows=self.selected()
        if len(rows)!=1:raise ValueError("Select one row.")
        return rows[0]

    def export(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            with open(path,"w",encoding="utf-8-sig",newline="") as out:
                writer=csv.DictWriter(out,fieldnames=self.cols,extrasaction="ignore")
                writer.writeheader()
                for row in self.records:
                    writer.writerow({k:("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v) for k,v in row.items()})


class Desktop:
    def __init__(self,root,svc):
        self.root,self.svc=root,svc
        root.title("CANIVRO Wholesale");root.geometry("1200x760");root.minsize(880,560)
        ttk.Style(root).configure("Treeview",rowheight=26)
        ttk.Style(root).configure("Heading.TLabel",font=("Segoe UI",20,"bold"))
        self.user=None;self.login()

    def safe(self,fn):
        def run(*args):
            try:return fn(*args)
            except Exception as exc:messagebox.showerror("CANIVRO",str(exc),parent=self.root)
        return run

    def clear(self):
        for child in self.root.winfo_children():child.destroy()

    def login(self):
        self.clear()
        first = self.svc.needs_admin()
        self.root.minsize(900, 760 if first else 680)
        ink, muted, paper, line = "#172B3B", "#65747F", "#F7F7F3", "#DCE2E4"
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=paper, foreground=ink)
        style.configure("TFrame", background=paper)
        style.configure("TLabel", background=paper, foreground=ink)
        style.configure("Heading.TLabel", font=("Segoe UI", 24, "bold"))
        style.configure("TButton", padding=(16, 10), background="white", bordercolor=line)
        style.map("TButton", background=[("active", "#EAF0F1")])
        style.configure("Primary.TButton", background=ink, foreground="white", padding=(18, 13), font=("Segoe UI", 11, "bold"))
        style.map("Primary.TButton", background=[("disabled", "#84929B"), ("pressed", "#10202D"), ("active", "#294B60")], foreground=[("disabled", "#E7ECEF")])
        style.configure("Login.TEntry", fieldbackground="white", bordercolor=line, padding=12, font=("Segoe UI", 12))
        style.map("Login.TEntry", bordercolor=[("focus", "#557A8A")])
        style.configure("Treeview", rowheight=36, fieldbackground="white", background="white", borderwidth=0)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=(12, 10), background="#EAF0F1")
        style.map("Treeview", background=[("selected", "#D9E8EC")], foreground=[("selected", ink)])
        style.configure("TNotebook", background=paper, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20, 12))
        style.map("TNotebook.Tab", background=[("selected", "white")])
        outer = tk.Frame(self.root, bg=paper)
        outer.pack(fill="both", expand=True)
        top = tk.Frame(outer, bg=paper, padx=32, pady=20)
        top.pack(fill="x")
        tk.Label(top, text="CANIVRO", font=("Segoe UI", 18, "bold"), fg=ink, bg=paper).pack(side="left")
        tk.Label(top, text="WHOLESALE WORKSPACE", font=("Segoe UI", 9), fg=muted, bg=paper).pack(side="left", padx=20)
        tk.Label(top, text="LOCAL DESKTOP", font=("Segoe UI", 9, "bold"), fg="#4E6C60", bg=paper).pack(side="right")
        body = tk.Frame(outer, bg=paper)
        body.pack(fill="both", expand=True, padx=24)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0, minsize=420)
        body.rowconfigure(0, weight=1)
        hero = tk.Frame(body, bg="#203E4D")
        hero.grid(row=0, column=0, sticky="nsew", padx=(0, 32))
        photo_view = tk.Label(hero, bg="#203E4D", borderwidth=0)
        photo_view.place(relwidth=1, relheight=1)
        photo = self._login_photo()
        resize_job = None
        if photo is not None:
            def resize_photo(event=None):
                nonlocal resize_job
                if resize_job is not None:
                    self.root.after_cancel(resize_job)
                def draw():
                    if not photo_view.winfo_exists():
                        return
                    width, height = max(1, hero.winfo_width()), max(1, hero.winfo_height())
                    image = ImageOps.fit(photo, (width, height), method=Image.Resampling.LANCZOS)
                    self.login_photo = ImageTk.PhotoImage(image)
                    photo_view.configure(image=self.login_photo)
                resize_job = self.root.after(80, draw)
            hero.bind("<Configure>", resize_photo)
        caption = tk.Frame(hero, bg="#203E4D", padx=28, pady=24)
        caption.place(relx=0, rely=1, relwidth=1, anchor="sw")
        tk.Label(caption, text="Built around your business.", font=("Segoe UI", 23, "bold"),
                 fg="white", bg="#203E4D", anchor="w").pack(fill="x")
        tk.Label(caption, text="From the stockroom to the balance sheet.",
                 font=("Segoe UI", 11), fg="#CDDCE1", bg="#203E4D", anchor="w").pack(fill="x", pady=(8, 0))
        def fit_caption(event):
            caption.winfo_children()[0].configure(wraplength=max(180, event.width-56))
            caption.winfo_children()[1].configure(wraplength=max(180, event.width-56))
        hero.bind("<Configure>", fit_caption, add="+")
        right = tk.Frame(body, bg=paper, width=420)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)
        panel = tk.Frame(right, bg=paper, padx=16, pady=16)
        panel.grid(row=1, column=0, sticky="ew")
        tk.Label(panel, text="YOUR BUSINESS, CONNECTED", font=("Segoe UI", 9, "bold"),
                 fg="#56737F", bg=paper).pack(anchor="w", pady=(0, 16))
        tk.Label(panel, text="Let's get started." if first else "Welcome back.",
                 font=("Segoe UI", 30, "bold"), fg=ink, bg=paper).pack(anchor="w")
        tk.Label(panel, text="Create your administrator account." if first else "Sign in to your Stock and Accounts workspace.",
                 font=("Segoe UI", 11), fg=muted, bg=paper, wraplength=350,
                 justify="left").pack(anchor="w", pady=(8, 24))
        name, pwd, confirm = tk.StringVar(value="ALI"), tk.StringVar(), tk.StringVar()
        secrets = []
        fields = []
        for label, var, hidden in [("Username", name, False), ("Password", pwd, True)] + ([("Confirm password", confirm, True)] if first else []):
            tk.Label(panel, text=label, font=("Segoe UI", 10, "bold"),
                     fg=ink, bg=paper).pack(anchor="w", pady=(8, 6))
            entry = ttk.Entry(panel, textvariable=var, width=30, show="*" if hidden else "", style="Login.TEntry")
            entry.pack(fill="x")
            fields.append(entry)
            if hidden:
                secrets.append(entry)
        shown = tk.BooleanVar()
        ttk.Checkbutton(panel, text="Show password", variable=shown,
                        command=lambda: [e.configure(show="" if shown.get() else "*") for e in secrets]).pack(anchor="w", pady=(12, 0))
        if first:
            tk.Label(panel, text="Use at least 12 characters.", font=("Segoe UI", 9),
                     fg=muted, bg=paper).pack(anchor="w", pady=(8, 0))
        error = tk.StringVar()
        tk.Label(panel, textvariable=error, fg="#9C3535", bg=paper,
                 font=("Segoe UI", 10), wraplength=350, justify="left").pack(anchor="w", pady=(10, 0))
        busy = False
        def submit(event=None):
            nonlocal first, busy
            if busy:
                return
            error.set("")
            if not name.get().strip() or not pwd.get():
                error.set("Enter your username and password to continue.")
                return
            busy = True
            button.configure(state="disabled", text="Signing in...")
            panel.update_idletasks()
            try:
                if first:
                    if pwd.get() != confirm.get():
                        raise ValueError("Passwords do not match.")
                    self.svc.bootstrap(name.get(), pwd.get())
                    first = False
                self.user = self.svc.request("/api/login", {"username":name.get(), "password":pwd.get()})["user"]
            except Exception as exc:
                error.set(str(exc))
                button.configure(state="normal", text="Create administrator" if first else "Sign in to workspace")
                busy = False
                secrets[0].focus_set()
                return
            pwd.set("")
            confirm.set("")
            self.module_home()
        button = ttk.Button(panel, text="Create administrator" if first else "Sign in to workspace",
                            style="Primary.TButton", command=submit)
        button.pack(fill="x", pady=(12, 20))
        tk.Frame(panel, bg=line, height=1).pack(fill="x")
        tk.Label(panel, text="Stock  /  Accounts  /  Reports", font=("Segoe UI", 10),
                 fg=muted, bg=paper).pack(anchor="w", pady=(16, 0))
        for entry in fields:
            entry.bind("<Return>", submit)
        (fields[0] if first else secrets[0]).focus_set()
        footer = tk.Frame(outer, bg=paper, padx=32, pady=16)
        footer.pack(fill="x")
        tk.Label(footer, text="CANIVRO  ·  Wholesale operations", font=("Segoe UI", 9), fg=muted, bg=paper).pack(side="left")
        tk.Label(footer, text="Your workspace runs on this computer.", font=("Segoe UI", 9), fg=muted, bg=paper).pack(side="right")

    def _login_photo(self):
        if Image is None:
            return None
        candidates=[]
        data_root=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share")) / "Canivro"
        candidates.extend([data_root/"login-photo.jpg",data_root/"login-photo.png",Path(__file__).with_name("static")/"family-photo.jpg",Path(__file__).with_name("static")/"family-photo.png",Path(__file__).with_name("static")/"canivro-menswear.jpg"])
        source=next((p for p in candidates if p.exists()),None)
        if source is None:
            return None
        try:
            image=Image.open(source).convert("RGB")
            image=ImageEnhance.Contrast(image).enhance(.92)
            silver=Image.new("RGB",image.size,(205,211,217))
            return Image.blend(image,silver,.06)
        except (OSError,ValueError):
            return None

    def module_home(self):
        self.clear()
        panel = ttk.Frame(self.root, padding=32)
        panel.pack(fill="both", expand=True)
        top = ttk.Frame(panel)
        top.pack(fill="x", pady=(0, 32))
        ttk.Label(top, text="CANIVRO", style="Heading.TLabel").pack(side="left")
        ttk.Button(top, text="Sign out", command=self.safe(self.logout)).pack(side="right")
        ttk.Label(top, text=f'{self.user["username"]}  /  {self.user["role"].title()}',
                  foreground="#65747F").pack(side="right", padx=24)
        ttk.Label(panel, text="Your business, at a glance.", style="Heading.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(panel, text="Choose a work area. Stock and Accounts share the same local database.",
                  foreground="#65747F").pack(anchor="w", pady=(0, 24))
        choices = ttk.Frame(panel)
        choices.pack(fill="both", expand=True)
        choices.columnconfigure(0, weight=1, uniform="areas")
        choices.columnconfigure(1, weight=1, uniform="areas")
        choices.rowconfigure(0, weight=1)
        areas = (
            ("Stock", "01 / STOCK OPERATIONS", "Keep every piece accounted for.",
             "Manage designs, sizes and colors. Record stock movements, review availability and print barcode labels.",
             "Variants  /  Movements  /  Barcodes"),
            ("Accounts", "02 / BUSINESS ACCOUNTS", "See where your business stands.",
             "Manage clients and suppliers. Post invoices, record payments and review your financial reports.",
             "Invoices  /  Payments  /  Reports"),
        )
        for column, (name, eyebrow, heading, description, detail) in enumerate(areas):
            card = tk.Frame(choices, bg="white", highlightbackground="#DCE2E4", highlightthickness=1, padx=28, pady=28)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 12) if column == 0 else (12, 0))
            tk.Label(card, text=eyebrow, bg="white", fg="#56737F", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 24))
            tk.Label(card, text=name, bg="white", fg="#172B3B", font=("Segoe UI", 30, "bold")).pack(anchor="w")
            title = tk.Label(card, text=heading, bg="white", fg="#172B3B", font=("Segoe UI", 14, "bold"), justify="left", anchor="w")
            title.pack(fill="x", pady=(12, 8))
            copy = tk.Label(card, text=description, bg="white", fg="#65747F", font=("Segoe UI", 11), justify="left", anchor="w")
            copy.pack(fill="x")
            def fit(event, labels=(title, copy)):
                for label in labels:
                    label.configure(wraplength=max(140, event.width-56))
            card.bind("<Configure>", fit)
            permitted = self.user["role"] == "admin" or self.user["role"] == name.lower()
            ttk.Button(card, text=f"Open {name}" if permitted else "Access limited to your role",
                       style="Primary.TButton", command=lambda area=name: self.dashboard(area),
                       state="normal" if permitted else "disabled").pack(side="bottom", fill="x", pady=(24, 0))
            tk.Label(card, text=detail, bg="white", fg="#65747F", font=("Segoe UI", 10)).pack(side="bottom", anchor="w")
        ttk.Label(panel, text="LOCAL WORKSPACE  ·  Your existing records and permissions apply.",
                  foreground="#65747F").pack(anchor="w", pady=(24, 0))

    def dashboard(self,area):
        self.area=area
        self.clear()
        bar=ttk.Frame(self.root,padding=10);bar.pack(fill="x")
        ttk.Label(bar,text=f"CANIVRO  /  {area}",style="Heading.TLabel").pack(side="left")
        ttk.Button(bar,text="Sign out",command=self.safe(self.logout)).pack(side="right")
        ttk.Button(bar,text="Work areas",command=self.module_home).pack(side="right",padx=8)
        ttk.Label(bar,text=f'{self.user["username"]} | {self.user["role"]} | Offline').pack(side="right",padx=14)
        self.tabs=ttk.Notebook(self.root);self.tabs.pack(fill="both",expand=True,padx=10,pady=(0,10));self.pages={}
        tabs=([("Stock",self.stock),("Documents",self.documents),("Reports",self.reports),("Barcode labels",self.barcode)]
              if area=="Stock" else [("Accounts",self.accounts),("Documents",self.documents),("Reports",self.reports)])
        if self.user["role"]=="admin":tabs.append(("Administration",self.admin))
        for name,fn in tabs:
            page=ttk.Frame(self.tabs,padding=10);self.tabs.add(page,text=name);self.pages[str(page)]=(page,fn)
        self.tabs.bind("<<NotebookTabChanged>>",self.safe(self.refresh));self.refresh()

    def logout(self):
        self.svc.request("/api/logout",{})
        self.svc.csrf=self.svc.request("/api/session")["csrf"];self.user=None;self.login()

    def refresh(self,event=None):
        tab=self.tabs.select()
        if not tab:return
        frame,fn=self.pages[tab]
        for c in frame.winfo_children():c.destroy()
        fn(frame)

    def table(self,frame,records,buttons=(),cols=None):
        bar=ttk.Frame(frame);bar.pack(fill="x",pady=(0,8))
        grid=Grid(frame)
        for title,fn in buttons:ttk.Button(bar,text=title,command=self.safe(lambda f=fn:f(grid))).pack(side="left",padx=3)
        ttk.Button(bar,text="Refresh",command=self.safe(self.refresh)).pack(side="left",padx=3)
        ttk.Button(bar,text="Export CSV",command=self.safe(grid.export)).pack(side="right")
        search=tk.StringVar();ttk.Entry(bar,textvariable=search,width=20).pack(side="right",padx=5)
        ttk.Label(bar,text="Search").pack(side="right")
        grid.pack(fill="both",expand=True);grid.load(records,cols)
        search.trace_add("write",lambda *_:grid.load([r for r in records if search.get().casefold() in str(r).casefold()],cols))
        return grid

    def show_table(self,title,records,cols=None):
        win=tk.Toplevel(self.root);win.title(title);win.geometry("950x550")
        grid=Grid(win);grid.pack(fill="both",expand=True);grid.load(records,cols)
        ttk.Button(win,text="Export CSV",command=self.safe(grid.export)).pack(pady=6)

    def form(self,title,fields,endpoint,extra=None,secret=()):
        def submit(data):
            self.svc.request(endpoint,{**(extra or {}),**data});self.refresh()
        ask(self.root,title,fields,submit,secret)

    def stock(self,frame):
        cat=self.svc.request("/api/catalog");data=cat["items"]
        for r in data:r["price"]=f'{r["price"]/100:.2f}'
        def edit(row=None):
            r=row or {}
            fields=[f(k,l,r.get(k,"")) for k,l in [("sku","SKU"),("design","Design"),("color","Color"),("size","Size"),("textile","Textile"),("barcode","Barcode")]]
            fields += [f("category","Category",r.get("category_id",""),picks(cat["categories"],blank=True)),f("price","Price",r.get("price","0")),f("currency","Currency",r.get("currency","USD"),options(CUR))]
            self.form("Stock variant",fields,"/api/items",{"id":r["id"]} if row else {})
        buttons=[("Add variant",lambda g:edit()),("Edit variant",lambda g:edit(g.one()))] if self.user["role"] in ("admin","stock") else []
        self.table(frame,data,buttons,["id","sku","design","color","size","textile","category","barcode","qty","price","currency"])

    def accounts(self,frame):
        data=self.svc.request("/api/accounts")
        def edit(row=None):
            r=row or {}
            fields=[f("code","Code",r.get("code","")),f("name","Name",r.get("name","")),f("kind","Type",r.get("kind","Customer"),options(("Customer","Supplier","Both"))),f("phone","Phone",r.get("phone","")),f("address","Address",r.get("address",""))]
            self.form("Contact",fields,"/api/parties",{"id":r["id"]} if row else {})
        self.table(frame,data["parties"],[("Add contact",lambda g:edit()),("Edit contact",lambda g:edit(g.one())),("Cheques",lambda g:self.show_table("Cheques",data["cheques"])),("Chart",lambda g:self.show_table("Chart of accounts",data["chart"]))],["id","code","name","kind","phone","address"])

    def documents(self,frame):
        data=self.svc.request("/api/documents")
        data=[r for r in data if (r["kind"] in ("receipt","issue","transfer")) == (self.area=="Stock")]
        for r in data:r["total"]=f'{r["total"]/100:.2f}'
        def details(grid):
            ident=grid.one()["id"];d=self.svc.request(f"/api/documents/{ident}")
            win=tk.Toplevel(self.root);win.title(f"Document {ident}");win.geometry("950x600")
            ttk.Label(win,text=str(d["document"]),wraplength=900).pack(pady=8)
            for label,key in (("Lines","lines"),("Journal","journal")):
                ttk.Label(win,text=label).pack(anchor="w")
                g=Grid(win);g.pack(fill="both",expand=True);g.load(d[key])
        self.table(frame,data,[("New document",lambda g:self.new_document()),("Details",details),("Print preview",lambda g:self.preview(self.svc.request(f'/api/documents/{g.one()["id"]}/pdf',binary=True)))],["id","kind","business_date","party","location","total","currency"])

    def new_document(self):
        kinds=list(STOCK)+list(SETTLEMENT)+["voucher","cheque-clear","cheque-return"]
        kinds=[k for k in kinds if (k in {"receipt","issue","transfer"})==(self.area=="Stock")]
        ask(self.root,"New document",[f("kind","Document type",kinds[0],options(kinds))],lambda d:self.doc_form(d["kind"]))

    def doc_form(self,kind):
        cat=self.svc.request("/api/catalog");accounts=self.svc.request("/api/accounts") if self.user["role"]!="stock" else {}
        fields=[f("business_date","Date (YYYY-MM-DD)",TODAY()),f("currency","Currency","USD",options(CUR)),f("memo","Memo")]
        if kind in COMMERCIAL or kind in SETTLEMENT:
            required="Supplier" if kind in ("purchase","purchase-return","pay","cheque-out") else "Customer"
            fields.append(f("party","Contact","",picks([p for p in accounts["parties"] if p["kind"] in (required,"Both")])))
        if kind in STOCK:
            fields.append(f("location","Location",1,picks(cat["locations"])))
            if kind=="transfer":fields.append(f("destination","Destination","",picks(cat["locations"])))
            if kind in RETURN:fields.append(f("original","Original document ID"))
        elif kind in ("cheque-clear","cheque-return"):
            fields.append(f("cheque","Pending cheque","",[(f'{r["id"]} | {r["name"]} | {r["number"]}',r["id"]) for r in accounts["cheques"] if r["status"]=="Pending"]))
        else:
            fields.append(f("amount","Amount"))
            if kind=="voucher":
                for key in ("debit","credit"):fields.append(f(key,key.title(),"",picks(accounts["chart"],key="code")))
            if kind in ("cheque-in","cheque-out"):fields.extend([f("bank","Bank"),f("number","Cheque number"),f("due","Due date",TODAY())])
        ref=str(uuid4())
        def submit(d):
            payload={**d,"kind":kind,"reference":ref}
            if kind in STOCK:self.lines(payload,cat["items"])
            else:self.post(payload)
        ask(self.root,kind.replace("-"," ").title(),fields,submit)

    def post(self,payload):
        if not messagebox.askyesno("Post document","Post this transaction to the database?",parent=self.root):return False
        result=self.svc.request("/api/documents",payload);self.refresh()
        messagebox.showinfo("CANIVRO",f'Document {result["id"]} posted.',parent=self.root);return True

    def lines(self,payload,items):
        win=tk.Toplevel(self.root);win.title("Document lines");win.geometry("850x500")
        grid=Grid(win);grid.pack(fill="both",expand=True,padx=8,pady=8)
        lines=[];cols=["item","description","qty","price","original_line"];grid.load(lines,cols)
        mapping={r["id"]:r for r in items}
        def add():
            fields=[f("item","Item","",[(f'{r["sku"]} | {r["design"]} / {r["color"]} / {r["size"]}',r["id"]) for r in items]),f("qty","Quantity","1")]
            if payload["kind"] in ("sale","purchase"):fields.append(f("price","Unit price","0"))
            if payload["kind"] in RETURN:fields.append(f("original_line","Original line ID"))
            def save(d):
                r=mapping.get(d["item"])
                if not r:raise ValueError("Select an item.")
                lines.append({**d,"description":r["design"]+" / "+r["color"]+" / "+r["size"]});grid.load(lines,cols)
            ask(win,"Add line",fields,save)
        def remove():
            for r in grid.selected():lines.remove(r)
            grid.load(lines,cols)
        def submit():
            if self.post({**payload,"lines":lines}):win.destroy()
        bar=ttk.Frame(win);bar.pack(pady=8)
        for text,fn in [("Add line",add),("Remove selected",remove),("Post document",submit)]:
            ttk.Button(bar,text=text,command=self.safe(fn)).pack(side="left",padx=5)

    def reports(self,frame):
        allowed=["stock","documents"] if self.area=="Stock" else ["documents","journal","trial","statement"]
        fields=[f("type","Report","stock",options(allowed)),f("from","From date"),f("to","To date"),f("layout","Orientation","auto",options(("auto","portrait","landscape")))]
        if self.user["role"]!="stock":
            fields.append(f("contact","Contact (statement)","",picks(self.svc.request("/api/accounts")["parties"],blank=True)))
        ttk.Label(frame,text="Reports and printing",style="Heading.TLabel").pack(anchor="w",pady=10)
        ttk.Button(frame,text="Select report / print preview",command=self.safe(lambda:ask(self.root,"Report filters",fields,lambda d:self.preview(self.svc.request("/api/reports/pdf",query=d,binary=True))))).pack(anchor="w",pady=8)
        if self.user["role"]!="stock":ttk.Button(frame,text="Ledger / CSV",command=self.safe(lambda:self.show_table("Ledger",self.svc.request("/api/ledger")))).pack(anchor="w",pady=8)

    def barcode(self,frame):
        cat=self.svc.request("/api/catalog")
        def batch(g):
            ids=[r["id"] for r in g.selected()]
            ask(self.root,"Barcode print layout",[f("profile","Layout","four",options(("three","four","group"))),f("copies","Copies per item","1"),f("height","Override height mm (blank = original)")],lambda d:self.preview(self.svc.request("/api/labels",{**d,"items":ids},binary=True)))
        def archived(g):
            ask(self.root,"Archived labels",[f("profile","Layout","four",options(("three","four","group"))),f("group_page","Group page (optional)"),f("height","Override height mm (optional)")],lambda d:self.preview(self.svc.request("/api/access/labels",query=d,binary=True)))
        self.table(frame,cat["items"],[("Print selected",batch),("Archived batches",archived)],["id","sku","design","color","size","barcode"])

    def admin(self,frame):
        data=self.svc.request("/api/admin")
        def setup(kind):
            fields=[f("name","Name")]
            if kind=="chart":fields.insert(0,f("code","Account code"))
            if kind=="users":fields=[f("username","Username"),f("password","Password"),f("role","Role","stock",options(("admin","stock","accounts")))]
            self.form("Administration",fields,"/api/setup",{"kind":kind},("password",) if kind=="users" else ())
        def backup(g):
            result=self.svc.request("/api/backup",{});messagebox.showinfo("Backup",result["file"],parent=self.root);self.refresh()
        def disable(g):
            r=g.one()
            if messagebox.askyesno("Disable account",r["username"],parent=self.root):
                self.svc.request("/api/setup",{"kind":"disable","user":r["id"]});self.refresh()
        self.table(frame,data["users"],[("User",lambda g:setup("users")),("Disable",disable),("Category",lambda g:setup("categories")),("Location",lambda g:setup("locations")),("Chart",lambda g:setup("chart")),("Backup",backup),("Audit",lambda g:self.show_table("Audit",data["audit"])),("Import MDB",lambda g:self.import_mdb()),("Archive",lambda g:self.archive())],["id","username","role","active"])

    def import_mdb(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("Taleb Access database","*.mdb")])
        if not path:return
        p=Path(path);raw=p.read_bytes()
        def upload(action,fingerprint=""):
            return self.svc.request("/api/access/import",form={"database":(BytesIO(raw),p.name),"action":action,"fingerprint":fingerprint})
        review=upload("review")
        win=tk.Toplevel(self.root);win.title("Review source data before importing");win.geometry("700x550")
        text=tk.Text(win,wrap="word");text.pack(fill="both",expand=True);text.insert("1.0",json.dumps(review,indent=2,ensure_ascii=False));text.configure(state="disabled")
        def save(action):
            if messagebox.askyesno("Confirm import","Import into the current database?",parent=win):
                upload(action,review["sha256"]);win.destroy();self.refresh()
        bar=ttk.Frame(win);bar.pack(pady=8)
        for action in ("archive","opening"):ttk.Button(bar,text=action.title(),command=self.safe(lambda a=action:save(a))).pack(side="left",padx=5)

    def archive(self):
        data=self.svc.request("/api/access")
        def show(d):
            table=self.svc.request("/api/access/table",query={"table":d["table"]})
            self.show_table(d["table"],[dict(zip(table["columns"],row)) for row in table["rows"]],table["columns"])
        ask(self.root,"Archived Access tables",[f("table","Table","",[(r["name"],r["name"]) for r in data["tables"]])],show)

    def preview(self,raw):
        from .desktop_print import Preview
        Preview(self.root,raw)


def main():
    parser=argparse.ArgumentParser(description="CANIVRO desktop")
    parser.add_argument("--data",type=Path,default=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"Canivro")
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    svc=Service(args.data)
    if args.self_test:
        svc.store.backup()
        return
    root=tk.Tk()
    Thread(target=backup_loop,args=(svc.store,23),daemon=True).start()
    Desktop(root,svc)
    root.mainloop()


if __name__=="__main__":
    main()
