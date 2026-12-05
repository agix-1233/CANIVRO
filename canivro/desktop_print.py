"""Native PDF preview and Windows printer output at physical page size."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

import pypdfium2 as pdfium
from PIL import ImageTk


class Preview(tk.Toplevel):
    def __init__(self,parent,raw):
        super().__init__(parent);self.title("CANIVRO • Print preview");self.geometry("900x750")
        self.raw=raw;self.doc=pdfium.PdfDocument(raw);self.index=0;self.zoom=1.0
        bar=ttk.Frame(self,padding=8);bar.pack(fill="x")
        self.status=ttk.Label(bar);self.status.pack(side="left",padx=8)
        for label,fn in [("Previous",lambda:self.move(-1)),("Next",lambda:self.move(1)),("Zoom +",lambda:self.scale(1.25)),("Zoom −",lambda:self.scale(.8)),("Save PDF",self.save),("Print",self.print_dialog)]:
            ttk.Button(bar,text=label,command=lambda f=fn:self.guard(f)).pack(side="left",padx=3)
        frame=ttk.Frame(self);frame.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(frame,bg="#777777")
        y=ttk.Scrollbar(frame,orient="vertical",command=self.canvas.yview)
        x=ttk.Scrollbar(frame,orient="horizontal",command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        self.canvas.grid(row=0,column=0,sticky="nsew");y.grid(row=0,column=1,sticky="ns");x.grid(row=1,column=0,sticky="ew")
        frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        self.protocol("WM_DELETE_WINDOW",self.close);self.draw()

    def guard(self,fn):
        try:fn()
        except Exception as exc:messagebox.showerror("Print preview",str(exc),parent=self)

    def draw(self):
        page=self.doc[self.index]
        bitmap=page.render(scale=self.zoom)
        try:self.image=ImageTk.PhotoImage(bitmap.to_pil().copy())
        finally:bitmap.close();page.close()
        self.canvas.delete("all");self.canvas.create_image(12,12,image=self.image,anchor="nw");self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.status.configure(text=f"{self.index+1}/{len(self.doc)} • {self.zoom:.0%}")

    def move(self,delta):
        self.index=max(0,min(len(self.doc)-1,self.index+delta));self.draw()

    def scale(self,factor):
        self.zoom=max(.5,min(3,self.zoom*factor));self.draw()

    def save(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".pdf",filetypes=[("PDF","*.pdf")])
        if path:Path(path).write_bytes(self.raw)

    def close(self):
        self.doc.close();self.destroy()

    def print_dialog(self):
        import win32print
        from .desktop import ask, f
        printers=[r[2] for r in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
        if not printers:raise ValueError("No Windows printers installed.")
        try:default=win32print.GetDefaultPrinter()
        except Exception:default=printers[0]
        ask(self,"Print at actual size",[f("printer","Windows printer",default,[(p,p) for p in printers])],lambda d:self.print_pages(d["printer"]))

    def print_pages(self,printer):
        import win32ui
        import win32con
        from PIL import ImageWin
        if not printer:raise ValueError("Select a printer.")
        dc=win32ui.CreateDC();dc.CreatePrinterDC(printer)
        started=False
        try:
            dx=dc.GetDeviceCaps(win32con.LOGPIXELSX);dy=dc.GetDeviceCaps(win32con.LOGPIXELSY)
            pw=dc.GetDeviceCaps(win32con.PHYSICALWIDTH);ph=dc.GetDeviceCaps(win32con.PHYSICALHEIGHT)
            ox=dc.GetDeviceCaps(win32con.PHYSICALOFFSETX);oy=dc.GetDeviceCaps(win32con.PHYSICALOFFSETY)
            for p in self.doc:
                try:
                    w,h=p.get_size()
                    if abs(w/72-pw/dx)>.2 or abs(h/72-ph/dy)>.2:
                        raise ValueError("Printer paper or orientation differs from PDF. Set A4 and matching orientation in Windows printer preferences.")
                finally:p.close()
            dc.StartDoc("CANIVRO");started=True
            for p in self.doc:
                try:
                    w,h=p.get_size();bitmap=p.render(scale=300/72)
                    try:
                        image=bitmap.to_pil().convert("RGB")
                        dc.StartPage()
                        ImageWin.Dib(image).draw(dc.GetHandleOutput(),(-ox,-oy,round(w*dx/72)-ox,round(h*dy/72)-oy))
                        dc.EndPage()
                    finally:bitmap.close()
                finally:p.close()
            dc.EndDoc();started=False
        finally:
            if started:dc.AbortDoc()
            dc.DeleteDC()
