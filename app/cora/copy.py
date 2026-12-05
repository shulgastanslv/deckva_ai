"""Fallback carousel copy when the model misses the topic. Every arc is about the topic."""

from __future__ import annotations

from typing import Any


def _plain_topic(topic: str) -> str:
    text = topic or ""
    if "Brief:" in text:
        text = text.split("Brief:", 1)[-1]
    if "Source copy:" in text:
        text = text.split("Source copy:", 1)[0]
    text = " ".join(text.split()).strip()
    return text or "эта тема"


def _fit(text: str, limit: int) -> str:
    """Cut on a word boundary. No ellipsis, so the line stays a finished phrase."""
    clean = " ".join((text or "").split()).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0].rstrip(".,;:—-«»\"'")
    return cut or clean[:limit].rstrip()


def _ru(language: str | None) -> bool:
    code = (language or "ru").strip().lower().replace("_", "-").split("-", 1)[0]
    return code in {"", "ru", "be", "uk"}


def _slide(
    layout: str,
    heading: str,
    body: str = "",
    items: tuple[str, ...] | list[str] = (),
    callout: str = "",
    tag: str = "",
) -> dict[str, Any]:
    return {
        "layout": layout,
        "heading": heading,
        "highlight": "",
        "body": body,
        "items": [item for item in items if item.strip()],
        "badges": [],
        "flow": "",
        "callout": callout,
        "tag": tag,
        "image_prompt": "",
    }


def _arc(cover: dict[str, Any], mids: list[dict[str, Any]], close: dict[str, Any], count: int) -> list[dict[str, Any]]:
    """Cover, a finished middle, and a closing slide. The last middle beat always stays."""
    total = max(1, count)
    if total == 1:
        return [cover]
    if total == 2 or not mids:
        return [cover, close]
    need = total - 2
    if need <= len(mids):
        chosen = [mids[-1]] if need == 1 else mids[: need - 1] + [mids[-1]]
    else:
        chosen = list(mids)
        index = 0
        while len(chosen) < need:
            chosen.insert(-1, mids[index % len(mids)])
            index += 1
    slides = [cover, *chosen, close]
    slides[0] = {**slides[0], "layout": "cover"}
    slides[-1] = {**slides[-1], "layout": "cta"}
    for slide in slides[1:-1]:
        if slide.get("layout") in {"cover", "cta"}:
            slide["layout"] = "statement"
    return slides


_HOLLOW_MARKS = (
    "сузь до одного",
    "первый кусок",
    "четыре выхода",
    "контент-план",
    "контент план",
    "допиши черновик",
    "один день в неделю",
    "narrow it to one",
    "first piece today",
    "content plan",
    "four pieces are the month",
)


