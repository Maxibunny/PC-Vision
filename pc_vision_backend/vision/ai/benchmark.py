"""S14 blinded benchmark protocol: do not report accuracy until 60 manually labelled cases exist.

Usage:
  python -m vision.ai.benchmark template --output benchmark_cases.jsonl
  python -m vision.ai.benchmark run --cases benchmark_cases.jsonl --models qwen3-vl:2b-instruct ...
No method is executed. Models only propose a validated method + params.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import time
from PIL import Image, ImageOps
from vision.ai.adapter import OllamaAdapter, ModelConfig, ModelFailure

# Shortlist keeps 2B model context small. Every name comes from real CV registry.
CANDIDATES = (
    "auto_photo_fix", "night_photo_fix", "shadow_recovery", "highlight_recovery",
    "auto_white_balance", "nlm_denoise", "unsharp_mask", "linear_contrast",
    "canny_edges", "document_scan", "ocr_extract_text", "image_statistics",
    "otsu_threshold", "resize", "gray_world",
)

SCENARIOS = {
    "simple_filter": [
        "На фото заметны шум и зерно: как очистить?", "Изображение размыто: как подчеркнуть резкость?",
        "Здесь слишком темно: что поправить?", "Слишком светлые участки, как вернуть детали?",
        "Цвета имеют жёлтый оттенок: что сделать?", "Как улучшить контраст?",
        "Усиль контраст локально", "Нужно выделить границы объектов",
        "Преобразуй в чёрно-белую маску", "Нужно уменьшить размер фотографии",
        "Сделай освещение более равномерным", "Подави цветовой шум",
        "Улучши баланс белого", "Измени размер кадра",
        "Сделай текст отчётливее", "На фото слишком светлое небо",
        "Слишком слабый контраст", "Найди края деталей",
        "Автоматически улучши качество", "Сними нежелательный цветовой оттенок",
    ],
    "analytics": [
        "Проанализируй гистограмму и яркость", "Оцени резкость фотографии",
        "Где вероятнее шум?", "Какие дефекты на изображении?",
        "Достаточно ли контраста?", "Есть ли пересветы?",
        "Насколько тёмные тени?", "Можно ли безопасно читать текст на документе?",
        "Какое преобразование лучше для документа?", "Определи присутствие линий",
        "Что измеряется на гистограмме?", "Сохраняются ли мелкие детали?",
        "Есть ли потери в светлых тонах?", "Может ли баланс белого быть неправильным?",
        "Нужна ли фильтрация шума?", "Есть ли края на изображении?",
        "Скажи, какая операция подходит для анализа", "Проверь читаемость текста",
        "Что изменить первым?", "Объясни, почему выбрана эта обработка",
    ],
    "multistep": [
        "Сначала убери шум, затем повысь читаемость", "Осветли ночной снимок, не теряя деталей",
        "Подготовь фото документа к OCR", "Сделай скан из фото листа",
        "Найди текст и подготовь изображение", "Исправь баланс белого и контраст",
        "Сначала обработай тени, затем резкость", "Подготовь фото к поиску границ",
        "Почисти шум перед анализом", "Сначала оцени изображение, потом предложи метод",
        "Оцени необходимость обработки без выполнения", "Сформируй план для повышения читаемости",
        "Как исправить потемнение и оттенок?", "Что делать с пересветом и шумом?",
        "Какая последовательность подходит для снимка ночью?", "Нужен контраст и подавление шума",
        "Сначала подготовь документ, потом распознай", "Как проверить результат коррекции?",
        "Выбери первый безопасный шаг", "Если задача неоднозначна, поясни это",
    ],
}

JSON_INSTRUCTION = (
    "Ответь строго одним JSON объектом вида "
    '{"method_id":"...", "reason":"...", "parameters":{}}. '
    "Выбери ТОЛЬКО один доступный метод из перечня: " + ", ".join(CANDIDATES) + ". "
    "Если неоднозначно, выбери ближайший метод и объясни сомнение. "
    "Ничего не запускай. Не придумывай идентификаторов."
)


def template_rows() -> list[dict]:
    rows = []
    for category, prompts in SCENARIOS.items():
        for index, prompt in enumerate(prompts, 1):
            rows.append({"case_id": f"{category}-{index:02}", "category": category,
                         "image": "", "prompt": prompt,
                         "allowed_methods": [], "verified_by": ""})
    assert len(rows) == 60
    return rows


def load_cases(path: Path, require_labels: bool = True) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(cases) < 60 or any(sum(x.get("category") == cat for x in cases) < 10 for cat in SCENARIOS):
        raise ValueError("Нужно не менее 60 задач и хотя бы 10 задач каждого типа")
    seen = set()
    for row in cases:
        cid = row.get("case_id")
        if not isinstance(cid, str) or cid in seen:
            raise ValueError("Повторяющийся или пустой case_id")
        seen.add(cid)
        name = row.get("image")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Для {cid} нужно указать путь к реальному изображению")
        if not (path.parent / name).resolve().is_file():
            raise ValueError(f"Для {cid} не найден файл фото {name}")
        if not isinstance(row.get("prompt"), str) or not row["prompt"].strip():
            raise ValueError(f"Для {cid} нужен русский промпт")
        labels = row.get("allowed_methods", [])
        if require_labels and (not row.get("verified_by") or not isinstance(labels, list) or not labels):
            raise ValueError(f"Для {cid} не размечены экспертные допустимые методы")
        if labels and (not isinstance(labels, list) or any(x not in CANDIDATES for x in labels)):
            raise ValueError(f"Некорректные метки: {cid}")
    return cases


def parse_recommendation(raw: str) -> tuple[bool, str | None, dict]:
    try:
        item = json.loads(raw)
        if not isinstance(item, dict) or item.get("method_id") not in CANDIDATES:
            return False, None, {}
        params = item.get("parameters", {})
        if not isinstance(params, dict):
            return False, None, {}
        from vision.core.registry import validate_parameters
        # Check real registry: no arbitrary model-suggested arguments can pass through.
        validate_parameters(item["method_id"], params)
        return True, item["method_id"], params
    except (ValueError, TypeError, KeyError, ImportError):
        return False, None, {}


def baseline_rule(prompt: str) -> str | None:
    """Conservative comparison, not a model and never an executor."""
    text = prompt.lower()
    rules = (
        (("ocr", "распознай", "распозна"), "ocr_extract_text"),
        (("текст", "скан", "документ", "лист"), "document_scan"),
        (("ноч", "темно", "осветли", "тёмн"), "night_photo_fix"),
        (("пересвет", "ярк", "небо", "светлые"), "highlight_recovery"),
        (("шум", "зерно"), "nlm_denoise"),
        (("резк", "чётко", "размыт"), "unsharp_mask"),
        (("белого", "оттенок", "цвета"), "auto_white_balance"),
        (("контраст",), "linear_contrast"),
        (("границы", "края", "линии"), "canny_edges"),
        (("гистограмм", "анализ", "оцени"), "image_statistics"),
        (("чёрно-бел", "маск"), "otsu_threshold"),
        (("размер",), "resize"),
    )
    return next((method for terms, method in rules if any(x in text for x in terms)), None)


def benchmark(cases_path: Path, models: list[str], output: Path) -> dict:
    cases = load_cases(cases_path)
    # The same expert-labelled cases are used for the deterministic baseline.
    results = [{"model": "baseline_rules", "case_id": row["case_id"],
                "category": row["category"], "valid_json_tool": bool(mid := baseline_rule(row["prompt"])),
                "method_id": mid, "matched_expert": mid in row["allowed_methods"] if mid else False,
                "elapsed_ms": 0, "error": None, "ram_peak_mb": None, "vram_peak_mb": None,
                "note": "Rules-only baseline; no model or CV execution"} for row in cases]
    for model in models:
        adapter = OllamaAdapter(ModelConfig(model=model))
        if not adapter.status()["available"]:
            raise ValueError(f"Модель {model} отсутствует в Ollama. Сначала: ollama pull {model}")
        for row in cases:
            with Image.open((cases_path.parent / row["image"]).resolve()) as source:
                img = ImageOps.exif_transpose(source).convert("RGB")
            started = time.perf_counter()
            try:
                reply = adapter.chat(row["prompt"], img, json_mode=True,
                                     system_message=JSON_INSTRUCTION)["reply"]
                valid, suggested, params = parse_recommendation(reply)
                error_message = None
            except ModelFailure as exc:
                reply, valid, suggested, params = "", False, None, {}
                error_message = f"{exc.code}: {exc.user_message}"
            results.append({"model": model, "case_id": row["case_id"], "category": row["category"],
                            "valid_json_tool": valid, "method_id": suggested,
                            "matched_expert": suggested in row["allowed_methods"] if valid else False,
                            "elapsed_ms": round((time.perf_counter() - started) * 1000),
                            "error": error_message,
                            "ram_peak_mb": None, "vram_peak_mb": None,
                            "note": "No CV executed; memory requires separate profiling"})
            # Incremental durable result: failure at case N doesn't erase cases 1..N-1.
            output.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n", encoding="utf-8")
    return {model: {"total": len(items := [r for r in results if r["model"] == model]),
                    "valid_rate": round(sum(x["valid_json_tool"] for x in items) / len(items), 3),
                    "match_rate": round(sum(x["matched_expert"] for x in items) / len(items), 3),
                    "mean_elapsed_ms": round(sum(x["elapsed_ms"] for x in items) / len(items))}
            for model in ["baseline_rules", *models]}


def main():
    parser = argparse.ArgumentParser(description="S14 VLM benchmarking with manual expert labels")
    sub = parser.add_subparsers(dest="command", required=True)
    tpl = sub.add_parser("template"); tpl.add_argument("--output", required=True, type=Path)
    run = sub.add_parser("run"); run.add_argument("--cases", required=True, type=Path)
    run.add_argument("--models", nargs="+", default=["qwen3-vl:2b-instruct"])
    run.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "template":
        args.output.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in template_rows()) + "\n", encoding="utf-8")
        print("Создан шаблон 60 задач: добавьте реальные фото и независимую разметку allowed_methods/verified_by")
    else:
        print(json.dumps(benchmark(args.cases, args.models, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
