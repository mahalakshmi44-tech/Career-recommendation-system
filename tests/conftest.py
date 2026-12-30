import pytest
import fitz
from pathlib import Path

from app import create_app
from config import TestConfig
from database import db
from data.seed_db import seed_all
from ml.generate_reference_data import generate_reference_dataset
from ml.clustering import train_kmeans_pipeline
from data.skills_catalog import CORE_ML_FEATURES


@pytest.fixture
def app(tmp_path):
    class TmpTestConfig(TestConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        ML_ARTIFACTS_DIR = str(tmp_path / "ml_artifacts")
        STATIC_CHARTS_DIR = str(tmp_path / "charts")
        REFERENCE_DATASET_PATH = str(tmp_path / "reference_skill_dataset.csv")

    application = create_app(TmpTestConfig)
    with application.app_context():
        db.create_all()
        seed_all()

        # Train isolated test K-Means artifacts in tmp_path
        df = generate_reference_dataset(TmpTestConfig.REFERENCE_DATASET_PATH, seed=42)
        train_kmeans_pipeline(
            df=df,
            feature_columns=CORE_ML_FEATURES,
            k_min=2,
            k_max=6,
            min_records=10,
            artifacts_dir=TmpTestConfig.ML_ARTIFACTS_DIR,
            charts_dir=TmpTestConfig.STATIC_CHARTS_DIR,
            save_artifacts=True,
        )
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def make_text_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_image_only_pdf_bytes() -> bytes:
    """Create a tiny valid PDF containing an embedded image and zero text (simulates scanned resume)."""
    import struct, zlib

    def png_1x1():
        def chunk(t, d):
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        idat = zlib.compress(b"\x00\xff\x00\x00")
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(50, 50, 150, 150), stream=png_1x1())
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def register_and_login(client, email="alice@example.com", password="Password123", name="Alice Candidate"):
    return client.post(
        "/register",
        data={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "qualification": "B.Tech",
            "department": "Computer Science",
            "graduation_year": "2026",
        },
        follow_redirects=True,
    )
