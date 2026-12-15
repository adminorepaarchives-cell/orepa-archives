"""Génération PDF destinée au versement et à la transformation de modèles.

Ce module transforme des images, des modèles HTML/textes ou des documents scannés en
fichiers PDF lisibles, prêts à être stockés dans les archives numériques.
"""
import io
import base64
import binascii
import re
from xml.sax.saxutils import escape
from PIL import Image as PILImage
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from reportlab.lib.pagesizes import A4, landscape

from core.validators import MAX_UPLOAD_SIZE, sanitize_html_content


def _css_dimension_to_points(value):
    """Convertit une dimension CSS (mm, cm, px, pt, in) en points PDF."""
    if value is None:
        return None
    match = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|px)', str(value).strip(), flags=re.IGNORECASE)
    if not match:
        return None
    numeric_value = float(match.group(1))
    unit = match.group(2).lower()
    factors = {
        'mm': 72 / 25.4,
        'cm': 72 / 2.54,
        'in': 72,
        'pt': 1,
        'px': 72 / 96,
    }
    return numeric_value * factors.get(unit, 1)


def _detect_document_page_size(content_html_or_text):
    """Détecte un format de page explicite dans les styles HTML d'un modèle."""
    source = str(content_html_or_text or '')
    if not source:
        return A4

    candidates = []
    selectors = [
        r'(?is)(?:#doc|\.document|\.a4-sheet|#printableArea|\.sheet|\.page)[^\{]*\{[^}]*?(?:width|min-width|max-width)\s*:\s*([^;}]*)[^}]*?(?:height|min-height|max-height)\s*:\s*([^;}]*)',
        r'(?is)style\s*=\s*["\'][^"\']*(?:width|min-width|max-width)\s*:\s*([^;"\']+)[^"\']*(?:height|min-height|max-height)\s*:\s*([^;"\']+)[^"\']*["\']',
    ]

    for pattern in selectors:
        for match in re.finditer(pattern, source):
            width_value = _css_dimension_to_points(match.group(1))
            height_value = _css_dimension_to_points(match.group(2))
            if width_value and height_value:
                candidates.append((width_value, height_value))

    if candidates:
        width_pts, height_pts = max(candidates, key=lambda pair: pair[0] * pair[1])
        return (width_pts, height_pts)

    width_value = None
    height_value = None
    for dimension_name in ('width', 'min-width', 'max-width'):
        if width_value is None:
            match = re.search(rf'(?is){dimension_name}\s*:\s*([^;}}]+)', source)
            if match:
                width_value = _css_dimension_to_points(match.group(1))
    for dimension_name in ('height', 'min-height', 'max-height'):
        if height_value is None:
            match = re.search(rf'(?is){dimension_name}\s*:\s*([^;}}]+)', source)
            if match:
                height_value = _css_dimension_to_points(match.group(1))
    if width_value and height_value:
        return (width_value, height_value)

    return A4
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

