"""S09 OCR adapter. Tesseract executable and language packs are external prerequisites."""
from __future__ import annotations

from pathlib import Path
from shutil import which
import os
import numpy as np
import cv2
from PIL import Image

from vision.methods.documents_s09 import _rgb, document_threshold


class OCRUnavailable(RuntimeError):
    pass


def _engine():
    try:
        import pytesseract
    except ImportError as exc:
        raise OCRUnavailable('Установите Python-пакет pytesseract (requirements.txt)') from exc
    if which('tesseract'):
        return pytesseract
    windows = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Tesseract-OCR' / 'tesseract.exe'
    if windows.is_file():
        pytesseract.pytesseract.tesseract_cmd = str(windows)
        return pytesseract
    raise OCRUnavailable('Tesseract OCR не установлен. Установите движок Tesseract и языковые данные; добавьте tesseract.exe в PATH.')


def ocr_document(image: Image.Image, *, language='eng', page_mode=6,
                 confidence_threshold=40, preprocess='adaptive', show_boxes=True):
    engine = _engine()
    if preprocess == 'adaptive':
        sample = document_threshold(image, mode='adaptive_gaussian', block_size=31, c=12)
    elif preprocess == 'otsu':
        sample = document_threshold(image, mode='otsu')
    else:
        sample = Image.fromarray(cv2.cvtColor(_rgb(image), cv2.COLOR_RGB2GRAY), 'L')
    try:
        data = engine.image_to_data(sample, lang=language, config=f'--psm {int(page_mode)}',
                                   output_type=engine.Output.DICT, timeout=20)
    except engine.TesseractNotFoundError as exc:
        raise OCRUnavailable('Исполняемый файл Tesseract OCR не найден') from exc
    except RuntimeError as exc:
        # timeouts and missing traineddata must not surface as HTTP 500
        raise OCRUnavailable('OCR не выполнен: проверьте язык, установленный traineddata и доступность Tesseract (20 с).') from exc
    rows = []
    for index, raw in enumerate(data.get('text', [])):
        token = str(raw).strip()
        try:
            score = float(data['conf'][index])
            x = int(data['left'][index]); y = int(data['top'][index])
            w = int(data['width'][index]); h = int(data['height'][index])
        except (ValueError, IndexError, KeyError, TypeError):
            continue
        if token and score >= confidence_threshold and w > 0 and h > 0:
            rows.append({'text': token[:100], 'confidence': round(score, 1),
                         'x': x, 'y': y, 'width': w, 'height': h,
                         'block': int(data['block_num'][index]),
                         'paragraph': int(data['par_num'][index]),
                         'line': int(data['line_num'][index])})
        if len(rows) >= 1000:
            break
    text_lines = []
    previous_group = None
    for row in rows:
        group = (row['block'], row['paragraph'], row['line'])
        if group != previous_group:
            text_lines.append([])
            previous_group = group
        text_lines[-1].append(row['text'])
    text = '\n'.join(' '.join(line) for line in text_lines)[:16000]
    canvas = _rgb(image)
    if show_boxes:
        for row in rows[:300]:
            x, y, w, h = row['x'], row['y'], row['width'], row['height']
            cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), (30, 210, 90), 1)
    out = Image.fromarray(canvas, 'RGB')
    mean_confidence = round(sum(row['confidence'] for row in rows) / len(rows), 1) if rows else 0.
    out.info['pcvision_ocr'] = {
        'text': text, 'language': language, 'word_count': len(rows),
        'mean_confidence': mean_confidence, 'boxes_shown': min(300, len(rows)) if show_boxes else 0,
    }
    out.info['pcvision_feature_metrics'] = {
        'kind': 'ocr', 'count': len(rows), 'drawn_count': min(300, len(rows)) if show_boxes else 0,
        'units': 'px', 'details': [
            {'label': 'Средняя уверенность, %', 'value': str(mean_confidence)},
            {'label': 'Язык', 'value': language},
        ]}
    return out
