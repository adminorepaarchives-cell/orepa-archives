"""Validation et nettoyage des fichiers et contenus HTML.

Cette couche protège l'application contre les uploads non autorisés et contre les
injections HTML malveillantes dans les champs de contenu éditable.
"""
import os
import re
from html import escape
from html.parser import HTMLParser

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_UPLOAD_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.txt'}
MAX_UPLOAD_SIZE = 10 * 1024 * 1024
ALLOWED_HTML_TAGS = {
    'a', 'b', 'blockquote', 'br', 'code', 'div', 'em', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'hr', 'i', 'img', 'li', 'mark', 'ol', 'p', 'pre', 'small', 'span', 'strong', 'sub', 'sup',
    'table', 'tbody', 'td', 'th', 'thead', 'tr', 'u', 'ul'
}
ALLOWED_HTML_ATTRS = {'align', 'alt', 'class', 'colspan', 'height', 'href', 'rowspan', 'src', 'title', 'width'}
MODEL_SNAPSHOT_TAGS = ALLOWED_HTML_TAGS | {
    'article', 'button', 'canvas', 'caption', 'col', 'colgroup', 'datalist', 'fieldset', 'figcaption',
    'figure', 'font', 'footer', 'header', 'input', 'label', 'legend', 'main', 'option', 'output',
    'picture', 's', 'section', 'select', 'source', 'strike', 'textarea',
}
MODEL_SNAPSHOT_ATTRS = ALLOWED_HTML_ATTRS | {
    'autocomplete', 'checked', 'cols', 'color', 'contenteditable', 'disabled', 'face', 'for', 'id', 'max',
    'hidden', 'maxlength', 'min', 'multiple', 'name', 'placeholder', 'readonly', 'required', 'role',
    'rows', 'selected', 'size', 'spellcheck', 'step', 'type', 'value', 'style',
}
MODEL_BOOLEAN_ATTRS = {'checked', 'disabled', 'hidden', 'multiple', 'readonly', 'required', 'selected'}
MODEL_STYLE_PROPERTIES = {
    'background-color', 'border', 'border-color', 'border-style', 'border-width', 'color',
    'display', 'font-family', 'font-size', 'font-style', 'font-weight', 'height', 'line-height',
    'margin', 'margin-bottom', 'margin-left', 'margin-right', 'margin-top', 'max-height',
    'max-width', 'min-height', 'min-width', 'padding', 'padding-bottom', 'padding-left',
    'padding-right', 'padding-top', 'text-align', 'text-decoration', 'text-indent',
    'text-transform', 'vertical-align', 'white-space', 'width',
}


class _HTMLSanitizer(HTMLParser):
    def __init__(self, allowed_tags=None, allowed_attrs=None, allow_model_styles=False):
        super().__init__(convert_charrefs=False)
        self.output = []
        self.allowed_tags = allowed_tags or ALLOWED_HTML_TAGS
        self.allowed_attrs = allowed_attrs or ALLOWED_HTML_ATTRS
        self.allow_model_styles = allow_model_styles

    def _sanitize_model_style(self, raw_style):
        safe_rules = []
        for declaration in raw_style.split(';'):
            if ':' not in declaration:
                continue
            property_name, value = declaration.split(':', 1)
            property_name = property_name.strip().lower()
            value = value.strip().replace('"', '').replace("'", '')
            if property_name not in MODEL_STYLE_PROPERTIES:
                continue
            if re.search(r'url|expression|javascript|vbscript|@import|behavior|binding', value, re.IGNORECASE):
                continue
            if not re.fullmatch(r'[\w\s#%,().+-]+', value):
                continue
            safe_rules.append(f'{property_name}: {value}')
        return '; '.join(safe_rules)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag not in self.allowed_tags:
            return
        safe_attrs = []
        for name, value in attrs:
            if name is None:
                continue
            attr_name = name.lower()
            if attr_name.startswith('on') or attr_name not in ALLOWED_HTML_ATTRS:
                if not (self.allow_model_styles and (attr_name in MODEL_SNAPSHOT_ATTRS or attr_name.startswith('data-'))):
                    continue
            if value is None:
                if self.allow_model_styles and attr_name in MODEL_BOOLEAN_ATTRS:
                    value = ''
                else:
                    continue
            if self.allow_model_styles and attr_name == 'style':
                value = self._sanitize_model_style(str(value))
                if not value:
                    continue
            if attr_name in {'href', 'src'}:
                clean_value = re.sub(r'[\x00-\x20]+', '', str(value)).lower()
                scheme_match = re.match(r'^([a-z][a-z0-9+.-]*):', clean_value)
                scheme = scheme_match.group(1) if scheme_match else ''
                if attr_name == 'href' and scheme not in {'', 'http', 'https', 'mailto', 'tel'}:
                    continue
                if attr_name == 'src' and scheme == 'data' and (
                    not self.allow_model_styles
                    or not re.fullmatch(
                        r'data:image/(?:png|jpe?g|gif|webp);base64,[a-z0-9+/]+={0,2}',
                        clean_value,
                    )
                ):
                    continue
                if attr_name == 'src' and scheme not in {'', 'http', 'https', 'data'}:
                    continue
            safe_attrs.append(f' {attr_name}="{escape(str(value), quote=True)}"')
        self.output.append(f'<{tag}{"".join(safe_attrs)}>' )

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() in self.allowed_tags and self.output:
            self.output[-1] = self.output[-1].replace('>', ' />', 1)

    def handle_endtag(self, tag):
        if tag.lower() in self.allowed_tags:
            self.output.append(f'</{tag.lower()}>')

    def handle_data(self, data):
        self.output.append(escape(data))

    def handle_entityref(self, name):
        self.output.append(f'&{name};')

    def handle_charref(self, name):
        self.output.append(f'&#{name};')

    def get_html(self):
        return ''.join(self.output)


