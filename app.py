from __future__ import annotations

import base64
import binascii
import hmac
import json
import os
import re
import shutil
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
TEMPLATE_NOTEBOOK = ROOT / "backend" / "processing_template.ipynb"
JOBS_DIR = Path(os.environ.get("LANDUSE_JOBS_DIR", ROOT / "runtime" / "jobs")).resolve()
JOBS_DIR.mkdir(parents=True, exist_ok=True)
GEOTERRA_MODE = os.environ.get("GEOTERRA_MODE", "local").strip().lower()
AUTH_USERNAME = os.environ.get("GEOTERRA_AUTH_USERNAME", "")
AUTH_PASSWORD = os.environ.get("GEOTERRA_AUTH_PASSWORD", "")
MAX_UPLOAD_BYTES = int(os.environ.get("GEOTERRA_MAX_UPLOAD_BYTES", str(2 * 1024**3)))
JOB_TTL_SECONDS = float(os.environ.get("GEOTERRA_JOB_TTL_HOURS", "24")) * 60 * 60

app = FastAPI(title="GeoTerra | Sistem Pemetaan Guna Tanah", docs_url=None, redoc_url=None)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.middleware("http")
async def protect_cloud_app(request, call_next):
    if GEOTERRA_MODE != "cloud" or request.url.path == "/api/health":
        return await call_next(request)

    if not AUTH_USERNAME or not AUTH_PASSWORD:
        return HTMLResponse(
            "Akses cloud belum dikonfigurasi. Tetapkan GEOTERRA_AUTH_USERNAME dan "
            "GEOTERRA_AUTH_PASSWORD pada tetapan rahsia hos.",
            status_code=503,
        )

    authorization = request.headers.get("authorization", "")
    valid_credentials = False
    try:
        scheme, encoded = authorization.split(" ", 1)
        if scheme.lower() == "basic":
            decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
            username, password = decoded.split(":", 1)
            valid_credentials = hmac.compare_digest(username, AUTH_USERNAME) and hmac.compare_digest(
                password, AUTH_PASSWORD
            )
    except (ValueError, UnicodeDecodeError, binascii.Error):
        valid_credentials = False

    if not valid_credentials:
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="GeoTerra", charset="UTF-8"'},
        )
    return await call_next(request)

_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="landuse-processing")

VECTOR_EXTENSIONS = {".zip", ".gpkg", ".geojson", ".json"}
RASTER_EXTENSIONS = {".tif", ".tiff"}
CELL_TITLES = [
    "Persediaan pustaka dan tetapan",
    "Pra-pemprosesan imej satelit",
    "Persampelan polygon latihan",
    "Latihan dan penilaian lima model",
    "Pemilihan model terbaik",
    "Penghasilan peta klasifikasi",
    "Ringkasan prestasi model",
    "Statistik dataset",
    "Taburan sampel latihan",
    "Validasi lanjutan",
    "Matriks kekeliruan",
    "Kepentingan ciri spektral",
    "Korelasi dan analisis PCA",
    "Keluasan setiap kelas",
    "Eksport polygon klasifikasi",
    "Laporan akhir",
    "Carta perbandingan model",
    "Persetujuan antara model",
    "Validasi silang lima lipatan",
    "Metrik tambahan",
    "Susun atur peta akhir",
]


def missing_dependencies() -> list[str]:
    from importlib.util import find_spec

    modules = {
        "rasterio": "rasterio",
        "geopandas": "geopandas",
        "shapely": "shapely",
        "scikit-learn": "sklearn",
        "xgboost": "xgboost",
        "TensorFlow": "tensorflow",
        "nbclient": "nbclient",
        "ipykernel": "ipykernel",
    }
    return [label for label, module in modules.items() if find_spec(module) is None]


def kernel_available() -> bool:
    try:
        from jupyter_client.kernelspec import KernelSpecManager

        return "geoterra" in KernelSpecManager().get_all_specs()
    except Exception:
        return False


