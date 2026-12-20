"""Builds Systolic_Array_Report.docx.  Run: python3 docs/report/build_report.py
Needs python-docx and pdftotext. The page numbers in the table of contents are
read from Systolic_Array_Report.pdf (an export of the .docx). If the layout
changes: build, export a new PDF, then build again."""
import re, subprocess
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL, WD_TAB_ALIGNMENT, WD_TAB_LEADER, WD_COLOR_INDEX
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
NAME = "Systolic_Array_Report"
WIDTH = 16.0   # text width in cm


def el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


class Report:
    def __init__(self, pages):
        self.pages, self.heads = pages, []
        self.nfig = self.ntab = 0
        d = self.d = Document()
        s = d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)
        s.different_first_page_header_footer = True
        def font(st, name, size, bold=None, color=None, before=0, after=0, line=None, keep=None):
            st = d.styles[st]; st.font.name = name; st.font.size = Pt(size)
            rf = st.element.get_or_add_rPr().get_or_add_rFonts()
            for a in list(rf.attrib):
                if "Theme" in a: del rf.attrib[a]
            for a in ("ascii", "hAnsi", "eastAsia", "cs"): rf.set(qn("w:" + a), name)
            if bold is not None: st.font.bold = bold
            st.font.italic = False
            st.font.color.rgb = RGBColor.from_string(color or "191919")
            pf = st.paragraph_format; pf.space_before, pf.space_after = Pt(before), Pt(after)
            if line: pf.line_spacing = line
            if keep is not None: pf.keep_with_next = keep
        font("Normal", "Times New Roman", 12, after=8, line=1.15)
        font("Title", "Arial", 24, True, "1F3864", after=10)
        font("Heading 1", "Arial", 17, True, "1F3864", 0, 10, keep=True)
        font("Heading 2", "Arial", 13, True, "1F3864", 14, 6, keep=True)
        font("Caption", "Arial", 9.5, False, "444444", 4, 12)
        font("List Bullet", "Times New Roman", 12, after=4, line=1.15)
        font("List Number", "Times New Roman", 12, after=4, line=1.15)
        pb = d.styles["Title"].element.pPr.find(qn("w:pBdr"))
        if pb is not None: d.styles["Title"].element.pPr.remove(pb)
        f = s.footer.paragraphs[0]; f.alignment = AL.CENTER
        self.field(f, "PAGE", "1")
        d.settings.element.find(qn("w:zoom")).set(qn("w:percent"), "100")
        st = d.settings.element; comp = st.find(qn("w:compat"))
        if comp is None:
            comp = el("w:compat"); nxt = st.find(qn("w:rsids")); nxt = nxt if nxt is not None else st.find(qn("m:mathPr")); nxt.addprevious(comp)
        comp.append(el("w:compatSetting", name="compatibilityMode", uri="http://schemas.microsoft.com/office/word", val="15"))
        d.core_properties.title = "Systolic-Array Accelerator for Neural Network Inference"
        d.core_properties.author = ""

    # -- inline text: **bold**, *italic*, `code`, [[placeholder]] --
    def runs(self, p, text, size=None, bold=False):
        for part in re.split(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+`|\[\[.+?\]\])", text):
            if not part: continue
            if part.startswith("**"): r = p.add_run(part[2:-2]); r.bold = True
            elif part.startswith("[["): r = p.add_run("[" + part[2:-2] + "]"); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            elif part.startswith("*"): r = p.add_run(part[1:-1]); r.italic = True
            elif part.startswith("`"):
                r = p.add_run(part[1:-1]); r.font.name = "Courier New"
                r.font.size = Pt((size or 12) - 1.5)
                continue
            else: r = p.add_run(part)
            if size: r.font.size = Pt(size)
            if bold: r.bold = True
        return p

    def field(self, p, instr, cached):
        for kind in ("begin", None, "separate", "text", "end"):
            r = p.add_run()
            if kind is None:
                t = el("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = f" {instr} "; r._r.append(t)
            elif kind == "text": r.text = cached
            else: r._r.append(el("w:fldChar", fldCharType=kind))

    def p(self, *texts):
        for t in texts: self.runs(self.d.add_paragraph(), t)
    def h1(self, t):
        h = self.d.add_heading(t, 1); h.paragraph_format.page_break_before = True; self.heads.append((1, t))
    def h2(self, t): self.d.add_heading(t, 2); self.heads.append((2, t))
    def bullets(self, *items):
        for t in items: self.runs(self.d.add_paragraph(style="List Bullet"), t)
    def steps(self, *items):
        """Numbered list that restarts at 1 each time."""
        num = self.d.part.numbering_part.numbering_definitions._numbering
        base = self.d.styles["List Number"].element.pPr.numPr.numId.val
        absid = num.num_having_numId(base).abstractNumId.val
        n = num.add_num(absid); n.add_lvlOverride(0).add_startOverride(1)
        for t in items:
            p = self.runs(self.d.add_paragraph(style="List Number"), t)
            pr = p._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val = 0; pr.get_or_add_numId().val = n.numId
    def eq(self, *lines):
        for i, t in enumerate(lines):
            p = self.d.add_paragraph(); p.alignment = AL.CENTER
            p.paragraph_format.space_after = Pt(10 if i == len(lines)-1 else 2)
            p.paragraph_format.keep_with_next = i < len(lines)-1
            self.runs(p, t)
    def code(self, text):
        lines = text.strip("\n").split("\n")
        for i, l in enumerate(lines):
            p = self.d.add_paragraph(); pf = p.paragraph_format
            pf.space_after = Pt(10 if i == len(lines)-1 else 0); pf.line_spacing = 1.0
            pf.left_indent = Cm(0.8); pf.keep_with_next = i < len(lines)-1
            r = p.add_run(l); r.font.name = "Courier New"; r.font.size = Pt(9.5)
            ppr = p._p.get_or_add_pPr(); shd = el("w:shd", val="clear", color="auto", fill="F2F2F2")
            ppr.find(qn("w:spacing")).addprevious(shd)
    def caption(self, kind, text, n, keep):
        p = self.d.add_paragraph(style="Caption")
        r = p.add_run(kind + " "); r.bold = True
        k = len(p.runs); self.field(p, f"SEQ {kind} \\* ARABIC", str(n))
        for r in p.runs[k:]: r.bold = True
        r = p.add_run(". "); r.bold = True
        self.runs(p, text, size=9.5); p.paragraph_format.keep_with_next = keep
        return p
    def fig(self, file, text, alt, width=WIDTH):
        self.nfig += 1
        p = self.d.add_paragraph(); p.alignment = AL.CENTER
        p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(6)
        pic = p.add_run().add_picture(str(FIG / file), width=Cm(width))
        pic._inline.docPr.set("descr", alt)
        self.caption("Figure", text, self.nfig, False)
    def table(self, text, widths, rows, num_from=1, bold_last=False, size=10):
        self.ntab += 1
        self.caption("Table", text, self.ntab, True).paragraph_format.space_after = Pt(4)
        k = WIDTH / sum(widths); widths = [w*k for w in widths]
        t = self.d.add_table(len(rows), len(widths)); t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        pr = t._tbl.tblPr
        b = el("w:tblBorders")
        for side in ("top", "bottom", "insideH"):
            b.append(el("w:" + side, val="single", sz=4 if side == "insideH" else 8, space=0,
                        color="CCCCCC" if side == "insideH" else "1F3864"))
        look = pr.find(qn("w:tblLayout"))
        look.addprevious(b)
        for i, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))): gc.set(qn("w:w"), str(int(widths[i]*567)))
        for ri, row in enumerate(rows):
            assert len(row) == len(widths), row
            tr = t.rows[ri]; trp = tr._tr.get_or_add_trPr(); trp.append(el("w:cantSplit"))
            if ri == 0: trp.append(el("w:tblHeader"))
            for ci, cell in enumerate(row):
                c = tr.cells[ci]; c.width = Cm(widths[ci]); p = c.paragraphs[0]
                pf = p.paragraph_format; pf.space_before = pf.space_after = Pt(3); pf.line_spacing = 1.0
                pf.keep_with_next = ri < len(rows)-1
                if ci >= num_from: p.alignment = AL.RIGHT
                self.runs(p, str(cell) or "\u00a0", size=size, bold=ri == 0 or (bold_last and ri == len(rows)-1))
                if ri == 0: c._tc.get_or_add_tcPr().append(el("w:shd", val="clear", color="auto", fill="DCE6F2"))
        sp = self.d.add_paragraph(); sp.paragraph_format.space_after = Pt(4); sp.paragraph_format.line_spacing = 0.7
    def toc(self, heads):
        """A real Word TOC field with its entries already filled in."""
        p = self.d.add_paragraph(); r = p.add_run("Contents"); r.bold = True
        r.font.name = "Arial"; r.font.size = Pt(17); r.font.color.rgb = RGBColor.from_string("1F3864")
        p.paragraph_format.page_break_before = True
        for i, (lvl, t) in enumerate(heads):
            p = self.d.add_paragraph(); pf = p.paragraph_format
            pf.space_after = Pt(0.5); pf.space_before = Pt(3 if lvl == 1 else 0); pf.line_spacing = 1.0
            pf.left_indent = Cm(0 if lvl == 1 else 0.8)
            pf.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            if i == 0:
                p.add_run()._r.append(el("w:fldChar", fldCharType="begin"))
                it = el("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = ' TOC \\o "1-2" \\h \\z \\u '
                p.add_run()._r.append(it)
                p.add_run()._r.append(el("w:fldChar", fldCharType="separate"))
            r = p.add_run(f"{t}\t{self.pages.get(t, '?')}"); r.bold = lvl == 1; r.font.size = Pt(11)
            if i == len(heads)-1: p.add_run()._r.append(el("w:fldChar", fldCharType="end"))


exec((HERE / "report_text.py").read_text(), globals())


def build(pages, heads):
    r = Report(pages)
    write_report(r, heads)
    r.d.save(HERE / f"{NAME}.docx")
    return r

def read_pages(pdf, heads):
    """Page number of every heading, found in an exported PDF."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True).stdout.split("\f")
    start = next(i for i, pg in enumerate(text) if re.search(r"^\s*Abstract\s*$", pg, re.M))
    pages = {}
    for _, t in heads:
        for i in range(start, len(text)):
            if t not in pages and any(l.strip() == t for l in text[i].splitlines()):
                pages[t] = i + 1
    missing = [t for _, t in heads if t not in pages]
    assert not missing, missing
    return pages


if __name__ == "__main__":
    pdf = HERE / f"{NAME}.pdf"
    heads = build({}, []).heads
    pages = read_pages(pdf, heads) if pdf.exists() else {}
    build(pages, heads)
    print("Built", HERE / f"{NAME}.docx", "" if pages else "(no PDF yet: contents page has no numbers)")
