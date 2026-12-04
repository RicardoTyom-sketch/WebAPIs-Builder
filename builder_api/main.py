import base64
import binascii
import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .models import Build, BuildID, Snapshot

SITE_DIR = Path(__file__).resolve().parent.parent / "site"
MAX_REQUEST = 26 * 1024**2
MAX_OUTPUT = 32 * 1024**2
BUILD_FOLDER = re.compile(r"build-[0-9a-f]{8}")
logger = logging.getLogger(__name__)
bearer = HTTPBearer(auto_error=False)
mimetypes.add_type("image/webp", ".webp")


def require_cms(request: Request, token: HTTPAuthorizationCredentials | None = Depends(bearer)):
    expected = request.app.state.token
    if not expected:
        raise HTTPException(503, "Falta configurar el token interno del Builder.")
    if token is None or not secrets.compare_digest(token.credentials.encode(), expected.encode()):
        raise HTTPException(401, "Credencial de servicio inválida.")


class Builder:
    def __init__(self, output: Path, timeout: int, keep: int, origins: dict[str, str]):
        self.output = output.resolve()
        self.timeout = timeout
        self.keep = keep
        self.origins = origins
        self.lock = threading.Lock()

    def build(self, snapshot: Snapshot) -> Build:
        if not self.lock.acquire(blocking=False):
            raise HTTPException(409, "Ya hay una generación en marcha.")
        try:
            return self._build(snapshot)
        finally:
            self.lock.release()

    def _build(self, snapshot: Snapshot) -> Build:
        self.output.mkdir(parents=True, exist_ok=True)
        while True:
            build_id = "build-" + secrets.token_hex(4)
            if not (self.output / build_id).exists():
                break

        with tempfile.TemporaryDirectory(prefix=".stage-", dir=self.output) as work:
            stage = Path(work)
            public = stage / "assets"
            shutil.copytree(SITE_DIR / "public", public)
            payload = snapshot.model_dump(exclude_none=True)
            if portrait := payload.get("portrait"):
                self.write_image(public, portrait, "media/perfil.webp")
            for post in payload["posts"]:
                cover = post.get("cover")
                if cover:
                    self.write_image(public, cover, f"media/{post['post_id']}.webp")

            data_file = stage / "snapshot.json"
            data_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = stage / "result"
            static = result / "static"
            env = {
                **os.environ,
                "WEBAPIS_SNAPSHOT": str(data_file),
                "WEBAPIS_OUT_DIR": str(static),
                "WEBAPIS_PUBLIC_DIR": str(public),
                "ASTRO_TELEMETRY_DISABLED": "1",
                "PUBLIC_SITE_ORIGIN": self.origins.get(str(snapshot.blog_id), os.getenv("PUBLIC_SITE_ORIGIN", "")),
            }
            cli = SITE_DIR / "node_modules" / "astro" / "astro.js"
            if not cli.is_file():
                raise HTTPException(500, "Faltan las dependencias de Astro en el Builder.")
            try:
                proc = subprocess.run(
                    [os.getenv("NODE_BINARY", "node"), str(cli), "build"], cwd=SITE_DIR, env=env,
                    timeout=self.timeout, capture_output=True, check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(500, "Astro excedió el límite de compilación.") from exc
            except OSError as exc:
                logger.error("No se pudo ejecutar Astro (%s)", type(exc).__name__)
                raise HTTPException(500, "No se pudo iniciar Astro.") from exc
            if proc.returncode or not (static / "index.html").is_file():
                logger.error("Falló Astro con código %s: %s", proc.returncode,
                             proc.stderr.decode("utf-8", errors="replace")[-1500:])
                raise HTTPException(500, "Astro no pudo generar el sitio.")
            files = [file for file in static.rglob("*") if file.is_file()]
            if len(files) > 3000 or sum(file.stat().st_size for file in files) > MAX_OUTPUT:
                raise HTTPException(500, "El sitio generado supera el límite de archivos o tamaño.")
            with zipfile.ZipFile(result / "site.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for file in sorted(files):
                    archive.write(file, file.relative_to(static).as_posix())
            result.rename(self.output / build_id)

        self.prune()
        return Build(
            build_id=build_id, blog_id=snapshot.blog_id, built_at=datetime.now(timezone.utc),
            pages_count=sum(file.suffix == ".html" for file in files),
            preview_url=f"/api/v1/builds/{build_id}/preview/",
        )

    @staticmethod
    def write_image(public: Path, image: dict, path: str):
        try:
            data = base64.b64decode(image.pop("data"), validate=True)
            if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
                raise ValueError("Formato inválido")
        except (ValueError, binascii.Error) as exc:
            raise HTTPException(422, "La imagen debe estar codificada como WebP.") from exc
        image["path"] = path
        target = public / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data)

    def prune(self):
        builds = sorted(
            (entry for entry in self.output.iterdir()
             if entry.is_dir() and BUILD_FOLDER.fullmatch(entry.name)),
            key=lambda entry: entry.stat().st_mtime_ns,
            reverse=True,
        )
        for expired in builds[self.keep:]:
            try:
                shutil.rmtree(expired)
            except OSError as exc:
                logger.warning("No se pudo limpiar %s (%s)", expired.name, type(exc).__name__)

    def file_at(self, build_id: str, page_path: str) -> Path:
        base = (self.output / build_id / "static").resolve()
        if "\\" in page_path or any(part in {".", ".."} for part in page_path.split("/")):
            raise HTTPException(404, "Página inexistente.")
        path = (base / page_path).resolve()
        if not path.is_relative_to(base):
            raise HTTPException(404, "Página inexistente.")
        if path.is_dir():
            path = path / "index.html"
        if not path.is_file():
            raise HTTPException(404, "No existe la página o la vista previa expiró.")
        return path


def create_app() -> FastAPI:
    app = FastAPI(title="WebAPIs · Builder", version="1.0.0",
                  description="Generación Astro y entrega de un artefacto estático inmutable.")
    app.state.token = os.getenv("SERVICE_TOKEN", "")
    origins = json.loads(os.getenv("PUBLIC_SITE_ORIGINS_BY_BLOG") or "{}")
    if not isinstance(origins, dict) or any(
        re.fullmatch(r"[1-9][0-9]*", key) is None or not isinstance(value, str) or not value
        for key, value in origins.items()
    ):
        raise ValueError("PUBLIC_SITE_ORIGINS_BY_BLOG requiere IDs de blog y orígenes públicos.")
    app.state.builder = Builder(
        Path(os.getenv("BUILD_DIR", "runtime/builds")),
        int(os.getenv("BUILD_TIMEOUT", "50")),
        max(1, int(os.getenv("MAX_BUILDS", "5"))),
        origins,
    )
    urls = {"PUBLIC_SITE_ORIGIN": os.getenv("PUBLIC_SITE_ORIGIN", ""),
            "METRICS_PUBLIC_URL": os.getenv("METRICS_PUBLIC_URL", ""), **origins}
    for config, value in urls.items():
        if value:
            parsed = urlsplit(value)
            if not parsed.hostname or not (
                parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"})
            ) or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
                raise ValueError(f"{config} requiere una URL HTTPS o local.")

    @app.middleware("http")
    async def cap_build_input(request: Request, call_next):
        if request.method == "POST" and request.url.path.rstrip("/") == "/api/v1/builds":
            authorization = request.headers.get("authorization", "")
            expected = app.state.token
            if not expected:
                return JSONResponse({"detail": "Falta configurar la credencial interna."}, status_code=503)
            if not authorization.startswith("Bearer ") or not secrets.compare_digest(
                authorization[7:].encode(), expected.encode()
            ):
                return JSONResponse({"detail": "Credencial de servicio inválida."}, status_code=401)
            length = request.headers.get("content-length", "")
            if not length.isascii() or not length.isdigit() or len(length) > 10:
                return JSONResponse({"detail": "Envía Content-Length con el tamaño de la instantánea."}, status_code=411)
            if int(length) > MAX_REQUEST:
                return JSONResponse({"detail": "La instantánea supera el tamaño admitido."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/health", tags=["Operación"])
    def health():
        if not (SITE_DIR / "node_modules" / "astro" / "astro.js").is_file():
            raise HTTPException(503, "Instala las dependencias de Astro.")
        return {"status": "ok"}

    @app.post("/api/v1/builds", response_model=Build, status_code=201, dependencies=[Depends(require_cms)],
              tags=["Builds"], responses={409: {"description": "Generación ocupada"},
                                          500: {"description": "Falló Astro o excedió su límite"}})
    def build(snapshot: Snapshot):
        return app.state.builder.build(snapshot)

    @app.get("/api/v1/builds/{build_id}/preview/{page_path:path}", response_class=FileResponse,
             dependencies=[Depends(require_cms)], tags=["Builds"],
             responses={200: {"description": "HTML o recurso estático"}, 404: {"description": "Vista previa ausente"}})
    def preview(build_id: BuildID, page_path: str):
        path = app.state.builder.file_at(build_id, page_path)
        return FileResponse(path, headers={"Cache-Control": "private, no-store",
                                           "Content-Security-Policy": "sandbox; script-src 'none'"})

    @app.get("/api/v1/builds/{build_id}/archive", response_class=FileResponse,
             dependencies=[Depends(require_cms)], tags=["Builds"],
             responses={200: {"content": {"application/zip": {}}}, 404: {"description": "Build ausente"}})
    def archive(build_id: BuildID):
        path = app.state.builder.output / build_id / "site.zip"
        if not path.is_file():
            raise HTTPException(404, "Este build no existe o expiró.")
        return FileResponse(path, filename=f"{build_id}.zip", media_type="application/zip")

    return app


app = create_app()