def sanitize_html_content(raw_html):
    """Nettoie un fragment HTML éditable pour retirer scripts, handlers et schémas dangereux."""
    if not raw_html:
        return ''
    cleaned = str(raw_html)
    cleaned = re.sub(r'<\s*script[^>]*>.*?<\s*/\s*script\s*>', '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r'<\s*style[^>]*>.*?<\s*/\s*style\s*>', '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"\son\w+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+style\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'(?i)\b(?:javascript:|vbscript:)\s*', '', cleaned)

    parser = _HTMLSanitizer()
    parser.feed(cleaned)
    parser.close()
    return parser.get_html().strip()


def sanitize_model_html_content(raw_html):
    """Nettoie un instantané de modèle en conservant ses champs et son formatage sûr."""
    if not raw_html:
        return ''
    cleaned = str(raw_html)
    cleaned = re.sub(r'<\s*script[^>]*>.*?<\s*/\s*script\s*>', '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r'<\s*style[^>]*>.*?<\s*/\s*style\s*>', '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    parser = _HTMLSanitizer(
        allowed_tags=MODEL_SNAPSHOT_TAGS,
        allowed_attrs=MODEL_SNAPSHOT_ATTRS,
        allow_model_styles=True,
    )
    parser.feed(cleaned)
    parser.close()
    return parser.get_html().strip()


def _expected_content_types(extension):
    """Retourne les MIME types attendus pour une extension donnée."""
    mapping = {
        '.pdf': {'application/pdf'},
        '.png': {'image/png'},
        '.jpg': {'image/jpeg'},
        '.jpeg': {'image/jpeg'},
        '.txt': {'text/plain', 'text/csv', 'application/octet-stream'},
    }
    return mapping.get(extension.lower(), set())


def validate_uploaded_file(value):
    """Valide les fichiers téléversés selon extension, taille et signature binaire."""
    if value is None:
        return

    filename = getattr(value, 'name', '') or ''
    extension = os.path.splitext(filename.lower())[1]
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(
            'Type de fichier non autorisé. Les extensions autorisées sont : PDF, PNG, JPG, JPEG et TXT.'
        )

    if hasattr(value, 'size') and value.size is not None and value.size > MAX_UPLOAD_SIZE:
        raise ValidationError('Le fichier dépasse la taille maximale autorisée de 10 Mo.')

    content_type = getattr(value, 'content_type', '')
    signature_looks_valid = False

    try:
        current_position = value.tell()
    except (AttributeError, OSError):
        current_position = None

    try:
        value.seek(0)
        sample = value.read(512)
        if not sample:
            raise ValidationError('Le fichier uploadé est vide.')

        if extension == '.pdf' and sample.startswith(b'%PDF'):
            signature_looks_valid = True
        elif extension == '.png' and sample.startswith(b'\x89PNG\r\n\x1a\n'):
            signature_looks_valid = True
        elif extension in {'.jpg', '.jpeg'} and sample.startswith(b'\xff\xd8\xff'):
            signature_looks_valid = True
        elif extension == '.txt' and b'\x00' not in sample[:256]:
            signature_looks_valid = True
    finally:
        if current_position is not None:
            value.seek(current_position)
        else:
            try:
                value.seek(0)
            except (AttributeError, OSError):
                pass

    if content_type:
        normalized_content_type = content_type.split(';', 1)[0].strip().lower()
        expected_types = _expected_content_types(extension)
        if expected_types and normalized_content_type not in expected_types and not signature_looks_valid:
            raise ValidationError('Le type de contenu ne correspond pas à l\'extension du fichier uploadé.')

    if extension == '.pdf' and not sample.startswith(b'%PDF'):
        raise ValidationError('Le fichier PDF est invalide : signature PDF introuvable.')
    if extension == '.png' and not sample.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValidationError('Le fichier PNG est invalide : signature PNG introuvable.')
    if extension in {'.jpg', '.jpeg'} and not sample.startswith(b'\xff\xd8\xff'):
        raise ValidationError('Le fichier image est invalide : signature JPEG introuvable.')
    if extension == '.txt' and b'\x00' in sample[:256]:
        raise ValidationError('Le fichier texte contient des octets binaires non autorisés.')

    if extension in {'.png', '.jpg', '.jpeg'}:
        try:
            value.seek(0)
            with Image.open(value) as image:
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > 20_000_000:
                    raise ValidationError('Les dimensions de l’image dépassent la limite autorisée de 20 mégapixels.')
                image.verify()
        except ValidationError:
            raise
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise ValidationError('Le fichier image est invalide ou ses dimensions ne sont pas sûres.') from exc
        finally:
            try:
                value.seek(0)
            except (AttributeError, OSError):
                pass

    return
