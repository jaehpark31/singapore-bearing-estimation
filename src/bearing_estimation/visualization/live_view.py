"""Browser view of ``live-bearing`` (``--viz``) with on-demand takes of audio and screen.

A local HTTP server (127.0.0.1) serves ``live_view.html``, a 3D open-space scene of the array, and
pushes every estimate to it as Server-Sent Events. Nothing is recorded until a take is started:
the window's record button or ``R`` key, or Enter (``r``) in the terminal; the same stops it, and
``q`` in the terminal ends the run. A take, ``takes/take-NNN/``, holds

- ``audio.wav``: every device channel, PCM_24, from the first block after the request;
- ``estimates.csv``: the estimates made while it ran (stream times, as the session table);
- ``screen.webm``: the canvas, recorded by the browser (MediaRecorder) and uploaded at the stop;
- ``audio_mono.wav``: the channel mean, peak-normalised to −1 dBFS, for listening and dubbing;
- ``screen_with_audio.mp4``: ``screen.webm`` with ``audio_mono.wav`` (ffmpeg), aligned by wall
  clock: the audio's first sample is placed at its capture time (block arrival minus the block
  and the input latency), the video's first frame at the MediaRecorder start;
- ``take.json``: those times, the offset and the gain, to redo the alignment by hand.
"""

from __future__ import annotations
import csv
import json
import math
import queue
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import numpy as np

PAGE = Path(__file__).with_name("live_view.html")
STATUS_EVERY_S = 0.1


