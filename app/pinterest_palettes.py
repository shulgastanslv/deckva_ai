"""50 carousel palettes built from the 2026 Pinterest Palette.

The five source hues are Cool Blue #D7EFFF, Jade #AEB8A0, Plum Noir #351E28,
Wasabi #E9F056 and Persimmon #FF5C34. Each entry is a readable pairing of those
families. A carousel picks one at random; it does not invent hex.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.palette import Palette


@dataclass(frozen=True)
class PinPalette:
    palette: Palette
    blurb: str
    keywords: tuple[str, ...]


def _p(
    name: str,
    bg: str,
    text: str,
    muted: str,
    accent: str,
    accent_text: str,
    grid: str,
    photo: str,
    blurb: str,
    keywords: tuple[str, ...],
) -> PinPalette:
    return PinPalette(
        Palette(name, bg, text, muted, accent, accent_text, grid, photo),
        blurb,
        keywords,
    )


# Grounds stay inside the five families: ice, jade, plum, wasabi, persimmon.
PIN_PALETTES: tuple[PinPalette, ...] = (
    _p(
        "frost_focus",
        "#F4FAFF", "#163044", "#4E6578", "#1C3A52", "#F4FAFF", "#D3E4F0", "#D7EFFF",
        "ледяной голубой, фокус, технологии, учёба, код / ice, tech, focus",
        ("python", "код", "code", "server", "сервер", "програм", "tech", "учёб", "учеб", "фокус", "ai", "ии"),
    ),
    _p(
        "glacier_persimmon",
        "#F7FBFF", "#1A2430", "#5C7080", "#FF5C34", "#2A120C", "#D5E4EF", "#D7EFFF",
        "лёд и хурма: еда, радость, контраст / ice and persimmon, food, joy",
        ("еда", "рецепт", "food", "кухн", "завтрак", "joy", "лето"),
    ),
    _p(
        "glacier_plum",
        "#F3F7FB", "#351E28", "#6A5864", "#351E28", "#F6EFEA", "#D4DEE8", "#D7EFFF",
        "лёд и сливовый нуар: красота, вечер, романтика / ice and plum, beauty",
        ("красот", "макияж", "beauty", "вечер", "роман", "мода", "fashion"),
    ),
    _p(
        "cool_blue_field",
        "#D7EFFF", "#163044", "#3E5A70", "#FF5C34", "#2A120C", "#B7D7F0", "#F4FAFF",
        "сплошной Cool Blue, ясность, здоровье, вода / full cool blue, wellness",
        ("здоров", "вода", "wellness", "сон", "медита", "дыхан", "холод", "ice"),
    ),
    _p(
        "subzero_night",
        "#163044", "#EAF6FF", "#9BB4C8", "#E9F056", "#1A2208", "#2C4A62", "#1C3A52",
        "ночная синева и васаби: город, музыка, энергия / night blue, city, music",
        ("город", "музык", "ночь", "city", "night", "концерт", "клуб"),
    ),
    _p(
        "ice_ink",
        "#F7FBFF", "#1A1C1E", "#5C656C", "#3E4A38", "#F3F6EE", "#E0EAF2", "#D7EFFF",
        "белый лёд и тёмный нефрит: редактура, интерьер / ice and deep jade",
        ("интерьер", "дом", "home", "дизайн", "design", "мебел"),
    ),
    _p(
        "frost_wasabi",
        "#EAF6FF", "#1A2418", "#4E6258", "#E9F056", "#1A2208", "#C9DDEA", "#D7EFFF",
        "Cool Blue и Wasabi: свежий хаос, спорт, старт / chilled chaos, sport",
        ("спорт", "тренир", "sport", "бег", "фитнес", "старт", "энерг"),
    ),
    _p(
        "navy_persimmon",
        "#1C3A52", "#F4FAFF", "#A9C4D6", "#FF5C34", "#2A120C", "#2E516C", "#163044",
        "тёмная синь и хурма: продукт, запуск, техника / navy and persimmon, product",
        ("запуск", "продукт", "product", "бренд", "startup", "гаджет"),
    ),
    _p(
        "powder_editorial",
        "#F7FBFF", "#1A1C1E", "#5E6972", "#351E28", "#F6EFEA", "#E2EEF6", "#D7EFFF",
        "пудровый лёд и слива: журнал, мода, текст / editorial ice and plum",
        ("журнал", "текст", "editorial", "стиль", "образ"),
    ),
    _p(
        "ice_jade",
        "#E7F2EC", "#1E2A24", "#52645A", "#D7EFFF", "#163044", "#D0E0D6", "#AEB8A0",
        "нефрит и лёд: сад, утро, спокойствие / jade and ice, garden, morning",
        ("сад", "утро", "природ", "растен", "garden", "morning", "чай"),
    ),
    _p(
        "jade_dream",
        "#F4F6F0", "#243028", "#5C6A5E", "#3E4A34", "#F3F6EE", "#D8DDD2", "#AEB8A0",
        "спокойный нефрит: дом, уход, баланс / quiet jade, home, care",
        ("уход", "кожа", "skin", "баланс", "yoga", "йога", "спа"),
    ),
    _p(
        "jade_field",
        "#AEB8A0", "#1E2918", "#3E4A34", "#351E28", "#F6EFEA", "#9AA890", "#E4E8DC",
        "сплошной Jade: природа, медленная жизнь / full jade, nature",
        ("природ", "nature", "лес", "эко", "slow", "дач"),
    ),
    _p(
        "moss_night",
        "#2C3628", "#F3F6EE", "#B7C2AE", "#E9F056", "#1A2208", "#465042", "#AEB8A0",
        "ночной мох и васаби: поход, кухня, земля / night moss, outdoors",
        ("поход", "кемп", "кухн", "земля", "outdoor", "hike"),
    ),
    _p(
        "jade_persimmon",
        "#F3F1EA", "#2A241C", "#6E685C", "#FF5C34", "#2A120C", "#E0D8CC", "#AEB8A0",
        "лён и хурма на нефрите: рецепт, керамика, тепло / linen, persimmon, craft",
        ("рецепт", "керамик", "выпеч", "хлеб", "cook", "тепло"),
    ),
    _p(
        "sage_ink",
        "#E7EBDF", "#1A1C16", "#55584C", "#351E28", "#F6EFEA", "#D2D8C8", "#AEB8A0",
        "шалфей и чернила: книги, письма, учёба / sage and ink, books",
        ("книг", "чтени", "письм", "book", "letter", "учёб", "учеб"),
    ),
    _p(
        "hidden_gem",
        "#D5DCC8", "#243024", "#3E4A34", "#FF5C34", "#2A120C", "#C0C8B2", "#F4F6F0",
        "дымчатый нефрит и вспышка хурмы: интерьер, акцент / smoky jade, interior",
        ("ремонт", "стен", "цвет", "interior", "paint", "декор"),
    ),
    _p(
        "forest_ice",
        "#243028", "#EAF6FF", "#B7C6C0", "#D7EFFF", "#163044", "#3A4A40", "#AEB8A0",
        "тёмный лес и Cool Blue: зима, фокус, тишина / forest and ice",
        ("зим", "тишин", "winter", "фокус", "лес"),
    ),
    _p(
        "jade_wasabi",
        "#F6F7E8", "#243018", "#5A6238", "#6E7420", "#F7F8EC", "#E0E4C4", "#E9F056",
        "нефрит и шартрез: свежесть, овощи, рынок / jade and chartreuse, market",
        ("овощ", "рынок", "зелень", "market", "fresh", "салат"),
    ),
    _p(
        "linen_jade",
        "#F7F4EC", "#3E4A38", "#6A7564", "#AEB8A0", "#1E2918", "#E6E0D4", "#D5DCC8",
        "тёплый лён и Jade: текстиль, уют, день / linen and jade, comfort",
        ("уют", "текстил", "дом", "cozy", "день"),
    ),
    _p(
        "olive_noir",
        "#1E2418", "#F4F6D4", "#C2C6A4", "#FF5C34", "#2A120C", "#343C2C", "#2C3628",
        "оливковая ночь и хурма: ужин, вино, стол / olive night, dinner",
        ("ужин", "вино", "стол", "dinner", "гост"),
    ),
    _p(
        "plum_noir",
        "#351E28", "#F6EFEA", "#C4A8AE", "#FF5C34", "#2A120C", "#5A3844", "#4A2A36",
        "сливовый нуар: роскошь, красота, злодейский вечер / plum noir, luxury, beauty",
        ("роскош", "люкс", "luxury", "вечер", "парфюм", "beauty", "красн"),
    ),
    _p(
        "villain_wasabi",
        "#351E28", "#E9F056", "#C6C48A", "#E9F056", "#1A2208", "#5A3844", "#2A1A22",
        "слива и кислотный васаби: вечеринка, смелость / plum and wasabi, party",
        ("вечерин", "смел", "party", "неон", "клуб", "танц"),
    ),
    _p(
        "plum_ice",
        "#351E28", "#EAF6FF", "#C9B4C0", "#D7EFFF", "#163044", "#5C4048", "#1C3A52",
        "слива и лёд: драма, кино, ночь / plum and ice, drama, cinema",
        ("кино", "фильм", "драм", "cinema", "ночь", "истор"),
    ),
    _p(
        "velvet_paper",
        "#F6F1F2", "#351E28", "#7A5C64", "#351E28", "#F6EFEA", "#E6D8DC", "#E8D4D8",
        "бархатная бумага: нежность, свадьба, цветы / velvet paper, flowers",
        ("свадьб", "цвет", "flower", "нежн", "подарок"),
    ),
    _p(
        "burgundy_heat",
        "#4A2430", "#F8E6DE", "#E0B8AE", "#FF5C34", "#2A120C", "#6A3844", "#351E28",
        "бургунд и хурма: страсть, еда, специи / burgundy and persimmon, spice",
        ("спец", "остр", "страст", "spice", "соус", "гриль"),
    ),
    _p(
        "plum_jade",
        "#2A1E24", "#E4E8DC", "#B7B8A8", "#AEB8A0", "#1E2918", "#46363C", "#351E28",
        "тёмная слива и нефрит: спа, ритуал, вечерний уход / plum and jade, ritual",
        ("ритуал", "спа", "ванн", "уход", "evening"),
    ),
    _p(
        "noir_blush",
        "#F8F1EE", "#351E28", "#8A6A64", "#FF5C34", "#2A120C", "#EADDD8", "#F0D2CC",
        "светлый румянец и хурма: красота, губы, тепло / blush and persimmon",
        ("губ", "румян", "макияж", "makeup", "тепло"),
    ),
    _p(
        "wine_night",
        "#241418", "#F6EFEA", "#C8B0A8", "#E9F056", "#1A2208", "#3E2A30", "#351E28",
        "винная ночь и васаби: бар, коктейль, город / wine night, cocktail",
        ("бар", "коктейл", "вино", "cocktail", "alcohol"),
    ),
    _p(
        "plum_poster",
        "#F4EFE8", "#1A1214", "#6A5C58", "#351E28", "#F6EFEA", "#E4D9D0", "#CDB8B4",
        "плакат: кремовая бумага и сливовый блок / poster, cream and plum",
        ("плакат", "афиш", "poster", "событ", "билет"),
    ),
    _p(
        "decadent_split",
        "#351E28", "#F6E4C8", "#E0C2AE", "#AEB8A0", "#1E2918", "#5A3844", "#4A2A36",
        "декаданс: слива, крем и нефрит / decadent plum, cream, jade",
        ("десерт", "шоколад", "торт", "dessert", "chocolate"),
    ),
    _p(
        "wasabi_jolt",
        "#E9F056", "#1A2208", "#3E4A10", "#351E28", "#F6EFEA", "#D4DE40", "#F4F7A8",
        "сплошной Wasabi: удар, спорт, молодость / full wasabi, jolt, youth",
        ("молодёж", "юность", "спорт", "jolt", "заряд", "утром"),
    ),
    _p(
        "wasabi_night",
        "#14160E", "#E9F056", "#C6CC78", "#E9F056", "#14160E", "#2A2E1C", "#1C2014",
        "чёрный и кислотный васаби: сцена, звук, ночь / black and wasabi, stage",
        ("сцен", "звук", "dj", "ночь", "stage", "бит"),
    ),
    _p(
        "chartreuse_editorial",
        "#F7F8EC", "#1A1C12", "#5C6048", "#351E28", "#F6EFEA", "#E4E6D0", "#E9F056",
        "кремовая бумага, слива, вспышка васаби / cream editorial, wasabi flash",
        ("заметк", "колонк", "editorial", "мысль", "эссе"),
    ),
    _p(
        "brat_calm",
        "#F4F6E4", "#243018", "#5C6848", "#FF5C34", "#2A120C", "#E0E4CC", "#E9F056",
        "спокойный шартрез и хурма: завтрак, цитрус / chartreuse and persimmon",
        ("завтрак", "цитрус", "фрукт", "breakfast", "сок"),
    ),
    _p(
        "electric_ice",
        "#F4F7C8", "#163044", "#3E5A48", "#1C3A52", "#EAF6FF", "#E0E6A0", "#D7EFFF",
        "васаби-поле и морская синь: путешествие, карта / wasabi field and navy",
        ("путешеств", "карта", "travel", "море", "поездк"),
    ),
    _p(
        "wasabi_plum_paper",
        "#F6F4E6", "#351E28", "#7A6848", "#351E28", "#E9F056", "#E4E0C8", "#E9F056",
        "бумага, слива, лаймовая подложка: мода, контраст / paper, plum, lime",
        ("образ", "гардероб", "outfit", "контраст", "стиль"),
    ),
    _p(
        "lime_heat",
        "#E9F056", "#1A2208", "#3E4A10", "#FF5C34", "#2A120C", "#D4DE40", "#F4F7A8",
        "васаби и хурма: фестиваль, лето, толпа / wasabi and persimmon, festival",
        ("фестив", "лето", "festival", "толп", "улиц"),
    ),
    _p(
        "chartreuse_jade",
        "#E4E8C8", "#243028", "#4E5A40", "#3E4A34", "#F3F6EE", "#D0D8B4", "#AEB8A0",
        "приглушённый шартрез и мох: огород, травы / muted chartreuse, herbs",
        ("трав", "огород", "herb", "зелён", "растен"),
    ),
    _p(
        "acid_editorial",
        "#F8F8F2", "#111410", "#4E5248", "#C8D420", "#1A2208", "#E6E6DA", "#E9F056",
        "белый лист и кислотная черта: новость, факт, цифра / white and acid line",
        ("новост", "факт", "цифр", "news", "данные", "отчёт"),
    ),
    _p(
        "wasabi_glacier",
        "#EAF6FF", "#1A2208", "#3E5648", "#E9F056", "#1A2208", "#C9DDEA", "#D7EFFF",
        "ледник и удар васаби: стартап, скорость / glacier and wasabi, speed",
        ("скорост", "стартап", "growth", "быстр", "sprint"),
    ),
    _p(
        "persimmon_joy",
        "#FF5C34", "#2A120C", "#6A2414", "#351E28", "#F6EFEA", "#E24E2C", "#FF8A68",
        "сплошная хурма: радость, еда, праздник / full persimmon, joy, feast",
        ("праздник", "радост", "еда", "feast", "party", "торт"),
    ),
    _p(
        "sweet_heat_paper",
        "#FFF4EE", "#2A1610", "#8A5848", "#FF5C34", "#2A120C", "#F0D8CE", "#FFD2C4",
        "тёплая бумага и хурма: выпечка, дом, уют / warm paper, baking",
        ("выпеч", "торт", "печен", "bake", "кухн", "рецепт"),
    ),
    _p(
        "persimmon_night",
        "#2A120C", "#FFE8DF", "#E0B0A0", "#FF5C34", "#2A120C", "#4A2418", "#3A1A12",
        "тёмная карамель и хурма: ужин, огонь, гриль / caramel night, fire",
        ("гриль", "огонь", "ужин", "fire", "мясо"),
    ),
    _p(
        "persimmon_plum",
        "#3A1C18", "#F8E8E0", "#E0B8A8", "#FF5C34", "#2A120C", "#5C342C", "#351E28",
        "хурма и слива: тайна и тепло / persimmon and plum, mystery and warmth",
        ("тайн", "роман", "любов", "mystery", "история"),
    ),
    _p(
        "tomato_ice",
        "#FFF6F2", "#163044", "#5C7080", "#FF5C34", "#2A120C", "#F0DDD6", "#D7EFFF",
        "томат на льду: напиток, лето, свежесть / tomato on ice, drink",
        ("напит", "лимонад", "drink", "лето", "кофе"),
    ),
    _p(
        "heat_jade",
        "#F6F3EC", "#243028", "#5C6858", "#FF5C34", "#2A120C", "#E2DCD0", "#AEB8A0",
        "тепло и нефрит: здоровье, тарелка, день / heat and jade, plate",
        ("тарелк", "обед", "здоров", "bowl", "рацион"),
    ),
    _p(
        "persimmon_ink",
        "#1A1C1E", "#F6F1EA", "#B0AAA4", "#FF5C34", "#2A120C", "#323438", "#2A2422",
        "чёрные чернила и хурма: продукт, обложка, акцент / ink and persimmon",
        ("обложк", "продукт", "бренд", "лого", "cover"),
    ),
    _p(
        "coral_field",
        "#FF7A52", "#2A120C", "#6A3018", "#351E28", "#F6EFEA", "#F06A42", "#FFD0C0",
        "коралловое поле и слива: отпуск, солнце, кожа / coral field, sun",
        ("отпуск", "солнц", "пляж", "sun", "лето", "кожа"),
    ),
    _p(
        "sun_plum",
        "#F8E6D8", "#351E28", "#7A5848", "#FF5C34", "#2A120C", "#EED4C4", "#F0C8B4",
        "солнечный крем и слива: семья, письмо, тепло / sun cream and plum",
        ("семь", "мама", "дети", "family", "письмо", "дом"),
    ),
    _p(
        "joy_wasabi",
        "#FF5C34", "#1A120C", "#6A2414", "#E9F056", "#1A2208", "#E24E2C", "#FF8A68",
        "хурма и васаби: максимальная громкость, игра, праздник / persimmon and wasabi",
        ("игр", "праздник", "громк", "game", "fun", "дет"),
    ),
)


def palette_by_name(name: str) -> Palette | None:
    key = (name or "").strip().lower().replace(" ", "_").replace("-", "_")
    for item in PIN_PALETTES:
        if item.palette.name == key:
            return item.palette
    return None


def palette_catalog_text() -> str:
    return "\n".join(f"- {item.palette.name}: {item.blurb}" for item in PIN_PALETTES)


def random_palette() -> Palette:
    """One of the 50 palettes, chosen independently of the topic."""
    import random

    return random.choice(PIN_PALETTES).palette


def palette_for_topic(topic: str) -> Palette:
    """Local pick when the model does not return a catalog name."""
    import hashlib

    text = (topic or "").lower().replace("ё", "е")
    best = PIN_PALETTES[0]
    best_score = 0
    for item in PIN_PALETTES:
        score = sum(1 for word in item.keywords if word in text)
        if score > best_score:
            best = item
            best_score = score
    if best_score > 0:
        return best.palette
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return PIN_PALETTES[int(digest[:8], 16) % len(PIN_PALETTES)].palette