def safe_name(filename: str | None, fallback: str) -> str:
    name = Path(filename or fallback).name
    name = re.sub(r"[^\w. -]+", "_", name, flags=re.UNICODE).strip(" .")
    return name or fallback


async def save_upload(upload: UploadFile, destination: Path, max_bytes: int) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with destination.open("wb") as target:
        while chunk := await upload.read(1024 * 1024):
            written += len(chunk)
            if written > max_bytes:
                raise ValueError(
                    f"Fail {upload.filename or ''} melebihi had "
                    f"{max_bytes / 1024**3:.1f} GB bagi setiap fail."
                )
            target.write(chunk)


def resolve_vector(path: Path, destination: Path, label: str) -> Path:
    if path.suffix.lower() != ".zip":
        return path

    extract_dir = destination / f"{label}_extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    shp_files: list[Path] = []
    with zipfile.ZipFile(path) as archive:
        members = []
        total_uncompressed = 0
        for info in archive.infolist():
            member = Path(info.filename)
            if member.is_absolute() or ".." in member.parts:
                raise ValueError("ZIP mengandungi laluan fail yang tidak dibenarkan.")
            total_uncompressed += info.file_size
            if total_uncompressed > 2 * 1024**3:
                raise ValueError("Saiz kandungan ZIP melebihi had 2 GB.")
            members.append(info)
        for info in members:
            if info.is_dir():
                continue
            out = extract_dir / Path(info.filename)
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if out.suffix.lower() == ".shp":
                shp_files.append(out)

    if len(shp_files) != 1:
        raise ValueError(f"ZIP untuk {label} mesti mengandungi tepat satu fail .shp.")
    return shp_files[0]


def update_status(job_id: str, **changes: Any) -> None:
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(changes)
            _jobs[job_id]["updated_at"] = datetime.now(timezone.utc).isoformat()


def cleanup_expired_jobs() -> None:
    cutoff = datetime.now(timezone.utc).timestamp() - JOB_TTL_SECONDS
    try:
        job_dirs = list(JOBS_DIR.iterdir())
    except OSError:
        return
    for job_dir in job_dirs:
        if not job_dir.is_dir():
            continue
        with _jobs_lock:
            state = _jobs.get(job_dir.name, {}).get("state")
        if state in {"queued", "processing"}:
            continue
        try:
            if job_dir.stat().st_mtime < cutoff:
                shutil.rmtree(job_dir, ignore_errors=True)
                with _jobs_lock:
                    _jobs.pop(job_dir.name, None)
        except OSError:
            continue


def expiry_worker() -> None:
    while True:
        cleanup_expired_jobs()
        threading.Event().wait(60 * 60)


threading.Thread(target=expiry_worker, name="landuse-job-cleanup", daemon=True).start()


def update_notebook_paths(notebook: dict[str, Any], paths: dict[str, str], class_field: str) -> None:
    first_code = next(
        (cell for cell in notebook.get("cells", []) if cell.get("cell_type") == "code"), None
    )
    if first_code is None:
        raise ValueError("Notebook pemprosesan tiada sel kod konfigurasi.")

    source = first_code.get("source", [])
    source_text = "".join(source) if isinstance(source, list) else str(source)
    replacements = {
        "S2_IMAGE_PATH": paths["sentinel"],
        "BOUNDARY_PATH": paths["boundary"],
        "TRAINING_SHP": paths["training"],
        "OUTPUT_FOLDER": paths["output"],
    }
    for key, value in replacements.items():
        pattern = rf"(?m)^{key}\s*=\s*.*$"
        source_text, count = re.subn(pattern, f"{key} = {json.dumps(value)}", source_text, count=1)
        if count != 1:
            raise ValueError(f"Tetapan {key} tidak ditemukan dalam notebook rujukan.")
    source_text, count = re.subn(
        r"(?m)^CLASS_FIELD\s*=\s*.*$",
        f"CLASS_FIELD = {json.dumps(class_field)}",
        source_text,
        count=1,
    )
    if count != 1:
        raise ValueError("Tetapan CLASS_FIELD tidak ditemukan dalam notebook rujukan.")
    first_code["source"] = source_text.splitlines(keepends=True)

    metadata = notebook.setdefault("metadata", {})
    metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    metadata.setdefault("language_info", {"name": "python"})