def copy_misses_topic(raw: dict[str, Any] | None, topic: str) -> bool:
    """True when the draft is empty or still the generic essay about drafts and plans."""
    del topic  # the ban list is enough: a real draft names its own subject
    if not isinstance(raw, dict):
        return True
    slides = raw.get("slides")
    if not isinstance(slides, list) or len(slides) < 1:
        return True
    chunks: list[str] = []
    ready = 0
    for slide in slides:
        if not isinstance(slide, dict):
            continue
        heading = str(slide.get("heading") or "").strip()
        body = str(slide.get("body") or "").strip()
        callout = str(slide.get("callout") or "").strip()
        items = slide.get("items") if isinstance(slide.get("items"), list) else []
        item_text = " ".join(str(item).strip() for item in items if str(item).strip())
        if heading and (body or item_text or callout):
            ready += 1
        chunks.append(f"{heading} {body} {callout} {item_text}")
    if ready < max(1, (len(slides) + 1) // 2):
        return True
    blob = " ".join(chunks).lower().replace("ё", "е")
    return any(mark in blob for mark in _HOLLOW_MARKS)


def _pack(name: str, *, ru: bool) -> dict[str, dict[str, Any]]:
    """One finished arc per skill. `name` is the topic, already cut on a word boundary."""
    if ru:
        return {
            "launch": {
                "tagline": "Можно запускать",
                "category": "Запуск",
                "cover": _slide("cover", name, "Что начинает работать, кому это нужно и какой первый запуск уже можно сделать.", tag="запуск"),
                "mids": [
                    _slide("statement", "Что начинает работать", f"«{name}» запущено, когда есть один видимый результат, а не список идей вокруг темы."),
                    _slide("tips", "Кому это нужно", items=("Тем, кому нужен рабочий результат, а не обзор.", "Тем, кто остановился на подготовке.", "Не тем, кто собирает инструменты вместо запуска.")),
                    _slide("statement", "Почему запуск держится", f"Повтор того же запуска по теме «{name}» показывает, что ответ не случайный."),
                    _slide("tips", "Что входит в первый запуск", items=("Одна рабочая версия, без соседних задач.", "Один способ её запустить.", "Один признак, что она ответила.")),
                ],
                "close": _slide("cta", "Запусти и посмотри ответ", f"Собери минимум по теме «{name}» и проверь его один раз.", callout="Запусти сейчас"),
            },
            "howto": {
                "tagline": "Шаг за шагом",
                "category": "Шаги",
                "cover": _slide("cover", name, "Каждый слайд — отдельный шаг. В конце есть что запустить и чем проверить, что это работает.", tag="шаги"),
                "mids": [
                    _slide("statement", "Подготовь то, без чего старт невозможен", f"Инструмент и место, где живёт «{name}». Пока этого нет, следующий шаг не на чем делать."),
                    _slide("statement", "Собери минимальную версию", f"Один законченный вариант «{name}», который уже можно запустить. Не полная версия и не чертёж."),
                    _slide("statement", "Добейся одного ответа", "Один запрос и один видимый результат. Молчание значит, что этот шаг ещё не закрыт."),
                    _slide("statement", "Закрой типичный сбой", f"Одна причина, из-за которой «{name}» не отвечает, и что поставить вместо неё."),
                    _slide("statement", "Повтори тот же запуск", "Если ответ тот же, минимальная версия уже есть. Новый слой добавляй только после этого."),
                ],
                "close": _slide("cta", "Повтори первый запуск", f"Открой то, что собрал по теме «{name}», и проверь ответ ещё раз.", callout="Проверь ответ"),
            },
            "offer": {
                "tagline": "Один контур",
                "category": "Оффер",
                "cover": _slide("cover", name, f"Сначала место, где «{name}» молчит, потом один способ это закрыть.", tag="один контур"),
                "mids": [
                    _slide("statement", "Где это обычно молчит", f"Тема открыта, а рабочего результата нет: нечем проверить, что «{name}» отвечает."),
                    _slide("statement", "Один рабочий контур", "Минимум, способ запуска и признак успеха. После этого тема перестаёт быть намерением.", callout="Минимум, запуск, ответ"),
                    _slide("statement", "Ответ виден без отчёта", f"Либо «{name}» ответило, либо нет. Этого достаточно, чтобы понять, что контур работает."),
                ],
                "close": _slide("cta", "Собери минимум сегодня", "Запусти его и посмотри ответ. Схему рисуй после, если ответ уже был.", callout="Запусти минимум"),
            },
            "tips": {
                "tagline": "Пять приёмов",
                "category": "Советы",
                "cover": _slide("cover", name, f"Пять приёмов, которые можно применить к «{name}» сразу.", tag="пять приёмов"),
                "mids": [
                    _slide("statement", "Держи одну версию", "Не открывай соседнюю задачу, пока эта не отвечает."),
                    _slide("statement", "Убери всё, без чего оно молчит", f"Оставь то, без чего «{name}» не работает. Остальное вычеркни до запуска."),
                    _slide("statement", "Проверяй одним запросом", "Один вход и один ожидаемый ответ. Так видно, сломался шаг или нет."),
                    _slide("statement", "Чини молчание, не надстройку", "Если ответа нет, чини текущий шаг. Новый слой маскирует поломку."),
                    _slide("statement", "Запиши то, что сработало", "Команда, настройка или порядок. Иначе следующий запуск начнётся с нуля."),
                ],
                "close": _slide("cta", "Оставь один приём", f"Тот, который ты применишь к «{name}» сейчас, и только его.", callout="Примени один приём"),
            },
            "story": {
                "tagline": "Как дошло",
                "category": "История",
                "cover": _slide("cover", name, f"Как «{name}» дошло от намерения до одного рабочего ответа.", tag="одна история"),
                "mids": [
                    _slide("statement", "Сначала было слишком много сразу", "Несколько версий параллельно, и ни одна не отвечала."),
                    _slide("orange_quote", "Пока нет ответа, это ещё не результат.", "Намерение не заменяет запуск."),
                    _slide("tips", "Что осталось в рабочей версии", items=("Одна версия вместо трёх.", "Один способ запуска.", "Один признак ответа.")),
                    _slide("statement", "Ответ стал повторяемым", f"Тот же запуск «{name}» дал тот же результат. Этого хватило, чтобы тема стала рабочей."),
                ],
                "close": _slide("cta", "Повтори этот запуск", f"Не чужой объём. Свой минимум по теме «{name}».", callout="Запусти ещё раз"),
            },
            "comparison": {
                "tagline": "Два режима",
                "category": "Выбор",
                "cover": _slide("cover", name, f"Два режима «{name}»: она либо остаётся намерением, либо начинает отвечать.", tag="два режима"),
                "mids": [
                    _slide("tips", "Бросить или довести", items=("Новая ветка до первого ответа.", "Запуск без проверки.", "Одна рабочая версия.", "Ответ уже виден.")),
                    _slide("tips", "Что меняется в работе", items=("Схема вместо запуска.", "Надстройка поверх молчания.", "Один запрос на одну проверку.", "Починка шага, который молчит.")),
                    _slide("statement", "Какой режим оставить", f"Тот, где «{name}» отвечает. Второй копит заготовки и не даёт результата."),
                ],
                "close": _slide("cta", "Оставь режим, который отвечает", "Вычеркни лишнюю ветку и проверь текущую версию.", callout="Проверь текущую версию"),
            },
            "checklist": {
                "tagline": "Перед запуском",
                "category": "Список",
                "cover": _slide("cover", name, f"Четыре пункта. «{name}» можно запускать, когда отмечен каждый.", tag="четыре пункта"),
                "mids": [
                    _slide("tips", "Инструмент", "Есть то, без чего запуск невозможен.", callout="Соседние инструменты не добавлены."),
                    _slide("tips", "Минимум", "Собрана одна версия, которую уже можно запустить.", callout="Это не чертёж и не список задач."),
                    _slide("tips", "Запрос", "Известно, что отправить и какой ответ ждать.", callout="Запрос записан рядом."),
                    _slide("tips", "Ответ", "Ответ уже был виден хотя бы один раз.", callout="Запуск можно повторить."),
                ],
                "close": _slide("cta", "Можно проверять", f"Если четыре пункта отмечены, запусти «{name}» ещё раз.", callout="Запусти ещё раз"),
            },
            "myths": {
                "tagline": "Четыре мифа",
                "category": "Мифы",
                "cover": _slide("cover", name, f"Четыре мифа, из-за которых «{name}» так и не начинает отвечать.", tag="четыре мифа"),
                "mids": [
                    _slide("statement", "Сначала нужна полная версия", "Минимум, который отвечает, уже двигает тему. Полная версия без ответа не двигает."),
                    _slide("statement", "Сначала нужна схема", f"Схема без запуска ничего не проверяет. Минимум «{name}» можно собрать и проверить сразу."),
                    _slide("statement", "Маленький результат не считается", "Считается ответ. Размер не заменяет проверку."),
                    _slide("statement", "Один сбой обнуляет всё", "Сбой чинится в текущей версии. Тема не меняется из-за одной ошибки."),
                ],
                "close": _slide("cta", "Оставь рабочий минимум", f"Запусти «{name}» и посмотри ответ. Остальное для старта не нужно.", callout="Посмотри ответ"),
            },
            "framework": {
                "tagline": "Четыре стадии",
                "category": "Схема",
                "cover": _slide("cover", name, f"Четыре стадии. «{name}» проходит их по порядку, без параллельных веток.", tag="четыре стадии"),
                "mids": [
                    _slide("statement", "Предмет", "Одна задача. Соседняя ждёт, пока эта не отвечает."),
                    _slide("statement", "Минимум", "Одна версия, которую можно запустить. Смена версии на середине обнуляет проверку."),
                    _slide("statement", "Запуск", "Один и тот же способ. Если он молчит, чини его, а не придумывай новый."),
                    _slide("statement", "Ответ", "У результата есть признак успеха. Без него даже длинная версия ещё не работает."),
                    _slide("statement", "Как применить", f"Запиши четыре слова под «{name}»: предмет, минимум, запуск, ответ."),
                ],
                "close": _slide("cta", "Запиши четыре слова", "Первый запуск сделай на том минимуме, который уже можно проверить.", callout="Запиши четыре слова"),
            },
            "pricing": {
                "tagline": "Два формата",
                "category": "Тариф",
                "cover": _slide("cover", name, f"Два формата работы с «{name}». Разница в том, кто проверяет ответ.", tag="два формата"),
                "mids": [
                    _slide("tips", "Сам", callout="Сам", items=("Сам", "Одна версия.", "Свой запуск.", "Проверка без разбора.")),
                    _slide("tips", "Вместе", callout="Вместе", items=("Вместе", "Разбор одного запуска.", "Запуск согласован.", "Правка после проверки.")),
                    _slide("statement", "Как выбрать", "Если запуск уже повторяется, хватит первого. Если версия молчит, нужен второй."),
                ],
                "close": _slide("cta", "Начни сам", f"Запусти «{name}» и посмотри ответ. Ко второму формату переходи, если запуск срывается дважды.", callout="Запусти сам"),
            },
            "aesthetic": {
                "tagline": "До ответа",
                "category": "Заметка",
                "cover": _slide("cover", name, "Держится на версии, которая уже отвечает, а не на новой схеме.", tag="одна мысль"),
                "mids": [
                    _slide("statement", "Вторая версия подменяет первую", "Первая ещё про дело. Вторая уже про то, как сделать иначе, и ответ так и не появляется.", tag="вторая версия"),
                    _slide("statement", "Схема рвётся раньше запуска", "Пока нет ответа, новая схема ничего не доказывает.", tag="до запуска"),
                    _slide("statement", "Ответ важнее удачной задумки", "Слабая версия, которая отвечает, продолжает тему. Сильная задумка без запуска её останавливает.", tag="есть ответ"),
                    _slide("statement", "Повторный ответ и есть результат", "Пока его нет, тема только названа.", tag="повтор"),
                ],
                "close": _slide("cta", "Проверь то, что уже собрано", "Не следующую версию. Эту.", tag="проверь"),
            },
        }
    return {
        "launch": {
            "tagline": "Ready to run",
            "category": "Launch",
            "cover": _slide("cover", name, "What starts working, who it is for, and which first run you can do now.", tag="launch"),
            "mids": [
                _slide("statement", "What starts working", f"“{name}” is launched when one result is visible, not when the ideas around it are listed."),
                _slide("tips", "Who it is for", items=("People who need a working result, not an overview.", "People who stopped at setup.", "Not people collecting tools instead of a run.")),
                _slide("statement", "Why the run holds", f"Repeating the same run of “{name}” shows the answer was not a fluke."),
                _slide("tips", "What the first run includes", items=("One working version, no side tasks.", "One way to start it.", "One sign that it answered.")),
            ],
            "close": _slide("cta", "Run it and look at the answer", f"Build the minimum of “{name}” and check it once.", callout="Run it now"),
        },
        "howto": {
            "tagline": "Step by step",
            "category": "Steps",
            "cover": _slide("cover", name, "Each slide is one step. At the end there is something to run and a way to check it.", tag="steps"),
            "mids": [
                _slide("statement", "Get what the start cannot skip", f"The tool and the place where “{name}” lives. Without that, the next step has nothing to stand on."),
                _slide("statement", "Build the minimum version", f"One finished version of “{name}” you can already run. Not the full thing, and not a diagram."),
                _slide("statement", "Get one answer", "One request and one visible result. Silence means this step is still open."),
                _slide("statement", "Close the usual failure", f"One reason “{name}” stays silent, and what to put in its place."),
                _slide("statement", "Repeat the same run", "If the answer is the same, the minimum is real. Add the next layer only after that."),
            ],
            "close": _slide("cta", "Repeat the first run", f"Open what you built for “{name}” and check the answer again.", callout="Check the answer"),
        },
        "offer": {
            "tagline": "One loop",
            "category": "Offer",
            "cover": _slide("cover", name, f"First the place where “{name}” stays silent, then one way to close it.", tag="one loop"),
            "mids": [
                _slide("statement", "Where it usually stays silent", f"The topic is open and there is no working result: nothing proves that “{name}” answers."),
                _slide("statement", "One working loop", "A minimum, a way to run it, and a sign of success. Then the topic stops being an intention.", callout="Minimum, run, answer"),
                _slide("statement", "The answer shows without a report", f"Either “{name}” answered or it did not. That is enough to know the loop works."),
            ],
            "close": _slide("cta", "Build the minimum today", "Run it and look at the answer. Draw the diagram after the answer exists.", callout="Run the minimum"),
        },
        "tips": {
            "tagline": "Five moves",
            "category": "Tips",
            "cover": _slide("cover", name, f"Five moves you can apply to “{name}” now.", tag="five moves"),
            "mids": [
                _slide("statement", "Keep one version", "Do not open a side task until this one answers."),
                _slide("statement", "Cut what it can stay silent without", f"Leave what “{name}” cannot run without. Cross out the rest before you start it."),
                _slide("statement", "Check with one request", "One input and one expected answer. That shows whether the step broke."),
                _slide("statement", "Fix the silence, not the layer on top", "If there is no answer, fix the current step. A new layer hides the break."),
                _slide("statement", "Write down what worked", "The command, the setting, or the order. Otherwise the next run starts from zero."),
            ],
            "close": _slide("cta", "Keep one move", f"The one you will apply to “{name}” now, and only that.", callout="Apply one move"),
        },
        "story": {
            "tagline": "How it answered",
            "category": "Story",
            "cover": _slide("cover", name, f"How “{name}” went from an intention to one working answer.", tag="one story"),
            "mids": [
                _slide("statement", "At first there was too much at once", "Several versions in parallel, and none of them answered."),
                _slide("orange_quote", "Until there is an answer, it is not a result yet.", "An intention does not replace a run."),
                _slide("tips", "What stayed in the working version", items=("One version instead of three.", "One way to run it.", "One sign of an answer.")),
                _slide("statement", "The answer became repeatable", f"The same run of “{name}” gave the same result. That was enough to make the topic real."),
            ],
            "close": _slide("cta", "Repeat that run", f"Not someone else's volume. Your minimum of “{name}”.", callout="Run it again"),
        },
        "comparison": {
            "tagline": "Two modes",
            "category": "Choice",
            "cover": _slide("cover", name, f"Two modes of “{name}”: it stays an intention, or it starts answering.", tag="two modes"),
            "mids": [
                _slide("tips", "Drop it or finish it", items=("A new branch before the first answer.", "A run with no check.", "One working version.", "The answer is already visible.")),
                _slide("tips", "What changes in the work", items=("A diagram instead of a run.", "A layer on top of silence.", "One request per check.", "Fixing the step that stays silent.")),
                _slide("statement", "Which mode to keep", f"The one where “{name}” answers. The other collects drafts and gives no result."),
            ],
            "close": _slide("cta", "Keep the mode that answers", "Cross out the extra branch and check the current version.", callout="Check the current version"),
        },
        "checklist": {
            "tagline": "Before you run it",
            "category": "List",
            "cover": _slide("cover", name, f"Four checks. “{name}” is ready to run when each one is marked.", tag="four checks"),
            "mids": [
                _slide("tips", "Tool", "You have what the run cannot start without.", callout="Extra tools are not added."),
                _slide("tips", "Minimum", "One version exists that you can already run.", callout="It is not a diagram or a task list."),
                _slide("tips", "Request", "You know what to send and which answer to expect.", callout="The request is written down."),
                _slide("tips", "Answer", "The answer has been visible at least once.", callout="The run can be repeated."),
            ],
            "close": _slide("cta", "You can check it", f"If all four are marked, run “{name}” again.", callout="Run it again"),
        },
        "myths": {
            "tagline": "Four myths",
            "category": "Myths",
            "cover": _slide("cover", name, f"Four myths that keep “{name}” from ever answering.", tag="four myths"),
            "mids": [
                _slide("statement", "You need the full version first", "A minimum that answers already moves the topic. A full version with no answer does not."),
                _slide("statement", "You need a diagram first", f"A diagram with no run checks nothing. The minimum of “{name}” can be built and checked now."),
                _slide("statement", "A small result does not count", "The answer counts. Size does not replace a check."),
                _slide("statement", "One failure resets everything", "A failure is fixed in the current version. The topic does not change because of one error."),
            ],
            "close": _slide("cta", "Keep the working minimum", f"Run “{name}” and look at the answer. The rest is not required to start.", callout="Look at the answer"),
        },
        "framework": {
            "tagline": "Four stages",
            "category": "Model",
            "cover": _slide("cover", name, f"Four stages. “{name}” goes through them in order, with no side branch.", tag="four stages"),
            "mids": [
                _slide("statement", "Subject", "One task. The next one waits until this one answers."),
                _slide("statement", "Minimum", "One version you can run. Switching versions halfway resets the check."),
                _slide("statement", "Run", "The same way to start it. If it stays silent, fix that way. Do not invent a new one."),
                _slide("statement", "Answer", "The result has a sign of success. Without it, a long version is still not working."),
                _slide("statement", "How to use it", f"Write four words for “{name}”: subject, minimum, run, answer."),
            ],
            "close": _slide("cta", "Write the four words", "Do the first run on the minimum you can already check.", callout="Write the four words"),
        },
        "pricing": {
            "tagline": "Two formats",
            "category": "Plans",
            "cover": _slide("cover", name, f"Two ways to work on “{name}”. The difference is who checks the answer.", tag="two formats"),
            "mids": [
                _slide("tips", "Solo", callout="Solo", items=("Solo", "One version.", "Your own run.", "A check with no review.")),
                _slide("tips", "Together", callout="Together", items=("Together", "One run reviewed.", "The run is agreed.", "A fix after the check.")),
                _slide("statement", "How to choose", "If the run already repeats, the first format is enough. If the version stays silent, you need the second."),
            ],
            "close": _slide("cta", "Start solo", f"Run “{name}” and look at the answer. Move to the second format only if that run slips twice.", callout="Run it yourself"),
        },
        "aesthetic": {
            "tagline": "Until it answers",
            "category": "Note",
            "cover": _slide("cover", name, "It holds because a version already answers, not because of a new diagram.", tag="one thought"),
            "mids": [
                _slide("statement", "The second version replaces the first", "The first is still about the work. The second is about doing it differently, and the answer never appears.", tag="second version"),
                _slide("statement", "The diagram breaks before the run", "Until there is an answer, a new diagram proves nothing.", tag="before the run"),
                _slide("statement", "An answer beats a clever plan", "A weak version that answers continues the topic. A strong idea with no run stops it.", tag="an answer"),
                _slide("statement", "A repeated answer is the result", "Until it exists, the topic is only named.", tag="repeat"),
            ],
            "close": _slide("cta", "Check what is already built", "Not the next version. This one.", tag="check it"),
        },
    }


def _default_pack(name: str, *, ru: bool) -> dict[str, Any]:
    if ru:
        return {
            "tagline": "По делу",
            "category": "Заметка",
            "cover": _slide("cover", name, "Что нужно для старта, какой первый ответ считается успехом и как его проверить.", tag="по делу"),
            "mids": [
                _slide("statement", "Собери минимальную версию", f"Самый маленький вариант «{name}», который уже может ответить. Не полная сборка."),
                _slide("statement", "Проверь один ответ", "Один запрос. Если ответа нет, этот шаг ещё открыт: чини его, не добавляй следующий."),
                _slide("statement", "Не надстраивай молчание", "Следующий слой — только после того, как первый ответ уже виден."),
                _slide("statement", "Запиши способ запуска", f"Команда или порядок, которым «{name}» отвечает. Иначе следующий запуск начнётся с нуля."),
            ],
            "close": _slide("cta", "Открой и посмотри ответ", f"Запусти то, что собрал по теме «{name}».", callout="Проверь сейчас"),
        }
    return {
        "tagline": "Plain",
        "category": "Note",
        "cover": _slide("cover", name, "What the start needs, which first answer counts, and how to check it.", tag="plain"),
        "mids": [
            _slide("statement", "Build the minimum version", f"The smallest version of “{name}” that can already answer. Not the full build."),
            _slide("statement", "Check one answer", "One request. If there is no answer, this step is still open: fix it, do not add the next one."),
            _slide("statement", "Do not build on silence", "The next layer comes only after the first answer is already visible."),
            _slide("statement", "Write down how to run it", f"The command or the order that makes “{name}” answer. Otherwise the next run starts from zero."),
        ],
        "close": _slide("cta", "Open it and look at the answer", f"Run what you built for “{name}”.", callout="Check it now"),
    }


def compose_raw(
    *,
    topic: str,
    skill_id: str | None,
    slides_count: int,
    language: str,
) -> dict[str, Any]:
    """Local arc about the topic. Used when the model returns nothing on-topic."""
    ru = _ru(language)
    name = _fit(_plain_topic(topic), 78)
    key = (skill_id or "").strip().lower()
    packs = _pack(name, ru=ru)
    pack = packs.get(key) or _default_pack(name, ru=ru)
    if key == "aesthetic":
        pack["cover"]["heading"] = _fit(name, 60)
    slides = _arc(pack["cover"], list(pack["mids"]), pack["close"], slides_count)
    return {
        "title": name,
        "tagline": str(pack["tagline"]),
        "category": str(pack["category"]),
        "slides": slides,
    }
