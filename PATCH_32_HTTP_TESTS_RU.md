# PC Vision — патч №32: устранение 22 ошибок HTTP unittest

Основание: Windows-отчёт `PCVISION_UNITTEST_FAILURES.log` от 14.11.2026.

## Подтверждённые причины

1. **17 случаев `DisallowedHost('testserver')`:** 7 `FAIL` (HTTP 400 вместо ожидаемых 200/422/503) и 10 `ERROR` (`response.json()` на HTML-ответе). Тесты вызывали `django.test.Client()` без явного HTTP_HOST. При запуске через `python -m unittest discover` Django не подготавливает testserver как при `manage.py test`. Исправлено использованием `Client(HTTP_HOST='127.0.0.1')`, разрешённого в локальной конфигурации.
2. **5 `ERROR` в S16:** `patch('vision.ai.workflow_views.plan_workflow', fake)` возвращал обычную функцию `fake`, а код пытался вызвать `fake.assert_called_once()`. Исправлено на `AsyncMock(side_effect=fake)` (через `new_callable=AsyncMock`), проверка `assert_awaited_once()`.

Рабочие `backend/settings.py` / `ALLOWED_HOSTS`, Django API, Android, FastMCP, Ollama и файлы нейросетевых моделей не затронуты.

## Что заменить

Архив содержит только следующие файлы (пути от `C:\Mehmat`):

- `vision\pc_vision_backend\tests\test_s14_ai_http.py`
- `vision\pc_vision_backend\tests\test_s15_agent_http.py`
- `vision\pc_vision_backend\tests\test_s16_workflow_http.py`
- `vision\pc_vision_backend\tests\test_s17_neural_http.py`
- `vision\PATCH_32_HTTP_TESTS_RU.md` (этот файл)

Раскрыть ZIP в `C:\Mehmat`, **НЕ** в `C:\Mehmat\vision`, поскольку архив уже содержит папку `vision`.

## CMD: локальные тесты после распаковки

```bat
cd /d C:\Mehmat\vision\pc_vision_backend
.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -q
```

Ожидается `OK` или `OK (skipped=...)` при условии отсутствия иных неисправностей. Это ожидание, а не результат фактического выполнения на Windows.

## CMD: повторный аудит

Запусти в **отдельных окнах CMD**, не закрывая их:

```bat
cd /d C:\Mehmat\vision
02_START_DJANGO.cmd
```

```bat
cd /d C:\Mehmat\vision
04_START_MCP.cmd
```

```bat
cd /d C:\Mehmat\vision
10_START_OLLAMA.cmd
```

```bat
cd /d C:\Mehmat\vision
03_START_BATCH_WORKER.cmd
```

Когда все сервисы готовы, в пятом окне:

```bat
cd /d C:\Mehmat\vision
13_FINAL_AUDIT.cmd
```

Если unittest снова покажет `FAIL`, посмотреть подробный лог:

```bat
notepad C:\Mehmat\vision\pc_vision_backend\PCVISION_UNITTEST_FAILURES.log
```

При успешном unittest этот лог автоматически удаляется программой аудита. `PCVISION_DEBUG=1` может продолжать выдавать `WARN`, поскольку это ожидаемое предупреждение о локальном dev-режиме.

## Проверки подготовки патча

- Проверена точная корреляция между 22 сбоями из Windows-traceback и двумя дефектами исходных тестов.
- Локальная Python-компиляция четырёх исправленных файлов выполнена.
- Проверена корректность примитива `AsyncMock`/`assert_awaited_once` отдельным тестом.
- Локальный `python -m unittest discover -s tests -p 'test_*.py' -q` — `Ran 438 tests ... OK (skipped=48)`.
- **Ограничение:** здесь нет установленного Django/FastMCP, поэтому 48 тестов, включая соответствующие HTTP-интеграционные проверки, пропущены. Реальное устранение всех 22 ошибок необходимо подтвердить повторным Windows-аудитом.
