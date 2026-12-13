"""Pure synthetic-test helper extracted from the private development harness."""
import base64
import re
import zlib

def inspect_pdf(data):
    """Inspect our ReportLab PDFs, respecting each embedded font's Unicode map."""
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise ValueError("INVALID_PDF_ENVELOPE")
    objects = {int(m[1]): m[2] for m in re.finditer(rb"(?m)^(\d+) 0 obj\r?\n(.*?)\r?\nendobj", data, re.S)}
    streams = {}
    for number, body in objects.items():
        match = re.search(rb"^(.*?)\bstream\r?\n(.*?)endstream", body, re.S)
        if not match:
            continue
        header, stream = match.groups()
        if b"ASCII85Decode" in header:
            stream = base64.a85decode(stream.strip(), adobe=True)
        if b"FlateDecode" in header:
            stream = zlib.decompress(stream)
        streams[number] = stream
    fonts, font_names = {}, {}
    for body in objects.values():
        name = re.search(rb"/Name /([^\s/]+)", body)
        cmap = re.search(rb"/ToUnicode (\d+) 0 R", body)
        if name and cmap:
            chars = {}
            stream = streams[int(cmap[1])]
            for block in re.findall(rb"beginbfchar(.*?)endbfchar", stream, re.S):
                for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                    chars[int(src, 16)] = bytes.fromhex(dst.decode()).decode("utf-16-be")
            fonts[name[1]] = chars
            font_names[name[1]] = re.search(rb"/BaseFont /([^\s/]+)", body)[1].decode("ascii")
    output, runs = [], []
    for body in objects.values():
        if not re.search(rb"/Type\s*/Page\b", body):
            continue
        stream = streams[int(re.search(rb"/Contents (\d+) 0 R", body)[1])]
        current = b"F1"
        tokens = rb"/(?P<font>F[\w+]+)\s+[\d.-]+\s+Tf|\((?P<literal>(?:\\.|[^\\)])*)\)\s*Tj|(?P<line>T\*|\bET\b)"
        for token in re.finditer(tokens, stream):
            if token["font"]:
                current = token["font"]
                continue
            if token["line"]:
                output.append(" ")
                continue
            def unescape(match):
                text = match[1]
                if text[:1] in b"01234567":
                    return bytes([int(text, 8)])
                return {b"n": b"\n", b"r": b"\r", b"t": b"\t"}.get(text, text)
            raw = re.sub(rb"\\([0-7]{1,3}|.)", unescape, token["literal"])
            chars = fonts.get(current, {})
            text = "".join(chars.get(n, chr(n)) for n in raw)
            output.append(text)
            runs.append({"font": font_names.get(current, current.decode("ascii")), "text": text})
    return {"pages": len(re.findall(rb"/Type\s*/Page\b", data)), "text": "".join(output),
            "unicode_map_entries": sum(len(c) for c in fonts.values()), "streams": len(streams),
            "font_runs": runs}
