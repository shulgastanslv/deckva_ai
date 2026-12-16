# fabric_render.py — per-slide Fabric JSON with named, role-tagged layers.
import json, uuid

W, H = 1080, 1350


def _text_obj(
    text,
    x,
    y,
    size,
    color,
    font,
    *,
    name,
    role,
    weight="normal",
    width=None,
):
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": width or 900,
        "text": text,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": "left",
        "lineHeight": 1.1,
        "objectCaching": True,
        "name": name,
        "infinityLayerRole": role,
        "id": str(uuid.uuid4()),
    }


def slide_to_fabric(meta, slide, index, total):
    pal = meta["palette"]
    fonts = meta["fonts"]
    sizes = meta["sizes"]
    slide_no = index + 1
    # Stable ids so the web client can group + label layers.
    slide_key = f"slide-{slide_no}"

    objects = []

    # Background (client folds fill into the Frame; not shown as a layer).
    objects.append(
        {
            "type": "rect",
            "version": "6.0.0",
            "left": 0,
            "top": 0,
            "width": W,
            "height": H,
            "fill": pal["bg"],
            "selectable": False,
            "name": "Background",
            "infinityLayerRole": "bg",
            "id": f"{slide_key}-bg",
        }
    )

    # Photo (mode A)
    if slide.get("imageUrl"):
        objects.append(
            {
                "type": "image",
                "version": "6.0.0",
                "left": 0,
                "top": 0,
                "width": W,
                "height": H,
                "src": slide["imageUrl"],
                "crossOrigin": "anonymous",
                "selectable": True,
                "name": "Image",
                "infinityLayerRole": "image",
                "id": f"{slide_key}-image",
            }
        )

    objects.append(
        _text_obj(
            slide["heading"],
            80,
            120,
            sizes["heading"],
            pal["text"],
            fonts["display"],
            name="Heading",
            role="heading",
            weight="bold",
            width=920,
        )
    )
    objects[-1]["id"] = f"{slide_key}-heading"

    objects.append(
        _text_obj(
            slide["about"],
            80,
            900,
            sizes["about"],
            pal["secondary"],
            fonts["body"],
            name="Body",
            role="about",
            width=920,
        )
    )
    objects[-1]["id"] = f"{slide_key}-about"

    objects.append(
        _text_obj(
            meta["brand"],
            80,
            1250,
            sizes["meta"],
            pal["text"],
            fonts["body"],
            name="Brand",
            role="brand",
            width=500,
        )
    )
    objects[-1]["id"] = f"{slide_key}-brand"

    objects.append(
        _text_obj(
            f"{slide_no}/{total}",
            900,
            1250,
            sizes["meta"],
            pal["text"],
            fonts["body"],
            name="Page",
            role="page",
            width=100,
        )
    )
    objects[-1]["id"] = f"{slide_key}-page"

    return {
        "version": "6.0.0",
        "objects": objects,
        "background": pal["bg"],
        "width": W,
        "height": H,
        # Hints for the web client / layer panel.
        "slideIndex": index,
        "slideLabel": f"Frame {slide_no}",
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
