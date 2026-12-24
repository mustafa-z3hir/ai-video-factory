"""
AI Video Factory V2 — Multi-Channel Viral Shorts & Documentary Engine
100% Free stack: Edge-TTS + Pillow (Word-by-Word Karaoke Highlight) + FFmpeg
"""
import argparse
import asyncio
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).parent.resolve()
FPS = 30

FORMATS = {
    "16x9": (1280, 720),
    "9x16": (1080, 1920),
}


def get_ffmpeg() -> str:
    sys_ffmpeg = shutil.which("ffmpeg")
    if sys_ffmpeg:
        return sys_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str], label: str = "ffmpeg") -> None:
    cmd = [get_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"[{label}] FFmpeg failed:\n{res.stderr}\nCMD: {' '.join(cmd)}")


def probe_duration(media_path: Path) -> float:
    cmd = [get_ffmpeg(), "-i", str(media_path)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 4.0


def load_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        r"C:\Windows\Fonts\verdanab.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


async def synthesize_scene_audio(
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    out_mp3: Path,
    retries: int = 4,
) -> tuple[float, list[dict[str, Any]]]:
    """Generate speech audio and word-level timestamps using Edge-TTS (with retry)."""
    word_events: list[dict[str, Any]] = []
    last_err: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            word_events = []
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            with open(out_mp3, "wb") as audio_file:
                async for chunk in communicate.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        audio_file.write(chunk["data"])
                    elif ctype == "WordBoundary":
                        start_sec = chunk["offset"] / 10_000_000.0
                        dur_sec = chunk["duration"] / 10_000_000.0
                        word_events.append(
                            {
                                "text": chunk["text"],
                                "start": start_sec,
                                "end": start_sec + dur_sec,
                            }
                        )
            last_err = None
            break
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                await asyncio.sleep(2.0 * attempt)

    if last_err is not None:
        raise last_err

    duration = probe_duration(out_mp3)

    if not word_events:
        words = text.split()
        if words:
            step = duration / len(words)
            for i, w in enumerate(words):
                word_events.append(
                    {"text": w, "start": i * step, "end": (i + 1) * step}
                )

    return duration, word_events


def build_karaoke_events(
    word_events: list[dict[str, Any]], max_words: int = 3
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Build:
    1) karaoke_frames: one entry per spoken word, carrying the full 2-3 word phrase
       and the active word index to highlight in bright yellow.
    2) srt_chunks: phrase-level chunks for .srt export.
    """
    phrases: list[list[dict[str, Any]]] = []
    buf: list[dict[str, Any]] = []

    for ev in word_events:
        buf.append(ev)
        ends_sentence = ev["text"].endswith((".", "!", "?", ";", ":"))
        if len(buf) >= max_words or ends_sentence:
            phrases.append(buf)
            buf = []
    if buf:
        phrases.append(buf)

    karaoke_frames: list[dict[str, Any]] = []
    srt_chunks: list[dict[str, Any]] = []

    for phrase in phrases:
        words = [w["text"] for w in phrase]
        srt_chunks.append(
            {
                "text": " ".join(words),
                "start": phrase[0]["start"],
                "end": phrase[-1]["end"],
            }
        )
        for idx, w in enumerate(phrase):
            karaoke_frames.append(
                {
                    "words": words,
                    "active_idx": idx,
                    "start": w["start"],
                    "end": w["end"],
                }
            )

    # Close tiny gaps so captions stay continuously crisp without flickering
    for i in range(len(karaoke_frames) - 1):
        if karaoke_frames[i + 1]["start"] - karaoke_frames[i]["end"] < 0.30:
            karaoke_frames[i]["end"] = karaoke_frames[i + 1]["start"]

    return karaoke_frames, srt_chunks


def render_karaoke_png(
    words: list[str],
    active_idx: int,
    width: int,
    height: int,
    font_size: int,
    out_png: Path,
    text_color: str = "#FFFFFF",
    highlight_color: str = "#FFD166",
    outline_color: str = "#000000",
    is_vertical: bool = True,
) -> None:
    """Render viral Shorts karaoke caption with active word highlighted in yellow."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_font(font_size)
    stroke_w = max(4, font_size // 10)
    space_w = int(font_size * 0.30)

    # Wrap words into 1 or 2 lines if needed
    max_text_w = int(width * (0.86 if is_vertical else 0.78))
    lines: list[list[tuple[int, str]]] = []
    cur_line: list[tuple[int, str]] = []
    cur_w = 0

    for idx, word in enumerate(words):
        bbox = draw.textbbox((0, 0), word, font=font, stroke_width=stroke_w)
        ww = bbox[2] - bbox[0]
        added = ww if not cur_line else space_w + ww
        if cur_w + added <= max_text_w or not cur_line:
            cur_line.append((idx, word))
            cur_w += added
        else:
            lines.append(cur_line)
            cur_line = [(idx, word)]
            cur_w = ww
    if cur_line:
        lines.append(cur_line)

    # Measure each line
    line_metrics = []
    for line in lines:
        widths = []
        max_h = 0
        for _, w in line:
            bb = draw.textbbox((0, 0), w, font=font, stroke_width=stroke_w)
            widths.append(bb[2] - bb[0])
            max_h = max(max_h, bb[3] - bb[1])
        total_lw = sum(widths) + space_w * max(0, len(line) - 1)
        line_metrics.append((line, widths, total_lw, max_h))

    line_spacing = int(font_size * 0.28)
    total_h = sum(m[3] for m in line_metrics) + line_spacing * max(0, len(line_metrics) - 1)
    max_lw = max((m[2] for m in line_metrics), default=0)

    if is_vertical:
        y_start = int(height * 0.67) - total_h // 2
    else:
        y_start = int(height * 0.84) - total_h // 2

    # Sleek dark pill backdrop
    pad_x = int(font_size * 0.50)
    pad_y = int(font_size * 0.32)
    draw.rounded_rectangle(
        [
            (width - max_lw) // 2 - pad_x,
            y_start - pad_y,
            (width + max_lw) // 2 + pad_x,
            y_start + total_h + pad_y,
        ],
        radius=int(font_size * 0.35),
        fill=(0, 0, 0, 150),
    )

    y = y_start
    for line, widths, total_lw, lh in line_metrics:
        x = (width - total_lw) // 2
        for (idx, word), ww in zip(line, widths):
            color = highlight_color if idx == active_idx else text_color
            draw.text(
                (x, y),
                word,
                font=font,
                fill=color,
                stroke_width=stroke_w,
                stroke_fill=outline_color,
            )
            x += ww + space_w
        y += lh + line_spacing

    img.save(out_png, "PNG")


def prepare_scene_image(src_image: Path, target_w: int, target_h: int, out_jpg: Path) -> None:
    with Image.open(src_image) as im:
        im = im.convert("RGB")
        src_w, src_h = im.size
        target_ratio = target_w / target_h
        src_ratio = src_w / src_h

        if src_ratio > target_ratio:
            new_w = int(src_h * target_ratio)
            left = (src_w - new_w) // 2
            im = im.crop((left, 0, left + new_w, src_h))
        else:
            new_h = int(src_w / target_ratio)
            top = (src_h - new_h) // 2
            im = im.crop((0, top, src_w, top + new_h))

        canvas_w = int(target_w * 1.16)
        canvas_h = int(target_h * 1.16)
        im = im.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
        im.save(out_jpg, "JPEG", quality=95)


def ken_burns_filter(motion: str, frames: int, target_w: int, target_h: int) -> str:
    f = max(1, frames)
    if motion == "zoom_out":
        z = f"1.14-0.14*(on/{f})"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z = "1.12"
        x = f"(iw-iw/zoom)*(on/{f})"
        y = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z = "1.12"
        x = f"(iw-iw/zoom)*(1-on/{f})"
        y = "ih/2-(ih/zoom/2)"
    else:
        z = f"1.00+0.14*(on/{f})"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"

    return (
        f"zoompan=z='{z}':x='{x}':y='{y}':d={f}:s={target_w}x{target_h}:fps={FPS},"
        f"vignette=PI/5,eq=contrast=1.06:saturation=1.08"
    )


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render_scene_clip(
    image_path: Path,
    audio_path: Path,
    duration: float,
    motion: str,
    karaoke_frames: list[dict[str, Any]],
    width: int,
    height: int,
    font_size: int,
    text_color: str,
    highlight_color: str,
    outline_color: str,
    work_dir: Path,
    scene_id: str,
    sfx_path: Path | None = None,
    padding_sec: float = 0.08,
) -> Path:
    clip_dur = duration + padding_sec
    frames = int(math.ceil(clip_dur * FPS))
    is_vertical = height > width

    prepped_img = work_dir / f"{scene_id}_prep.jpg"
    prepare_scene_image(image_path, width, height, prepped_img)

    sub_pngs: list[tuple[Path, float, float]] = []
    for idx, kf in enumerate(karaoke_frames):
        png_path = work_dir / f"{scene_id}_k_{idx:03d}.png"
        render_karaoke_png(
            words=kf["words"],
            active_idx=kf["active_idx"],
            width=width,
            height=height,
            font_size=font_size,
            out_png=png_path,
            text_color=text_color,
            highlight_color=highlight_color,
            outline_color=outline_color,
            is_vertical=is_vertical,
        )
        sub_pngs.append((png_path, kf["start"], kf["end"]))

    inputs = ["-i", str(prepped_img), "-i", str(audio_path)]
    sfx_idx = None
    if sfx_path and sfx_path.exists():
        sfx_idx = 2
        inputs.extend(["-i", str(sfx_path)])

    sub_start_idx = 3 if sfx_idx is not None else 2
    for png_path, _, _ in sub_pngs:
        inputs.extend(["-i", str(png_path)])

    filter_parts = [f"[0:v]{ken_burns_filter(motion, frames, width, height)}[v0]"]
    prev_label = "v0"

    for i, (_, start_s, end_s) in enumerate(sub_pngs):
        in_idx = sub_start_idx + i
        next_label = f"v{i + 1}"
        filter_parts.append(
            f"[{prev_label}][{in_idx}:v]overlay=0:0:enable='between(t,{start_s:.3f},{end_s:.3f})'[{next_label}]"
        )
        prev_label = next_label

    if sfx_idx is not None:
        filter_parts.append(
            f"[1:a]apad=pad_dur={padding_sec:.2f}[va];"
            f"[{sfx_idx}:a]volume=0.22[sfx];"
            f"[va][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
        )
    else:
        filter_parts.append(f"[1:a]apad=pad_dur={padding_sec:.2f}[aout]")

    out_clip = work_dir / f"{scene_id}.mp4"
    run_ffmpeg(
        [
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            f"[{prev_label}]",
            "-map",
            "[aout]",
            "-t",
            f"{clip_dur:.3f}",
            "-r",
            str(FPS),
            "-c:v",
            "libx264",
            "-preset",
            "faster",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            str(out_clip),
        ],
        label=f"scene:{scene_id}",
    )
    return out_clip


def write_metadata(
    episode: dict[str, Any],
    channel: dict[str, Any],
    fmt: str,
    out_txt: Path,
) -> None:
    lang = channel["language"]
    title = episode["title"][lang]
    desc = episode["description"][lang]
    tags = episode.get("tags", {}).get(lang, [])
    hashtags = " ".join(channel.get("default_hashtags", []))
    is_shorts = fmt == "9x16"

    content = (
        f"CHANNEL: {channel['name']} ({lang.upper()})\n"
        f"FORMAT: {fmt} ({'YouTube Shorts / TikTok / Reels' if is_shorts else 'YouTube Standard 16:9'})\n"
        f"{'=' * 60}\n\n"
        f"TITLE:\n{title}\n\n"
        f"DESCRIPTION:\n{desc}\n\n{hashtags}\n\n"
        f"TAGS:\n{', '.join(tags)}\n\n"
        f"YOUTUBE STUDIO REMINDER:\n"
        f"- Mark 'Altered or synthetic content' -> YES when uploading.\n"
    )
    out_txt.write_text(content, encoding="utf-8")


async def build_video(episode_dir: Path, channel_path: Path, fmt: str) -> Path:
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    channel = json.loads(channel_path.read_text(encoding="utf-8"))

    lang = channel["language"]
    width, height = FORMATS[fmt]
    is_shorts = fmt == "9x16"
    sub_cfg = channel.get("subtitle", {})
    font_size = sub_cfg.get("font_size_9x16" if is_shorts else "font_size_16x9", 62 if is_shorts else 48)
    max_words = sub_cfg.get("max_words_per_line", 3 if is_shorts else 5)
    text_color = sub_cfg.get("text_color", "#FFFFFF")
    highlight_color = sub_cfg.get("highlight_color", "#FFD166")
    outline_color = sub_cfg.get("outline_color", "#000000")
    padding_sec = 0.08 if is_shorts else 0.25

    sfx_path = ROOT_DIR / "assets" / "sfx" / "whoosh_boom.wav"
    if not sfx_path.exists():
        sfx_path = None

    out_dir = ROOT_DIR / "output" / episode["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{episode['id']}_{channel['id']}_{fmt}.mp4"
    out_srt = out_dir / f"{episode['id']}_{channel['id']}_{fmt}.srt"
    out_meta = out_dir / f"{episode['id']}_{channel['id']}_{fmt}_metadata.txt"

    print(f"\n>>> Building [{channel['id']}] ({lang.upper()}) | {fmt} -> {out_mp4.name}", flush=True)

    srt_entries: list[str] = []
    srt_counter = 1
    timeline_offset = 0.0

    with tempfile.TemporaryDirectory(prefix="aivf_") as tmp:
        work_dir = Path(tmp)
        scene_clips: list[Path] = []

        for idx, scene in enumerate(episode["scenes"]):
            sid = scene["id"]
            img_path = episode_dir / scene["image"]
            if not img_path.exists():
                raise FileNotFoundError(f"Missing scene image: {img_path}")

            narration = scene["narration"][lang]
            audio_mp3 = work_dir / f"{sid}_{lang}.mp3"

            print(f"  - [{sid}] Synthesizing ({channel['voice']})...", flush=True)
            dur, word_events = await synthesize_scene_audio(
                text=narration,
                voice=channel["voice"],
                rate=channel.get("voice_rate", "+8%" if is_shorts else "-2%"),
                pitch=channel.get("voice_pitch", "-2Hz"),
                out_mp3=audio_mp3,
            )
            karaoke_frames, srt_chunks = build_karaoke_events(word_events, max_words=max_words)

            for ch in srt_chunks:
                s_t = format_srt_time(timeline_offset + ch["start"])
                e_t = format_srt_time(timeline_offset + ch["end"])
                srt_entries.append(f"{srt_counter}\n{s_t} --> {e_t}\n{ch['text']}\n")
                srt_counter += 1

            print(f"  - [{sid}] Rendering {dur + padding_sec:.1f}s ({scene.get('motion', 'zoom_in')})...", flush=True)
            clip = render_scene_clip(
                image_path=img_path,
                audio_path=audio_mp3,
                duration=dur,
                motion=scene.get("motion", "zoom_in"),
                karaoke_frames=karaoke_frames,
                width=width,
                height=height,
                font_size=font_size,
                text_color=text_color,
                highlight_color=highlight_color,
                outline_color=outline_color,
                work_dir=work_dir,
                scene_id=sid,
                sfx_path=sfx_path if idx > 0 else None,
                padding_sec=padding_sec,
            )
            scene_clips.append(clip)
            timeline_offset += dur + padding_sec

        concat_list = work_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{c.as_posix()}'" for c in scene_clips),
            encoding="utf-8",
        )
        merged_mp4 = work_dir / "merged.mp4"
        run_ffmpeg(
            ["-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(merged_mp4)],
            label="concat",
        )

        music_rel = channel.get("music")
        music_path = (ROOT_DIR / music_rel) if music_rel else None
        if music_path and music_path.exists():
            total_dur = probe_duration(merged_mp4)
            fade_out_start = max(0.0, total_dur - 1.5)
            vol = float(channel.get("music_volume", 0.16))
            print(f"  - Mixing ambient music ({music_path.name} @ {int(vol * 100)}%)...", flush=True)
            run_ffmpeg(
                [
                    "-i",
                    str(merged_mp4),
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(music_path),
                    "-filter_complex",
                    (
                        f"[1:a]atrim=0:{total_dur:.3f},volume={vol:.3f},"
                        f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.3f}:d=1.5[bg];"
                        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
                    ),
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-movflags",
                    "+faststart",
                    str(out_mp4),
                ],
                label="mix_music",
            )
        else:
            shutil.copy2(merged_mp4, out_mp4)

    out_srt.write_text("\n".join(srt_entries), encoding="utf-8")
    write_metadata(episode, channel, fmt, out_meta)
    print(f"  OK -> {out_mp4}", flush=True)
    return out_mp4


async def main() -> None:
    parser = argparse.ArgumentParser(description="AI Video Factory V2")
    parser.add_argument("--episode", required=True, help="Path to episode directory")
    parser.add_argument("--channel", help="Path to channel JSON profile")
    parser.add_argument("--format", choices=["16x9", "9x16", "both"], default="9x16")
    parser.add_argument("--all", action="store_true", help="Render for both EN and TR channels")
    args = parser.parse_args()

    ep_dir = Path(args.episode).resolve()
    fmts = ["9x16", "16x9"] if args.format == "both" else [args.format]

    if args.all:
        channel_paths = [
            ROOT_DIR / "channels" / "history_en.json",
            ROOT_DIR / "channels" / "history_tr.json",
        ]
    elif args.channel:
        channel_paths = [Path(args.channel).resolve()]
    else:
        raise SystemExit("Provide either --channel <path> or --all")

    for ch_path in channel_paths:
        for fmt in fmts:
            await build_video(ep_dir, ch_path, fmt)


if __name__ == "__main__":
    asyncio.run(main())
