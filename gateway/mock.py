"""In-process test client only. No listener, GPIO, network or real photo store."""
from dataclasses import dataclass
from io import BytesIO
import secrets
from threading import RLock
from zipfile import ZipFile

from flask import Flask, Response, abort, request, session
from PIL import Image

from .importer import install

ORIGIN = "http://192.168.4.1"


@dataclass
class Pending:
    owner: str
    start: int
    approved: bool = False


class Camera:
    def __init__(self, root, clock_ms, *, radio=None):
        self.radio = radio
        self.root = root
        self.now = clock_ms
        self.lock = RLock()
        self.enabled = False
        self.generation = None
        self.captures = 0
        self.revoke(None)

    def revoke(self, generation):
        self.generation = generation
        self.pending = None
        self.registered = None
        self.retry_at = 0

    def boot(self):
        with self.lock:
            self.enabled = False
            self.app = None
            if self.radio is not None:
                self.radio.stop()
            try:
                key = secrets.token_bytes(32)
                app = make_app(self, key)
                install(self.root, self.revoke, self.radio.apply if self.radio is not None else None)
                self.app = app
            except Exception:
                # Never forward parser errors or private paths to a client/log.
                if self.radio is not None:
                    self.radio.stop()
                self.revoke(None)
                return False
            self.enabled = True
            return True

    def waiting(self):
        if self.pending and self.now() >= self.pending.start + 30000:
            self.pending = None
        return self.pending

    def shutter(self, pressed_ms):
        """One debounced release from the simulated button, never an HTTP input."""
        # A stalled import must not block an offline capture.
        if not self.enabled:
            self.captures += 1
            return "captured"
        with self.lock:
            now = self.now()
            pending = self.waiting()
            if (self.enabled and pending and not pending.approved and
                    pending.start <= pressed_ms <= now - 2000):
                pending.approved = True
                return "approved"
            self.captures += 1
            return "captured"


def jpeg(size):
    buf = BytesIO()
    Image.new("RGB", size, "orange").save(buf, "JPEG")
    return buf.getvalue()


def make_app(camera, key):
    app = Flask(__name__, static_folder=None)
    app.config.update(SECRET_KEY=key, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Strict", MAX_CONTENT_LENGTH=1024,
                      PERMANENT_SESSION_LIFETIME=900)
    original = jpeg((32, 16))
    thumb = jpeg((8, 4))

    def token():
        try:
            return secrets.token_urlsafe(32)
        except OSError:
            camera.enabled = False
            if camera.radio is not None:
                camera.radio.stop()
            camera.revoke(None)
            abort(503)

    def authorized():
        return (camera.registered is not None and session.get("auth") == camera.registered and
                session.get("generation") == camera.generation and
                camera.now() < session.get("expires", 0))

    @app.before_request
    def guard():
        camera.lock.acquire()
        request.environ["camera.locked"] = True
        if not camera.enabled or camera.app is not app:
            abort(503)
        if request.host != "192.168.4.1" or request.headers.get("Origin", ORIGIN) != ORIGIN:
            abort(403)
        if request.method != "GET":
            csrf = request.headers.get("X-CSRF-Token", "")
            if (request.method != "POST" or request.origin != ORIGIN or
                    not csrf or not csrf.isascii() or
                    not secrets.compare_digest(csrf, session.get("csrf", ""))):
                abort(403)
        if request.endpoint not in {"pair", "status"} and not authorized():
            abort(401)

    @app.teardown_request
    def unlock(error):
        if request.environ.pop("camera.locked", False):
            camera.lock.release()

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/pair/status")
    def status():
        if "csrf" not in session:
            session["csrf"] = token()
        pending = camera.waiting()
        state = "idle"
        if pending and pending.owner == session.get("request"):
            state = "pending"
            if pending.approved:
                auth, csrf = token(), token()
                session.clear()
                session.update(auth=auth, csrf=csrf, generation=camera.generation,
                               expires=camera.now() + 900000)
                camera.registered = auth
                camera.pending = None
        if authorized():
            state = "registered"
        return {"state": state, "csrf": session["csrf"]}

    @app.post("/api/pair")
    def pair():
        if camera.waiting():
            abort(409)
        if camera.now() < camera.retry_at:
            abort(429)
        session["request"] = token()
        camera.pending = Pending(session["request"], camera.now())
        camera.retry_at = camera.now() + 5000
        return {"state": "pending"}, 202

    @app.get("/api/photos")
    def photos():
        return {"photos": [{"id": "sample"}]}

    @app.get("/api/photos/sample/file")
    def file():
        return Response(original, mimetype="image/jpeg",
                        headers={"Content-Disposition": 'attachment; filename="sample.jpg"'})

    @app.get("/api/photos/sample/thumb")
    def thumbnail():
        return Response(thumb, mimetype="image/jpeg")

    @app.post("/api/export")
    def export():
        if request.get_json() != {"ids": ["sample"]}:
            abort(400)
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("sample.jpg", original)
        return Response(buf.getvalue(), mimetype="application/zip")

    return app
