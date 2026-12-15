"""Utilitaires de génération de documents et de traitement des signatures.

Ce module sert à produire les fiches PDF d'inscription et à normaliser les images de
signature avant leur stockage ou leur impression dans les documents officiels.
"""
import os
import base64
from xml.sax.saxutils import escape
from io import BytesIO
from PIL import Image, ImageChops
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from django.core.files.base import ContentFile
from django.conf import settings
from django.utils import timezone

MAX_SIGNATURE_BYTES = 1024 * 1024
MAX_SIGNATURE_WIDTH = 2000
MAX_SIGNATURE_HEIGHT = 1000


def process_signature_image(sig_input, bg_white=True):
    """
    Traite une image de signature :
    1. Fait disparaître le fond blanc / clair en le rendant 100% blanc ou transparent.
    2. CONSERVE STRICTEMENT L'ÉCRITURE ET LA COULEUR D'ORIGINE DE L'IMAGE SANS MODIFICATION.
    Retourne un objet BytesIO contenant l'image PNG.
    """
    if not sig_input:
        return None

    try:
        if isinstance(sig_input, str) and ',' in sig_input:
            header, data = sig_input.split(',', 1)
            if len(data) > MAX_SIGNATURE_BYTES * 4 // 3 + 8:
                return None
            raw_bytes = base64.b64decode(data, validate=True)
            if len(raw_bytes) > MAX_SIGNATURE_BYTES:
                return None
            img = Image.open(BytesIO(raw_bytes))
        elif hasattr(sig_input, 'read'):
            if getattr(sig_input, 'size', 0) > MAX_SIGNATURE_BYTES:
                return None
            img = Image.open(sig_input)
            sig_input.seek(0)
        else:
            return None

        width, height = img.size
        if width > MAX_SIGNATURE_WIDTH or height > MAX_SIGNATURE_HEIGHT or width * height > 2_000_000:
            return None

        img.load()
        img = img.convert("RGBA")
        red, green, blue, alpha = img.split()
        threshold = [0 if value <= 200 else 255 for value in range(256)]
        bright_background = ImageChops.multiply(
            ImageChops.multiply(red.point(threshold), green.point(threshold)),
            blue.point(threshold),
        )
        adjusted_alpha = alpha.point([value if value > 20 else 255 for value in range(256)])
        if bg_white:
            background = Image.new('L', img.size, 255)
            red = Image.composite(background, red, bright_background)
            green = Image.composite(background, green, bright_background)
            blue = Image.composite(background, blue, bright_background)
            alpha = Image.composite(background, adjusted_alpha, bright_background)
        else:
            transparent = Image.new('L', img.size, 0)
            red = Image.composite(transparent, red, bright_background)
            green = Image.composite(transparent, green, bright_background)
            blue = Image.composite(transparent, blue, bright_background)
            alpha = Image.composite(transparent, adjusted_alpha, bright_background)
        img = Image.merge('RGBA', (red, green, blue, alpha))

        output_buffer = BytesIO()
        img.save(output_buffer, format="PNG")
        output_buffer.seek(0)
        return output_buffer
    except Exception:
        return None


