"""Unicode English-layout PDF exports in the isolated reviewed runtime."""
import io
import os
import struct
import threading
from itertools import groupby
from pathlib import Path
from xml.sax.saxutils import escape
from .schema import stamp, validate
from .reconstruct import verify


_FONT_LOCK = threading.Lock()
_UNSUPPORTED = "PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON"


class _FontMarkup:
    """Use installed, embeddable glyphs without changing document characters."""

    def __init__(self):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        self.metrics, self.font_type = pdfmetrics, TTFont
        self.directory = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        self.fonts, self.characters = {}, {}
        if self._load("AtSNArial", "arial.ttf") is None:
            raise FileNotFoundError("UNICODE_FONT_MISSING")

    def _load(self, name, filename):
        if name not in self.fonts:
            path = self.directory / filename
            if not path.is_file():
                self.fonts[name] = None
            else:
                with _FONT_LOCK:
                    if name not in self.metrics.getRegisteredFontNames():
                        font = self.font_type(name, str(path))
                        flags = struct.unpack_from(">H", font.face.get_table("OS/2"), 8)[0]
                        # These editable PDFs require installable/editable embedding
                        # and permission to subset outlines. Do not relax font rights.
                        if flags & 0x0300 or (flags & 0x000F) not in (0, 8):
                            raise ValueError("PDF_FONT_EMBEDDING_NOT_ALLOWED")
                        self.metrics.registerFont(font)
                    self.fonts[name] = self.metrics.getFont(name)
        return self.fonts[name]

    def _choose(self, char, bold, italic):
        key = (char, bold, italic)
        if key in self.characters:
            return self.characters[key]
        # This installed ReportLab version writes BMP-only ToUnicode mappings.
        # Never produce a broken text mapping for an unsupported supplementary char.
        if ord(char) > 0xFFFF:
            raise ValueError(_UNSUPPORTED)
        suffix, filename = {
            (False, False): ("", "arial.ttf"), (True, False): ("Bold", "arialbd.ttf"),
            (False, True): ("Italic", "ariali.ttf"), (True, True): ("BoldItalic", "arialbi.ttf")
        }[bold, italic]
        candidates = [("AtSNArial" + suffix, filename),
                      ("AtSNTahomaBold" if bold else "AtSNTahoma", "tahomabd.ttf" if bold else "tahoma.ttf"),
                      ("AtSNJhengHeiBold" if bold else "AtSNJhengHei", "msjhbd.ttc" if bold else "msjh.ttc")]
        # Tahoma/JhengHei have no native italic face. Keep their real glyphs;
        # surrounding Latin text retains its Arial italic/bold-italic face.
        for name, filename in candidates:
            font = self._load(name, filename)
            if font and (char in "\r\n\t" or font.face.charToGlyph.get(ord(char), 0)):
                self.characters[key] = name
                return name
        raise ValueError(_UNSUPPORTED)

    def text(self, value, bold=False, italic=False):
        result = []
        for name, characters in groupby(value, lambda c: self._choose(c, bold, italic)):
            text = escape("".join(characters)).replace("\n", "<br/>")
            result.append(f'<font name="{name}">{text}</font>')
        return "".join(result)


