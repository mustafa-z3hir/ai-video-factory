"""Fetch public-domain historical images from Wikimedia Commons API for documentary scenes."""
import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image, ImageEnhance


def fetch_commons_image(query: str, out_path: Path, index: int = 0) -> bool:
    headers = {"User-Agent": "AIVideoFactory/2.0 (documentary educational tool)"}
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": "6",
            "gsrlimit": "10",
            "prop": "imageinfo",
            "iiprop": "url|size|mime",
            "iiurlwidth": "1200",
            "format": "json",
        }
    )
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    pages = list(data.get("query", {}).get("pages", {}).values())
    candidates = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        img_url = info.get("thumburl") or info.get("url")
        mime = info.get("mime", "")
        if img_url and ("jpeg" in mime or "png" in mime):
            candidates.append(img_url)

    if not candidates:
        print(f"No Commons results for: {query}", flush=True)
        return False

    chosen = candidates[min(index, len(candidates) - 1)]
    img_req = urllib.request.Request(chosen, headers=headers)
    with urllib.request.urlopen(img_req, timeout=30) as r:
        raw = r.read()

    im = Image.open(io.BytesIO(raw)).convert("RGB")
    # Apply subtle moody documentary color grade so archival photos blend with AI artwork
    im = ImageEnhance.Contrast(im).enhance(1.15)
    im = ImageEnhance.Brightness(im).enhance(0.88)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, "JPEG", quality=93)
    print(f"OK ({out_path.stat().st_size // 1024} KB) <- {query} -> {out_path.name}", flush=True)
    return True


if __name__ == "__main__":
    tasks = [
        # Dyatlov remaining 2
        ("Dyatlov Pass expedition tent snow 1959", "episodes/ep02_dyatlov_pass/images/scene_05.jpg", 0),
        ("Ural mountains winter snow night forest", "episodes/ep02_dyatlov_pass/images/scene_06.jpg", 0),
        # Voynich remaining 4 (REAL 1400s Voynich Manuscript scans!)
        ("Voynich Manuscript botanical plant", "episodes/ep03_voynich_book/images/scene_03.jpg", 0),
        ("Voynich Manuscript astronomical zodiac", "episodes/ep03_voynich_book/images/scene_04.jpg", 0),
        ("Voynich Manuscript balneological", "episodes/ep03_voynich_book/images/scene_05.jpg", 0),
        ("Beinecke Rare Book Manuscript Library Yale", "episodes/ep03_voynich_book/images/scene_06.jpg", 0),
        # Mary Celeste remaining 3
        ("Mary Celeste ship 1872", "episodes/ep04_mary_celeste/images/scene_04.jpg", 0),
        ("wooden sailing ship barrels cargo hold", "episodes/ep04_mary_celeste/images/scene_05.jpg", 0),
        ("stormy dark Atlantic ocean waves", "episodes/ep04_mary_celeste/images/scene_06.jpg", 0),
    ]
    root = Path(__file__).parent
    for q, rel, idx in tasks:
        try:
            fetch_commons_image(q, root / rel, idx)
        except Exception as e:
            print(f"ERR {rel}: {e}", flush=True)