def _clean(value):
    """JSON-safe: NaN and infinities become null, numpy scalars plain numbers."""
    if isinstance(value, dict):
        return {k: _clean(v) for (k, v) in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return value if math.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return None


class Take:
    """One recording: audio written by the stream thread, video uploaded by the browser."""

    def __init__(self, folder, rate_hz, channels, row_fields, stream_start_s, audio_start_unix):
        import soundfile as sf

        self.folder = folder
        folder.mkdir(parents=True)
        self.audio = sf.SoundFile(folder / "audio.wav", "w", rate_hz, channels, subtype="PCM_24")
        self.table = open(folder / "estimates.csv", "w", newline="")
        self.writer = csv.DictWriter(self.table, fieldnames=row_fields)
        self.writer.writeheader()
        self.samples = 0
        self.mix_peak = 0.0
        self.meta = dict(
            take=folder.name,
            rate_hz=rate_hz,
            channels=channels,
            audio="audio.wav",
            stream_start_s=stream_start_s,
            audio_start_unix=audio_start_unix,
        )
        self.closed = threading.Event()
        self.video_expected = threading.Event()
        self.video_saved = threading.Event()
        self.lock = threading.Lock()
        self.muxer = None

    @property
    def name(self):
        return self.folder.name

    def write(self, block):
        self.audio.write(block)
        self.samples += len(block)
        self.mix_peak = max(self.mix_peak, float(np.abs(block.mean(axis=1)).max(initial=0.0)))

    def close(self, stop_unix):
        self.audio.close()
        self.table.close()
        with self.lock:
            self.meta.update(
                audio_s=self.samples / self.meta["rate_hz"],
                stream_end_s=self.meta["stream_start_s"] + self.samples / self.meta["rate_hz"],
                audio_stop_unix=stop_unix,
            )
        self.save_meta()
        self.closed.set()

    def save_meta(self):
        with self.lock:
            text = json.dumps(_clean(self.meta), indent=2) + "\n"
        (self.folder / "take.json").write_text(text)

    def mono_mix(self):
        """``audio_mono.wav``: channel mean, peak at −1 dBFS (gain at most +60 dB)."""
        import soundfile as sf

        gain_db = min(60.0, -1.0 - 20 * math.log10(max(self.mix_peak, 1e-9)))
        gain = 10 ** (gain_db / 20)
        with (
            sf.SoundFile(self.folder / "audio.wav") as src,
            sf.SoundFile(
                self.folder / "audio_mono.wav", "w", src.samplerate, 1, subtype="PCM_24"
            ) as dst,
        ):
            for block in src.blocks(blocksize=48000, dtype="float32", always_2d=True):
                dst.write(np.clip(block.mean(axis=1) * gain, -1, 1))
        with self.lock:
            self.meta["audio_mono"] = dict(file="audio_mono.wav", gain_db=round(gain_db, 2))

    def mux(self, log):
        """``screen_with_audio.mp4`` from ``screen.webm`` and ``audio_mono.wav``."""
        self.closed.wait()
        try:
            self.mono_mix()
            if not self.video_expected.is_set():
                return
            if not self.video_saved.wait(60):
                log(f"{self.name}: no screen upload within 60 s; audio only")
                return
            ffmpeg = _ffmpeg()
            if ffmpeg is None:
                self.meta["mux"] = dict(error="ffmpeg not found")
                return
            offset = self.meta["video"]["started_unix"] - self.meta["audio_start_unix"]
            audio_input = (
                ["-ss", f"{offset:.3f}"] if offset >= 0 else ["-itsoffset", f"{-offset:.3f}"]
            )
            command = [
                ffmpeg, "-y", "-loglevel", "error", "-i", "screen.webm", *audio_input,
                "-i", "audio_mono.wav", "-map", "0:v:0", "-map", "1:a:0",
                "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-r", "30",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                "screen_with_audio.mp4",
            ]  # fmt: skip
            log(
                f"{self.name}: making screen_with_audio.mp4 (video starts {offset:+.3f} s after audio)"
            )
            began = time.perf_counter()
            done = subprocess.run(command, cwd=self.folder, capture_output=True, text=True)
            with self.lock:
                self.meta["mux"] = dict(
                    file="screen_with_audio.mp4" if done.returncode == 0 else None,
                    video_minus_audio_start_s=round(offset, 4),
                    command=" ".join(command[1:]),
                    returncode=done.returncode,
                    seconds=round(time.perf_counter() - began, 1),
                )
                if done.returncode:
                    self.meta["mux"]["stderr"] = done.stderr[-2000:]
            log(
                f"{self.name}: wrote {self.folder / 'screen_with_audio.mp4'}"
                if done.returncode == 0
                else f"{self.name}: ffmpeg failed ({done.returncode}); see take.json"
            )
        finally:
            self.save_meta()


class LiveView:
    """Serve the page, broadcast estimates, and run takes. ``on_*`` are for the stream thread."""

    def __init__(
        self, *, mics_xyz, mic_labels, azimuth_deg, path_classes, takes_dir, rate_hz, row_fields,
        info, port=8765, open_browser=True, stdin_commands=True, quiet=False,
    ):  # fmt: skip
        self.init = _clean(
            dict(
                mics_xyz=np.asarray(mics_xyz, float).round(4).tolist(),
                mic_labels=list(mic_labels),
                azimuth_deg=np.asarray(azimuth_deg, float).tolist(),
                path_classes=list(path_classes),
                **info,
            )
        )
        (self.takes_dir, self.rate_hz, self.row_fields) = (Path(takes_dir), rate_hz, row_fields)
        (self.port, self.open_browser) = (port, open_browser)
        (self.stdin_commands, self.quiet) = (stdin_commands, quiet)
        self.clients = []
        self.clients_lock = threading.Lock()
        self.requests = queue.Queue()
        self.takes = {}
        self.take = None
        self.quit_requested = False
        self.server = None
        self.url = None
        self.last_status = -math.inf

    # -- threads -------------------------------------------------------------------------------

    def start(self):
        handler = type("Handler", (_Handler,), {"view": self})
        for port in range(self.port, self.port + 20):
            try:
                self.server = ThreadingHTTPServer(("127.0.0.1", port), handler)
                break
            except OSError:
                continue
        if self.server is None:
            raise ValueError(f"no free port in {self.port}–{self.port + 19} for --viz")
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.log(
            f"view: {self.url}  (record: Enter or r here, R or the button in the window; q quits)"
        )
        if self.stdin_commands and sys.stdin is not None and sys.stdin.isatty():
            threading.Thread(target=self._read_stdin, daemon=True).start()
        if self.open_browser:
            _open_window(self.url)

    def _read_stdin(self):
        for line in sys.stdin:
            word = line.strip().lower()
            if word in ("", "r", "rec", "record", "s", "stop"):
                self.requests.put("toggle" if word in ("", "r", "rec", "record") else "stop")
            elif word in ("q", "quit", "exit"):
                self.requests.put("quit")
            else:
                self.log("commands: Enter or r = start/stop a take, s = stop, q = quit")

    def log(self, text):
        print(text, flush=True)
        self.broadcast("note", dict(text=text))

    def broadcast(self, kind, data):
        message = f"event: {kind}\ndata: {json.dumps(_clean(data), separators=(',', ':'))}\n\n"
        with self.clients_lock:
            for client in self.clients:
                try:
                    client.put_nowait(message)
                except queue.Full:
                    pass

    def state(self):
        take = self.take
        return dict(
            recording=take is not None,
            take=None if take is None else take.name,
            since_unix=None if take is None else take.meta["audio_start_unix"],
        )

    # -- stream thread -------------------------------------------------------------------------

    def on_block(self, block, stream_start_s, first_sample_unix):
        """Apply pending requests at this block boundary, then record the block if in a take."""
        while not self.requests.empty():
            action = self.requests.get_nowait()
            if action == "quit":
                self.quit_requested = True
            elif action in ("toggle", "start") and self.take is None:
                self._start(block.shape[1], stream_start_s, first_sample_unix)
            elif action in ("toggle", "stop") and self.take is not None:
                self._stop()
        if self.take is not None:
            self.take.write(block)

    def on_estimate(self, estimate):
        if estimate is None:
            return
        if self.take is not None:
            self.take.writer.writerow(estimate.row())
        self.broadcast(
            "est",
            dict(
                t=round(estimate.t_s, 3),
                az=estimate.azimuth_deg,
                tr=estimate.tracked_deg,
                sc=round(estimate.score, 4),
                af=round(estimate.active_fraction, 3),
                lv=round(estimate.level_db, 2),
                fl=round(estimate.floor_db, 2),
                pp=[round(float(p), 3) for p in estimate.path_probs],
                lat=round(estimate.latency_ms, 1),
                curve=np.round(np.asarray(estimate.curve, float), 3).tolist(),
            ),
        )

    def on_status(self, t_s, level_db, floor_db):
        now = time.monotonic()
        if now - self.last_status < STATUS_EVERY_S:
            return
        self.last_status = now
        take = self.take
        self.broadcast(
            "status",
            dict(
                t=round(t_s, 3),
                level_db=level_db,
                floor_db=floor_db,
                **self.state(),
                take_s=None if take is None else take.samples / self.rate_hz,
            ),
        )

    def _start(self, channels, stream_start_s, first_sample_unix):
        number = len(self.takes) + 1
        take = Take(
            self.takes_dir / f"take-{number:03d}", self.rate_hz, channels, self.row_fields,
            stream_start_s, first_sample_unix,
        )  # fmt: skip
        self.takes[take.name] = take
        self.take = take
        self.broadcast("rec", dict(on=True, take=take.name, since_unix=first_sample_unix))
        self.log(f"● recording {take.folder} (stream {stream_start_s:.2f} s)")

    def _stop(self):
        take = self.take
        self.take = None
        take.close(time.time())
        self.broadcast("rec", dict(on=False, take=take.name))
        self.log(f"■ stopped {take.name}: {take.samples / self.rate_hz:.1f} s of audio")
        take.muxer = threading.Thread(target=take.mux, args=(self.log,), daemon=True)
        take.muxer.start()

    def close(self, upload_wait_s=20.0, mux_wait_s=900.0):
        """Stop a running take, wait for its screen upload and mp4, then stop the server."""
        if self.take is not None:
            self._stop()
        try:
            for take in self.takes.values():
                if take.video_expected.is_set() and not take.video_saved.is_set():
                    print(f"waiting up to {upload_wait_s:.0f} s for the {take.name} screen upload…")
                    take.video_saved.wait(upload_wait_s)
                if take.muxer is not None and take.muxer.is_alive():
                    print(f"waiting for {take.name} audio_mono.wav / mp4…", flush=True)
                    take.muxer.join(mux_wait_s)
        except KeyboardInterrupt:
            print("stopped waiting; a take may lack its video or mp4")
        self.broadcast("bye", {})
        time.sleep(0.2)
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()

    def summary(self):
        return [
            dict(take=t.name, audio_s=t.samples / self.rate_hz, video=t.video_saved.is_set())
            for t in self.takes.values()
        ]

    # -- HTTP thread ---------------------------------------------------------------------------

    def video_started(self, query):
        """The browser began recording the canvas for a take: accept one recorder per take."""
        take = self.takes.get(query.get("take", ""))
        if take is None or take.video_expected.is_set() or take.closed.is_set():
            return dict(accept=False)
        take.video_expected.set()
        with take.lock:
            take.meta["video"] = dict(
                file="screen.webm",
                started_unix=float(query["started_ms"]) / 1000,
                mime=query.get("mime"),
                width=int(query.get("width", 0)),
                height=int(query.get("height", 0)),
            )
        return dict(accept=True)

    def save_video(self, query, reader, length):
        take = self.takes.get(query.get("take", ""))
        if take is None or not take.video_expected.is_set() or take.video_saved.is_set():
            return dict(saved=False)
        with open(take.folder / "screen.webm", "wb") as f:
            left = length
            while left > 0:
                chunk = reader.read(min(left, 1 << 20))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        with take.lock:
            take.meta["video"].update(
                stopped_unix=float(query["stopped_ms"]) / 1000, bytes=length - left
            )
        take.video_saved.set()
        self.log(f"{take.name}: screen.webm saved ({(length - left) / 1e6:.1f} MB)")
        return dict(saved=True)


class _Handler(BaseHTTPRequestHandler):
    view: LiveView

    def log_message(self, *args):
        pass

    def _reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/events":
            self._events()
        else:
            self._reply(404, dict(error="not found"))

    def _events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        client = queue.Queue(maxsize=2000)
        view = self.view
        client.put(f"event: init\ndata: {json.dumps({**view.init, **view.state()})}\n\n")
        with view.clients_lock:
            view.clients.append(client)
        try:
            while True:
                try:
                    message = client.get(timeout=1.0)
                except queue.Empty:
                    message = ": keep-alive\n\n"
                self.wfile.write(message.encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with view.clients_lock:
                view.clients.remove(client)

    def do_POST(self):
        url = urlparse(self.path)
        query = {k: v[-1] for (k, v) in parse_qs(url.query).items()}
        length = int(self.headers.get("Content-Length") or 0)
        if url.path == "/video":
            self._reply(200, self.view.save_video(query, self.rfile, length))
            return
        body = self.rfile.read(length) if length else b""
        if url.path == "/command":
            action = json.loads(body or b"{}").get("action", "toggle")
            if action not in ("toggle", "start", "stop"):
                self._reply(400, dict(error=f"unknown action {action!r}"))
                return
            self.view.requests.put(action)
            self._reply(200, dict(ok=True))
        elif url.path == "/video-started":
            self._reply(200, self.view.video_started(query))
        else:
            self._reply(404, dict(error="not found"))


def _open_window(url):
    """A Chrome/Chromium app window (no tabs) if there is one, else the default browser."""
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        exe = shutil.which(name)
        if exe:
            subprocess.Popen(
                [exe, f"--app={url}", "--new-window", "--disable-background-timer-throttling",
                 "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
            )  # fmt: skip
            return
    webbrowser.open(url, new=1)
