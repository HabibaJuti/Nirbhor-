"""Optional helpers: OCR text and PDF417/QR decoding from NID photos.

IMPORTANT: output is only a hint shown to a human admin. It does NOT prove that an NID is genuine,
and barcode layouts differ between card generations, so nothing here is trusted automatically.
Needs optional packages: pytesseract (+ Tesseract with 'ben' data) and pyzbar. Missing -> returns None.
"""


def extract_hint(path, kind):
    if kind == "face":
        return None
    parts = []
    try:
        from PIL import Image
        img = Image.open(path)
    except Exception:
        return None
    try:
        from pyzbar.pyzbar import decode
        codes = decode(img)
        if codes:
            parts.append("BARCODE: " + "; ".join(c.data.decode("utf8", "ignore")[:200] for c in codes))
    except Exception:
        pass
    try:
        import pytesseract
        txt = pytesseract.image_to_string(img, lang="ben+eng").strip()
        if txt:
            parts.append("OCR: " + txt[:600])
    except Exception:
        pass
    return "\n".join(parts) or None
