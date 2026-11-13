# PC Vision — пакет №20 — S12: локальный FastMCP POC

## Назначение

Это **рабочая кодовая заготовка MCP-сервера**, но не интегрированный AI-агент.
Все алгоритмы вызывают `vision.core.executor.execute()`, который также использует REST `/api/process-image/`. Новых CV-методов нет: в реестре **117**.

В Android **новых вкладок пока нет**: это серверный этап. Вкладки прежние: «Размытие и шум», «Границы и контуры», «Цветокоррекция». Проверка MCP выполняется через CMD/Client/MCP Inspector.

## Установка (Windows)

1. Распаковать ZIP в `C:\Mehmat` с заменой в `C:\Mehmat\vision`. Запустить привычный `02_START_DJANGO.cmd`: обновлённый `requirements.txt` установит **fastmcp==4.1.8** в `.venv`.
2. Для демонстрации работы с Django и MCP одновременно оставить открытым окно Django и запустить **`04_START_MCP.cmd`** (отдельное CMD). MCP HTTP: `http://127.0.0.1:8765/mcp`.
3. В другом CMD запустить **`05_TEST_MCP.cmd`**. Скрипт использует настоящий `Client`, делает `tools/list`, передаёт картинку по MCP в base64, вызывает три CV-инструмента, читает результаты как бинарные изображения и проверяет `ImageContent`.
4. Более подробная проверка: `cd /d C:\Mehmat\vision\pc_vision_backend` и `.venv\Scripts\python.exe -m unittest discover -s tests -v`.
5. Для полностью автономного теста в **одном процессе**, даже без открытого `04_START_MCP.cmd`, выполнить `.venv\Scripts\python.exe -m pcvision_mcp.smoke`.

Не открывайте `/mcp` обычным браузером как веб-страницу: это endpoint протокола MCP, а не HTML. Используйте MCP-клиент или Inspector.

**Защита:** режим POC слушает **только `127.0.0.1`**, не требует токена и **не должен** выставляться через проброс портов, обратный прокси или в сеть. Перед удалённым подключением нужна реальная авторизация, разделение пользователей и транспортная защита.

## Что доступно по `tools/list`

| Tool | Назначение |
|---|---|
| `list_methods(category="")` | Краткий каталог всех 117 методов, фильтр по вкладке |
| `get_method(method_id)` | Полная схема JSON, ограничения, подсказки |
| `ingest_image(image_base64, mime_type, sha256="")` | Реальная передача PNG/JPEG/WebP через MCP с контролем SHA-256; получает `image_id` |
| `get_image_info(image_id)` | Размер, формат, SHA-256, исходный ID, дополнительные сведения |
| `get_result_image(image_id)` | Небольшое изображение как base64 + MIME |
| `get_result_preview(image_id)` | Небольшое изображение как **MCP ImageContent** |
| `apply_cv_method(image_id, method_id, parameters={}, reference_image_id="")` | Универсальный POC-вызов любого метода реестра |
| `cv_blur(image_id, radius=2.0)` | Размытие; метод `blur` |
| `cv_canny_edges(image_id, low_threshold=70, high_threshold=150, blur_size=3)` | Границы; метод `canny_edges` |
| `cv_gray_world(image_id, strength=1.0, max_gain=3.0)` | Коррекция белого; метод `gray_world` |
| `cv_gaussian_filter(image_id, kernel_size=7, sigma=1.5, strength=1.0)` | Контролируемое Gaussian-размытие |

MCP resource `pcvision://images/{image_id}` возвращает **только метаданные** (не файл). Для передачи пикселей предназначены tools `get_result_image` и `get_result_preview`.

### Пример цепочки

1. Клиент фотографирует/берёт изображение A и кодирует содержимое файла в base64.
2. Через `ingest_image(image_base64="...", mime_type="image/png", sha256="...")` получает `{ok:true, image:{image_id:"uuid", ...}}`.
3. Через `cv_canny_edges(image_id="uuid", low_threshold=50, high_threshold=140, blur_size=3)` получает `{ok:true, result_id:"uuid", ...}`.
4. Через `get_result_image(result_id)` либо `get_result_preview(result_id)` получает фото результата. Для клиента VLM второй метод отдаёт непосредственно `ImageContent`.
5. Для двухфайловых методов загрузить B отдельным `ingest_image`, затем вызвать `apply_cv_method(..., reference_image_id="uuid_B")`.

