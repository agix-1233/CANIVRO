"""Print layouts shared by the preview and the PDF download."""
from collections import defaultdict
from datetime import date
from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape

from arabic_reshaper import reshape
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

INK = colors.HexColor("#172740")
MUTED = colors.HexColor("#52637a")
LINE = colors.HexColor("#dce3ed")
LIGHT = colors.HexColor("#f2f5f9")
ASSETS = Path(__file__).with_name("static")
FONT = ASSETS/"fonts"
for family,file in (("CanivroText","DejaVuSans.ttf"),("CanivroBold","DejaVuSans-Bold.ttf"),
                    ("CanivroDisplay","DejaVuSerif.ttf")):
    pdfmetrics.registerFont(TTFont(family,str(FONT/file)))


def visual(value):
    string = str(value if value is not None else "—")
    if re.search(r"[\u0590-\u08ff]",string):
        string = get_display(reshape(string))
    # Allow hard wraps in dense archive tables and long references.
    return escape(string).replace("\n","<br/>")


def price(value,currency=""):
    return f"{currency} {value/100:,.2f}".strip()


INVOICE_MARGINS = (360,480,279,904)  # Left, top, right, bottom in Access twips.


def page_report(title, description, columns, records, figures=(), numeric=(), layout="auto", margins=None):
    stream=BytesIO()
    wide=layout=="landscape" or (layout=="auto" and len(columns)>6)
    left,top,right_margin,bottom = (38,15,38,22) if margins is None else (value/20 for value in margins)
    pdf=SimpleDocTemplate(stream,pagesize=landscape(A4) if wide else A4,
                          leftMargin=left,rightMargin=right_margin,topMargin=top+55,bottomMargin=bottom+24,
                          title=title,author="Canivro")
    body=ParagraphStyle("body",fontName="CanivroText",fontSize=8.3,leading=12,textColor=INK,splitLongWords=True)
    right=ParagraphStyle("right",parent=body,alignment=TA_RIGHT)
    head=ParagraphStyle("head",parent=body,fontName="CanivroBold",fontSize=8,textColor=colors.white)
    heading=ParagraphStyle("heading",fontName="CanivroDisplay",fontSize=25,leading=32,textColor=INK)
    note=ParagraphStyle("note",fontName="CanivroText",fontSize=9,leading=14,textColor=MUTED)
    figure=ParagraphStyle("figure",parent=body,fontName="CanivroBold",fontSize=10,leading=14)
    elements=[Paragraph(visual(title),heading),Paragraph(visual(description),note),Spacer(1,16)]
    if figures:
        summary=LongTable([[Paragraph(visual(v),figure) for v in figures]],colWidths=[pdf.width/len(figures)]*len(figures))
        summary.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LIGHT),("BOX",(0,0),(-1,-1),.5,LINE),
                                     ("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10)]))
        elements.extend([summary,Spacer(1,15)])
    grid=[[Paragraph(visual(key),head) for key in columns]]
    grid.extend([[Paragraph(visual(value),right if index in numeric else body) for index,value in enumerate(row)]
                 for row in records])
    if len(grid)==1:
        elements.append(Paragraph("No records match these filters.",note))
    else:
        weights = [1.55 if key in {"Design","Description","Account","Contact","Name","Item"} else
                   .83 if key in {"Size","Qty","Code","Document","Units"} else 1.08 for key in columns]
        table=LongTable(grid,colWidths=[pdf.width*weight/sum(weights) for weight in weights],repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),INK),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT]),
            ("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,0),.6,INK),
            ("LINEBELOW",(0,1),(-1,-1),.25,LINE),("TOPPADDING",(0,0),(-1,-1),7),
            ("BOTTOMPADDING",(0,0),(-1,-1),7)]))
        elements.append(table)

    def furniture(canvas,document):
        width,height=document.pagesize
        canvas.saveState()
        canvas.drawImage(str(ASSETS/"canivro-mark.png"),left,height-top-34,width=23,height=26,mask="auto",preserveAspectRatio=True)
        canvas.setFont("CanivroBold",12)
        canvas.setFillColor(INK)
        canvas.drawString(left+34,height-top-24,"CANIVRO")
        canvas.setFont("CanivroText",8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(width-right_margin,height-top-24,"Wholesale operations")
        canvas.setStrokeColor(LINE)
        canvas.line(left,height-top-40,width-right_margin,height-top-40)
        canvas.line(left,bottom+15,width-right_margin,bottom+15)
        canvas.drawString(left,bottom+1,f"Generated {date.today().isoformat()}")
        canvas.drawRightString(width-right_margin,bottom+1,f"Page {document.page}")
        canvas.restoreState()

    pdf.build(elements,onFirstPage=furniture,onLaterPages=furniture)
    stream.seek(0)
    return stream


def business_report(kind, data, description, layout):
    if kind=="stock":
        columns=["SKU","Design","Color","Size","Location","Units"]
        items={i["id"]:i for i in data["items"]}
        locations={l["id"]:l["name"] for l in data["locations"]}
        rows=[]
        for level in data["levels"]:
            item=items[level["item_id"]]
            rows.append((item["sku"],item["design"],item["color"],item["size"],
                         locations[level["location_id"]],f'{level["qty"]:,}'))
        rows.sort()
        return page_report("Stock on hand",description,columns,rows,
                           (f'{sum(l["qty"] for l in data["levels"]):,} units',f'{len(data["items"]):,} variants'),(5,),layout)
    if kind=="documents":
        rows=[[d["id"],title_kind(d["kind"]),d["business_date"],d["party"] or d["location"],
               d["currency"],price(d["total"])] for d in data]
        return page_report("Document activity",description,["Document","Type","Date","Contact","Currency","Total"],
                           rows,(f"{len(rows):,} documents",),(5,),layout)
    if kind=="trial":
        totals=defaultdict(lambda:[0,0])
        for j in data:
            pair=totals[(j["code"],j["name"],j["currency"])]
            pair[0]+=j["debit"]
            pair[1]+=j["credit"]
        rows=[[c,n,k,price(v[0]),price(v[1]),price(v[0]-v[1])] for (c,n,k),v in sorted(totals.items())]
        return page_report("Trial balance",description,["Code","Account","Currency","Debit","Credit","Balance"],
                           rows,(f"{len(rows):,} account / currency balances",),(3,4,5),layout)
    rows=[[j["business_date"],j["id"],j["party"],j["name"],j["currency"],price(j["debit"]),price(j["credit"])]
          for j in data if kind=="journal" or (j["party"] and j["code"] in ("1100","2000"))]
    return page_report("Journal" if kind=="journal" else "Contact activity",description,
                       ["Date","Document","Contact","Account","Currency","Debit","Credit"],rows,
                       (f"{len(rows):,} postings",),(5,6),layout)


def title_kind(value):
    special={"sale":"Sales invoice","purchase":"Purchase invoice","receive":"Customer payment",
             "pay":"Supplier payment","receipt":"Stock receipt","issue":"Stock issue","transfer":"Stock transfer"}
    return special.get(value,value.replace("-"," ").capitalize())


def document_report(data,layout):
    d=data["document"]
    description=" · ".join(str(value) for value in (d["business_date"],d["party"] or d["location"],d["address"],d["memo"]) if value)
    financial=d["kind"] not in {"receipt","issue","transfer"}
    if data["lines"]:
        columns=["SKU","Description","Qty","Unit price","Line total"] if financial else ["SKU","Description","Qty"]
        rows=[[l["sku"],l["description"],l["qty"],*([price(l["price"]),price(l["qty"]*l["price"])] if financial else [])]
              for l in data["lines"]]
        numeric=(2,3,4) if financial else (2,)
    else:
        columns=["Ledger account","Debit","Credit"]
        rows=[[j["name"],price(j["debit"]),price(j["credit"])] for j in data["journal"]]
        numeric=(1,2)
    figures=(f'Total {price(d["total"],d["currency"])}',) if financial else ()
    margins=INVOICE_MARGINS if d["kind"] in {"sale","purchase","sale-return","purchase-return"} else None
    return page_report(f'{title_kind(d["kind"])} #{d["id"]}',description,columns,rows,figures,numeric,layout,margins)
