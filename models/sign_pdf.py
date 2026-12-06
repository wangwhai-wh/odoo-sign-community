# -*- coding: utf-8 -*-
# Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details.
"""Build the sealing page that is appended to a document once it is signed.

Only reportlab (already an Odoo dependency) and pypdf are used, so the module
keeps working on a stock Odoo installation.
"""

import base64
import hashlib
import io
import logging
import os

_logger = logging.getLogger(__name__)

FONT_NAME = 'SignCJK'
_FONT_CANDIDATES = (
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/arphic/uming.ttc',
)


def _font_name():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return FONT_NAME
    for path in _FONT_CANDIDATES:
        if not os.path.exists(path):
            continue
        for index in (0, 1):
            try:
                pdfmetrics.registerFont(TTFont(FONT_NAME, path, subfontIndex=index))
                return FONT_NAME
            except Exception:  # noqa: BLE001 - a broken font must not break signing
                continue
    _logger.warning('sign_community: no CJK font found, the sealing page falls back to Helvetica')
    return 'Helvetica'


def _to_bytes(value):
    """Normalise a Binary field value (v20 returns BinaryValue objects)."""
    if not value:
        return b''
    if isinstance(value, str):
        return base64.b64decode(value)
    return bytes(value)


def _prepare_image(value):
    """Return (png_bytes, width, height) keeping transparency, or None."""
    data = _to_bytes(value)
    if not data:
        return None
    try:
        from PIL import Image
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:  # noqa: BLE001 - not an image, skip it
        _logger.warning('sign_community: cannot read the stamp image (%s bytes)', len(data))
        return None
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue(), image.size[0], image.size[1]


