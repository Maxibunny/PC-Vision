"""Real model smoke test, run on Windows after 11_SETUP_NEURAL_MODELS.cmd."""
from PIL import Image, ImageDraw
from .models import catalog
from .inference import execute, _session


def main():
    state = catalog()
    for op in state['operations']:
        print(f'{op["method_id"]}: {"READY" if op["ready"] else "NOT INSTALLED"}; {op["model"]}')
    if state['ready_count'] != len(state['operations']):
        raise SystemExit('Install weights and ONNX Runtime via 11_SETUP_NEURAL_MODELS.cmd')
    photo = Image.new('RGB', (96, 80), (220, 220, 215))
    draw = ImageDraw.Draw(photo)
    draw.rectangle((20, 12, 78, 70), fill=(34, 92, 154))
    # Print model I/O contracts to make version-specific ONNX errors diagnosable.
    for key in ('ssd', 'u2netp', 'sr'):
        try:
            session = _session(key)
            print(f'MODEL {key}: inputs={[(i.name, i.shape, i.type) for i in session.get_inputs()]}; '
                  f'outputs={[(o.name, o.shape, o.type) for o in session.get_outputs()]}', flush=True)
        except Exception as exc:
            print(f'MODEL {key}: initialization failed: {type(exc).__name__}: {exc}', flush=True)
    failures = []
    for op in state['operations']:
        method_id = op['method_id']
        try:
            result, metadata = execute(photo, method_id)
            if not isinstance(result, Image.Image):
                raise AssertionError('Expected Pillow image')
            expected = (288, 240) if method_id == 'ai_super_resolution' else (96, 80)
            if result.size != expected:
                raise AssertionError(f'Wrong size: expected {expected}, got {result.size}')
            if method_id == 'ai_background_removal' and result.mode != 'RGBA':
                raise AssertionError('Background removal must return RGBA')
            if method_id == 'ai_saliency_segmentation' and result.mode != 'L':
                raise AssertionError('Saliency mask must return grayscale')
            print(f'PASS {method_id}: {result.size}, {result.mode}; metadata={metadata}', flush=True)
        except Exception as exc:
            failures.append(method_id)
            print(f'FAIL {method_id}: {type(exc).__name__}: {exc}', flush=True)
    # Check the second SR path: multiple overlapping 224×224 model tiles.
    # The 96×80 photo above checks padding and cropping for a single tile.
    try:
        larger = photo.resize((280, 260), Image.Resampling.BILINEAR)
        output, metadata = execute(larger, 'ai_super_resolution')
        if output.size != (840, 780):
            raise AssertionError(f'Wrong tiled output: {output.size}')
        print(f'PASS ai_super_resolution tiled: {output.size}; metadata={metadata}', flush=True)
    except Exception as exc:
        failures.append('ai_super_resolution_tiled')
        print(f'FAIL ai_super_resolution tiled: {type(exc).__name__}: {exc}', flush=True)
    if failures:
        raise SystemExit(f'FAIL S17 real-model smoke: {len(failures)} operation(s): {", ".join(failures)}')
    print('PASS all real S17 neural model executions')


if __name__ == '__main__':
    main()
