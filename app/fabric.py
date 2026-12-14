# fabric_render.py
import json, uuid

def _text_obj(text, x, y, size, color, font, weight="normal", width=None):
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left", "originY": "top",
        "left": x, "top": y,
        "width": width or 900,
        "text": text,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": "left",
        "lineHeight": 1.1,
        "objectCaching": False,
        "id": str(uuid.uuid4()),
    }

def slide_to_fabric(meta, slide, index, total):
    W, H = 1080, 1350
    pal = meta["palette"]
    fonts = meta["fonts"]
    sizes = meta["sizes"]

    objects = []

    # фон
    objects.append({
        "type": "rect",
        "version": "6.0.0",
        "left": 0, "top": 0, "width": W, "height": H,
        "fill": pal["bg"],
        "selectable": False,
        "id": str(uuid.uuid4()),
    })

    # картинка (mode A)
    if slide.get("imageUrl"):
        objects.append({
            "type": "image",
            "version": "6.0.0",
            "left": 0, "top": 0, "width": W, "height": H,
            "src": slide["imageUrl"],
            "crossOrigin": "anonymous",
            "selectable": True,
            "id": str(uuid.uuid4()),
        })

    # заголовок
    objects.append(_text_obj(
        slide["heading"], 80, 120, sizes["heading"],
        pal["text"], fonts["display"], weight="bold", width=920,
    ))

    # about
    objects.append(_text_obj(
        slide["about"], 80, 900, sizes["about"],
        pal["secondary"], fonts["body"], width=920,
    ))

    # мета (brand / номер)
    objects.append(_text_obj(
        meta["brand"], 80, 1250, sizes["meta"],
        pal["text"], fonts["body"], width=500,
    ))
    objects.append(_text_obj(
        f"{index+1}/{total}", 900, 1250, sizes["meta"],
        pal["text"], fonts["body"], width=100,
    ))

    return {
        "version": "6.0.0",
        "objects": objects,
        "background": pal["bg"],
        "width": W,
        "height": H,
    }

def build_fabric_doc(data):
    total = len(data["slides"])
    return {
        "meta": data["meta"],
        "slides": [
            slide_to_fabric(data["meta"], s, i, total)
            for i, s in enumerate(data["slides"])
        ],
    }