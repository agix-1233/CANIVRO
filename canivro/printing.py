from decimal import Decimal, InvalidOperation
from io import BytesIO

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

# Left, top, right, bottom, detail width, detail height, and across count.
# Twips come from the PrtMip record in the matched Access report body.
PROFILES = {
    "three": (2155,255,567,9639,7881,1290,3),
    "four": (1701,1134,314,4536,8732,1175,4),
    "group": (1985,240,240,792,2722,1318,3),
}


def labels(items, profile, height_mm=None):
    if not isinstance(profile,str) or profile not in PROFILES:
        raise ValueError("Choose a barcode layout.")
    left,top,right,bottom,detail_width,detail_height,columns = PROFILES[profile]
    left,top,right,bottom,detail_width,detail_height = (
        value/20 for value in (left,top,right,bottom,detail_width,detail_height)
    )
    row_height=detail_height
    if height_mm not in (None,""):
        try:
            mm=Decimal(str(height_mm))
            if not Decimal("15")<=mm<=Decimal("80"):
                raise ValueError()
            row_height=float(mm)*72/25.4
        except (ValueError,InvalidOperation):
            raise ValueError("Row height must be between 15 and 80 mm.") from None
    width,height=A4
    occupied = detail_width*(columns if profile=="group" else 1)
    cell=min(occupied,width-left-right)/columns
    per_page=int((height-top-bottom)//row_height)
    if not per_page:
        raise ValueError("The row height does not fit on this label page.")
    if not items:
        raise ValueError("There are no labels in this batch.")
    stream=BytesIO()
    pdf=Canvas(stream,pagesize=A4)
    pdf.setTitle("Canivro labels")
    for index,item in enumerate(items):
        if index and index%(per_page*columns)==0:
            pdf.showPage()
        row,column=divmod(index%(per_page*columns),columns)
        x,y=left+column*cell,height-top-(row+1)*row_height
        if not item:  # Retain empty slots from the archived print batch.
            continue
        if profile=="group":
            caption=fit(item["design"],"Helvetica-Bold",10,cell-6)
            pdf.setFont("Helvetica-Bold",10)
            pdf.drawCentredString(x+cell/2,y+row_height/2,caption)
            continue
        code=item["barcode"]
        if not code or any(not 32<=ord(c)<=126 for c in code):
            raise ValueError("Every printed item needs an ASCII barcode.")
        barcode=Code128(code,barHeight=18,barWidth=.73)
        scale=min(1,(cell-8)/barcode.width)
        if scale<.45:
            raise ValueError("A barcode is too wide for this layout.")
        middle=y+row_height/2
        pdf.saveState()
        pdf.translate(x+(cell-barcode.width*scale)/2,middle-9)
        pdf.scale(scale,1)
        barcode.drawOn(pdf,0,0)
        pdf.restoreState()
        pdf.setFont("Helvetica",7)
        pdf.drawCentredString(x+cell/2,middle-17,code)
        caption=fit(f'{item["design"]} • {item["textile"]} • {item["size"]}',"Helvetica",7,cell-5)
        pdf.drawCentredString(x+cell/2,middle+13,caption)
    pdf.save()
    stream.seek(0)
    return stream


def fit(caption,font,size,width):
    while caption and stringWidth(caption,font,size)>width:
        caption=caption[:-1]
    return caption