def render(source, notes=None, quality=None, document=None):
    validate(source)
    if notes is not None:
        verify(source, notes)
    edited_document = document
    if edited_document is not None:
        from .document import verify_document
        verify_document(source, notes, edited_document)
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

    # Resolve only text actually rendered in this PDF. A source-only character
    # must not prevent export of independently saved notes or an edited version.
    fonts = _FontMarkup()
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = "AtSNArial"
    for level in (1, 2, 3):
        styles["Heading" + str(level)].keepWithNext = True
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 15
    styles.add(ParagraphStyle("Reference", fontName="AtSNArial", fontSize=8, leading=11,
        textColor=colors.HexColor("#526579"), spaceBefore=4, spaceAfter=12))
    styles.add(ParagraphStyle("SourceLabel", parent=styles["Reference"], keepWithNext=True))
    styles.add(ParagraphStyle("ReferencedBody", parent=styles["BodyText"], keepWithNext=True))
    styles.add(ParagraphStyle("ListBody", parent=styles["ReferencedBody"], leftIndent=18, bulletIndent=2))
    buffer = io.BytesIO()
    title = "Detailed Structured Notes" if notes else "Full Transcript"
    if source["language"].startswith("fr"):
        title = "Notes structurées détaillées" if notes else "Transcription intégrale"
    document = SimpleDocTemplate(buffer, title=title, author="LocalAtSN", pagesize=(595.28, 841.89),
        leftMargin=48, rightMargin=48, topMargin=48, bottomMargin=48)
    review = "Human-corrected transcript" if source["reviewed"] else "Unreviewed transcript"
    blocks = [Paragraph(title, styles["Title"]), Paragraph(escape(review + f" · Revision {source['revision']}"), styles["BodyText"]),
        Paragraph(escape("Source SHA-256: " + source["sha256"]), styles["Reference"])]
    if notes and (notes.get("warnings") or notes.get("fallback_used") or notes["architecture"] == "E-source-first-extractive"):
        blocks.append(Paragraph("RECONSTRUCTION WARNING: " + ("Extractive fallback is present. " if notes.get("fallback_used") or notes["architecture"] == "E-source-first-extractive" else "") + f"{len(notes.get('warnings', []))} processing warnings. Review source relationships and incomplete reconstruction in the app.", styles["BodyText"]))
    if quality and quality.get("warning_count"):
        blocks.append(Paragraph(f"ASR REVIEW WARNING: {int(quality['warning_count'])} original transcript intervals contained only digital silence, including 0.25 seconds of padding. Check these passages against the recording. Original ASR wording was preserved for review.", styles["BodyText"]))
    if edited_document is not None:
        label = "USER-EDITED DRAFT" if edited_document["user_modified"] else "AI original restored"
        blocks.extend([Paragraph(label + f" · Document revision {edited_document['revision']}", styles["BodyText"]),
                       Paragraph("Edited wording and organization are not automatically verified. Retained references provide navigation, not proof of support for manual changes.", styles["BodyText"]),
                       Paragraph("Document SHA-256: " + edited_document["sha256"], styles["Reference"])])
        if edited_document["removed_original_blocks"]:
            blocks.append(Paragraph(f"{len(edited_document['removed_original_blocks'])} original blocks removed; review information coverage.", styles["BodyText"]))
        number = 0
        for block in edited_document["blocks"]:
            markup = ""
            for run in block["runs"]:
                markup += fonts.text(run["text"], run["bold"], run["italic"])
            number = number + 1 if block["kind"] == "number" else 0
            bullet = str(number) + "." if number else "•" if block["kind"] == "bullet" else None
            style = styles["Heading" + str(block["level"])] if block["kind"] == "heading" else styles["ListBody"] if bullet else styles["ReferencedBody"]
            blocks.append(Paragraph(markup or "<br/>", style, bulletText=bullet))
            label = "User-modified · not automatically verified" if block["user_modified"] else "AI heading · review organization" if block["kind"] == "heading" else "Reconstructed · semantic review required" if block["verification"] == "ai-reconstructed-unverified" else "Extractive source wording"
            from .references import label as reference_label
            refs = reference_label(block["sources"])
            blocks.append(Paragraph(escape(label + (" · " + refs if refs else " · No passage reference")), styles["SourceLabel"] if block["kind"] == "heading" else styles["Reference"]))
    elif notes:
        blocks.extend([Paragraph("DRAFT · Review thematic organization before use", styles["BodyText"]),
            Paragraph("Recorded claims, not independently established facts. " + ("AI-reconstructed prose: references support traceability, not automatic semantic verification." if notes["schema"] == "localatsn.notes.v2" else "Extractive fallback: original wording is retained; broader conversational noise may remain."), styles["BodyText"]), Spacer(1, 16)])
        for section in notes["sections"]:
            blocks.append(Paragraph(fonts.text(section["title"]), styles["Heading2"]))
            blocks.append(Paragraph("AI heading · review organization", styles["SourceLabel"]))
            for passage in section["passages"]:
                blocks.append(Paragraph(fonts.text(passage["text"]), styles["ReferencedBody"]))
                from .references import label as reference_label
                refs = reference_label(passage["sources"])
                label = "Extractive fallback · " if passage.get("provenance") == "extractive-fallback" else ""
                blocks.append(Paragraph(escape(label + refs), styles["Reference"]))
    else:
        for segment in source["segments"]:
            blocks.append(Paragraph(escape(f"{segment['id']} [{stamp(segment['start'])}–{stamp(segment['end'])}]"), styles["SourceLabel"]))
            if quality and segment["id"] in quality.get("segment_ids", []):
                blocks.append(Paragraph("Original ASR warning: digitally silent interval", styles["SourceLabel"]))
            blocks.append(Paragraph(fonts.text(segment["text"]), styles["BodyText"]))
    def footer(canvas, doc):
        canvas.setFont("AtSNArial", 8)
        canvas.drawString(48, 25, "LocalAtSN · " + ("Draft structured notes" if notes else review))
        canvas.drawRightString(547, 25, str(doc.page))
    document.build(blocks, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