def generate_multipage_pdf_from_images(images_b64_list, filename_prefix="Scan_Multipage", auto_orient=False, image_scale=2):
    """
    Génère un fichier PDF multi-pages A4 à partir d'une liste d'images base64.
    """
    if not isinstance(images_b64_list, list) or not images_b64_list:
        raise ValidationError("Aucune image valide n'a été fournie pour générer le document.")
    if len(images_b64_list) > 30:
        raise ValidationError("Un scan ne peut pas dépasser 30 pages.")

    pdf_buffer = io.BytesIO()
    # Format A4 : 595.27 x 841.89 points
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    page_count = 0
    for index, b64_str in enumerate(images_b64_list):
        if not b64_str:
            continue
        if not isinstance(b64_str, str):
            raise ValidationError(f"La page {index + 1} n'est pas une image valide.")
        
        # Extraire la partie base64
        if ',' in b64_str:
            _, data = b64_str.split(',', 1)
        else:
            data = b64_str

        if len(data) > (MAX_UPLOAD_SIZE * 4 // 3) + 8:
            raise ValidationError(f"La page {index + 1} dépasse la taille maximale autorisée de 10 Mo.")
        
        try:
            img_bytes = base64.b64decode(data, validate=True)
            if len(img_bytes) > MAX_UPLOAD_SIZE:
                raise ValidationError(
                    f"La page {index + 1} dépasse la taille maximale autorisée de 10 Mo."
                )
            pil_img = PILImage.open(io.BytesIO(img_bytes))
            width, height = pil_img.size
            if width <= 0 or height <= 0 or width * height > 20_000_000:
                raise ValidationError(f"La page {index + 1} dépasse les dimensions autorisées.")
            pil_img.load()
            
            # Convertir RGBA / P en RGB
            if pil_img.mode in ('RGBA', 'LA', 'P'):
                background = PILImage.new('RGB', pil_img.size, (255, 255, 255))
                if pil_img.mode == 'P':
                    pil_img = pil_img.convert('RGBA')
                background.paste(pil_img, mask=pil_img.split()[-1] if pil_img.mode == 'RGBA' else None)
                pil_img = background

            # PNG évite de dégrader les textes et les traits fins des modèles capturés.
            temp_img_buffer = io.BytesIO()
            pil_img.save(temp_img_buffer, format='PNG', optimize=True)
            temp_img_buffer.seek(0)

            if auto_orient:
                point_scale = 72 / (96 * image_scale)
                page_size = (pil_img.width * point_scale, pil_img.height * point_scale)
            else:
                page_size = landscape(A4) if pil_img.width > pil_img.height else A4
            c.setPageSize(page_size)
            page_width, page_height = page_size

            # Les captures de modèles occupent leur feuille entière; les scans gardent une marge.
            margin = 0 if auto_orient else 20
            max_w = page_width - (2 * margin)
            max_h = page_height - (2 * margin)
            
            orig_w, orig_h = pil_img.size
            ratio = min(max_w / orig_w, max_h / orig_h)
            
            draw_w = orig_w * ratio
            draw_h = orig_h * ratio
            
            # Centrer sur la page A4
            x = (page_width - draw_w) / 2
            y = (page_height - draw_h) / 2

            # Dessiner avec ImageReader
            img_reader = ImageReader(temp_img_buffer)
            c.drawImage(img_reader, x, y, width=draw_w, height=draw_h)
            c.showPage()
            page_count += 1
        except ValidationError:
            raise
        except (binascii.Error, ValueError, OSError, PILImage.DecompressionBombError) as exc:
            raise ValidationError(f"La page {index + 1} n'est pas une image valide.") from exc

    if page_count == 0:
        raise ValidationError("Aucune image valide n'a été fournie pour générer le document.")

    c.save()
    pdf_buffer.seek(0)
    safe_filename = re.sub(r'[^\w\-_\.]', '_', filename_prefix)
    return ContentFile(pdf_buffer.getvalue(), name=f"{safe_filename}.pdf")


def generate_vector_pdf_from_model(titre, content_html_or_text, author_name="Agent OREPA", bureau_name="OREPA-Ouest"):
    """
    Génère un document PDF vectoriel qui respecte le format du document métier si celui-ci est déclaré.
    """
    pdf_buffer = io.BytesIO()
    page_size = _detect_document_page_size(content_html_or_text)
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=page_size,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#0369a1'),
        alignment=1 # Centré
    )
    
    title_style = ParagraphStyle(
        'DocTitleStyle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#0f172a'),
        alignment=1,
        spaceAfter=15
    )

    body_style = ParagraphStyle(
        'DocBodyStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#1e293b'),
        spaceAfter=8
    )

    elements = []

    # En-tête institutionnel
    elements.append(Paragraph("<b>RÉPUBLIQUE D'HAÏTI</b><br/>DIRECTION NATIONALE DE L'EAU POTABLE ET DE L'ASSAINISSEMENT (DINEPA)<br/>OFFICE RÉGIONAL D'EAU POTABLE ET D'ASSAINISSEMENT (OREPA-OUEST)", header_style))
    elements.append(Spacer(1, 10))
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#38bdf8'), spaceBefore=5, spaceAfter=15))

    # Titre du document
    safe_titre = titre or "Document Sans Titre"
    escaped_titre = escape(safe_titre.upper())
    escaped_author = escape(str(author_name or ''))
    escaped_bureau = escape(str(bureau_name or ''))
    elements.append(Paragraph(f"<u>{escaped_titre}</u>", title_style))
    elements.append(Spacer(1, 10))

    # Nettoyage et extraction des paragraphes de texte
    clean_text = sanitize_html_content(content_html_or_text or '')
    clean_text = re.sub(r'<style[^>]*>.*?</style>', '', clean_text, flags=re.DOTALL)
    clean_text = re.sub(r'<script[^>]*>.*?</script>', '', clean_text, flags=re.DOTALL)

    clean_text = clean_text.replace('<br>', '\n').replace('<br/>', '\n').replace('<br />', '\n')
    clean_text = re.sub(r'</p>', '\n\n', clean_text)
    clean_text = re.sub(r'</div>', '\n', clean_text)
    clean_text = re.sub(r'<[^>]+>', '', clean_text)
    
    lines = [line.strip() for line in clean_text.split('\n') if line.strip()]

    if not lines:
        lines = ["Contenu textuel du document enregistré."]

    for line in lines:
        escaped_line = line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        elements.append(Paragraph(escaped_line, body_style))

    # Pied de page / Signature
    elements.append(Spacer(1, 20))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor('#cbd5e1'), spaceBefore=10, spaceAfter=15))
    
    footer_text = f"<b>Émis par :</b> {escaped_author} ({escaped_bureau}) &nbsp;&nbsp;|&nbsp;&nbsp; <b>Document Numérique Officiel OREPA-Archives</b>"
    elements.append(Paragraph(footer_text, ParagraphStyle('FooterText', parent=body_style, fontSize=8, textColor=colors.HexColor('#64748b'), alignment=1)))

    doc.build(elements)
    pdf_buffer.seek(0)
    
    safe_filename = re.sub(r'[^\w\-_\.]', '_', safe_titre[:30])
    return ContentFile(pdf_buffer.getvalue(), name=f"{safe_filename}.pdf")
