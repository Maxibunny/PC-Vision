# PC Vision — Android + Django

PC Vision — мобильная лаборатория обработки изображений с Android-клиентом (Kotlin, Jetpack Compose) и Django API. React не используется в действующей версии.

## Первое включение после чистой пересборки

**Начни с файла `README_FIRST_START_RU.txt` в корне проекта.**

1. `01_PREPARE_ANDROID.cmd` — одноразовая подготовка Android SDK / Gradle Wrapper (проверяет официальный JAR, уже включённый в ZIP, без загрузки).
2. `02_START_DJANGO.cmd` — запуск Django из `pc_vision_backend/.venv` на `127.0.0.1:8000`.
3. `pc-vision-android` — папка, которую нужно открыть через **Android Studio → File → Open**. Выбрать **app (Android App)** и созданный эмулятор.
4. `03_START_ANDROID.cmd` — альтернативная сборка и запуск приложения на AVD без кнопки Android Studio Run.
5. `04_DIAGNOSTICS.cmd` — диагностика конфигураций без изменения кода.

## Как устроено

- `pc_vision_backend/` — `manage.py`, `backend/settings.py`, REST API и модульные методы в `vision/methods/`.
- `pc-vision-android/` — `app/src/main/...` с Compose UI, Retrofit и хранением фото.
- `pc-vision-android/.run/app.run.xml` — переносимая Android App-конфигурация. Не запускает Django.
- `pc-vision-android/gradle/libs.versions.toml` — каталог версий плагинов и библиотек.
- `pc-vision-android/gradle/wrapper/gradle-wrapper.properties` — Gradle 8.13 + SHA256 архива.
- `pc-vision-android/SETUP_GRADLE_WRAPPER.ps1` — проверка подписанного официальной контрольной суммой Wrapper JAR; загрузка из закреплённого GitHub-тега только если он удалён.
- `TZ_PC_VISION.txt` — техническое задание, а не подтверждение реализации всех этапов.

Android Emulator подключается к Django по `http://10.0.2.2:8000/`. Это адрес хоста, доступный из Android Emulator; он не является адресом Android Studio или реального Android-устройства.

## Ограничения

Для запуска нужны Windows с Android Studio, Android SDK API 36 и AVD, JDK 17+, Python 3.10+, интернет для первой загрузки Gradle и Python-зависимостей. APK и Android SDK не включаются в ZIP; Wrapper JAR включён и проверен по официальному SHA-256 (launcher версии 9.0.0 для Gradle runtime 8.13). Реальная Windows/Android-сборка в среде подготовки архива не выполнялась.

Перед переносом `.git` или `db.sqlite3` следуй инструкции в `README_FIRST_START_RU.txt`. Не переносить старую `.idea` — именно в ней могла сохраниться сломанная конфигурация Run.
