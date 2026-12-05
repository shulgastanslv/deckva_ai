"""Finished carousel copy for each skill. Built from the topic, not from the model."""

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


def _pack(name: str, *, ru: bool) -> dict[str, dict[str, Any]]:
    """One finished arc per skill. `name` is the topic, already cut on a word boundary."""
    if ru:
        return {
            "launch": {
                "tagline": "Один запуск",
                "category": "Запуск",
                "cover": _slide("cover", name, "Пять слайдов: что запускается, для кого это и с чего начать сегодня.", tag="запуск"),
                "mids": [
                    _slide("statement", "Что именно запускается", "Один результат, который можно назвать одной фразой. Набор идей запуском не считается."),
                    _slide("tips", "Кому это подходит", items=("Тем, кто уже начинал и бросал на второй неделе.", "Тем, кому нужен первый законченный выход.", "Не тем, кто собирает план вместо материала.")),
                    _slide("statement", "Почему это держится", "Один и тот же шаг раз в неделю даёт ряд. Разовый рывок заканчивается черновиком."),
                    _slide("tips", "Что входит в запуск", items=("Одна тема без ответвлений.", "Один формат выпуска.", "Один день, когда материал выходит.")),
                ],
                "close": _slide("cta", "Начни с одного выхода", "Не с контент-плана на месяц. С одного законченного материала по этой теме.", callout="Сделай его сегодня"),
            },
            "howto": {
                "tagline": "Шаг за шагом",
                "category": "Шаги",
                "cover": _slide("cover", name, "Пять шагов. Каждый закрывается за один вечер, без подготовки на месяц вперёд.", tag="пять шагов"),
                "mids": [
                    _slide("statement", "Выбери один формат", "Текст, голос или короткое видео. Второй формат отложи, пока не соберётся ряд из четырёх выходов."),
                    _slide("statement", "Поставь день выхода", "Один день в неделю. Если день сорвался, материал переносится на него же, а не заменяется новым планом."),
                    _slide("statement", "Начни с вопроса читателя", "До черновика запиши, что человек сможет сделать после текста. Если ответа нет, тему не открывай."),
                    _slide("statement", "Доведи текст до точки", "Материал выходит, когда мысль закончена. Правка идёт после публикации, а не вместо неё."),
                    _slide("statement", "Сверь четыре выхода", "Если четыре материала вышли в свой день, ритм уже есть. Это и есть результат месяца."),
                ],
                "close": _slide("cta", "Выпусти первый материал", "Один законченный кусок, не расписание. Открой черновик и поставь точку.", callout="Поставь точку сегодня"),
            },
            "offer": {
                "tagline": "Один контур",
                "category": "Оффер",
                "cover": _slide("cover", name, "Сначала сбой, потом один способ его закрыть: формат, день и точка.", tag="один контур"),
                "mids": [
                    _slide("statement", "Ряд обрывается на старте", "Тема открыта, формат не выбран, день выхода не назначен. Поэтому первый материал не доходит до людей."),
                    _slide("statement", "Один контур вместо плана", "Три решения: чем выпускать, в какой день и где у текста точка. После этого тема перестаёт расползаться.", callout="Формат, день и точка"),
                    _slide("statement", "Результат виден без отчёта", "Четыре выхода в свой день либо есть, либо их нет. Этого достаточно, чтобы понять, что контур работает."),
                ],
                "close": _slide("cta", "Собери контур сегодня", "Запиши формат и день. Первый текст выпусти в этот день, не на следующей неделе.", callout="Запиши формат и день"),
            },
            "tips": {
                "tagline": "Пять приёмов",
                "category": "Советы",
                "cover": _slide("cover", name, "Пять приёмов. Каждый можно применить к ближайшему материалу, не ко всему году.", tag="пять приёмов"),
                "mids": [
                    _slide("statement", "Одна тема на месяц", "Новую не открывай, пока по этой не вышли четыре материала. Иначе ряд не начинается."),
                    _slide("statement", "Пиши меньше, чем хочется", "Один тезис и один пример. Всё, что не служит тезису, вычеркни до публикации."),
                    _slide("statement", "Держи список вопросов", "Десять вопросов читателя. Каждый выход закрывает один вопрос, а не все сразу."),
                    _slide("statement", "Публикуй в тот же день", "Текст, который переночевал в черновиках, обычно не выходит. Точка ставится сегодня."),
                    _slide("statement", "Отмечай выход, не охват", "Галочка за опубликованный материал. Цифры смотри раз в месяц, не после каждого поста."),
                ],
                "close": _slide("cta", "Оставь один приём", "Не все пять. Тот, который ты сделаешь на этой неделе, и только его.", callout="Выбери приём сейчас"),
            },
            "story": {
                "tagline": "Как дошло",
                "category": "История",
                "cover": _slide("cover", name, "История одного брошенного старта, который дошёл до месяца без нового плана.", tag="одна история"),
                "mids": [
                    _slide("statement", "Старт был на каждый день", "Тема нравилась, расписание стояло плотное. Через две недели остались только черновики."),
                    _slide(
                        "orange_quote",
                        "План на каждый день не переживает первую пропущенную дату.",
                        "После первого пропуска график рассыпается, и тема остаётся в черновиках.",
                    ),
                    _slide("tips", "Остался узкий контур", items=("Один формат вместо трёх.", "Один день в календаре.", "Текст до точки именно в этот день.")),
                    _slide("statement", "Через месяц ряд был виден", "Четыре материала вышли в свой день. Не идеальные. Законченные, и этого хватило."),
                ],
                "close": _slide("cta", "Повтори узкий контур", "Не чужой объём. Свой день и один формат на ближайшие четыре выхода.", callout="Поставь день на эту неделю"),
            },
            "comparison": {
                "tagline": "Два режима",
                "category": "Выбор",
                "cover": _slide("cover", name, "Два режима одной темы: она либо расползается, либо доходит до конца.", tag="два режима"),
                "mids": [
                    _slide(
                        "tips",
                        "Бросить или довести",
                        items=(
                            "Новая тема каждую неделю.",
                            "Черновик без даты выхода.",
                            "Одна тема на четыре выхода.",
                            "День выхода назначен заранее.",
                        ),
                    ),
                    _slide(
                        "tips",
                        "Что меняется в работе",
                        items=(
                            "План на месяц вперёд.",
                            "Правка вместо публикации.",
                            "Один вопрос на один текст.",
                            "Публикация в тот же день.",
                        ),
                    ),
                    _slide("statement", "Какой режим оставить", "Тот, где у материала есть день и точка. Второй режим копит черновики и не доходит до людей."),
                ],
                "close": _slide("cta", "Оставь режим, который дописывает", "Вычеркни лишний формат. Оставь один день и доведи ближайший текст до точки.", callout="Вычеркни лишний формат"),
            },
            "checklist": {
                "tagline": "Перед стартом",
                "category": "Список",
                "cover": _slide("cover", name, "Четыре пункта. Тема готова к ряду, когда отмечен каждый.", tag="четыре пункта"),
                "mids": [
                    _slide("tips", "Формат", "Выбран один способ: текст, голос или короткое видео.", callout="Второй формат не добавлен."),
                    _slide("tips", "День", "В календаре стоит один день выхода на ближайшие четыре недели.", callout="День не звучит как «когда будет время»."),
                    _slide("tips", "Вопрос", "У первого материала есть один вопрос читателя, записанный до черновика.", callout="Вопрос лежит рядом с текстом."),
                    _slide("tips", "Точка", "Последнее предложение закрывает мысль, а не обещает продолжение.", callout="Текст можно опубликовать сегодня."),
                ],
                "close": _slide("cta", "Можно выпускать", "Если четыре пункта отмечены, первый материал выходит сегодня, а не после ещё одного плана.", callout="Открой черновик"),
            },
            "myths": {
                "tagline": "Четыре мифа",
                "category": "Мифы",
                "cover": _slide("cover", name, "Четыре мифа, из-за которых тема не доживает до второго месяца.", tag="четыре мифа"),
                "mids": [
                    _slide("statement", "Нужно писать каждый день", "Один законченный выход в неделю держит ряд. Семь начатых текстов его не держат."),
                    _slide("statement", "Сначала нужен план на месяц", "План без первого текста ничего не запускает. Текст можно выпустить в тот же день."),
                    _slide("statement", "Короткий текст не считается", "Считается законченная мысль. Длина не заменяет точку в конце."),
                    _slide("statement", "Пропуск обнуляет всё", "Пропуск переносится на тот же день. Тема не меняется из-за одной пропущенной даты."),
                ],
                "close": _slide("cta", "Оставь ритм, не объём", "Назначь один день и допиши ближайший текст. Остальное для старта не нужно.", callout="Назначь день"),
            },
            "framework": {
                "tagline": "Контур месяца",
                "category": "Схема",
                "cover": _slide("cover", name, "Четыре стадии. Тема проходит их по порядку, без параллельных веток.", tag="четыре стадии"),
                "mids": [
                    _slide("statement", "Тема", "Одна тема на четыре выхода. Новая ждёт, пока эти четыре не вышли."),
                    _slide("statement", "Формат", "Один способ выпуска. Смена формата на середине обнуляет ритм, даже если тема та же."),
                    _slide("statement", "День", "Один день в неделе. Материал выходит в этот день или переносится на него же."),
                    _slide("statement", "Точка", "Каждый материал кончается выводом. Без точки он остаётся черновиком, даже если он длинный."),
                    _slide("statement", "Как применить", "Запиши четыре слова: тема, формат, день, точка. Это и есть контур на месяц."),
                ],
                "close": _slide("cta", "Собери контур на бумаге", "Четыре слова, без расписания на каждый день. Первый выход поставь на ближайший назначенный день.", callout="Запиши четыре слова"),
            },
            "pricing": {
                "tagline": "Два тарифа",
                "category": "Тариф",
                "cover": _slide("cover", name, "Два тарифа. Разница не в количестве текстов, а в том, кто держит ритм.", tag="два тарифа"),
                "mids": [
                    _slide("tips", "Сам", callout="Сам", items=("Сам", "Один формат на месяц.", "Свой день выхода.", "Четыре текста без разбора.")),
                    _slide("tips", "Вместе", callout="Вместе", items=("Вместе", "Разбор одного текста в неделю.", "День выхода согласован.", "Правка после публикации.")),
                    _slide("statement", "Как выбрать", "Если день уже стоит в календаре, хватит первого тарифа. Если тексты застревают в черновике, нужен второй."),
                ],
                "close": _slide("cta", "Начни с тарифа «Сам»", "Поставь день на эту неделю и выпусти один текст. Ко второму тарифу переходи, только если день сорвался дважды.", callout="Поставь день"),
            },
            "aesthetic": {
                "tagline": "До точки",
                "category": "Заметка",
                "cover": _slide("cover", name, "Месяц держится не на новом плане, а на тексте, который уже начат.", tag="одна мысль"),
                "mids": [
                    _slide("statement", "Второй заход подменяет тему", "Первый черновик ещё про дело. Второй уже про то, как сказать лучше, и дело остаётся без точки.", tag="второй заход"),
                    _slide("statement", "План на каждый день рвётся первым", "Пропущенная дата отменяет весь график. Один день в неделю пережить проще, и ряд не обнуляется.", tag="один день"),
                    _slide("statement", "Точка важнее удачной фразы", "Слабый законченный текст продолжает тему. Сильный черновик её останавливает.", tag="до точки"),
                    _slide("statement", "Четыре выхода и есть месяц", "Пока их нет, тема только объявлена. Ряд виден без статистики: материалы либо вышли, либо нет.", tag="четыре выхода"),
                ],
                "close": _slide("cta", "Допиши то, что открыто", "Не следующую тему. Этот текст, до последнего предложения.", tag="допиши"),
            },
        }
    return {
        "launch": {
            "tagline": "One launch",
            "category": "Launch",
            "cover": _slide("cover", name, "Five slides: what is launching, who it is for, and what to do today.", tag="launch"),
            "mids": [
                _slide("statement", "What is actually launching", "One result you can name in a single sentence. A pile of ideas is not a launch."),
                _slide("tips", "Who it is for", items=("People who started and stopped in week two.", "People who need one finished piece.", "Not people collecting a plan instead of a draft.")),
                _slide("statement", "Why it holds", "The same step once a week builds a run. A single push ends as a draft."),
                _slide("tips", "What the launch includes", items=("One topic, no side branches.", "One format.", "One day the piece goes out.")),
            ],
            "close": _slide("cta", "Start with one piece", "Not a month-long plan. One finished piece on this topic.", callout="Make it today"),
        },
        "howto": {
            "tagline": "Step by step",
            "category": "Steps",
            "cover": _slide("cover", name, "Five steps. Each one closes in a single evening, with no month of prep.", tag="five steps"),
            "mids": [
                _slide("statement", "Pick one format", "Text, voice, or a short video. Leave the second format until four pieces are out."),
                _slide("statement", "Set the day it ships", "One day a week. If you miss it, move the piece to that day. Do not write a new plan."),
                _slide("statement", "Start from the reader's question", "Before the draft, write what the person can do after reading. No answer, no new topic."),
                _slide("statement", "Finish the thought", "The piece ships when the thought is done. Edit after it is out, not instead of shipping."),
                _slide("statement", "Check four pieces", "If four pieces shipped on their day, the rhythm is real. That is the month."),
            ],
            "close": _slide("cta", "Ship the first piece", "One finished piece, not a schedule. Open the draft and end it.", callout="End it today"),
        },
        "offer": {
            "tagline": "One loop",
            "category": "Offer",
            "cover": _slide("cover", name, "First the break, then one way to close it: format, day, and an ending.", tag="one loop"),
            "mids": [
                _slide("statement", "The run dies at the start", "The topic is open, the format is unset, and no day is booked. The first piece never reaches anyone."),
                _slide("statement", "One loop, not a plan", "Three decisions: how you ship, which day, and where the piece ends. Then the topic stops spreading.", callout="Format, day, ending"),
                _slide("statement", "You can see it without a report", "Four pieces on their day are either there or not. That is enough to know the loop works."),
            ],
            "close": _slide("cta", "Build the loop today", "Write the format and the day. Ship the first piece on that day, not next week.", callout="Write the format and the day"),
        },
        "tips": {
            "tagline": "Five moves",
            "category": "Tips",
            "cover": _slide("cover", name, "Five moves. Each one applies to the next piece, not to the whole year.", tag="five moves"),
            "mids": [
                _slide("statement", "One topic for the month", "Do not open another until four pieces on this one are out. Otherwise the run never starts."),
                _slide("statement", "Write less than you want", "One claim and one example. Cut anything that does not serve the claim before you publish."),
                _slide("statement", "Keep a list of questions", "Ten reader questions. Each piece answers one of them, not all of them."),
                _slide("statement", "Publish the same day", "A draft that sleeps overnight usually stays a draft. End it today."),
                _slide("statement", "Mark the ship, not the reach", "A check for a published piece. Look at numbers once a month, not after every post."),
            ],
            "close": _slide("cta", "Keep one move", "Not all five. The one you will do this week, and only that.", callout="Pick it now"),
        },
        "story": {
            "tagline": "How it held",
            "category": "Story",
            "cover": _slide("cover", name, "A start that died, then lasted a month without a new plan.", tag="one story"),
            "mids": [
                _slide("statement", "The start was every day", "The topic was exciting and the calendar was full. Two weeks later only drafts were left."),
                _slide(
                    "orange_quote",
                    "A daily plan does not survive the first missed date.",
                    "After the first miss the grid falls apart, and the topic stays in drafts.",
                ),
                _slide("tips", "What stayed was a narrow loop", items=("One format instead of three.", "One day on the calendar.", "The piece ends on that day.")),
                _slide("statement", "A month later the run was visible", "Four pieces went out on their day. Not perfect. Finished, and that was enough."),
            ],
            "close": _slide("cta", "Repeat the narrow loop", "Not someone else's volume. Your day and one format for the next four pieces.", callout="Book the day this week"),
        },
        "comparison": {
            "tagline": "Two modes",
            "category": "Choice",
            "cover": _slide("cover", name, "Two modes of one topic: it either spreads out or it gets finished.", tag="two modes"),
            "mids": [
                _slide("tips", "Quit or finish", items=("A new topic every week.", "A draft with no ship date.", "One topic for four pieces.", "The ship day is booked.")),
                _slide("tips", "What changes in the work", items=("A plan a month ahead.", "Editing instead of publishing.", "One question per piece.", "Publishing the same day.")),
                _slide("statement", "Which mode to keep", "The one where the piece has a day and an ending. The other mode collects drafts and reaches no one."),
            ],
            "close": _slide("cta", "Keep the mode that finishes", "Cross out the extra format. Keep one day and end the next piece.", callout="Cross out the extra format"),
        },
        "checklist": {
            "tagline": "Before you start",
            "category": "List",
            "cover": _slide("cover", name, "Four checks. The topic is ready for a run when each one is marked.", tag="four checks"),
            "mids": [
                _slide("tips", "Format", "One way to ship: text, voice, or a short video.", callout="A second format is not added."),
                _slide("tips", "Day", "One ship day is on the calendar for the next four weeks.", callout="The day is not “when I have time”."),
                _slide("tips", "Question", "The first piece has one reader question, written before the draft.", callout="The question sits next to the text."),
                _slide("tips", "Ending", "The last sentence closes the thought. It does not promise a sequel.", callout="The piece can go out today."),
            ],
            "close": _slide("cta", "You can ship", "If all four are marked, the first piece goes out today, not after another plan.", callout="Open the draft"),
        },
        "myths": {
            "tagline": "Four myths",
            "category": "Myths",
            "cover": _slide("cover", name, "Four myths that keep a topic from lasting into the second month.", tag="four myths"),
            "mids": [
                _slide("statement", "You have to write every day", "One finished piece a week holds the run. Seven started drafts do not."),
                _slide("statement", "You need a month plan first", "A plan without a first piece starts nothing. The piece can ship the same day."),
                _slide("statement", "A short piece does not count", "A finished thought counts. Length does not replace an ending."),
                _slide("statement", "A miss resets everything", "A miss moves to the same day next week. The topic does not change because of one miss."),
            ],
            "close": _slide("cta", "Keep the rhythm, not the volume", "Book one day and finish the next piece. The rest is not required to start.", callout="Book the day"),
        },
        "framework": {
            "tagline": "A month loop",
            "category": "Model",
            "cover": _slide("cover", name, "Four stages. The topic goes through them in order, with no side branch.", tag="four stages"),
            "mids": [
                _slide("statement", "Topic", "One topic for four pieces. A new one waits until those four are out."),
                _slide("statement", "Format", "One way to ship. Changing format halfway resets the rhythm, even if the topic stays."),
                _slide("statement", "Day", "One day in the week. The piece ships that day or moves to that same day."),
                _slide("statement", "Ending", "Every piece ends on a conclusion. Without it, a long draft is still a draft."),
                _slide("statement", "How to use it", "Write four words: topic, format, day, ending. That is the month."),
            ],
            "close": _slide("cta", "Write the loop down", "Four words, not a daily schedule. Put the first piece on the next booked day.", callout="Write the four words"),
        },
        "pricing": {
            "tagline": "Two plans",
            "category": "Plans",
            "cover": _slide("cover", name, "Two plans. The difference is who holds the rhythm, not how many pieces you write.", tag="two plans"),
            "mids": [
                _slide("tips", "Solo", callout="Solo", items=("Solo", "One format for the month.", "Your own ship day.", "Four pieces, no review.")),
                _slide("tips", "Together", callout="Together", items=("Together", "One piece reviewed each week.", "The ship day is agreed.", "An edit after it is published.")),
                _slide("statement", "How to choose", "If the day is already on the calendar, the first plan is enough. If drafts keep stalling, you need the second."),
            ],
            "close": _slide("cta", "Start on Solo", "Book a day this week and ship one piece. Move to the second plan only if that day slips twice.", callout="Book the day"),
        },
        "aesthetic": {
            "tagline": "To the end",
            "category": "Note",
            "cover": _slide("cover", name, "The month holds because of the piece already started, not because of a new plan.", tag="one thought"),
            "mids": [
                _slide("statement", "The second pass replaces the topic", "The first draft is still about the work. The second is about saying it better, and the work never ends.", tag="second pass"),
                _slide("statement", "A daily plan breaks first", "One missed date cancels the whole grid. One day a week is easier to keep, and the run stays.", tag="one day"),
                _slide("statement", "An ending beats a good line", "A weak finished piece continues the topic. A strong draft stops it.", tag="an ending"),
                _slide("statement", "Four pieces are the month", "Until they exist, the topic is only announced. You can see the run without stats.", tag="four pieces"),
            ],
            "close": _slide("cta", "Finish what is open", "Not the next topic. This piece, through the last sentence.", tag="finish it"),
        },
    }