def _wrap(text, font, size, max_width):
    """Wrap text by measure, works for CJK (no spaces) as well as latin text."""
    from reportlab.pdfbase import pdfmetrics

    lines = []
    for paragraph in str(text or '').split('\n'):
        if not paragraph:
            lines.append('')
            continue
        current = ''
        for char in paragraph:
            candidate = current + char
            if pdfmetrics.stringWidth(candidate, font, size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = char
        if current:
            lines.append(current)
    return lines


def _digest(sign_request, original):
    seed = '%s|%s|%s|%s' % (
        sign_request.name or '',
        sign_request.token or '',
        original and hashlib.sha256(original).hexdigest() or '',
        sign_request.signed_on or '',
    )
    return hashlib.sha256(seed.encode('utf-8')).hexdigest().upper()


def build_stamp_page(sign_request, original=None):
    """Render a single A4 page holding the company seal and the signature."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    font = _font_name()
    width, height = A4
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle('%s - sealing page' % (sign_request.name or ''))
    pdf.setAuthor(sign_request.company_id.name or 'Odoo')

    margin = 20 * mm
    left = margin
    right = width - margin

    # ---- header -------------------------------------------------------
    y = height - 28 * mm
    pdf.setFillColorRGB(0.13, 0.20, 0.24)
    pdf.setFont(font, 19)
    pdf.drawString(left, y, '电子签名与盖章页')
    y -= 6 * mm
    pdf.setStrokeColorRGB(0.13, 0.20, 0.24)
    pdf.setLineWidth(1.4)
    pdf.line(left, y, right, y)

    y -= 7 * mm
    pdf.setFillColorRGB(0.42, 0.49, 0.53)
    pdf.setFont(font, 9.5)
    note = '本页由系统在签署完成时自动生成，与正文共同构成完整文件，请与正文一并保存。'
    for line in _wrap(note, font, 9.5, right - left):
        pdf.drawString(left, y, line)
        y -= 4.8 * mm

    # ---- info block ---------------------------------------------------
    y -= 3 * mm
    rows = [
        ('文件名称', sign_request.filename or sign_request.subject or ''),
        ('签署编号', sign_request.name or ''),
        ('甲方（盖章方）', sign_request.party_a_name or sign_request.company_id.name or ''),
        ('乙方（签署人）', sign_request.signer_name or ''),
        ('签署时间', str(sign_request.signed_on or '')),
        ('签署 IP', sign_request.signed_ip or ''),
    ]
    label_width = 26 * mm
    pdf.setFont(font, 10)
    for label, value in rows:
        pdf.setFillColorRGB(0.42, 0.49, 0.53)
        pdf.drawString(left, y, label)
        pdf.setFillColorRGB(0.13, 0.20, 0.24)
        if value:
            pdf.drawString(left + label_width, y, str(value))
        y -= 6.2 * mm

    # ---- seal and signature boxes -------------------------------------
    box_width = (right - left - 12 * mm) / 2.0
    box_height = 46 * mm
    box_top = y - 6 * mm
    boxes = (
        (left, '甲方盖章', sign_request.party_a_seal, sign_request.party_a_name or ''),
        (left + box_width + 12 * mm, '乙方签字', sign_request.signature, sign_request.signer_name or ''),
    )
    for x, title, image_value, caption in boxes:
        pdf.setStrokeColorRGB(0.68, 0.74, 0.78)
        pdf.setDash(2, 2)
        pdf.setLineWidth(0.8)
        pdf.rect(x, box_top - box_height, box_width, box_height, stroke=1, fill=0)
        pdf.setDash()
        pdf.setFillColorRGB(0.42, 0.49, 0.53)
        pdf.setFont(font, 9)
        pdf.drawString(x + 3 * mm, box_top - 6 * mm, title)
        prepared = _prepare_image(image_value)
        if prepared:
            png, image_w, image_h = prepared
            inner_w = box_width - 14 * mm
            inner_h = box_height - 18 * mm
            ratio = min(inner_w / float(image_w), inner_h / float(image_h))
            draw_w = image_w * ratio
            draw_h = image_h * ratio
            pdf.drawImage(
                ImageReader(io.BytesIO(png)),
                x + (box_width - draw_w) / 2.0,
                box_top - box_height + 8 * mm,
                width=draw_w, height=draw_h, mask='auto',
            )
        else:
            pdf.setFillColorRGB(0.76, 0.80, 0.83)
            pdf.setFont(font, 9)
            pdf.drawCentredString(x + box_width / 2.0, box_top - box_height / 2.0, '未提供')
        if caption:
            pdf.setFillColorRGB(0.13, 0.20, 0.24)
            pdf.setFont(font, 9.5)
            pdf.drawCentredString(x + box_width / 2.0, box_top - box_height - 6 * mm, caption)

    # ---- footprint ----------------------------------------------------
    y = box_top - box_height - 18 * mm
    digest = _digest(sign_request, original)
    pdf.setFillColorRGB(0.42, 0.49, 0.53)
    pdf.setFont(font, 8.5)
    pdf.drawString(left, y, '文件指纹（SHA-256）')
    y -= 4.6 * mm
    pdf.setFillColorRGB(0.13, 0.20, 0.24)
    pdf.setFont(font, 8)
    for offset in range(0, len(digest), 64):
        pdf.drawString(left, y, digest[offset:offset + 64])
        y -= 4.2 * mm

    y -= 6 * mm
    pdf.setFillColorRGB(0.55, 0.61, 0.65)
    pdf.setFont(font, 9)
    statement = (
        '本文件中甲方的电子印章由发起方上传，乙方的签名由签署人在签署页面手写生成。'
        '签署时间、来源 IP 与上方的文件指纹随本页一并固化，可作为签署行为的凭证。'
    )
    for line in _wrap(statement, font, 9, right - left):
        pdf.drawString(left, y, line)
        y -= 5 * mm

    pdf.setFillColorRGB(0.70, 0.75, 0.78)
    pdf.setFont(font, 8)
    pdf.drawCentredString(width / 2.0, 14 * mm, 'Odoo Community e-Signature · 第 %s 号签署请求' % (sign_request.name or ''))

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _date_hits(page):
    """Locate the "签订日期：____ 年 __ 月 __ 日" lines on a page.

    Returns (x, baseline_y, font_size, right_limit) tuples. The right limit is
    the x of the next fragment on the same line, so the blank area can be
    cleared without touching the neighbouring column.
    """
    fragments = []

    def visitor(text, cm, tm, font_dict, font_size):
        cleaned = (text or '').strip()
        if cleaned:
            # pypdf hands over the text matrix and the current transformation
            # matrix separately; the real position is cm x tm.
            x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
            y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
            fragments.append((x, y, font_size or 10.0, cleaned))

    try:
        page.extract_text(visitor_text=visitor)
    except Exception:  # noqa: BLE001 - text extraction is optional
        return []

    hits = []
    for x, y, size, text in fragments:
        if not text.startswith('签订日期') or '合同编号' in text:
            continue
        # the other 签订日期 column on the same row, if any
        others = [f[0] for f in fragments
                  if abs(f[1] - y) < 3 and f[0] > x + 4 and f[3].startswith('签订日期')]
        hits.append((x, y, size, min(others) - 4 if others else None))
    return hits


def _date_overlay(hits, width, height, date_text, font):
    """White out the date blanks and print the signing date on top."""
    from reportlab.pdfgen import canvas

    from reportlab.pdfbase import pdfmetrics

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(width, height))
    for x, y, size, limit in hits:
        start = x + 5 * size + 0.5          # "签订日期：" is five full-width glyphs
        # the blank pattern holds 15 full-width slots: ______ 年 ____ 月 ____ 日
        end = limit if limit else start + 15.5 * size
        end = min(end, width - 30)
        slot = max(end - start - 2, 20)
        scale = 1.0
        text_width = pdfmetrics.stringWidth(date_text, font, size)
        if text_width > slot:
            scale = slot / text_width
        pdf.setFillColorRGB(1, 1, 1)
        pdf.rect(start, y - 0.32 * size, max(end - start, 12), 1.20 * size, stroke=0, fill=1)
        pdf.setFillColorRGB(0.07, 0.13, 0.17)
        pdf.setFont(font, size * scale)
        pdf.drawString(start + (1 if scale == 1.0 else 0), y, date_text)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def build_signed_pdf(sign_request, original, date_text=None):
    """Fill the signing date, then append the sealing page. Returns bytes or False."""
    original = _to_bytes(original)
    if not original.startswith(b'%PDF'):
        _logger.warning('sign_community: %s is not a PDF, the signed copy is not generated', sign_request.name)
        return False
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        _logger.warning('sign_community: pypdf is missing, the sealed copy is not generated')
        return False
    try:
        reader = PdfReader(io.BytesIO(original))
        writer = PdfWriter()
        font = _font_name()
        for page in reader.pages:
            if date_text:
                hits = _date_hits(page)
                if hits:
                    box = page.mediabox
                    overlay = _date_overlay(hits, float(box.width), float(box.height),
                                            date_text, font)
                    page.merge_page(PdfReader(io.BytesIO(overlay)).pages[0])
            writer.add_page(page)
        writer.add_page(PdfReader(io.BytesIO(build_stamp_page(sign_request, original))).pages[0])
        output = io.BytesIO()
        writer.write(output)
    except Exception:  # noqa: BLE001 - signing must not fail because of the stamp
        _logger.exception('sign_community: could not build the sealed copy of %s', sign_request.name)
        return False
    return output.getvalue()