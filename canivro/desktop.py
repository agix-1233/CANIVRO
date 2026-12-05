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
        self.clear();first=self.svc.needs_admin()
        self.root.geometry("1200x760");self.root.minsize(900,600)
        self.root.columnconfigure(0,weight=3);self.root.columnconfigure(1,weight=2);self.root.rowconfigure(0,weight=1)
        hero=tk.Frame(self.root,bg="#9da6b0");hero.grid(row=0,column=0,sticky="nsew")
        hero.rowconfigure(0,weight=1);hero.columnconfigure(0,weight=1)
        photo=self._login_photo()
        if photo is not None:
            photo_view=tk.Label(hero,bg="#9da6b0",borderwidth=0)
            photo_view.grid(row=0,column=0,sticky="nsew")
            resize_job=None
            def resize_photo(event):
                nonlocal resize_job
                if resize_job is not None:
                    self.root.after_cancel(resize_job)
                def draw():
                    if not photo_view.winfo_exists():
                        return
                    width,height=max(1,photo_view.winfo_width()),max(1,photo_view.winfo_height())
                    image=ImageOps.fit(photo,(width,height),method=Image.Resampling.LANCZOS)
                    self.login_photo=ImageTk.PhotoImage(image)
                    photo_view.configure(image=self.login_photo)
                resize_job=self.root.after(90,draw)
            photo_view.bind("<Configure>",resize_photo)
        else:
            tk.Label(hero,text="CANIVRO",font=("Segoe UI",30,"bold"),fg="white",bg="#9da6b0").grid(row=0,column=0)
        caption=tk.Frame(hero,bg="#25344a",padx=20,pady=12)
        caption.place(relx=0,rely=1,anchor="sw",relwidth=1)
        tk.Label(caption,text="CANIVRO",font=("Segoe UI",20,"bold"),fg="white",bg="#25344a").pack(anchor="w")
        tk.Label(caption,text="Wholesale menswear operations  •  Offline desktop",font=("Segoe UI",10),fg="#d7dee8",bg="#25344a").pack(anchor="w")
        panel=tk.Frame(self.root,bg="#f7f8fa",padx=46,pady=42);panel.grid(row=0,column=1,sticky="nsew")
        panel.columnconfigure(0,weight=1)
        tk.Label(panel,text="CANIVRO",font=("Segoe UI",22,"bold"),fg="#203957",bg="#f7f8fa").pack(anchor="w",pady=(20,34))
        tk.Label(panel,text="Welcome back",font=("Georgia",27),fg="#162541",bg="#f7f8fa").pack(anchor="w")
        tk.Label(panel,text="Create your administrator" if first else "Sign in to manage stock, invoices and accounts",font=("Segoe UI",10),fg="#647184",bg="#f7f8fa",wraplength=360).pack(anchor="w",pady=(7,20))
        name,pwd,confirm=tk.StringVar(value="ALI"),tk.StringVar(),tk.StringVar()
        secrets=[]
        for label,var,hidden in [("Username",name,False),("Password",pwd,True)]+([("Confirm password",confirm,True)] if first else []):
            tk.Label(panel,text=label,font=("Segoe UI",10,"bold"),fg="#203957",bg="#f7f8fa").pack(anchor="w",pady=(8,3))
            e=ttk.Entry(panel,textvariable=var,width=36,show="*" if hidden else "");e.pack(fill="x",ipady=7)
            if hidden:secrets.append(e)
        shown=tk.BooleanVar();ttk.Checkbutton(panel,text="Show password",variable=shown,command=lambda:[e.configure(show="" if shown.get() else "*") for e in secrets]).pack(anchor="w",pady=8)
        if first:tk.Label(panel,text="Password must have at least 12 characters.",font=("Segoe UI",9),fg="#647184",bg="#f7f8fa").pack(anchor="w")
        def submit(event=None):
            nonlocal first
            if first:
                if pwd.get()!=confirm.get():raise ValueError("Passwords do not match.")
                self.svc.bootstrap(name.get(),pwd.get());first=False
            self.user=self.svc.request("/api/login",{"username":name.get(),"password":pwd.get()})["user"]
            pwd.set("");confirm.set("");self.module_home()
        ttk.Button(panel,text="Create administrator" if first else "Sign in",command=self.safe(submit)).pack(fill="x",pady=14,ipady=4)
        for e in secrets:e.bind("<Return>",self.safe(submit))
        secrets[0].focus_set()

    def _login_photo(self):
        if Image is None:
            return None
        candidates=[]
        data_root=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share")) / "Canivro"
        candidates.extend([data_root/"login-photo.jpg",data_root/"login-photo.png",Path(__file__).with_name("static")/"family-photo.jpg",Path(__file__).with_name("static")/"family-photo.png"])
        source=next((p for p in candidates if p.exists()),None)
        if source is None:
            return None
        try:
            image=Image.open(source).convert("RGB")
            image=ImageEnhance.Contrast(image).enhance(.92)
            silver=Image.new("RGB",image.size,(205,211,217))
            return Image.blend(image,silver,.22)
        except (OSError,ValueError):
            return None

    def module_home(self):
        self.clear()
        panel=ttk.Frame(self.root,padding=36);panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="CANIVRO Wholesale",style="Heading.TLabel").pack(anchor="w",pady=(12,5))
        ttk.Label(panel,text=f'Welcome, {self.user["username"]}. Choose your work area.').pack(anchor="w",pady=(0,35))
        choices=ttk.Frame(panel);choices.pack(fill="both",expand=True)
        choices.columnconfigure(0,weight=1);choices.columnconfigure(1,weight=1)
        choices.rowconfigure(0,weight=1)
        for column,(name,description) in enumerate((("Stock","Designs, sizes, stock movements and barcode labels"),("Accounts","Clients, invoices, payments, cheques and reports"))):
            card=ttk.Frame(choices,padding=32,relief="solid",borderwidth=1)
            card.grid(row=0,column=column,sticky="nsew",padx=(0,12) if column==0 else (12,0))
            ttk.Label(card,text=name,style="Heading.TLabel").pack(anchor="w",pady=(35,12))
            ttk.Label(card,text=description,wraplength=290).pack(anchor="w",pady=(0,28))
            permitted=self.user["role"]=="admin" or self.user["role"]==(name.lower())
            ttk.Button(card,text=f"Open {name}",command=lambda area=name:self.dashboard(area),state="normal" if permitted else "disabled").pack(anchor="w")
        ttk.Button(panel,text="Sign out",command=self.safe(self.logout)).pack(anchor="e",pady=(18,0))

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
