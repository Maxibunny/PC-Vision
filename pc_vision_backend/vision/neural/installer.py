"""Explicit model download with pinned sources and SHA checks, never at API startup."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen
from .models import MODEL_SPECS, file_is_verified, model_dir


class DownloadError(RuntimeError):
    pass


def install(key: str) -> Path:
    spec = MODEL_SPECS[key]
    root = model_dir()
    root.mkdir(parents=True, exist_ok=True)
    destination = root / spec.filename
    if file_is_verified(spec):
        return destination
    # Do not trust an existing wrong model and do not overwrite it until verified.
    descriptor, temp_name = tempfile.mkstemp(prefix='.pcvision_model_', suffix='.part', dir=root)
    os.close(descriptor)
    temp = Path(temp_name)
    size = 0
    checksum = hashlib.sha256()
    try:
        request = Request(spec.url, headers={'User-Agent': 'PCVision-S17-model-installer/1.0'})
        with urlopen(request, timeout=90) as stream, temp.open('wb') as output:
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > 100 * 1024 * 1024:
                    raise DownloadError('Вес модели превышает лимит 100 МиБ')
                checksum.update(chunk)
                output.write(chunk)
        if checksum.hexdigest() != spec.sha256:
            raise DownloadError(f'SHA-256 не совпадает для {spec.filename}: скачан неверный файл')
        os.replace(temp, destination)
        return destination
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description='Download verified S17 ONNX model weights')
    parser.add_argument('--model', choices=['all', *MODEL_SPECS], default='all')
    args = parser.parse_args()
    keys = MODEL_SPECS if args.model == 'all' else (args.model,)
    for key in keys:
        path = install(key)
        print(f'[PC Vision S17] SHA-256 OK: {path.name} ({path.stat().st_size:,} bytes)')
    print('[PC Vision S17] Model installation completed.')


if __name__ == '__main__':
    main()
