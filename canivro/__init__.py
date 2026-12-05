import functools
from pathlib import Path
import secrets
import sqlite3

from flask import Flask, abort, g, jsonify, render_template, request, send_file, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import Store, audit, rows
from .operations import CURRENCIES, day, integer, money, post, word
from .printing import labels

ROLES = ("admin","stock","accounts")


def create_app(data_dir, secure=False, demo=False):
    app = Flask(__name__)
    root = Path(data_dir)
    app.config.update(MAX_CONTENT_LENGTH=2_000_000, SESSION_COOKIE_SECURE=secure,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict")
    store = Store(root/"canivro.sqlite3")
    store.initialize()
    with store.connect(write=True) as db:
        db.execute("INSERT OR IGNORE INTO settings VALUES('secret',?)",(secrets.token_hex(48),))
        app.secret_key = db.execute("SELECT value FROM settings WHERE key='secret'").fetchone()[0]
    app.extensions["store"] = store

    def access(*allowed):
        def decorate(function):
            @functools.wraps(function)
            def wrapped(*args,**kwargs):
                if not g.user:
                    abort(401)
                if allowed and g.user["role"] not in allowed:
                    abort(403)
                return function(*args,**kwargs)
            return wrapped
        return decorate

    @app.before_request
    def authenticate():
        g.user = None
        if session.get("user"):
            with store.connect() as db:
                g.user = db.execute("SELECT id,username,role FROM users WHERE id=? AND active=1",
                                    (session["user"],)).fetchone()
        if request.method == "POST" and request.path.startswith("/api/") and (
            not session.get("csrf") or not secrets.compare_digest(
                session["csrf"],request.headers.get("X-CSRF-Token",""))
        ):
            abort(403)

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ValueError)
    @app.errorhandler(PermissionError)
    @app.errorhandler(sqlite3.IntegrityError)
    def user_error(error):
        if isinstance(error, PermissionError):
            return jsonify(error=str(error)),403
        if isinstance(error, sqlite3.IntegrityError):
            return jsonify(error="A record already exists or a selected reference is invalid."),409
        return jsonify(error=str(error)),400

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        app.logger.error("Database operation failed: %s", error)
        return jsonify(error="The database is temporarily unavailable."),503

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def http_error(error):
        return jsonify(error=error.name),error.code

    @app.get("/")
    def index():
        return render_template("index.html",demo=demo)

    @app.get("/branding/photo")
    def photo():
        for suffix in ("jpg","png","jpeg"):
            file = root/f"login-photo.{suffix}"
            if file.is_file():
                return send_file(file,mimetype="image/png" if suffix=="png" else "image/jpeg")
        return send_file(Path(app.static_folder)/"canivro-menswear.jpg")

    @app.get("/api/session")
    def current():
        return jsonify(csrf=session.setdefault("csrf",secrets.token_hex(32)),
                       user=dict(g.user) if g.user else None)

    @app.post("/api/login")
    def login():
        from time import time
        with store.connect() as db:
            user = db.execute("SELECT * FROM users WHERE username=? AND active=1",
                              (word(payload().get("username"),"username",64),)).fetchone()
        now = time()
        if now < session.get("next_login",0):
            return jsonify(error="Wait a few seconds before trying again."),429
        candidate = word(payload().get("password"),"password",160)
        if not user or not check_password_hash(user["password"],candidate):
            session["next_login"]=now+3
            return jsonify(error="Incorrect username or password."),401
        session.clear()
        session["user"]=user["id"]
        return current_after_login(user)

    def current_after_login(user):
        return jsonify(csrf=session.setdefault("csrf",secrets.token_hex(32)),
                       user={key:user[key] for key in ("id","username","role")})

    @app.post("/api/logout")
    @access()
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/catalog")
    @access()
    def catalog():
        with store.connect() as db:
            return jsonify(items=rows(db,"""SELECT i.*,c.name AS category,
              (SELECT coalesce(sum(qty),0) FROM balances WHERE item_id=i.id) AS qty
              FROM items i LEFT JOIN categories c ON c.id=i.category_id ORDER BY i.design,i.color,i.size"""),
              locations=rows(db,"SELECT * FROM locations ORDER BY name"),
              categories=rows(db,"SELECT * FROM categories ORDER BY name"),
              levels=rows(db,"SELECT * FROM balances"))

    @app.post("/api/items")
    @access("admin","stock")
    def item():
        data = payload()
        values=(word(data.get("sku"),"SKU",60),word(data.get("design"),"design"),
                word(data.get("color"),"color",60),word(data.get("size"),"size",30),
                word(data.get("textile",""),"textile",80,True),
                integer(data["category"]) if data.get("category") else None,
                word(data.get("barcode",""),"barcode",60,True),money(data.get("price","0")), data.get("currency"))
        if values[-1] not in CURRENCIES:
            raise ValueError("Choose a currency.")
        with store.connect(write=True) as db:
            editable = "sku,design,color,size,textile,category_id,barcode,price,currency"
            if data.get("id"):
                ident=integer(data["id"],maximum=2_000_000_000)
                assignments=",".join(f"{key}=?" for key in editable.split(","))
                if not db.execute(f"UPDATE items SET {assignments} WHERE id=?",(*values,ident)).rowcount:
                    abort(404)
            else:
                ident=db.execute(f"INSERT INTO items({editable}) VALUES(?,?,?,?,?,?,?,?,?)",values).lastrowid
            audit(db,g.user["id"],"catalog",ident)
        return jsonify(id=ident)

    @app.get("/api/accounts")
    @access("admin","accounts")
    def accounts():
        with store.connect() as db:
            return jsonify(parties=rows(db,"SELECT * FROM parties ORDER BY name"),chart=rows(db,"SELECT * FROM chart ORDER BY code"),
                cheques=rows(db,"""SELECT c.*,d.currency,d.total,d.kind,p.name,coalesce(e.status,'Pending') AS status FROM cheques c
                JOIN documents d ON d.id=c.document_id JOIN parties p ON p.id=d.party_id
                LEFT JOIN cheque_events e ON e.cheque_id=c.id ORDER BY c.due"""))

    @app.post("/api/parties")
    @access("admin","accounts")
    def party():
        data=payload()
        kind=data.get("kind")
        if kind not in ("Customer","Supplier","Both"):
            raise ValueError("Choose a contact type.")
        values=(word(data.get("code"),"code",40),word(data.get("name"),"name"),kind,
                word(data.get("phone",""),"phone",60,True),word(data.get("address",""),"address",250,True))
        with store.connect(write=True) as db:
            if data.get("id"):
                ident=integer(data["id"],maximum=2_000_000_000)
                if not db.execute("UPDATE parties SET code=?,name=?,kind=?,phone=?,address=? WHERE id=?",(*values,ident)).rowcount:
                    abort(404)
            else:
                ident=db.execute("INSERT INTO parties(code,name,kind,phone,address) VALUES(?,?,?,?,?)",values).lastrowid
            audit(db,g.user["id"],"contact",ident)
        return jsonify(id=ident)

    @app.post("/api/documents")
    @access()
    def create_document():
        with store.connect(write=True) as db:
            ident=post(db,g.user,payload())
        return jsonify(id=ident)

    def document_filter():
        clauses,args=[],[]
        for param,operator in (("from",">="),("to","<=")):
            if request.args.get(param):
                clauses.append(f"d.business_date{operator}?")
                args.append(day(request.args[param]))
        if g.user["role"] == "stock":
            clauses.append("d.kind IN ('receipt','issue','transfer')")
        elif g.user["role"] == "accounts":
            clauses.append("d.kind NOT IN ('receipt','issue','transfer')")
        return (" AND ".join(clauses) or "1=1"),args

    @app.get("/api/documents")
    @access()
    def documents():
        where,args=document_filter()
        with store.connect() as db:
            return jsonify(rows(db,f"""SELECT d.id,d.kind,d.business_date,d.total,d.currency,p.name AS party,l.name AS location
              FROM documents d LEFT JOIN parties p ON d.party_id=p.id LEFT JOIN locations l ON l.id=d.location_id
              WHERE {where} ORDER BY d.id DESC LIMIT 1000""",args))

    @app.get("/api/documents/<int:ident>")
    @access()
    def details(ident):
        where,args=document_filter()
        with store.connect() as db:
            result=rows(db,f"""SELECT d.*,p.name AS party,p.address,l.name AS location, t.name AS destination
               FROM documents d LEFT JOIN parties p ON d.party_id=p.id LEFT JOIN locations l ON l.id=d.location_id
               LEFT JOIN locations t ON t.id=d.destination_id WHERE d.id=? AND {where}""", (ident,*args))
            if not result:
                abort(404)
            return jsonify(document=result[0],lines=rows(db,"SELECT * FROM lines WHERE document_id=? ORDER BY id",(ident,)),
                journal=rows(db,"SELECT j.*,c.name FROM journal j JOIN chart c ON c.code=j.account WHERE document_id=?",(ident,)))

    @app.get("/api/ledger")
    @access("admin","accounts")
    def ledger():
        where,args=document_filter()
        with store.connect() as db:
            return jsonify(rows(db,f"""SELECT d.business_date,d.id,d.currency,c.code,c.name,p.name AS party,j.debit,j.credit
                FROM journal j JOIN documents d ON d.id=j.document_id JOIN chart c ON c.code=j.account
                LEFT JOIN parties p ON p.id=d.party_id WHERE {where} ORDER BY d.business_date,d.id,j.id""",args))

    @app.post("/api/labels")
    @access("admin","stock")
    def print_labels():
        data=payload()
        quantity=integer(data.get("copies"),maximum=100)
        picks=data.get("items")
        if not isinstance(picks,list) or not 1<=len(picks)<=50 or len(picks)*quantity>500:
            raise ValueError("Choose up to 500 labels per print batch.")
        batch=[]
        with store.connect() as db:
            for ident in picks:
                item=db.execute("SELECT * FROM items WHERE id=?",(integer(ident),)).fetchone()
                if not item:
                    abort(404)
                batch.extend([item]*quantity)
        return send_file(labels(batch,data.get("profile"),data.get("height")),mimetype="application/pdf",
                         download_name="canivro-labels.pdf")

    @app.post("/api/setup")
    @access("admin")
    def setup():
        data=payload()
        kind=data.get("kind")
        with store.connect(write=True) as db:
            if kind in ("categories","locations"):
                db.execute(f"INSERT INTO {kind}(name) VALUES(?)",(word(data.get("name"),"name"),))
            elif kind=="chart":
                db.execute("INSERT INTO chart VALUES(?,?)",(word(data.get("code"),"account code",30),word(data.get("name"),"account name")))
            elif kind=="users":
                username=word(data.get("username"),"username",64)
                role=data.get("role")
                if role not in ROLES:
                    raise ValueError("Choose a staff role.")
                hashed=password_hash(data.get("password"))
                old=db.execute("SELECT id,role FROM users WHERE username=?",(username,)).fetchone()
                if old and old["id"] == g.user["id"] and role!="admin":
                    raise ValueError("Keep your own administrator role.")
                db.execute("""INSERT INTO users(username,password,role) VALUES(?,?,?) ON CONFLICT(username)
                    DO UPDATE SET password=excluded.password,role=excluded.role,active=1""",(username,hashed,role))
            elif kind=="disable":
                ident=integer(data.get("user"),maximum=2_000_000_000)
                if ident==g.user["id"]:
                    raise ValueError("You cannot disable your own account.")
                db.execute("UPDATE users SET active=0 WHERE id=?",(ident,))
            else:
                raise ValueError("Choose an administration action.")
            audit(db,g.user["id"],"setup",kind)
        return jsonify(ok=True)

    @app.get("/api/admin")
    @access("admin")
    def admin():
        with store.connect() as db:
            return jsonify(users=rows(db,"SELECT id,username,role,active FROM users ORDER BY username"),
                audit=rows(db,"""SELECT a.*,u.username FROM audit a LEFT JOIN users u ON u.id=a.actor
                   ORDER BY a.id DESC LIMIT 100"""),
                backups=sorted([p.name for p in (root/"backups").glob("*.sqlite3")],reverse=True)[:30])

    @app.post("/api/backup")
    @access("admin")
    def backup():
        saved=store.backup()
        with store.connect(write=True) as db:
            audit(db,g.user["id"],"backup",saved.name)
        return jsonify(file=saved.name)

    return app


def payload():
    data=request.get_json()
    if not isinstance(data,dict):
        raise ValueError("Expected a form submission.")
    return data


def password_hash(value):
    password=word(value,"password",160)
    if len(password)<12:
        raise ValueError("Use at least 12 characters for the password.")
    return generate_password_hash(password)
