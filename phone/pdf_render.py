"""PDF page -> PNG. Android: built-in PdfRenderer (no extra packages).
Desktop preview: PyMuPDF if installed (python -m pip install pymupdf)."""
import os

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")


def _on_android():
    try:
        import android  # noqa: F401
        return True
    except ImportError:
        return False


def render(pdf_path, page, out_png, width=1400):
    """Render page index `page` to out_png. -> (page_count, error_or_None)"""
    try:
        if _on_android():
            return _render_android(pdf_path, page, out_png, width)
        return _render_mupdf(pdf_path, page, out_png, width)
    except ImportError:
        return 0, "No PDF renderer here. On a PC run: python -m pip install pymupdf"
    except Exception as e:
        return 0, "Could not open this PDF (%s)." % type(e).__name__


def _render_mupdf(path, page, out, width):
    import fitz
    doc = fitz.open(path)
    n = len(doc)
    page = max(0, min(page, n - 1))
    p = doc[page]
    scale = width / max(p.rect.width, 1)
    scale = min(scale, 3000 / max(p.rect.height, 1))
    p.get_pixmap(matrix=fitz.Matrix(scale, scale)).save(out)
    doc.close()
    return n, None


def _render_android(path, page, out, width):
    from jnius import autoclass
    File = autoclass("java.io.File")
    PFD = autoclass("android.os.ParcelFileDescriptor")
    PdfRenderer = autoclass("android.graphics.pdf.PdfRenderer")
    PdfPage = autoclass("android.graphics.pdf.PdfRenderer$Page")
    Bitmap = autoclass("android.graphics.Bitmap")
    Cfg = autoclass("android.graphics.Bitmap$Config")
    Fmt = autoclass("android.graphics.Bitmap$CompressFormat")
    Color = autoclass("android.graphics.Color")
    FOS = autoclass("java.io.FileOutputStream")
    fd = PFD.open(File(path), PFD.MODE_READ_ONLY)
    r = PdfRenderer(fd)
    try:
        n = r.getPageCount()
        page = max(0, min(page, n - 1))
        pg = r.openPage(page)
        try:
            w, h = pg.getWidth(), pg.getHeight()
            scale = min(width / float(w), 3000.0 / h)
            bmp = Bitmap.createBitmap(int(w * scale), int(h * scale), Cfg.ARGB_8888)
            bmp.eraseColor(Color.WHITE)
            pg.render(bmp, None, None, PdfPage.RENDER_MODE_FOR_DISPLAY)
        finally:
            pg.close()
        fos = FOS(out)
        bmp.compress(Fmt.PNG, 100, fos)
        fos.close()
        return n, None
    finally:
        r.close()
        fd.close()
