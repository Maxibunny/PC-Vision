"""Validate explicit, single-input pipelines against the one CV registry."""
from vision.core.registry import REGISTRY, validate_parameters

MAX_STEPS = 8


def normalize_plan(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError("Ожидается от 1 до 8 шагов")
    plan = []
    for step in steps:
        if not isinstance(step, dict) or set(step) - {"method_id", "parameters"}:
            raise ValueError("Шаг должен содержать method_id и parameters")
        method = step.get("method_id")
        params = step.get("parameters", {})
        if not isinstance(method, str) or method not in REGISTRY:
            raise ValueError("Неизвестный метод обработки")
        if "REFERENCE_IMAGE" in REGISTRY[method].input_types:
            raise ValueError("Цепочка S23 поддерживает только методы с одним изображением")
        if not isinstance(params, dict):
            raise ValueError("parameters должен быть объектом")
        plan.append({"method_id": method, "parameters": validate_parameters(method, params)})
    return plan
