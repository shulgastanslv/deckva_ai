# CORA — как собирается карусель

**CORA Fast** берёт один запрос и отдаёт Fabric-карусель.
Модели ходят только в **OpenRouter**. Биллинг снаружи, на Next.js.

Точка входа: `POST /cora/run` → `run_cora_fast()`.

![CORA: Intake, Plan, Execute, Assemble](cora.svg)

Короткая версия этой же схемы — в [README](../README.md).

Статусы запуска: `planning` → `executing` → `assembling` → `done`.
Исключение на модели или сборке сохраняется как `failed`.

---

## 1. Intake

Из запроса читаются тема, язык, ratio, число слайдов (1–10), `handle`, `showHandle`, `skillId`, `font`, `brandKit`.

- Картинки из `cover` и вложений приводятся к data URL. Обложка идёт первой.
- `seedText` и текстовые вложения склеиваются в один seed, не длиннее 8000 символов.
- Если есть хотя бы одно фото или непустой `cover`, обложка обязательна (`forceCover`).

`stockPhotos` сохраняется в intake, но на подбор картинок не влияет.

## 2. Plan

Планировщик модель не вызывает. `decide_design` берёт seed из `coraRunId` и темы, поэтому повтор того же id даёт тот же каркас.

В design попадают `hasCover`, `mood`, `gridMode`, `accentBias`, `photoRatio`, место обложки, `midRoles` и `midLayouts`.

Без skill роли середины берутся из пулов: hook, offer, proof, howto, pain, story и другие.
С заданным `skillId` skill переписывает роли, layouts и brief. `aesthetic` ещё ставит mood `pinterest_editorial`, убирает сетку и растягивает фото на весь кадр.

Дальше `build_skeleton_plan` заводит пустые слоты со стабильными id:

```text
s0_headline, s0_body, s0_cover?
s1_headline, s1_body
…
sN_headline, sN_body    последний слайд — CTA
```

Текстов в плане ещё нет. Это карта объектов, которые клиент потом сможет менять по id.

## 3. Execute

Здесь два обязательных вызова OpenRouter, и они идут одновременно: палитра не ждёт тексты.

1. `fill_and_layout` пишет `title`, `category`, `tagline` и слайды. В тему подмешиваются brief skill и seed.
2. `generate_palette` параллельно собирает свежие hex под тему и mood. Если вызов падает, остаётся `DEFAULT_PALETTE`.
3. `normalize_slides` добивает число слайдов до N. Если модель вернула меньше, чем просили, недостающие слайды дописывает ещё один вызов. Если и он не вышел, дырки закрываются локально.
4. Первый слайд становится `cover`, когда обложка нужна, иначе cover с него снимается. Последний слайд всегда `cta`. Середина не получает cover и cta.
5. `image_prompt` на слайдах пустой. Сервер картинки не ищет.

Фото раскладываются так: первое — на обложку, следующие — на средние слайды, CTA без фото.
Для `aesthetic` тот же набор ещё режется по слотам кадра (`build_aesthetic_photo_sets`). Чужих фото туда не добавляется.

Шрифт выбирает `quick_typography`, без модели. Override `font` или первый подходящий шрифт brand kit побеждает автовыбор. Потолок кегля заголовка в каталоге — 70. `showHandle: false` выключает хэндл.

Если `fill_and_layout` падает, задача палитры отменяется, запуск становится `failed`.

## 4. Assemble

1. Тексты слайдов записываются в слоты плана (`bind_content_to_plan`).
2. Шаблон берётся по `skillId`. Неизвестный или пустой skill — шаблон по умолчанию. `manifesto`, `niches`, `lookbook` открывают aesthetic.
3. Слайд собирается в Fabric-объекты: прямоугольники, текст, картинки. На текстовые и картиночные слои ставится `coraObjectId` из плана (`s0_headline` и дальше).
4. `save: true` дополнительно пишет JSON в `output/`.
5. Событие `carousel.built` уходит в плагины. Исключение плагина попадает в `pluginResults` и не меняет статус на `failed`.

Ответ: `plan`, `objectBindings`, `palette`, `carousel`, `pluginResults`.

### Плагины

Реестр сам поднимает пакет `app/cora/plugins/<id>/`, если тот вызывает `register()`.

- `activation = "auto"` — на каждый успешный билд.
- `activation = "manual"` — только если id есть в `plugins` запроса или в `CORA_PLUGINS`.
- `skipPlugins` выключает плагин на один запрос.

**tRender** (`auto`) рисует слайды в PNG:

```text
renders/Имя карусели [30.11.2026 21-05]/
  01.png
  02.png
  meta.json
```

Папка с тем же именем и той же минутой получает суффикс ` (2)`.
Выключить: `TRENDER_ENABLED=0` или `"skipPlugins": ["tRender"]`.
Масштаб: `"pluginOptions": {"tRender": {"scale": 0.5}}` или `TRENDER_SCALE`.

## Skills

`skillId` фиксирует роли середины и brief копирайтера.

| skill | о чём каркас |
|-------|----------------|
| `launch` | хук, оффер, кому, пруф, CTA |
| `howto` | шаги, в конце результат и CTA |
| `offer` | боль, решение, пруф, CTA |
| `tips` | обложка и по одному совету |
| `story` | контекст, поворот, результат, CTA |
| `comparison` | было / стало или A против B |
| `checklist` | цель и пункты списка |
| `myths` | миф, затем факт |
| `framework` | имя модели и стадии |
| `pricing` | тарифы и кому какой |
| `aesthetic` | одна мысль на всю карусель |

Без skill роли выбираются из пулов.

### Skill `aesthetic`

Тексты по-прежнему пишет `fill_and_layout`. Геометрия живёт в `AestheticTemplate` (`app/templates/aesthetic.py`).

Три кадра: `split` (два слота рядом), `full` (один кадр), `center` (заголовок и продолжение по центру). Соседний слайд получает другой кадр. Пустой слот закрашивается одним из 25 пастельных цветов, без стоковой фотографии.

Серия стоит слева сверху, `@handle` или номер слайда — справа сверху. Блок текста держится рядом с местом, выбранным на первом слайде.

Mood: `pinterest_editorial`. `image_prompt` пустой. Слайды читаются по порядку: заголовок продолжает предыдущую мысль, `body` — одно предложение к ней, последний слайд закрывает её конкретным действием.

Шрифт только из пяти: Poppins, Nunito, Manrope, Montserrat, Rubik (`AESTHETIC_FONT_CATALOG` в `app/fonts.py`).

## Где это в коде

| кусок | файл |
|-------|------|
| Оркестратор | `app/cora/runner.py` |
| Design и слоты | `app/cora/plan.py` |
| Skills | `app/cora/skills.py` |
| Тексты | `app/content.py`, `app/prompts.py` |
| Палитра | `app/palette.py` |
| Шрифт | `app/fonts.py` |
| Сборка Fabric | `app/cora/assemble.py`, `app/templates/` |
| Кадры aesthetic | `app/templates/aesthetic.py` |
| Фото aesthetic | `app/cora/aesthetic/photos.py` |
| Плагины | `app/cora/plugins/` |

## Коротко

CORA сначала запирает каркас без модели: mood, роли и id слотов.
Потом одновременно просит тексты и палитру, шрифт выбирает сама, кладёт только присланные фото и собирает Fabric так, чтобы у каждого текста остался стабильный `coraObjectId`.