def generate_registration_pdf(user, include_code=False, admin_user=None, admin_signature_b64=None):
    """
    Génère la fiche officielle unique de demande d'inscription à OREPA-Archives en PDF.
    - Ne montre jamais le code d'accès brut en clair.
    - Contient la signature du demandeur et celle du SuperAdmin (lorsqu'approuvée).
    - Libellé 'Prénoms :' au lieu de 'Prénom :'.
    - Fond blanc pour les signatures.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    header_rep_style = ParagraphStyle(
        'HeaderRep',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=colors.HexColor('#0F172A'),
        alignment=1
    )

    header_dinepa_style = ParagraphStyle(
        'HeaderDinepa',
        parent=styles['Heading3'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#0F172A'),
        alignment=1
    )

    header_orepa_style = ParagraphStyle(
        'HeaderOrepa',
        parent=styles['Heading3'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#111184'),
        alignment=1
    )

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=17,
        textColor=colors.HexColor('#0F172A'),
        alignment=1
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Heading3'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#111184'),
        alignment=1
    )

    label_style = ParagraphStyle(
        'FieldLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#1E293B')
    )

    value_style = ParagraphStyle(
        'FieldValue',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#334155')
    )

    code_style = ParagraphStyle(
        'CodeValue',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#DC2626') if include_code else colors.HexColor('#64748B')
    )

    story = []

    # Chemins des images officielles dans static/images
    static_img_dir = os.path.join(settings.BASE_DIR, 'static', 'images')
    path_dinepa = os.path.join(static_img_dir, 'logo_dinepa.jpg')
    path_haiti = os.path.join(static_img_dir, 'armoiries_haiti.png')
    path_orepa = os.path.join(static_img_dir, 'logo_orepa.png')

    if os.path.exists(path_dinepa):
        elem_left = RLImage(path_dinepa, width=120, height=50)
    else:
        elem_left = Paragraph("<b>DINEPA</b>", title_style)

    if os.path.exists(path_haiti):
        elem_center = RLImage(path_haiti, width=65, height=50)
    else:
        elem_center = Paragraph("<b>HAÏTI</b>", title_style)

    if os.path.exists(path_orepa):
        elem_right = RLImage(path_orepa, width=110, height=50)
    else:
        elem_right = Paragraph("<b>OREPA-OUEST</b>", title_style)

    # 1. RANGEE 1 : LES 3 LOGOS COTE A COTE
    logos_table = Table([[elem_left, elem_center, elem_right]], colWidths=[180, 180, 180])
    logos_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (0,0), 'LEFT'),
        ('ALIGN', (1,0), (1,0), 'CENTER'),
        ('ALIGN', (2,0), (2,0), 'RIGHT'),
        ('PADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(logos_table)
    story.append(Spacer(1, 12))

    # 2. RANGEE 2 : LES 3 INTITULES STRICTS SUPERPOSES (CENTRES)
    story.append(Paragraph("République d'Haïti", header_rep_style))
    story.append(Spacer(1, 2))
    story.append(Paragraph("Direction Nationale de l'Eau Potable et de l'Assainissement", header_dinepa_style))
    story.append(Spacer(1, 2))
    story.append(Paragraph("Office Régional d'Eau Potable et d'Assainissement - OUEST", header_orepa_style))
    story.append(Spacer(1, 10))

    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#38bdf8'), spaceAfter=12))

    # 3. TITRE DU DOCUMENT & RÉFÉRENCE
    version_title = "FICHE DE DEMANDE D'INSCRIPTION & D'AFFECTATION"
    story.append(Paragraph(version_title, title_style))
    story.append(Paragraph(f"Référence Dossier : REF-OREPA-{user.id:05d}", subtitle_style))
    story.append(Spacer(1, 12))

    # 4. TABLEAU DES INFORMATIONS DE L'AGENT (AVEC 'Prénoms :' POINT 10)
    bureau_nom = user.bureau.nom if user.bureau else "Administration Générale"
    date_aff = user.date_affectation.strftime('%d/%m/%Y') if user.date_affectation else "Non spécifiée"
    fonction_val = user.fonction if user.fonction else "Agent OREPA"
    
    code_display = "CONFIDENTIEL (Réservé à l'Agent)"

    data = [
        [Paragraph("Nom :", label_style), Paragraph(escape(user.last_name.upper()), value_style)],
        [Paragraph("Prénoms :", label_style), Paragraph(escape(user.first_name), value_style)],
        [Paragraph("Email Professionnel :", label_style), Paragraph(escape(user.email), value_style)],
        [Paragraph("Fonction / Titre :", label_style), Paragraph(escape(fonction_val), value_style)],
        [Paragraph("Bureau d'Affectation :", label_style), Paragraph(escape(bureau_nom), value_style)],
    ]
    if getattr(user, 'est_coordonnateur', False) and user.bureau and user.bureau.code == 'CELL_SUPERV':
        data.append([Paragraph("Rôle Spécifique :", label_style), Paragraph("Coordonnateur de la Cellule de Supervision", value_style)])
    data.extend([
        [Paragraph("Date d'Affectation :", label_style), Paragraph(date_aff, value_style)],
        [Paragraph("Code d'Accès Système :", label_style), Paragraph(code_display, code_style)],
    ])

    t = Table(data, colWidths=[180, 360])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor('#F8FAFC')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('PADDING', (0,0), (-1,-1), 6),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t)
    story.append(Spacer(1, 15))

    # 5. SECTION VALIDATION HIERARCHIQUE & SIGNATURES (FOND BLANC POINT 11)
    story.append(Paragraph("<b>CADRE RÉSERVÉ À LA VALIDATION HIERARCHIQUE</b>", label_style))
    story.append(Spacer(1, 8))

    # Cellule Gauche : Signature du Demandeur
    left_elements = [Paragraph("<b>Signature du Demandeur :</b><br/>", value_style)]
    if hasattr(user, 'signature_user_b64') and user.signature_user_b64:
        user_sig_io = process_signature_image(user.signature_user_b64, bg_white=True)
        if user_sig_io:
            left_elements.append(RLImage(user_sig_io, width=130, height=45))
        else:
            left_elements.append(Paragraph("_______________________", value_style))
    else:
        left_elements.append(Paragraph("_______________________", value_style))

    # Cellule Droite : Signature du SuperAdmin
    admin_info_html = "<b>Sceau & Signature Admin Archives :</b><br/>"
    if admin_user:
        admin_name = admin_user.get_full_name() or admin_user.username
        date_appr = timezone.now().strftime('%d/%m/%Y à %H:%M')
        admin_info_html += f"<font size=7 textcolor='#0369a1'>Approuvé par : {escape(admin_name)} (Super-Admin)<br/>Le : {escape(date_appr)}</font><br/>"
    else:
        admin_info_html += "<br/>"

    right_elements = [Paragraph(admin_info_html, value_style)]

    if admin_signature_b64:
        admin_sig_io = process_signature_image(admin_signature_b64, bg_white=True)
        if admin_sig_io:
            right_elements.append(RLImage(admin_sig_io, width=130, height=45))
        else:
            right_elements.append(Paragraph("_______________________", value_style))
    else:
        right_elements.append(Paragraph("_______________________", value_style))

    valid_data = [
        [left_elements, right_elements]
    ]
    valid_table = Table(valid_data, colWidths=[270, 270])
    valid_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#FFFFFF')), # FOND BLANC
        ('PADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(valid_table)

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    filename = f"Fiche_Inscription_{user.last_name}_{user.first_name}.pdf"
    return ContentFile(pdf_bytes, name=filename)
