#!/usr/bin/env python3
"""Build the Frontera news manifest from Prensa's public Google Doc and photos."""
import hashlib
import html
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('content/media/centro-de-vida-frontera')
DOC = SOURCE / 'Novedad Frontera.docx'
TITLE = 'Centro de vida: una agenda de trabajo que trasciende los límites jurisdiccionales'
HEADINGS = {5: 'Salud mental y acceso a la justicia: dos ejes prioritarios', 9: 'Una agenda de trabajo compartida'}
DATE = '2026-12-15'  # Confirmada por el usuario; el documento no indica fecha editorial.
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def asset(path):
    data = (ROOT / path).read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)}


with ZipFile(ROOT / DOC) as archive:
    document = ET.fromstring(archive.read('word/document.xml'))
    if any(name.startswith('word/media/') for name in archive.namelist()):
        raise SystemExit('El documento contiene imágenes incrustadas; revisar manualmente.')
    relationships = ET.fromstring(archive.read('word/_rels/document.xml.rels'))
    if any(item.get('TargetMode') == 'External' for item in relationships):
        raise SystemExit('El documento contiene enlaces; revisar antes de importar.')

paragraphs = []
for paragraph in document.findall('.//' + W + 'body/' + W + 'p'):
    runs = []
    for run in paragraph.findall('./' + W + 'r'):
        value = ''.join(node.text or '' for node in run.findall('.//' + W + 't'))
        if value:
            props = run.find(W + 'rPr')
            bold = props is not None and props.find(W + 'b') is not None
            runs.append((value, bold))
    if runs and ''.join(text for text, _ in runs).strip():
        paragraphs.append(runs)

plain = [''.join(text for text, _ in runs).strip() for runs in paragraphs]
if len(plain) != 14 or plain[0] != TITLE or plain[1] != 'FOTOS':
    raise SystemExit('Cambió la estructura editorial; revisar antes de importar.')
if any(plain[index] != heading for index, heading in HEADINGS.items()):
    raise SystemExit('Los subtítulos editoriales cambiaron.')

body = []
for index, runs in enumerate(paragraphs[2:], 2):
    if index in HEADINGS:
        body.append('<h2>' + html.escape(plain[index]) + '</h2>')
    else:
        pieces = [('<strong>' + html.escape(text, quote=False) + '</strong>') if bold else html.escape(text, quote=False) for text, bold in runs]
        body.append('<p>' + ''.join(pieces).strip() + '</p>')

photos = [SOURCE / 'FOTOS' / f'{number}.png' for number in range(1, 11)]
cover = SOURCE / 'FOTOS' / 'PORTADA - Novedad web.png'
all_images = [cover, *photos]
if any(not (ROOT / path).is_file() for path in all_images):
    raise SystemExit('Falta alguna imagen de Prensa.')
if len({asset(path)['sha256'] for path in all_images}) != len(all_images):
    raise SystemExit('Hay imágenes duplicadas.')

slug = unicodedata.normalize('NFKD', TITLE).encode('ascii', 'ignore').decode().lower()
slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
manifest = {
    'version': 'ddna-frontera-news-v1',
    'source_id': 'ddna-news-centro-de-vida-frontera-20261215',
    'source_url': 'https://drive.google.com/drive/folders/1l6L7S-TRDBoDTif1ivrAgAtOKg41MAY9?usp=drive_link',
    'source_document_url': 'https://docs.google.com/document/d/14vwUxS-1d42jF50US98R6Xexo6LjngcaZCTe9JsF8Vo/edit',
    'title': TITLE,
    'slug': slug,
    'publication_date': DATE,
    'date_policy': 'user_confirmed_today_2026-12-15',
    'content': '\n'.join(body),
    'sources': [asset(DOC)],
    'featured': asset(cover),
    'gallery': [asset(path) for path in photos],
    'carousel': False,
    'classification': {'post_tag': 'novedad', 'category': 'novedades'},
    'editorial_instructions': ['FOTOS', 'No se indica carrusel; galería estática en orden 1–10.'],
}
out = ROOT / 'content/novedad-centro-de-vida-frontera.json'
out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'{out}: {len(body)} bloques, portada + {len(photos)} fotos, fecha {DATE}')
