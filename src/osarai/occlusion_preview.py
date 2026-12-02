"""Générateur local d'aperçus visuels pleine taille et mobile Retina (`800 px`) des masques."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from osarai import ExitCode, OsaraiError
from osarai.schemas import AssetsFile, FlashcardsFile, OcclusionBox, QuizFile
from osarai.yaml_io import load_yaml

TARGET_FILL_RGBA = (180, 83, 9, 255)
TARGET_OUTLINE_RGBA = (153, 27, 27, 255)
POINTER_OUTLINE_RGBA = (124, 45, 18, 255)
TARGET_TEXT_RGBA = (255, 255, 255, 255)
HALO_RGBA = (255, 255, 255, 255)

MASK_FILL_RGBA = (71, 85, 105, 255)
MASK_OUTLINE_RGBA = (30, 41, 59, 255)
MASK_TEXT_RGBA = (255, 255, 255, 255)

MOBILE_PREVIEW_WIDTH = 800
ZOOM_CROP_RADIUS_PX = 100
ZOOM_OUTPUT_SIZE_PX = 400


def _load_badge_font(box_height_px: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    font_size = max(11, min(36, int(box_height_px * 0.55)))
    try:
        return ImageFont.load_default(size=font_size)
    except TypeError:  # pragma: no cover
        return ImageFont.load_default()


def _compose_on_white(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(white_bg, rgba)


def _draw_pointer_arrow(
    draw: ImageDraw.ImageDraw,
    box: OcclusionBox,
    width: int,
    height: int,
) -> None:
    assert box.from_x is not None and box.from_y is not None
    tip_x = (box.x / 100.0) * width
    tip_y = (box.y / 100.0) * height
    orig_x = (box.from_x / 100.0) * width
    orig_y = (box.from_y / 100.0) * height

    dx = tip_x - orig_x
    dy = tip_y - orig_y
    length = max(1.0, math.hypot(dx, dy))
    ux = dx / length
    uy = dy / length
    px = -uy
    py = ux

    ref = min(width, height)
    badge_r = max(26, round(ref * 0.030))
    shaft_w = max(6, round(ref * 0.006))
    head_len = max(22, round(ref * 0.022))
    head_half_w = max(13, round(ref * 0.013))
    stroke_w = max(3, round(ref * 0.0035))
    halo_r = max(5, round(ref * 0.0045))

    shaft_end_x = tip_x - ux * (head_len * 0.65)
    shaft_end_y = tip_y - uy * (head_len * 0.65)
    base_x = tip_x - ux * head_len
    base_y = tip_y - uy * head_len

    tri = [
        (tip_x, tip_y),
        (base_x + px * head_half_w, base_y + py * head_half_w),
        (base_x - px * head_half_w, base_y - py * head_half_w),
    ]

    # 1. Halo blanc 100 % uniforme (dilatation de Minkowski par un disque de rayon `hr`)
    hr = halo_r + stroke_w // 2
    draw.line(
        [(orig_x, orig_y), (shaft_end_x, shaft_end_y)],
        fill=HALO_RGBA,
        width=shaft_w + 2 * halo_r,
    )
    draw.polygon(tri, fill=HALO_RGBA)
    for i in range(3):
        p1, p2 = tri[i], tri[(i + 1) % 3]
        draw.line([p1, p2], fill=HALO_RGBA, width=2 * hr)
        draw.ellipse([p1[0] - hr, p1[1] - hr, p1[0] + hr, p1[1] + hr], fill=HALO_RGBA)
    br = badge_r + hr
    draw.ellipse(
        [orig_x - br, orig_y - br, orig_x + br, orig_y + br],
        fill=HALO_RGBA,
    )

    # 2. Tige, pointe de flèche et pastille circulaire `?`
    draw.line(
        [(orig_x, orig_y), (shaft_end_x, shaft_end_y)],
        fill=TARGET_FILL_RGBA,
        width=shaft_w,
    )
    draw.polygon(
        tri,
        fill=TARGET_FILL_RGBA,
        outline=POINTER_OUTLINE_RGBA,
        width=stroke_w,
    )
    draw.ellipse(
        [orig_x - badge_r, orig_y - badge_r, orig_x + badge_r, orig_y + badge_r],
        fill=TARGET_FILL_RGBA,
        outline=POINTER_OUTLINE_RGBA,
        width=stroke_w,
    )

    label = box.badge or "?"
    font = _load_badge_font(badge_r * 2)
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = orig_x - tw / 2.0 - bbox[0]
    ty = orig_y - th / 2.0 - bbox[1]
    draw.text((tx, ty), label, fill=TARGET_TEXT_RGBA, font=font)


def _crop_pointer_zoom(rendered_full: Image.Image, pointer: OcclusionBox) -> Image.Image:
    full_w, full_h = rendered_full.size
    cx = round((pointer.x / 100.0) * full_w)
    cy = round((pointer.y / 100.0) * full_h)
    half = min(ZOOM_CROP_RADIUS_PX, max(16, min(full_w, full_h) // 3))
    x0 = max(0, min(full_w - 2 * half, cx - half))
    y0 = max(0, min(full_h - 2 * half, cy - half))
    x1 = min(full_w, x0 + 2 * half)
    y1 = min(full_h, y0 + 2 * half)
    cropped = rendered_full.crop((x0, y0, x1, y1))
    return cropped.resize((ZOOM_OUTPUT_SIZE_PX, ZOOM_OUTPUT_SIZE_PX), Image.Resampling.LANCZOS)


def _draw_occlusion_boxes(base_img: Image.Image, boxes: list[OcclusionBox]) -> Image.Image:
    canvas = _compose_on_white(base_img)
    width, height = canvas.size
    box_overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(box_overlay, "RGBA")
    stroke_w = max(2, round(min(width, height) * 0.004))

    pointers = [b for b in boxes if b.role == "pointer"]
    rect_boxes = [b for b in boxes if b.role != "pointer"]

    for box in rect_boxes:
        assert box.w is not None and box.h is not None
        x0 = round((box.x / 100.0) * width)
        y0 = round((box.y / 100.0) * height)
        x1 = max(x0 + 2, round(((box.x + box.w) / 100.0) * width))
        y1 = max(y0 + 2, round(((box.y + box.h) / 100.0) * height))

        if box.role == "target":
            fill = TARGET_FILL_RGBA
            outline = TARGET_OUTLINE_RGBA
            text_color = TARGET_TEXT_RGBA
        else:
            fill = MASK_FILL_RGBA
            outline = MASK_OUTLINE_RGBA
            text_color = MASK_TEXT_RGBA

        draw.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=stroke_w)

        if box.badge:
            font = _load_badge_font(y1 - y0)
            bbox = draw.textbbox((0, 0), box.badge, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = x0 + ((x1 - x0) - tw) / 2.0 - bbox[0]
            ty = y0 + ((y1 - y0) - th) / 2.0 - bbox[1]
            draw.text((tx, ty), box.badge, fill=text_color, font=font)

    composited = Image.alpha_composite(canvas, box_overlay)

    if pointers:
        # Sur-échantillonnage 2× pour un lissage parfait des diagonales et du halo arrondi
        ptr_overlay_2x = Image.new("RGBA", (width * 2, height * 2), (0, 0, 0, 0))
        ptr_draw = ImageDraw.Draw(ptr_overlay_2x, "RGBA")
        for ptr in pointers:
            _draw_pointer_arrow(ptr_draw, ptr, width * 2, height * 2)
        ptr_overlay = ptr_overlay_2x.resize((width, height), Image.Resampling.LANCZOS)
        composited = Image.alpha_composite(composited, ptr_overlay)

    return composited.convert("RGB")


def generate_occlusion_previews(
    theme_dir: Path,
    out_dir: Path,
    item_id: str | None = None,
) -> list[Path]:
    """Génère hors Git `<item_id>--full.png` et `<item_id>--mobile-800w.png`."""
    if not theme_dir.is_dir():
        raise OsaraiError(
            f"Dossier de thème introuvable : {theme_dir}",
            ExitCode.VALIDATION_ERROR,
            details={"theme_dir": str(theme_dir)},
        )

    assets_path = theme_dir / "assets.yaml"
    try:
        assets_file = AssetsFile.model_validate(load_yaml(assets_path))
    except Exception as exc:
        if isinstance(exc, OsaraiError):
            raise
        raise OsaraiError(
            f"`assets.yaml` invalide dans {theme_dir} : {exc}",
            ExitCode.VALIDATION_ERROR,
            details={"file": str(assets_path)},
        ) from exc

    asset_map = {entry.asset_id: entry for entry in assets_file.assets}
    occluded_items: list[tuple[str, str, list[OcclusionBox]]] = []

    cards_path = theme_dir / "flashcards.yaml"
    if cards_path.is_file():
        try:
            cards_file = FlashcardsFile.model_validate(load_yaml(cards_path))
        except Exception as exc:
            if isinstance(exc, OsaraiError):
                raise
            raise OsaraiError(
                f"`flashcards.yaml` invalide dans {theme_dir} : {exc}",
                ExitCode.VALIDATION_ERROR,
                details={"file": str(cards_path)},
            ) from exc

        for card in cards_file.cards:
            if card.type == "basic" and card.asset_role == "front_occluded" and card.asset_id:
                if not card.id:
                    raise OsaraiError(
                        "Exécutez `uv run osarai assign-ids` avant `preview-occlusions`.",
                        ExitCode.VALIDATION_ERROR,
                        details={"file": str(cards_path)},
                    )
                occluded_items.append((card.id, card.asset_id, card.occlusions))

    quiz_path = theme_dir / "quiz.yaml"
    if quiz_path.is_file():
        try:
            quiz_file = QuizFile.model_validate(load_yaml(quiz_path))
        except Exception as exc:
            if isinstance(exc, OsaraiError):
                raise
            raise OsaraiError(
                f"`quiz.yaml` invalide dans {theme_dir} : {exc}",
                ExitCode.VALIDATION_ERROR,
                details={"file": str(quiz_path)},
            ) from exc

        for question in quiz_file.questions:
            if question.asset_role == "front_occluded" and question.asset_id:
                if not question.id:
                    raise OsaraiError(
                        "Exécutez `uv run osarai assign-ids` avant `preview-occlusions`.",
                        ExitCode.VALIDATION_ERROR,
                        details={"file": str(quiz_path)},
                    )
                occluded_items.append((question.id, question.asset_id, question.occlusions))

    if item_id is not None:
        base_item_id = item_id.split("#", 1)[0].strip()
        occluded_items = [it for it in occluded_items if it[0] == base_item_id]
        if not occluded_items:
            raise OsaraiError(
                f"Aucun élément occulté trouvé pour `item_id={item_id!r}` dans {theme_dir}.",
                ExitCode.VALIDATION_ERROR,
                details={"item_id": item_id, "theme_dir": str(theme_dir)},
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    generated_paths: list[Path] = []

    for elem_id, asset_id, boxes in occluded_items:
        asset_entry = asset_map.get(asset_id)
        if asset_entry is None:
            raise OsaraiError(
                f"`asset_id={asset_id!r}` introuvable dans `assets.yaml` pour `{elem_id}`.",
                ExitCode.VALIDATION_ERROR,
                details={"item_id": elem_id, "asset_id": asset_id},
            )
        img_path = theme_dir / "assets" / asset_entry.filename
        if not img_path.is_file():
            raise OsaraiError(
                f"Fichier image manquant : {img_path}",
                ExitCode.VALIDATION_ERROR,
                details={"file": str(img_path)},
            )

        with Image.open(img_path) as src_img:
            base_rgba = _compose_on_white(src_img)

        rendered_full = _draw_occlusion_boxes(base_rgba, boxes)
        full_path = out_dir / f"{elem_id}--full.png"
        rendered_full.save(full_path, format="PNG")
        generated_paths.append(full_path)

        src_w, src_h = base_rgba.size
        target_w = min(src_w, MOBILE_PREVIEW_WIDTH)
        mobile_h = max(1, round(src_h * (target_w / src_w)))
        resized_base = (
            base_rgba
            if (target_w, mobile_h) == (src_w, src_h)
            else base_rgba.resize((target_w, mobile_h), Image.Resampling.LANCZOS)
        )
        rendered_mobile = _draw_occlusion_boxes(resized_base, boxes)
        mobile_path = out_dir / f"{elem_id}--mobile-800w.png"
        rendered_mobile.save(mobile_path, format="PNG")
        generated_paths.append(mobile_path)

        first_pointer = next((b for b in boxes if b.role == "pointer"), None)
        if first_pointer is not None:
            rendered_zoom = _crop_pointer_zoom(rendered_full, first_pointer)
            zoom_path = out_dir / f"{elem_id}--zoom.png"
            rendered_zoom.save(zoom_path, format="PNG")
            generated_paths.append(zoom_path)

    return generated_paths
