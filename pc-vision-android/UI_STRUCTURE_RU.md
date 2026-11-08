# PC Vision — структура Android UI после рефакторинга

Обновление: исправление Kotlin smart cast и разбиение `PcVisionScreen.kt` на части.
Текущий пакет **не меняет Django, REST API, Gradle и MainActivity.kt**.

## Точка входа и маршрут данных

`MainActivity.kt` -> `PcVisionScreen.kt` -> экран по текущему `VisionScreenStep`

- `MainActivity` подключает `MainViewModel` и передаёт состояние/обработчики в `PcVisionScreen`.
- `PcVisionScreen` хранит состояние выбранного экрана, временные настройки и вызывает **только** нужный UI-экран. Обработку изображений он не выполняет: отправка в Django осуществляется через обработчики `MainViewModel`.
- Методы из `GET /api/methods/` группируются функцией `createCatalogGroups()` в `PcVisionCatalogUi.kt`. При выборе метода открывается персональная форма. Для новых методов работает существующий `DynamicMethodSettingsScreen.kt`.
- Оригинальное фото декодируется для предпросмотра на IO-потоке. В `PcVisionScreen.kt` оно передаётся пипетке через локальное `val bitmapForPicker`, а не через smart cast делегированного Compose State.

## Куда вносить изменения

| Файл | Ответственность |
|---|---|
| `PcVisionScreen.kt` | Маршруты, Compose-состояние, обработчики переходов/применения метода |
| `PcVisionUiModels.kt` | Палитра, состояния экранов, модели карточек и цветовых пар |
| `PcVisionBrowseScreens.kt` | Домашняя страница, список категорий и методов |
| `PcVisionMethodSetupScreens.kt` | Старые индивидуальные формы семи методов |
| `PcVisionSetupControls.kt` | Общая обёртка и ползунок настройки |
| `DynamicMethodSettingsScreen.kt` | Форма метода, создаваемая из JSON-параметров сервера (не изменялся) |
| `PcVisionResultScreen.kt` | Сравнение, горизонтальный свайп, сохранение |
| `PcVisionColorFields.kt` | Редактирование HEX и пар цветов |
| `PcVisionBlenderColorDialog.kt` | Диалог выбора HSV/alpha/яркости |
| `PcVisionPixelPickerDialog.kt` | Пипетка по оригинальному фото |
| `PcVisionSharedComponents.kt` | Кнопки, шапки, статусы, карточки |
| `PcVisionCatalogUi.kt` | Отображение серверного каталога и fallback-групп |
| `PcVisionImageColorUtils.kt` | Вспомогательные функции цвета и bitmap |

## Правила дальнейшей разработки

1. Новые алгоритмы регистрировать в реестре Django. Добавлять их форму в огромный `when` Android не требуется, если метод представлен схемой API.
2. Новые UI-элементы размещать в соответствующих файлах, а не в `PcVisionScreen.kt`.
3. Границы изменяемого Compose-состояния проверять через локальные `val`, если требуется non-null значение: Kotlin **не делает smart cast** для делегированного `var`/`val by State`.
4. Реальный результат сборки проверять в Android Studio: **Sync Project with Gradle Files → Build → Rebuild Project → запуск конфигурации `app`**.
5. `start_pc_vision_backend.bat` запускает Django независимо от Android Studio; его запуск не связан с конфигурацией Android App.

## Что изменено без расширения бизнес-функциональности

- Исправлен `Smart cast to 'Bitmap' is impossible` в пипетке.
- Устранено обращение к уже удалённой паре цветов из открытого диалога.
- При выборе нового изображения сбрасываются открытые диалоги выбора цвета.
- Горизонтальный жест на странице результата суммирует перемещение: теперь не нужно движение >35 px в одном отдельном событии.
- Экранные компоненты перенесены без изменения их внешних параметров и API `PcVisionScreen`.

**Проверка:** выполнен статический аудит объявлений и структуры исходников. Полная Gradle-сборка в среде создания патча не выполнялась: отсутствует Android SDK. Это необходимо проверить на Windows.
