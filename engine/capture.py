"""Save a recorded FORMA experiment, including its live WebGL viewport and UI.

python capture.py http://127.0.0.1:8000/ experiment.mp4
python capture.py http://127.0.0.1:8000/ lineage.mp4 --generations 0 -2 -1 --seconds 5

Needs Python Playwright, local Chrome or Chromium, and FFmpeg with libx264.
--seconds sets the output length per generation. The full recorded interval
is sampled evenly, including both endpoints. No pose or image is synthesized.
"""
import argparse
import base64
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from playwright.sync_api import Error, sync_playwright


def encoder():
    local = Path(__file__).resolve().parent / 'work' / 'movie_env' / 'imageio_ffmpeg' / 'binaries'
    candidates = [os.getenv('FFMPEG_BINARY'), shutil.which('ffmpeg'), *local.glob('ffmpeg*.exe')]
    for path in filter(None, candidates):
        check = subprocess.run([str(path), '-hide_banner', '-encoders'],
                               capture_output=True, timeout=15)
        if check.returncode == 0 and b' libx264 ' in check.stdout:
            return str(path)
    raise RuntimeError('FFmpeg with libx264 required. Set FFMPEG_BINARY to the executable.')


def launch(playwright, width, height):
    failures = []
    for channel in ('chrome', 'chromium', None):
        browser = None
        try:
            browser = playwright.chromium.launch(channel=channel, headless=True,
                                                  args=['--enable-gpu', '--enable-webgl'])
            page = browser.new_page(viewport={'width': width, 'height': height},
                                    device_scale_factor=1)
            gpu = page.evaluate("""() => {
                const gl = document.createElement('canvas').getContext('webgl2');
                if (!gl) return null;
                const ext = gl.getExtension('WEBGL_debug_renderer_info');
                return gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
            }""")
            if gpu:
                print(f'Chrome {browser.version}, {gpu}', flush=True)
                return browser, page
            failures.append('WebGL 2 unavailable')
        except Error as error:
            failures.append(str(error).splitlines()[0])
        if browser:
            browser.close()
    raise RuntimeError('No WebGL 2 browser: ' + ', '.join(failures))


def frame(page, generation, seconds):
    return page.evaluate("""async ([index,t]) => {
        const {duration} = await window.recordFrame(index,t);
        if (!Number.isFinite(duration) || duration <= 0) throw Error('Invalid recording duration');
        return duration;
    }""", [generation, seconds])


def capture_frames(page, sink, args):
    client = page.context.new_cdp_session(page)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(args.url, wait_until='domcontentloaded', timeout=60000)
    page.wait_for_function("typeof window.recordFrame === 'function'", timeout=90000)
    page.evaluate('document.fonts.ready.then(() => true)')
    params = dict(format='jpeg', quality=95, fromSurface=True, optimizeForSpeed=True)
    written = 0
    for index in args.generations:
        duration = frame(page, index, 0)
        page.wait_for_function("""() => [...document.querySelectorAll('canvas')].some(c =>
            c.width && c.height && c.clientWidth && c.clientHeight && c.getContext('webgl2'))""",
            timeout=15000)
        steps = max(2, round((args.seconds or duration) * args.fps))
        print(f'Generation {index}: {duration:g} s simulation, {steps} frames, '
              f'{duration*args.fps/steps:.2f}x', flush=True)
        hashes = set()
        started = time.perf_counter()
        for n in range(steps):
            if n:
                t = duration * n / (steps - 1)
                if not math.isclose(frame(page, index, t), duration):
                    raise RuntimeError('Recording changed during capture')
            jpeg = base64.b64decode(client.send('Page.captureScreenshot', params)['data'])
            if errors:
                raise RuntimeError('Page error: ' + errors[0])
            hashes.add(hashlib.sha256(jpeg).digest())
            sink.write(jpeg)
            written += 1
        if len(hashes) < 2:
            raise RuntimeError(f'Frozen image for generation {index}')
        print(f'{len(hashes)} distinct screenshots in {time.perf_counter()-started:.2f} s', flush=True)
    return written


def verify(ffmpeg, movie, expected):
    decoded = subprocess.run([ffmpeg, '-v', 'error', '-xerror', '-i', str(movie), '-an',
                              '-nostats', '-progress', 'pipe:1', '-f', 'null', '-'],
                             check=True, stdout=subprocess.PIPE, timeout=120)
    counts = re.findall(rb'(?m)^frame=(\d+)', decoded.stdout)
    if not counts or int(counts[-1]) != expected:
        raise RuntimeError(f'Incomplete video: expected {expected} decodable frames')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('file', type=Path)
    parser.add_argument('--generations', type=int, nargs='+', default=[0, -1])
    parser.add_argument('--seconds', type=float, default=6, help='Per generation, 0 = real time')
    parser.add_argument('--fps', type=int, default=24)
    parser.add_argument('--width', type=int, default=1280)
    parser.add_argument('--height', type=int, default=800)
    args = parser.parse_args()
    if args.file.suffix.lower() != '.mp4' or not 0 <= args.seconds <= 3600 or not 1 <= args.fps <= 120:
        parser.error('Expected .mp4, --seconds 0..3600, --fps 1..120')
    if any(v < 2 or v % 2 for v in (args.width,args.height)):
        parser.error('Dimensions must be positive even numbers')
    ffmpeg = encoder()
    args.file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.file.parent, prefix='movie-') as temporary:
        movie = Path(temporary) / 'encoded.mp4'
        command = [ffmpeg, '-v', 'error', '-f', 'image2pipe', '-framerate', str(args.fps),
                   '-c:v', 'mjpeg', '-i', 'pipe:0', '-an', '-c:v', 'libx264',
                   '-crf', '16', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                   '-movflags', '+faststart', str(movie)]
        with sync_playwright() as pw:
            browser, page = launch(pw, args.width, args.height)
            try:
                with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
                    with proc.stdin as sink:
                        expected = capture_frames(page, sink, args)
                    if proc.wait(timeout=90):
                        raise RuntimeError('FFmpeg failed to encode the video')
            finally:
                browser.close()
        verify(ffmpeg, movie, expected)
        movie.replace(args.file)
        print(f'Verified {expected} frames, {expected / args.fps:.2f} s, {args.file.resolve()}')


if __name__ == '__main__':
    main()
