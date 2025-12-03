from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from PIL import Image
import io, base64, traceback

# Импорт твоих методов
from .methods import (
    flip_horizontal,
    grayscale_weighted,
    grayscale_average,
    color_correction,
    gray_world,
    linear_contrast,
    gamma_correction,
    brightness_piecewise,
    brightness_spline,
)


@csrf_exempt
def process_image(request):
    """
    Обработчик API для обработки изображения.
    Принимает POST-запрос с файлом 'image' и параметром 'method'.
    """

    if request.method != "POST":
        return JsonResponse({"error": "Только POST-запросы поддерживаются"}, status=405)

    if "image" not in request.FILES:
        return JsonResponse({"error": "Файл изображения не передан"}, status=400)

    try:
        uploaded_file = request.FILES["image"]
        pil_image = Image.open(uploaded_file).convert("RGB")

        method_name = request.POST.get("method", "grayscale_weighted")

        # Выбор метода
        if method_name == "grayscale_average":
            processed_image = grayscale_average.apply(pil_image)
        elif method_name == "flip_horizontal":
            processed_image = flip_horizontal.apply(pil_image)
        elif method_name == "color_correction":
            Rsrc = request.POST.get("Rsrc", "0,0,0")
            Rdst = request.POST.get("Rdst", "0,0,0")
            Rsrc = tuple(map(int, Rsrc.split(",")))
            Rdst = tuple(map(int, Rdst.split(",")))
            processed_image = color_correction.apply(pil_image, Rsrc, Rdst)
        elif method_name == "gray_world":
            processed_image = gray_world.apply(pil_image)
        elif method_name == "linear_contrast":
            processed_image = linear_contrast.apply(pil_image)
        elif method_name == "gamma_correction":
            gamma = float(request.POST.get("gamma", "1.0"))
            processed_image = gamma_correction.apply(pil_image, gamma)
        elif method_name == "brightness_piecewise":
            points_str = request.POST.get("points", "0,50;128,200;255,255")
            points = [tuple(map(int, p.split(","))) for p in points_str.split(";")]
            processed_image = brightness_piecewise.apply(pil_image, points)
        elif method_name == "brightness_spline":
            points_str = request.POST.get("points", "0,0;128,128;255,255")
            points = [tuple(map(int, p.split(","))) for p in points_str.split(";")]
            processed_image = brightness_spline.apply(pil_image, points)
        else:
            processed_image = grayscale_weighted.apply(pil_image)

        # Сериализация изображений в base64
        buf_original = io.BytesIO()
        buf_processed = io.BytesIO()
        pil_image.save(buf_original, format="JPEG")
        processed_image.save(buf_processed, format="JPEG")

        original_b64 = base64.b64encode(buf_original.getvalue()).decode("utf-8")
        processed_b64 = base64.b64encode(buf_processed.getvalue()).decode("utf-8")

        return JsonResponse({
            "original": f"data:image/jpeg;base64,{original_b64}",
            "processed": f"data:image/jpeg;base64,{processed_b64}",
            "method": method_name
        })

    except Exception as e:
        # Теперь выводим стек ошибки прямо в JSON, чтобы видеть причину
        error_trace = traceback.format_exc()
        print("Ошибка при обработке изображения:\n", error_trace)
        return JsonResponse({
            "error": f"Ошибка обработки изображения: {str(e)}",
            "traceback": error_trace
        }, status=500)
