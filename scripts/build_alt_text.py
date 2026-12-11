#!/usr/bin/env python3
"""
Give content images real alt text; mark decorative images as decorative.

    python3 scripts/build_alt_text.py            # apply
    python3 scripts/build_alt_text.py --check    # fail if stale

The template shipped with alt="" on every single image. The fix is NOT to
put text on all of them: for purely decorative images (arrows, menu glyphs,
the background "stones", quote marks) an empty alt is the correct choice,
because it tells a screen reader to skip them. Filling those in makes the
page noisier to listen to, not more accessible.

So this splits the images in two:
  - decorative -> keep alt="", add aria-hidden="true" so they are skipped
  - content    -> a real description, from the data files where we have one

Anything not recognised is reported rather than guessed at.

It also marks below-the-fold images loading="lazy" (see ABOVE_FOLD).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Filename fragments that identify purely decorative artwork.
DECORATIVE = (
    "arrow-up", "menu-icon", "logo-icon", "stones-", "quotes-", "floated-icon",
    "zoom-icon", "video-icon", "phone-call", "location.svg", "team-icon",
    "pattern-", "bg-", "shape-", "dots", "curve", "separator", "line-",
    "why-image", "buy-", "map-icon", "loc-hover", "email-1", "duration.svg",
    "speedometer", "team-group", "hill.svg", "campings", "toilet", "kitchen-tool",
    "lights", "smoking", "wifi-signal", "share-icon", "review-icon", "heart-icon",
    "phone-1", "quote-icon", "about-icon-", "about-stone-", "about-vector-",
    "f-icon-", "hills-image", "icon-1", "icon-2", "icon-3", "icon-4", "icon-5",
    "icon-6", "newsletter-image", "signature-",
)

# Descriptions for recurring content imagery.
CONTENT = {
    "gallery/attabad-lake": "Turquoise Attabad Lake below a rocky landslide ridge",
    "gallery/naltar-skier": "A skier carving through spray on the slopes at Naltar",
    "gallery/hussaini-bridge": "A visitor in a life jacket on the Hussaini suspension bridge",
    "gallery/hopper-glacier": "The Hopper glacier seen from the trail above Nagar",
    "gallery/blossom-season": "A blossoming tree above stone terraces in spring",
    "gallery/phander-valley": "River and pine forest in the Phander valley",
    "gallery/k2-from-baltoro": "K2 rising above the Baltoro glacier",
    "gallery/batura-glacier": "The Batura glacier winding through the Karakoram",
    "gallery/batura-meadow": "Stone huts on a meadow beside the Batura glacier",
    "gallery/sheosar-lake": "Mountains reflected in Sheosar Lake on the Deosai plains",
    "gallery/fairy-meadows-camp": "Camping among pines at Fairy Meadows",
    "gallery/shimshal-camp": "Tents on the high pastures of the Shimshal pass",
    "news-": "Hunzoria journal article",
    "post-thumb-": "Journal article thumbnail",
    "testi-thumb-": "Hunzoria traveller",
    "rev-thumb-": "Hunzoria traveller",
    "author-": "Article author",
    "team-": "Hunzoria guide",
    "gallery-": "Mountain scenery in Gilgit-Baltistan",
    "tour-": "Trip in Gilgit-Baltistan",
    "activity-": "Day activity in Gilgit-Baltistan",
    "f-image-": "Trekking in the Karakoram",
    "trek-": "Trekking in the Karakoram",
    "dest-": "Destination in Gilgit-Baltistan",
    "banner-": "Mountain landscape in Gilgit-Baltistan",
    "image-": "Mountain landscape in Gilgit-Baltistan",
    "404-": "Page not found illustration",
    "world-map": "Map of Hunzoria trip destinations",
    "europe-map": "Regional map",
    "asia-map": "Regional map",
    "north-america-map": "Regional map",
    "new-logo-web.webp": "Hunzoria",
    "hiker-cutout.webp": "Hiker with a backpack and trekking poles climbing uphill",
    "sponsor-": "Partner logo",
    "about-thumb-": "Hunzoria guides in the mountains",
    "about-best-travel": "Two skiers with their gear on a snowfield below snow-capped peaks",
}

IMG = re.compile(r'<img\b[^>]*>')

# Images visible the moment a page opens. These load immediately; everything
# else gets loading="lazy" so the browser only fetches it when the visitor
# scrolls near it.
ABOVE_FOLD = ("new-logo-web.webp", "menu-icon", "main-slider/", "hiker-cutout")


_SIZE_CACHE: dict = {}


def image_size(src_path: str) -> tuple[int, int] | None:
    """Intrinsic (width, height) of a local image, or None if unknown."""
    if src_path in _SIZE_CACHE:
        return _SIZE_CACHE[src_path]
    path = ROOT / src_path
    size = None
    if path.is_file():
        if path.suffix.lower() == ".svg":
            head = path.read_text(encoding="utf-8", errors="ignore")[:4000]
            root = re.search(r"<svg\b[^>]*>", head)
            if root:
                w = re.search(r'\swidth="([\d.]+)(?:px)?"', root.group(0))
                h = re.search(r'\sheight="([\d.]+)(?:px)?"', root.group(0))
                vb = re.search(r'viewBox="[\d.\-]+[ ,]+[\d.\-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', root.group(0))
                if w and h:
                    size = (round(float(w.group(1))), round(float(h.group(1))))
                elif vb:
                    size = (round(float(vb.group(1))), round(float(vb.group(2))))
        else:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    size = im.size
            except Exception:
                size = None
    _SIZE_CACHE[src_path] = size
    return size


def add_lazy(tag: str) -> str:
    """Lazy-load below-the-fold images and reserve their space.

    width/height match the file's own size, so with the theme's global
    `img { max-width: 100%; height: auto }` they change nothing visually -
    they only let the browser hold the right amount of room before the
    image arrives, so the page doesn't jump while scrolling.
    """
    m = re.search(r'src="([^"]*)"', tag)
    if not m:
        return tag
    src_path = m.group(1)
    if any(frag in src_path for frag in ABOVE_FOLD):
        return tag
    if "loading=" not in tag:
        tag = tag.replace("<img", '<img loading="lazy" decoding="async"', 1)
    if "width=" not in tag and "height=" not in tag:
        size = image_size(src_path)
        if size and size[0] > 0 and size[1] > 0:
            tag = tag.replace("<img", f'<img width="{size[0]}" height="{size[1]}"', 1)
    return tag


def describe(src_path: str) -> str | None:
    name = src_path.rsplit("/", 1)[-1]
    for frag in DECORATIVE:
        if frag in name:
            return None  # decorative
    for frag, text in CONTENT.items():
        if name.startswith(frag) or frag in name:
            return text
    return ""  # unknown - reported


def fix_tag(tag: str, unknown: set) -> str:
    m = re.search(r'src="([^"]*)"', tag)
    if not m:
        return tag
    src_path = m.group(1)

    existing = re.search(r'alt="([^"]*)"', tag)
    if existing and existing.group(1).strip():
        return tag  # already described - leave it alone

    desc = describe(src_path)

    if desc is None:
        # Decorative: empty alt is correct; make it explicit to assistive tech.
        if 'alt="' not in tag:
            tag = tag.replace("<img", '<img alt=""', 1)
        if "aria-hidden" not in tag:
            tag = tag.replace("<img", '<img aria-hidden="true"', 1)
        return tag

    if desc == "":
        unknown.add(src_path)
        return tag

    if 'alt="' in tag:
        tag = re.sub(r'alt="[^"]*"', f'alt="{desc}"', tag, count=1)
    else:
        tag = tag.replace("<img", f'<img alt="{desc}"', 1)
    return tag


def main() -> int:
    check_only = "--check" in sys.argv
    unknown: set = set()
    stale = []

    for path in sorted(ROOT.glob("*.html")):
        src = path.read_text(encoding="utf-8")
        updated = IMG.sub(lambda m: add_lazy(fix_tag(m.group(0), unknown)), src)
        if updated != src:
            stale.append(path.name)
            if not check_only:
                path.write_text(updated, encoding="utf-8")

    print(f"{'would update' if check_only else 'updated'}: {len(stale)} pages")
    if unknown:
        print("\nUnrecognised images (add a rule to CONTENT or DECORATIVE):")
        for u in sorted(unknown):
            print("  -", u)
    return 1 if (check_only and stale) else 0


if __name__ == "__main__":
    raise SystemExit(main())
