"""Render the widescreen Deckva edit, previews and H.264/AAC master."""
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from PIL import Image
from graphics import ROOT, sk
from imageio_ffmpeg import get_ffmpeg_exe
from scenes import W, H, draw
from timing import SECONDS

FPS = 60
WORK = ROOT / ".work" / "wide"
MOVIE = ROOT / "Deckva.mp4"


def frame(t):
    surface = sk.Surface(W, H)
    draw(surface.getCanvas(), t)
    return surface.makeImageSnapshot()


def sheet(name, times, columns, width):
    height = width*9//16
    page = Image.new("RGB", (columns*width, height*((len(times)+columns-1)//columns)))
    for i, t in enumerate(times):
        im = Image.frombytes("RGB", (W, H), frame(t).tobytes(), "raw", "BGRX")
        page.paste(im.resize((width, height), Image.Resampling.LANCZOS),
                   (i % columns*width, i//columns*height))
    page.save(ROOT/name, quality=95)


def proof():
    sheet("intro.jpg", [1.55, 2.42, 3.35, 3.85], 2, 640)
    sheet("frames.jpg", [.23, .88, 1.55, 3.3, 4.18, 4.66, 5.66, 6.8,
                         7.45, 8.11, 8.8, 9.86, 10.72, 11.45, 12.8, 13.46,
                         14.04, 14.56, 15.53, 16.6, 17.95, 18.95, 19.97, 20.97,
                         21.89, 22.99, 23.94, 24.84, 25.33, 26.42, 27.62, 29.46],
          4, 384)


def segment(second):
    part = WORK / f"{second:02}.mp4"
    args = [get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-s", f"{W}x{H}", "-pix_fmt", "bgra", "-r", str(FPS),
            "-i", "pipe:0", "-filter_threads", "1",
            "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
            "-color_trc", "bt709", "-color_primaries", "bt709", "-c:v", "libx264",
            "-crf", "15", "-preset", "veryfast", "-threads", "2", str(part)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as ff:
        for i in range(FPS):
            ff.stdin.write(frame(second+i/FPS).tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("Video encoder failed")
    part.replace(WORK / f"ready-{second:02}.mp4")
    return second


def render():
    WORK.mkdir(parents=True, exist_ok=True)
    parts = [WORK / f"ready-{i:02}.mp4" for i in range(SECONDS)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(segment, i) for i, part in enumerate(parts)
                 if "--resume" not in sys.argv or not part.exists()]
        for f in as_completed(tasks):
            print(f"Encoded second {f.result()+1}/{SECONDS}", flush=True)
    timeline = WORK / "frames.txt"
    timeline.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="ascii")
    master = WORK / "master.mp4"
    subprocess.run([get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-i", str(timeline), "-i", str(ROOT/"Side-A.wav"),
                    "-c:v", "copy", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "256k",
                    "-metadata", "title=Deckva | Still a 5K", str(master)], check=True)
    master.replace(MOVIE)


if __name__ == "__main__":
    if "--proof" in sys.argv:
        proof()
    else:
        render()
