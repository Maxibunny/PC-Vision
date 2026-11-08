PC VISION - НОВАЯ ЧИСТАЯ УСТАНОВКА
================================
Причина исходной ошибки: Android Studio использует старую конфигурацию
start_pc_vision_backend c Working directory C:\Mehmat\FIIT\1 course\vision.
Это ошибка настройки Run в Android Studio, не запуска эмулятора.

ВАЖНО: НЕ УДАЛЯЙ СРАЗУ СТАРЫЙ ПРОЕКТ.

1. ПОЛНОСТЬЮ ЗАКРОЙ Android Studio.
2. Переименуй C:\Mehmat\vision в C:\Mehmat\vision_OLD (Проводник).
   Не копируй старые .idea, .run, .gradle, local.properties или .venv.
3. Распакуй архив в C:\Mehmat\ . Должен появиться C:\Mehmat\vision.
4. Если нужен старый GitHub-репозиторий: скопируй ТОЛЬКО папку
   C:\Mehmat\vision_OLD\.git в C:\Mehmat\vision\.git.
   Эта папка НЕ входит в ZIP из соображений безопасности и размера.
5. При необходимости скопируй файл
   C:\Mehmat\vision_OLD\pc_vision_backend\db.sqlite3
   в C:\Mehmat\vision\pc_vision_backend\db.sqlite3.
6. Дважды щёлкни C:\Mehmat\vision\01_PREPARE_ANDROID.cmd.
   Он проверяет SDK и SHA-256 gradle-wrapper.jar, который теперь уже лежит в проекте (без скачивания при первом запуске).
   Для первой подготовки нужен интернет.
7. Дважды щёлкни C:\Mehmat\vision\02_START_DJANGO.cmd.
   Оставь окно Django открытым: API на http://127.0.0.1:8000/api/health/.
8. Открой в Android Studio ИМЕННО
   C:\Mehmat\vision\pc-vision-android (НЕ C:\Mehmat\vision).
   File > Open > pc-vision-android.
   Дождись Gradle Sync. Если понадобится SDK, Tools > SDK Manager:
   Android SDK Platform 36, SDK Build Tools, Platform-Tools, Android Emulator.
9. Android Studio > Tools > Device Manager > Create device (если нет AVD).
10. Вверху, рядом с кнопкой Run, выбери APP (Android App), не backend.
    Если показано start_pc_vision_backend, зайди Run > Edit Configurations,
    УДАЛИ этот старый launcher и выбери app. Он НИКОГДА не запускает APK.
11. Нажми зеленый Run / Shift+F10 для app.

АЛЬТЕРНАТИВА БЕЗ RUN КОНФИГУРАЦИЙ ANDROID STUDIO:
Запусти C:\Mehmat\vision\03_START_ANDROID.cmd.
Он соберет APK, запустит установленный AVD и откроет MainActivity.

Если что-то не работает: запусти 04_DIAGNOSTICS.cmd, сохрани лог ошибки.

НЕ УДАЛЯЙ vision_OLD, пока Android-приложение не запускается успешно,
Django не обрабатывает фотографии и Git push не проверен.

Технические ограничения: сюда НЕ включены Windows Android SDK, AVD,
бинарные зависимости Gradle и Python, которые нужно установить на ПК.
Файлы кода восстановлены. Реальный Windows/Android-запуск в этой среде
не проверен.
