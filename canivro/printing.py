from io import BytesIO

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from .operations import integer

# Saved Access page margins in twips, converted to points. The per-label
# placement is adjustable separately from the margins recovered from Access.
MARGINS = {"single": (360,360,279,845), "four": (360,360,240,845)}


def labels(items, profile, height_mm):
    if not isinstance(profile,str) or profile not in MARGINS:
        raise ValueError("Choose a barcode layout.")
    row_height = integer(height_mm, 15, 80) * 72 / 25.4
    left, top, right, bottom = (value / 20 for value in MARGINS[profile])
    columns = 4 if profile == "four" else 1
    width, height = A4
    cell = (width-left-right)/columns
    per_page = int((height-top-bottom)//row_height)
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=A4)
    for index, item in enumerate(items):
        if index and index % (per_page*columns) == 0:
            pdf.showPage()
        row, column = divmod(index % (per_page*columns), columns)
        x, y = left+column*cell, height-top-(row+1)*row_height
        code = item["barcode"]
        if not code or any(not 32 <= ord(c) <= 126 for c in code):
            raise ValueError("Every printed item needs an ASCII barcode.")
        barcode = Code128(code,barHeight=18,barWidth=.73)
        scale = min(1,(cell-8)/barcode.width)
        if scale < .45:
            raise ValueError("A barcode is too wide for this layout.")
        pdf.saveState()
        pdf.translate(x+(cell-barcode.width*scale)/2,y+8)
        pdf.scale(scale,1)
        barcode.drawOn(pdf,0,0)
        pdf.restoreState()
        pdf.setFont("Helvetica",7)
        pdf.drawCentredString(x+cell/2,y+1,code)
        caption = f'{item["design"]} • {item["textile"]} • {item["size"]}'
        while pdf.stringWidth(caption,"Helvetica",7)>cell-5:
            caption=caption[:-1]
        pdf.drawCentredString(x+cell/2,y+28,caption)
    pdf.save()
    stream.seek(0)
    return stream
