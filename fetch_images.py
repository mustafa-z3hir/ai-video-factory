"""Free AI image fetcher using Pollinations.ai (Flux) for unlimited $0 scene artwork."""
import io
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image


def download_pollinations(
    prompt: str,
    out_path: Path,
    width: int = 768,
    height: int = 1396,
    seed: int = 42,
) -> bool:
    encoded = urllib.parse.quote(prompt, safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={seed}&model=flux"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    out_path.parent.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
                if len(data) > 15_000:
                    im = Image.open(io.BytesIO(data)).convert("RGB")
                    # Trim bottom 56px margin so generated frames stay completely clean
                    w, h = im.size
                    if h > 200:
                        im = im.crop((0, 0, w, h - 56))
                    im.save(out_path, "JPEG", quality=94)
                    print(f"OK ({out_path.stat().st_size // 1024} KB) -> {out_path}", flush=True)
                    return True
        except Exception as exc:
            print(f"Attempt {attempt} failed for {out_path.name}: {exc}", flush=True)
            time.sleep(3 * attempt)
    return False


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python fetch_images.py <output.jpg> <prompt> [seed]")
        sys.exit(1)
    out = Path(sys.argv[1])
    prompt = sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42
    ok = download_pollinations(prompt, out, seed=seed)
    sys.exit(0 if ok else 1)
