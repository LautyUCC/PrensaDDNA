#!/usr/bin/env python3
"""Build the 09/12/2026 MUNA news manifest from Prensa's DOCX and original images."""
import hashlib
import html
import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('content/media/distincion-muna-20261209')
DOC = SOURCE / 'Novedad distinción MUNA.docx'
PDF = SOURCE / 'Novedad distinción MUNA.pdf'
TITLE = 'MUNA: 20 municipios de Córdoba recibieron distinciones por sus avances en políticas públicas de niñez y adolescencia'
HEADINGS = {7: 'Cuatro cohortes de municipios reconocidos', 13: 'Deán Funes se incorporó a MUNA', 17: 'Fortalecer las políticas públicas desde cada territorio'}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def asset(path):
    data = (ROOT / path).read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)}


with ZipFile(ROOT / DOC) as archive:
    document = ET.fromstring(archive.read('word/document.xml'))
    if any(name.startswith('word/media/') for name in archive.namelist()):
        raise SystemExit('El DOCX contiene imágenes incrustadas; revisar manualmente.')

paragraphs = []
for paragraph in document.findall('.//' + W + 'body/' + W + 'p'):
    runs = []
    for run in paragraph.findall('.//' + W + 'r'):
        value = ''.join(node.text or '' for node in run.findall('.//' + W + 't'))
        if value:
            props = run.find(W + 'rPr')
            bold = props is not None and props.find(W + 'b') is not None
            runs.append((value, bold))
    if runs:
        paragraphs.append(runs)

plain = [''.join(text for text, _ in runs).strip() for runs in paragraphs]
if len(plain) != 20 or plain[0] != TITLE or plain[1] != 'FOTOS':
    raise SystemExit('La estructura editorial cambió; revisar antes de importar.')
if any(plain[index] != heading for index, heading in HEADINGS.items()):
    raise SystemExit('Los subtítulos editoriales cambiaron.')

pdf_text = subprocess.check_output(['pdftotext', '-layout', str(ROOT / PDF), '-'], text=True)
normalize = lambda value: re.sub(r'\s+', ' ', value).strip()
pdf_normalized = normalize(pdf_text)
for index, paragraph in enumerate(plain):
    if index in (0, 1):
        continue
    if normalize(paragraph) not in pdf_normalized:
        raise SystemExit(f'El párrafo {index} del DOCX no coincide con el PDF; revisar.')

body = []
for index, runs in enumerate(paragraphs[2:], 2):
    if index in HEADINGS:
        body.append('<h2>' + html.escape(plain[index]) + '</h2>')
        continue
    pieces = [('<strong>' + html.escape(text, quote=False) + '</strong>') if bold else html.escape(text, quote=False) for text, bold in runs]
    body.append('<p>' + ''.join(pieces).strip() + '</p>')

photos = [SOURCE / 'FOTOS' / f'{number}.png' for number in range(1, 13)]
cover = SOURCE / 'FOTOS' / 'PORTADA.png'
all_images = [cover, *photos]
if any(not (ROOT / path).is_file() for path in all_images):
    raise SystemExit('Falta alguna imagen de Prensa.')
hashes = [asset(path)['sha256'] for path in all_images]
if len(hashes) != len(set(hashes)):
    raise SystemExit('Hay imágenes duplicadas.')

slug = unicodedata.normalize('NFKD', TITLE).encode('ascii', 'ignore').decode().lower()
slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
manifest = {
    'version': 'ddna-distincion-muna-news-v1',
    'source_id': 'ddna-news-distincion-muna-20261209',
    'source_url': 'https://drive.google.com/drive/folders/1q6gsJ-IHNRJSMKW7DPnvdFpyo1YwU0Fv?usp=drive_link',
    'title': TITLE,
    'slug': slug,
    'publication_date': '2026-12-09',
    'date_policy': 'user_confirmed_today_2026-12-09',
    'content': '\n'.join(body),
    'sources': [asset(DOC), asset(PDF)],
    'featured': asset(cover),
    'gallery': [asset(path) for path in photos],
    'carousel': False,
    'classification': {'post_tag': 'novedad', 'category': 'novedades'},
    'editorial_instructions': ['FOTOS', 'No se indica carrusel; galería estática en orden 1–12.'],
}
out = ROOT / 'content/novedad-distincion-muna-20261209.json'
out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'{out}: {len(body)} bloques, portada + {len(photos)} fotos, fecha {manifest["publication_date"]}')
