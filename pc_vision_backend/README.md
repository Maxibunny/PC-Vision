# PC Vision — пакет 01 (S00 / S01 / часть S02)

Это **первый** этап реализации ТЗ, не завершённый диплом. Рабочая архитектура: Android (Kotlin/Jetpack Compose) → Django multipart REST → единый Python CV-core.

## Запуск Django (Windows CMD)

Простой способ: запустить `start_pc_vision_backend.bat` из корня `vision`.
Скрипт определяет местоположение Django относительно самого файла; абсолютные пути не требуются.
В Android Studio запускать конфигурацию **Android App — app**, а не `start_pc_vision_backend`.


```bat
cd /d "C:\Mehmat\vision\pc_vision_backend"
py -3.10 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py test vision
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Можно использовать `py -3.11`, `py -3.12` или другую поддерживаемую версию, если Python 3.10 отсутствует. API доступны только в локальной dev-среде. Android-эмулятор обращается к хосту через `10.0.2.2:8000`.

## Основные API

- `GET /api/health/` — состояние.
- `GET /api/methods/` — список 16 реально работающих методов, параметры, диапазоны и JSON Schema (Pydantic 2).
- `POST /api/process-image/` — прежний multipart (`image`, `method`, параметры), прежний результат `original`, `processed`, `method` в формате base64 (JPEG). Это временная совместимость.
- Маршрут `/api/shutdown/` удалён из-за опасной остановки сервера без авторизации.

## Реализованные методы

Исходные: `flip_horizontal`, `grayscale_weighted`, `grayscale_average`, `linear_contrast`, `gamma_correction`, `blur`, `gray_world`, `color_correction`.

Новые: `flip_vertical`, `rotate_90`, `rotate_180`, `rotate_270`, `rotate_custom`, `resize`, `grayscale_luminance`, `grayscale_invert`.

Для нового метода: функция в `vision/methods/`, регистрация в `vision/core/registry.py`. Вызывает `vision/core/executor.py`, API и Android получают общий список и ограничения. Исходные имена legacy-параметров сохранены.

## Замечания по безопасности и пределам текущего этапа

В dev-конфигурации `DEBUG=1`, разрешены только локальные `ALLOWED_HOSTS` и не включён публичный CORS. `SECRET_KEY` пока dev-only, его **нельзя** применять на публичном сервере. Для публикации требуются HTTPS, авторизация, ограничение ресурсов/скорости и полноценное хранилище (следующие этапы). Можно задать `PCVISION_DEBUG=0`, `PCVISION_SECRET_KEY`, `PCVISION_ALLOWED_HOSTS` через окружение.

Файлы обрабатываются в памяти, не сохраняются на сервере. Результат в старом контракте кодируется JPEG и теряет альфа-канал. Лимит входа: 12 МиБ / 12 млн пикселей; JPEG, PNG, WebP, ориентация EXIF учитывается. Никаких MCP/AI вызовов пока нет.

## Проверки

Быстрые unit-тесты `tests/test_core.py` проверяют алгоритмы, пиксели, валидацию параметров, запрет неизвестных методов и обработку некорректных файлов. Отдельные тесты `vision/tests.py` проверяют HTTP-маршруты при установленном Django.

В Android Studio следует выбирать **Run Configuration = app (Android App)**. При ошибке о старом рабочем каталоге запустите `FIX_ANDROID_STUDIO_RUN_CONFIG.cmd` из корня `vision` с закрытой IDE. Android-сборку запускать в Android Studio через `Sync Project with Gradle Files` и `Build > Rebuild Project`. В исходном ZIP не хватало `gradle/libs.versions.toml` и `gradle/wrapper/gradle-wrapper.jar`. Каталог восстановлен; `gradlew.bat` при первом запуске попытается скачать официальный JAR с проверкой SHA-256. Потребуется интернет. Если скачать JAR не удалось, см. `SETUP_GRADLE_WRAPPER.ps1`.