def _default_pack(name: str, *, ru: bool) -> dict[str, Any]:
    if ru:
        return {
            "tagline": "По делу",
            "category": "Заметка",
            "cover": _slide("cover", name, "Три ясных шага. Каждый можно сделать отдельно, и вместе они закрывают тему.", tag="три шага"),
            "mids": [
                _slide("statement", "Сузь до одного результата", "Назови, что должно появиться. Если это нельзя сказать одной фразой, тема ещё не собрана."),
                _slide("statement", "Сделай первый кусок сегодня", "Не весь объём. Один законченный фрагмент, который уже можно показать."),
                _slide("statement", "Повтори тот же кусок", "Второй выход по той же теме важнее новой идеи. Ряд начинается со второго раза."),
            ],
            "close": _slide("cta", "Закрой первый кусок", "Открой то, что уже начато, и доведи это до конца сегодня.", callout="Доведи до конца"),
        }
    return {
        "tagline": "Plain",
        "category": "Note",
        "cover": _slide("cover", name, "Three clear steps. Each one stands alone, and together they close the topic.", tag="three steps"),
        "mids": [
            _slide("statement", "Narrow it to one result", "Name what should exist. If you cannot say it in one sentence, the topic is not ready."),
            _slide("statement", "Make the first piece today", "Not the whole volume. One finished fragment you can already show."),
            _slide("statement", "Repeat that same piece", "A second piece on the same topic beats a new idea. The run starts at the second one."),
        ],
        "close": _slide("cta", "Close the first piece", "Open what you already started and finish it today.", callout="Finish it"),
    }


def compose_raw(
    *,
    topic: str,
    skill_id: str | None,
    slides_count: int,
    language: str,
) -> dict[str, Any]:
    """Title, category, and a full slide arc. Same result for a weak model and a strong one."""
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