В протоколе нет принятия произвольных путей, команд CMD, URL изображений и доступа к файлам за пределами внутреннего каталога UUID.

## Границы POC

- `ingest_image`: до **4 МиБ бинарного файла** и **2 млн пикселей**; допустимые форматы — PNG/JPEG/WebP. Исходная строка base64 больше этих ограничений отклоняется до декодирования.
- Результат на диске не более 16 МиБ. `get_result_image` и `get_result_preview`: до 4 МиБ для возврата через протокол. Дополнительно действует ограничение общего хранилища — 256 МиБ (один локальный пользователь, без межпроцессной квоты).
- Хранилище: `pc_vision_backend/pcvision_mcp_private/` (исключено из Git), или путь из доверенной серверной переменной `PCVISION_MCP_STORAGE_DIR`. Права доступа зависят от Windows ACL пользователя, в S12 нет логина или шифрования на диске.
- Удаление устаревших записей вручную: `.venv\Scripts\python.exe -m pcvision_mcp.prune --days 7`. Не затрагивает Android/SQLite очередь.
- Длительные вычисления вызываются синхронно, без выделенного лимита CPU/time на tool. Не открывать сервер внешним пользователям; добавить rate limit/timeout в последующем релизе.
- `mcp_available` каталога Android ещё **не изменён**, поскольку в S13 должны появиться отдельные типизированные обёртки **для всех 117 методов**.
- **Нет реального вызова LLM**. `pcvision_mcp/function_calling.py` лишь преобразует MCP-описания в схему функций и проверяет условный результат модели. Интеграция конкретного inference runtime и VLM ~2B предусмотрена S14–S16.
- Django не проксирует изображения из Android к MCP автоматически: демонстрационный MCP-клиент и отдельный сервис работают, но совместный Android → Django → MCP pipeline — следующий блок. Для обычного ручного режима Android ничего не изменено.

## Как рассказать преподавателю

**Tools/list** — перечень возможностей с типизированным JSON Schema. **Tools/call** — исполнение выбранного инструмента с аргументами. **Resources** — адресуемые по URI данные/метаданные. **FastMCP** — сервер реализации протокола, а **function calling** — контракт, через который модель предлагает имя функции и JSON аргументы. MCP сам не выбирает метод и не является языковой моделью.

Наш `pcvision_mcp/function_calling.py` делает из MCP `inputSchema` структуру `{"type":"function","function":{"name":...,"description":...,"parameters":...}}` и проверяет whitelist. Это только подготовка к агенту. **LLM не запускалась и не проверялась.**

## Тесты и объективные ограничения проверки

В среде подготовки: `python -m unittest discover -s tests -q` — **291 тест, 267 успешны, 24 пропущены** (из них один новый тест реального FastMCP-протокола, 23 старых Django HTTP/DB). Библиотека `fastmcp` отсутствует в среде и не доступна через её индекс, поэтому **успешный `tools/list`, `tools/call` и HTTP-транспорт в реальном FastMCP здесь подтвердить нельзя**. Тесты протокола и CMD-smoke включены в патч и должны быть выполнены на Windows после установки пакетов.

## Состав новых файлов

- `pc_vision_backend/pcvision_mcp/{storage,service,server,client,smoke,function_calling,prune}.py`;
- `pc_vision_backend/tests/test_s12_*.py`;
- `pc_vision_backend/requirements.txt`, `pc_vision_backend/.gitignore`;
- `04_START_MCP.cmd`, `05_TEST_MCP.cmd`.

### Проверяемая документация

- FastMCP Tools: https://gofastmcp.com/docs/servers/tools
- FastMCP Client: https://gofastmcp.com/docs/clients/client
- FastMCP запуск: https://gofastmcp.com/docs/deployment/running-server
- PyPI fastmcp 4.1.8: https://pypi.org/project/fastmcp/4.1.8/