def run_notebook(job_id: str, job_dir: Path, class_field: str) -> None:
    try:
        missing = missing_dependencies()
        if missing:
            raise RuntimeError("Pustaka pemprosesan belum dipasang: " + ", ".join(missing))

        from nbclient import NotebookClient

        input_dir = job_dir / "input"
        output_dir = job_dir / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        training = resolve_vector(next(input_dir.glob("training.*")), input_dir, "training")
        boundary = resolve_vector(next(input_dir.glob("boundary.*")), input_dir, "boundary")
        sentinel = next((p for p in input_dir.iterdir() if p.name.startswith("sentinel.")), None)
        if sentinel is None:
            raise ValueError("Fail Sentinel-2 tidak ditemui selepas muat naik.")

        with TEMPLATE_NOTEBOOK.open("r", encoding="utf-8") as source:
            notebook = json.load(source)
        update_notebook_paths(
            notebook,
            {
                "training": str(training),
                "boundary": str(boundary),
                "sentinel": str(sentinel),
                "output": str(output_dir),
            },
            class_field,
        )
        run_path = job_dir / "processing_run.ipynb"
        run_path.write_text(json.dumps(notebook, ensure_ascii=False), encoding="utf-8")

        code_cells = sum(cell.get("cell_type") == "code" for cell in notebook.get("cells", []))
        code_index = 0

        class TrackingNotebookClient(NotebookClient):
            def execute_cell(self, cell, cell_index, *args, **kwargs):
                nonlocal code_index
                if cell.get("cell_type") == "code":
                    title = CELL_TITLES[min(code_index, len(CELL_TITLES) - 1)]
                    progress = min(90, 8 + int((code_index / max(code_cells, 1)) * 78))
                    update_status(
                        job_id,
                        progress=progress,
                        current_step=title,
                        step_number=code_index + 1,
                        total_steps=code_cells,
                    )
                    code_index += 1
                return super().execute_cell(cell, cell_index, *args, **kwargs)

        update_status(job_id, state="processing", progress=5, current_step="Menjalankan pipeline kajian")
        client = TrackingNotebookClient(
            notebook,
            timeout=None,
            kernel_name="geoterra",
            resources={"metadata": {"path": str(job_dir)}},
            allow_errors=False,
            record_timing=True,
        )
        executed = client.execute()
        run_path.write_text(json.dumps(executed, ensure_ascii=False), encoding="utf-8")

        archive_path = job_dir / "Hasil_Pemetaan_Guna_Tanah.zip"
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
            for item in output_dir.rglob("*"):
                if item.is_file():
                    archive.write(item, item.relative_to(output_dir))

        size = archive_path.stat().st_size
        update_status(
            job_id,
            state="complete",
            progress=100,
            current_step="Semua hasil siap",
            result_name=archive_path.name,
            result_size=size,
            result_path=str(archive_path),
        )
    except Exception as exc:  # surfaced in the local UI for recovery
        update_status(
            job_id,
            state="error",
            progress=100,
            current_step="Pemprosesan dihentikan",
            error=str(exc),
        )


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return (WEB_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, Any]:
    missing = missing_dependencies()
    has_kernel = kernel_available()
    auth_configured = GEOTERRA_MODE != "cloud" or bool(AUTH_USERNAME and AUTH_PASSWORD)
    return {
        "ready": not missing and TEMPLATE_NOTEBOOK.exists() and has_kernel and auth_configured,
        "missing_dependencies": missing,
        "notebook_available": TEMPLATE_NOTEBOOK.exists(),
        "kernel_available": has_kernel,
        "mode": GEOTERRA_MODE,
        "auth_configured": auth_configured,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
    }


