# Deckva AI — CORA

FastAPI-сервис: **CORA Fast** + каталог моделей + OpenRouter gateway.

Все LLM-вызовы — только через **OpenRouter** (`OPENROUTER_API_KEY` на сервере).  
Ollama / локальные веса / BYOK **не используются**.  
Кредиты / биллинг — на **Next.js сервере**, здесь только генерация.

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
| `app/catalog.py` | каталог моделей + ACL планов |
| `app/cora/` | CORA Fast: plan → execute → assemble |
| `app/content.py` | tool `llm.fill_and_layout` |
| `app/palette.py` / `templates/` | палитра + Fabric templates (OOP registry по skillId) |
| `app/cora/aesthetic/` | multi-slot фото для aesthetic collage |
| `app/stock_photos.py` | Unsplash search по `image_prompt` |
| `app/templates/` | визуальные шаблоны по `skillId` (aesthetic/manifesto/niches/lookbook + …) |

## API

### `GET /health`
Сервис + статус OpenRouter.

### `GET /models`
Полный каталог моделей. Дневной лимит генераций — в Next.js.

### `GET /fonts`
20 шрифтов (2026) + список `typeScales`. Шрифт и размеры на run выбирает ИИ.

### `POST /cora/run` — единственный путь генерации
```json
{
  "userId": "u1",
  "topic": "как фитнес-тренеру вести блог",
  "language": "ru",
  "ratio": "4:5",
  "slidesCount": 7,
  "handle": "@coach",
  "showHandle": true,
  "cover": "",
  "mode": "fast",
  "modelId": "gemini-flash",
  "save": false
}
```

Ответ: `coraRunId`, `CarouselPlan` с object ids, Fabric `carousel` (+ `typography` в design).

Плагины: `GET /cora/plugins`. На успешный билд auto-плагин **tRender** пишет PNG слайдов в `renders/Имя карусели [дд.мм.гггг чч-мм]/`. Выключить на запрос: `"skipPlugins": ["tRender"]`. Масштаб: `"pluginOptions": {"tRender": {"scale": 0.5}}`. Свой плагин — пакет в `app/cora/plugins/<id>/`, который вызывает `register()`.

Типографика: ИИ выбирает шрифт из каталога `GET /fonts` (все с кириллицей+латиницей) и шкалу размеров (`typeScale`).  
Макс. размер заголовка — **70**. Опциональный override: `"font": "Poppins"`.  
Author handle: `"showHandle": false` — не рисовать хэндл на слайдах (`handle` тогда не обязателен).

### `GET /cora/runs/{coraRunId}` / `GET /cora/runs?userId=`
Статус и история run.

### `POST /internal/ai/complete`
Внутренний gateway: `{ modelId, messages, responseFormat }`.

## Env

| переменная | смысл |
|------------|--------|
| `OPENROUTER_API_KEY` | платформенный ключ (**обязателен**) |
| `DECKVA_DEFAULT_MODEL_ID` | дефолт каталога (`gemini-flash`) |
| `OPENROUTER_BASE_URL` | override API base |
| `UNSPLASH_ACCESS_KEY` | поиск обложек/фото в Unsplash (**нужен** для автофото) |
| `DECKVA_STOCK_PHOTOS` | `1`/`0` — автоподбор Unsplash по `image_prompt` (по умолчанию вкл., если есть ключ) |
| `CORA_PLUGINS` | id плагинов через запятую, которые запускать на каждый билд помимо auto |
| `TRENDER_ENABLED` | `0` — не рендерить карусели плагином tRender |
| `TRENDER_DIR` | папка рендеров (по умолчанию `renders/`) |
| `TRENDER_SCALE` | масштаб PNG, `0.25`–`1` (по умолчанию `1`) |

### Сток-фото в карусели

CORA просит у модели `image_prompt` (english search query). Если своих картинок в `cover` / `attachments` нет и задан `UNSPLASH_ACCESS_KEY`, сервис сам ищет фото в Unsplash и вставляет на cover + 1–2 mid-слайда.

Отключить на запрос: `"stockPhotos": false` в `POST /cora/run`.
