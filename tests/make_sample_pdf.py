"""Builds a small fake textbook: a table-of-contents page, pages with printed numbers (PDF page = printed + 1),
a table, and one scanned-style image page. Run: python tests/make_sample_pdf.py"""
import fitz
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.platypus import Table
from PIL import Image, ImageDraw, ImageFont
import pathlib

HERE = pathlib.Path(__file__).parent

def build():
    tmp = HERE / "_tmp.pdf"
    c = canvas.Canvas(str(tmp), pagesize=A4)
    def foot(n): c.setFont("Helvetica", 10); c.drawString(300, 30, str(n))
    c.setFont("Helvetica", 11)
    for i, l in enumerate(["Table of Contents", "Unit 3. Linear equations and inequalities ........ 1", "6. Equations and inequalities ........ 1",
                           "Unit 9. Measures of dispersion ........ 5", "21. Variance ........ 5"]):
        c.drawString(60, 780 - 18 * i, l)
    c.showPage()
    c.setFont("Helvetica-Bold", 14); c.drawString(60, 780, "Unit 3. Linear equations and inequalities"); c.setFont("Helvetica", 11)
    for i, l in enumerate(["To solve a linear inequality, isolate x as in an equation.",
                           "When you multiply or divide both sides by a negative number, the sign of the inequality is reversed.",
                           "Example: -2x + 6 > 10 gives -2x > 4, so x < -2."]):
        c.drawString(60, 750 - 18 * i, l)
    foot(1); c.showPage()
    c.drawString(60, 780, "Check your result by testing a value on the number line."); foot(2); c.showPage()
    c.drawString(60, 780, "Table of values of f(x) = 2x + 1")
    t = Table([["x", "-1", "0", "1", "2"], ["f(x)", "-1", "1", "3", "5"]], colWidths=[60] * 5)
    t.setStyle([("GRID", (0, 0), (-1, -1), 0.5, (0, 0, 0))]); t.wrapOn(c, 400, 100); t.drawOn(c, 60, 700); foot(3); c.showPage()
    c.drawString(60, 780, "A function maps each x to one value of y."); foot(4); c.showPage()
    c.drawString(60, 780, "Unit 9. Measures of dispersion  The standard deviation is the square root of the variance."); foot(5); c.showPage()
    c.save()
    img = Image.new("RGB", (1240, 400), "white"); d = ImageDraw.Draw(img)
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
    except Exception: f = ImageFont.load_default()
    d.text((60, 60), "The variance measures how far values are from the mean.", font=f, fill="black")
    png = HERE / "_scan.png"; img.save(png)
    a = fitz.open(str(tmp)); s = fitz.open(); p = s.new_page(width=595, height=300); p.insert_image(p.rect, filename=str(png)); a.insert_pdf(s)
    a.save(str(HERE / "sample_book.pdf")); tmp.unlink(); png.unlink()

if __name__ == "__main__":
    build(); print("ok")