@app.post("/api/jobs", status_code=202)
async def create_job(
    training: UploadFile = File(...),
    boundary: UploadFile = File(...),
    sentinel: UploadFile = File(...),
    class_field: str = Form("macroclass"),
) -> dict[str, str]:
    if missing_dependencies():
        raise HTTPException(
            status_code=503,
            detail="Kebergantungan pemprosesan belum tersedia. Pasang semua pakej daripada requirements.txt dan mulakan semula sistem.",
        )
    if not kernel_available():
        raise HTTPException(
            status_code=503,
            detail="Kernel GeoTerra belum dipasang. Jalankan arahan pemasangan kernel dalam README.md.",
        )
    if not TEMPLATE_NOTEBOOK.exists():
        raise HTTPException(status_code=500, detail="Templat notebook pemprosesan tidak ditemui.")
    class_field = class_field.strip()
    if not re.fullmatch(r"[\w -]{1,80}", class_field, flags=re.UNICODE):
        raise HTTPException(status_code=422, detail="Nama medan kelas tidak sah.")

    for label, upload, allowed in (
        ("polygon latihan", training, VECTOR_EXTENSIONS),
        ("polygon sempadan", boundary, VECTOR_EXTENSIONS),
        ("imej Sentinel-2", sentinel, RASTER_EXTENSIONS),
    ):
        if Path(upload.filename or "").suffix.lower() not in allowed:
            raise HTTPException(status_code=415, detail=f"Format fail {label} tidak disokong.")

    job_id = uuid.uuid4().hex[:12]
    job_dir = JOBS_DIR / job_id
    input_dir = job_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    try:
        await save_upload(
            training,
            input_dir / f"training{Path(training.filename or '').suffix.lower()}",
            MAX_UPLOAD_BYTES,
        )
        await save_upload(
            boundary,
            input_dir / f"boundary{Path(boundary.filename or '').suffix.lower()}",
            MAX_UPLOAD_BYTES,
        )
        await save_upload(
            sentinel,
            input_dir / f"sentinel{Path(sentinel.filename or '').suffix.lower()}",
            MAX_UPLOAD_BYTES,
        )
    except ValueError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise

    with _jobs_lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "state": "queued",
            "progress": 2,
            "current_step": "Fail diterima; menunggu pemprosesan",
            "step_number": 0,
            "total_steps": len(CELL_TITLES),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    _pool.submit(run_notebook, job_id, job_dir, class_field)
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Kerja pemprosesan tidak ditemui.")
        return {key: value for key, value in job.items() if key != "result_path"}


@app.get("/api/jobs/{job_id}/download")
def download_job(job_id: str) -> FileResponse:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None or job.get("state") != "complete":
            raise HTTPException(status_code=404, detail="Hasil belum tersedia.")
        path = Path(job["result_path"])
    return FileResponse(path, filename=path.name, media_type="application/zip")


@app.get("/api/jobs/{job_id}/files")
def result_files(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None or job.get("state") != "complete":
            raise HTTPException(status_code=404, detail="Hasil belum tersedia.")
        output_dir = JOBS_DIR / job_id / "output"
    files = sorted(
        {p.name for p in output_dir.rglob("*") if p.is_file()},
        key=str.casefold,
    )
    return {"files": files[:100], "total": len(files)}


@app.delete("/api/jobs/{job_id}")
def cleanup_job(job_id: str) -> dict[str, bool]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Kerja pemprosesan tidak ditemui.")
        if job.get("state") not in {"complete", "error"}:
            raise HTTPException(status_code=409, detail="Kerja masih berjalan dan tidak boleh dibersihkan.")
        _jobs.pop(job_id, None)
    shutil.rmtree(JOBS_DIR / job_id, ignore_errors=True)
    return {"removed": True}


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    uvicorn.run("app:app", host=host, port=port, reload=False)
