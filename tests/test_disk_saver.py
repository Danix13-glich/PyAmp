from __future__ import annotations

from pathlib import Path

from app.utils import disk_saver

#: Contenido por encima de MIN_COMPRESS_BYTES (64 KB) para que compense.
BIG = b"cache" * 20000  # 100 KB


def test_compress_and_restore_app_data_roundtrip(tmp_path: Path) -> None:
    covers = tmp_path / "covers"
    covers.mkdir()
    payload = b"imagen" * 20000
    (covers / "portada.jpg").write_bytes(payload)

    archive = disk_saver.archive_for(covers)
    freed = disk_saver.compress_app_data((covers,))
    assert archive.is_file()
    assert not covers.exists()
    # Lo que se reporta es el ahorro real (tamaño original − tamaño del .zip).
    assert 0 < freed < len(payload)

    assert disk_saver.restore_app_data((covers,)) == ["covers"]
    assert (covers / "portada.jpg").read_bytes() == payload
    assert not archive.exists()


def test_compress_app_data_skips_tiny_folders(tmp_path: Path) -> None:
    small = tmp_path / "small"
    small.mkdir()
    (small / "nota.txt").write_text("hola", encoding="utf-8")

    assert disk_saver.compress_app_data((small,)) == 0
    assert small.is_dir()
    assert not disk_saver.archive_for(small).exists()


def test_restore_app_data_despite_the_empty_folder_created_on_startup(
    tmp_path: Path,
) -> None:
    """`ensure_app_dirs()` crea la carpeta vacía ANTES de restaurar.

    Con la carpeta existente el .zip se quedaba sin descomprimir (los datos
    "perdidos" en el .zip hasta que alguien la borrara).
    """
    covers = tmp_path / "covers"
    covers.mkdir()
    (covers / "portada.jpg").write_bytes(b"imagen" * 20000)
    disk_saver.compress_app_data((covers,))

    covers.mkdir()  # igual que al arrancar la app: carpeta creada, vacía
    assert disk_saver.restore_app_data((covers,)) == ["covers"]
    assert (covers / "portada.jpg").read_bytes() == b"imagen" * 20000
    assert not disk_saver.archive_for(covers).exists()


def test_restore_app_data_does_not_overwrite_existing_files(tmp_path: Path) -> None:
    covers = tmp_path / "covers"
    covers.mkdir()
    (covers / "portada.jpg").write_bytes(b"vieja")
    archive = disk_saver.archive_for(covers)
    archive.write_bytes(b"")  # .zip corrupto: no debe pisar lo que ya hay

    assert disk_saver.restore_app_data((covers,)) == []
    assert (covers / "portada.jpg").read_bytes() == b"vieja"
    assert archive.is_file()


def test_project_report_and_restore(tmp_path: Path) -> None:
    cache = tmp_path / ".mypy_cache"
    cache.mkdir()
    (cache / "data").write_bytes(BIG)

    assert disk_saver.project_report(tmp_path) == [(".mypy_cache", len(BIG))]
    freed = disk_saver.compress_project(tmp_path)
    assert 0 < freed <= len(BIG)
    assert not cache.exists()
    assert (tmp_path / ".mypy_cache.zip").is_file()
    assert disk_saver.project_report(tmp_path) == []

    assert disk_saver.restore_project(tmp_path) == 1
    assert (cache / "data").read_bytes() == BIG
    assert not (tmp_path / ".mypy_cache.zip").exists()


def test_build_and_dist_are_not_compressed(tmp_path: Path) -> None:
    # Son binarios ya comprimidos: comprimirlos ahorra ~3 MB y cuesta 11 s.
    build = tmp_path / "build"
    build.mkdir()
    (build / "objeto.o").write_bytes(b"0" * 4096)

    assert disk_saver.project_report(tmp_path) == []
    assert disk_saver.compress_project(tmp_path) == 0
    assert build.is_dir()


def test_remove_heavy_deletes_build_and_dist(tmp_path: Path) -> None:
    build = tmp_path / "build"
    build.mkdir()
    (build / "objeto.o").write_bytes(b"0" * 100)
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "pyamp").write_bytes(b"binario" * 10)

    assert disk_saver.heavy_report(tmp_path) == [("build", 100), ("dist", 70)]
    assert disk_saver.remove_heavy(tmp_path) == 170
    assert not build.exists()
    assert not dist.exists()


def test_pending_archives_reports_compressed_folders(tmp_path: Path) -> None:
    cache = tmp_path / ".ruff_cache"
    cache.mkdir()
    (cache / "entry").write_bytes(BIG)
    disk_saver.compress_project(tmp_path)

    assert ".ruff_cache" in disk_saver.pending_archives(tmp_path)


def test_human_size_scales_units() -> None:
    assert disk_saver.human_size(512) == "512 B"
    assert disk_saver.human_size(2048) == "2.0 KB"
    assert disk_saver.human_size(5 * 1024 * 1024) == "5.0 MB"
