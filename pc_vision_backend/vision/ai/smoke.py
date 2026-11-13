"""Real local model smoke test: run after downloading Ollama weights on Windows."""
import json
import sys
import time
from PIL import Image, ImageDraw
from vision.ai.adapter import OllamaAdapter, ModelFailure


def main():
    adapter = OllamaAdapter()
    try:
        state = adapter.status()
        if not state["available"]:
            print("MODEL_UNAVAILABLE: ollama pull " + state["model"])
            return 2
        img = Image.new("RGB", (320, 220), "white")
        draw = ImageDraw.Draw(img)
        draw.rectangle((55, 45, 260, 175), fill="#2768BA")
        draw.ellipse((105, 75, 200, 165), fill="yellow")
        started = time.perf_counter()
        answer = adapter.chat("Какие две геометрические фигуры заметны? Ответь кратко на русском.", img)
        print(json.dumps({"model": answer["model"], "reply": answer["reply"],
                          "wall_ms": round((time.perf_counter()-started)*1000),
                          "executed_cv": False}, ensure_ascii=False, indent=2))
        return 0
    except ModelFailure as exc:
        print(f"{exc.code}: {exc.user_message}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
