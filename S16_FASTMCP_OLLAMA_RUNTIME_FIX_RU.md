# PC Vision — исправление запуска S16 и FastMCP 4.1.8

## Причина ошибки `POST /api/ai/workflow/step/` → HTTP 500

Приложение получало корректный `CallToolResult` от FastMCP, но в
`pcvision_mcp/client.py` обращалось к устаревшему полю `result.isError`.
В FastMCP 4.1.8 используется `result.is_error`. Аналогично поле схемы
инструмента теперь `tool.input_schema`, а не `tool.inputSchema`.

Изменённые файлы: `pcvision_mcp/client.py`, `pcvision_mcp/smoke.py`,
`tests/test_s12_mcp_protocol.py`, `tests/test_s13_mcp_protocol.py`.
Новые регрессионные тесты: `tests/test_s16_mcp_sdk_compat.py`.

Заменены обращения во всех найденных местах, включая тест `05_TEST_MCP.cmd`.
Версию FastMCP или Python менять не требуется, если в CMD указана FastMCP 4.1.8.

## Как пользоваться новым `10_START_OLLAMA.cmd`

1. Один раз установите Ollama с https://ollama.com/download/windows, если ещё нет.
2. Дважды щёлкните `C:\Mehmat\vision\10_START_OLLAMA.cmd`.
3. Скрипт проверит API `http://127.0.0.1:11434/api/tags`.
4. Если API уже отвечает — второй сервер не запустится.
5. Если API не отвечает — откроется отдельное окно `ollama serve`.
6. Если `qwen3-vl:2b-instruct` отсутствует — скрипт выполнит `ollama pull qwen3-vl:2b-instruct`.
   Для первой загрузки нужны Интернет и свободное место на диске.
7. Успешная проверка печатает `[PC Vision AI] READY`.

Статус READY означает, что API доступен и модель скачана, а НЕ то, что
модель уже загружена в видеопамять. Весовые коэффициенты загружаются
при первом запросе в AI, а в дальнейшем могут выгружаться из памяти.

CMD использует Python из `pc_vision_backend\.venv`, как и другие скрипты
PC Vision, но не требует дополнительных pip-пакетов.

## Порядок запуска на Windows

В отдельных окнах CMD:

1. `10_START_OLLAMA.cmd` — убедитесь, что выводит READY.
2. `02_START_DJANGO.cmd` — проверьте `http://127.0.0.1:8000/api/health/`.
3. `04_START_MCP.cmd` — порт `127.0.0.1:8765`.
4. `05_TEST_MCP.cmd` — проверка протокола инструментов.
5. `09_TEST_AI_WORKFLOW.cmd` — реальная многошаговая проверка S16.

Если окно `ollama serve` открылось отдельно, не закрывайте его до
завершения AI-тестов. Если Windows-приложение Ollama уже обслуживает API
в фоне, отдельное окно может не открыться.

Существующие окна Django и MCP требуется перезапустить после применения
исправления, чтобы они импортировали обновлённый Python-код.

Ручная диагностика в новой CMD:

```
ollama --version
ollama list
curl http://127.0.0.1:11434/api/tags
```

## Проверки и ограничения

- `python -m unittest discover -s tests -p "test_*.py" -q`:
  381 тест, 338 успешных, 43 пропущены (требуют Django/FastMCP).
- 5 новых тестов проверяют имена полей FastMCP 4.x и ограничения MCP;
  7 новых тестов проверяют сценарии запуска Ollama.
- Проверен синтаксис Python и отсутствие старых имён полей в текущем backend.
- Полная проверка сетевого соединения FastMCP и Ollama на Windows здесь не выполнена;
  её запускают `05_TEST_MCP.cmd` и `09_TEST_AI_WORKFLOW.cmd`.
- Изменений в Android и новых CV-методов нет.
- НЕ публикуйте MCP-порт 8765 и Ollama-порт 11434 в интернет.
