# Deckva AI — CORA

FastAPI-сервис: **CORA Fast** собирает карусель за один `POST /cora/run`.

Все LLM-вызовы идут через **OpenRouter** (`OPENROUTER_API_KEY` на сервере).
Ollama, локальные веса и BYOK не используются.
Кредиты и биллинг живут на **Next.js**, здесь только генерация.

## Как устроена CORA

![CORA: Intake, Plan, Execute, Assemble](docs/cora.svg)

Один запрос проходит четыре фазы. Модель нужна только в Execute: тексты и палитра запускаются вместе, шрифт выбирается на месте.

| фаза | что делает | модель |
|------|------------|--------|
| **Intake** | Тема, язык, skill, фото и текстовые заметки. Фото или непустой cover делает обложку обязательной. | нет |
| **Plan** | Mood, сетка, роли и слоты `s*_headline` / `s*_body`. Выбор один и тот же для пары `coraRunId` + тема. Skill переписывает каркас. | нет |
| **Execute** | `fill_and_layout` и палитра параллельно. Шрифт — `quick_typography`. В слайды попадают только фото пользователя. | да |
| **Assemble** | Шаблон по `skillId`, Fabric-слои со стабильным `coraObjectId`. Затем плагины. | нет |

Статусы: `planning` → `executing` → `assembling` → `done`. Сбой модели или сборки даёт `failed`. Ошибка плагина ответ не отменяет.

**tRender** (`activation = auto`) после сборки пишет PNG в `renders/Имя карусели [дд.мм.гггг чч-мм]/`. Повтор в ту же минуту получает суффикс ` (2)`.

Skills: `launch`, `howto`, `offer`, `tips`, `story`, `comparison`, `checklist`, `myths`, `framework`, `pricing`, `aesthetic`.
`manifesto`, `niches` и `lookbook` — это `aesthetic`.

`aesthetic` ведёт одну мысль по слайдам. Кадры `split`, `full` и `center` не повторяются у соседей. Пустой слот — пастельный плейсхолдер. Шрифт берётся из Poppins, Nunito, Manrope, Montserrat, Rubik.

Пошаговый разбор: [docs/cora.md](docs/cora.md).

## Запуск

```bash
export OPENROUTER_API_KEY=sk-or-...
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Модули

| модуль | роль |
|--------|------|
| `app/llm.py` | Model Gateway → OpenRouter |
| `app/catalog.py` | каталог моделей |
| `app/cora/runner.py` | оркестратор: intake → plan → execute → assemble |
| `app/cora/plan.py` | design и слоты без LLM |
| `app/cora/skills.py` | смысловой каркас skill |
| `app/content.py` | `fill_and_layout` и добор недостающих слайдов |
| `app/palette.py` | палитра |
| `app/fonts.py` | каталог и локальный выбор шрифта |
| `app/templates/` | Fabric-шаблоны по `skillId` |
| `app/cora/aesthetic/` | раскладка своих фото по слотам aesthetic |
| `app/cora/plugins/` | хуки после сборки, в том числе tRender |

## API

### `GET /health`

Сервис и статус OpenRouter.

### `GET /models`

Каталог моделей. Дневной лимит генераций — в Next.js.

### `GET /fonts`

20 шрифтов с кириллицей и латиницей, плюс список `typeScales`.
На запуске шрифт выбирается локально. Свой вариант: `"font": "Poppins"`.

### `GET /cora/plugins`

Установленные плагины. Новый плагин — пакет `app/cora/plugins/<id>/`, который вызывает `register()`.

### `POST /cora/run`

Единственный путь генерации.

```json
{
  "userId": "u1",
  "topic": "как фитнес-тренеру вести блог",
  "language": "ru",
  "ratio": "4:5",
  "slidesCount": 7,
  "handle": "@coach",
  "showHandle": true,
  "skillId": "howto",
  "mode": "fast",
  "modelId": "gemini-flash",
  "save": false
}
```

Ответ: `coraRunId`, план со слотами, палитра, Fabric `carousel`, `pluginResults`.

### `POST /cora/edit`

Правка уже собранной карусели из редактора. В теле — `instruction`, `language`, `document` (тексты, роли, цвета; без `src` картинок).

Ответ — частичный патч: `summary`, опционально `palette`, `fontFamily`, `slides[].objects` с `text` / `fill` / шрифтовыми полями. Геометрию, число объектов и фото сервер не меняет. Клиент накладывает патч на живые слайды.

`showHandle: false` убирает хэндл со слайдов, и тогда `handle` не обязателен.
`stockPhotos` ни на что не влияет: пустой слот остаётся плейсхолдером.
Выключить tRender на один запрос: `"skipPlugins": ["tRender"]`.
Масштаб PNG: `"pluginOptions": {"tRender": {"scale": 0.5}}`.

### `GET /cora/runs/{coraRunId}` и `GET /cora/runs?userId=`

Статус одного запуска и история пользователя.

### `POST /internal/ai/complete`

Внутренний gateway: `{ modelId, messages, responseFormat }`.

## Env

| переменная | смысл |
|------------|--------|
| `OPENROUTER_API_KEY` | ключ OpenRouter, обязателен |
| `DECKVA_DEFAULT_MODEL_ID` | модель по умолчанию (`gemini-flash`) |
| `OPENROUTER_BASE_URL` | другой адрес API |
| `CORA_PLUGINS` | id плагинов через запятую, дополнительно к auto |
| `TRENDER_ENABLED` | `0` — не писать PNG |
| `TRENDER_DIR` | папка рендеров, по умолчанию `renders/` |
| `TRENDER_SCALE` | масштаб PNG, от `0.25` до `1` |
