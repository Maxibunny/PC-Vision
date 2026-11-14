"""S16 real local HTTP smoke: Django + FastMCP + Ollama must already be running."""
from __future__ import annotations

import base64
import io
import json
import sys
from urllib import request, error
import uuid

from PIL import Image, ImageDraw

API = 'http://127.0.0.1:8000/api/ai/workflow'


def post(path: str, photo: bytes, fields: dict[str, str]) -> dict:
    boundary = '----PCVisionWorkflow' + uuid.uuid4().hex
    payload = bytearray()
    for key, value in fields.items():
        payload.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode('utf-8'))
    payload.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="test.png"\r\n'
                   'Content-Type: application/octet-stream\r\n\r\n'.encode('ascii'))
    payload.extend(photo)
    payload.extend(f'\r\n--{boundary}--\r\n'.encode('ascii'))
    req = request.Request(API + path, bytes(payload),
                          headers={'Content-Type': f'multipart/form-data; boundary={boundary}'}, method='POST')
    try:
        with request.urlopen(req, timeout=360) as res:
            data = json.loads(res.read(12 * 1024 * 1024).decode('utf-8'))
            if not isinstance(data, dict):
                raise ValueError('Unexpected response shape')
            return data
    except error.HTTPError as exc:
        response = exc.read(10000).decode('utf-8', errors='replace')
        raise RuntimeError(f'HTTP {exc.code}: {response}') from exc


def main():
    image = Image.new('RGB', (256, 192), (65, 80, 100))
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 190, 140), fill=(175, 135, 90))
    draw.ellipse((80, 55, 150, 125), fill=(225, 170, 90))
    data = io.BytesIO()
    image.save(data, format='PNG')
    current = data.getvalue()
    task = 'Слегка сгладь шум и затем умеренно повысь резкость, не делая цвета неестественными.'
    plan = post('/plan/', current, {'prompt': task})
    print('PLANNED (no tools executed):', [(step['method_id'], step['parameters']) for step in plan['steps']])
    if plan.get('executed_tools') != [] or len(plan['steps']) not in (2, 3):
        raise RuntimeError('Unconfirmed tools executed or plan invalid')
    print('The next request APPROVES the first step and runs MCP. Press Ctrl+C to cancel.')
    token = plan['plan_token']
    for index, expected in enumerate(plan['steps']):
        result = post('/step/', current, {'plan_token': token})
        if result['tool_name'] != expected['tool_name'] or result['step_index'] != index:
            raise RuntimeError('Wrong method executed')
        print(f'STEP {index + 1}: {result["name_ru"]}, subjective VLM judgment:',
              result['assessment']['verdict'], '-', result['assessment']['reason'])
        print('  pixel MSE:', result['metrics']['mse'], '(difference, not image quality)')
        if not result['accepted']:
            print('STOPPED: VLM suggests worse. Previous result retained.')
            break
        image_data = result['result_image']
        if not image_data.startswith('data:image/') or ';base64,' not in image_data:
            raise RuntimeError('Missing image payload')
        current = base64.b64decode(image_data.partition(';base64,')[2], validate=True)
        Image.open(io.BytesIO(current)).verify()
        token = result.get('next_token')
        if not token:
            print('DONE: Workflow completed')
            break
    print('PASS: actual Django -> Ollama -> MCP -> CV workflow')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('FAILED:', exc, file=sys.stderr)
        sys.exit(1)
