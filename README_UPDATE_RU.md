# Обновление существующего C:\Mehmat\vision

1. Останови Django, закрой Android Studio.
2. Распакуй ZIP **в `C:\Mehmat`**, согласись на объединение папки `vision` и замену совпадающих файлов. Не удаляй действующую папку: в ней находятся `.git`, `pc_vision_backend/.venv`, `pc_vision_backend/db.sqlite3` и локальные настройки.
3. Не заменяй вручную `.git`, `.idea`, `local.properties`, `.venv` — их нет в ZIP.
4. Запусти `01_PREPARE_ANDROID.cmd` (проверка Gradle Wrapper и SDK; JAR уже включён, интернет для JAR не нужен).
5. Запусти `02_START_DJANGO.cmd` — при первом старте применятся стандартные миграции Django.
6. Открой `C:\Mehmat\vision\pc-vision-android` через Android Studio, выбери `app` и нужный эмулятор, нажми Run.
7. Проверка: на главном экране появилась кнопка «Выбрать фотографию из галереи»; каталог Django содержит 27 методов. Попробуй `crop`, `pad_image`, `grayscale_red_channel` и сохрани результат.
8. Если в IDE опять выбран `start_pc_vision_backend`, вручную в Run → Edit Configurations выбери/создай Android App `app`. Django всегда запускается отдельно.
9. Из корня `C:\Mehmat\vision` сделай `git status`, `git add .`, `git commit -m "PC Vision: expand S02 geometry and Android gallery"`, `git push -u origin main`.

Для обновления не нужен `git init`, поскольку `.git` уже есть.
