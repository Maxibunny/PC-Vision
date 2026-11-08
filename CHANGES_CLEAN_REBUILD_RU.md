# Чистая пересборка PC Vision — 07.11.2026

- Проект собран в новом каталоге `vision` без `.git`, `.idea`, `local.properties`, кэшей и сохранённых конфигураций `start_pc_vision_backend`.
- Android получает только один настроенный запуск `pc-vision-android/.run/app.run.xml` типа `Android App`.
- Gradle: восстановлен catalog `gradle/libs.versions.toml`, wrapper properties, Gradle scripts. В пакете 02 включён проверенный официальный Gradle Wrapper JAR 9.0.0 (SHA-256 76805e32c009c0cf0dd5d206bddc9fb22ea42e84db904b764f3047de095493f3), который запускает Gradle 8.13 из `gradle-wrapper.properties`; дополнительная загрузка JAR не требуется.
- `app/build.gradle.kts`: `compileSdk = 36`, Kotlin compilerOptions DSL / JVM 11, без deprecated `kotlinOptions`.
- Добавлены `01_PREPARE_ANDROID.cmd`, `02_START_DJANGO.cmd`, `03_START_ANDROID.cmd`, `04_DIAGNOSTICS.cmd`.
- Существующий код Django, Kotlin и изображения перенесены без создания нового пустого приложения.
- Старый React не включён, согласно ТЗ. В Git старый React может оставаться как отслеживаемый путь до коммита удаления.

**Важно:** ошибка `working directory ... FIIT\1 course\vision does not exist` относится к Run-конфигурации локальной Android Studio, которая отсутствует в ZIP; ни смена Python, ни установка Gradle сами по себе не изменят сохранённый запуск в открытой IDE. Не переносить `.idea` из старой копии.
