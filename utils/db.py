"""
Veritabanı yardımcıları.

- foods.db ve logs.db bağlantılarını context manager ile yönetir
- data/ klasörü yoksa otomatik oluşturur
- DB dosyaları yoksa sqlite otomatik oluşturur
- Tablo oluşturma (CREATE TABLE IF NOT EXISTS)
- Seed besin verileri (seed_foods)
- logs şema migration (ensure_logs_schema)
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional


# Proje kök dizini: utils/ klasörünün bir üstü
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"  # DÜZELTME: data/ klasörü path merkezi
FOODS_DB_PATH = DATA_DIR / "foods.db"
LOGS_DB_PATH = DATA_DIR / "logs.db"


def _ensure_data_dir() -> None:
    """
    data/ klasörü yoksa oluşturur.
    """
    try:
        os.makedirs(DATA_DIR, exist_ok=True)  # DÜZELTME: data/ yoksa çökme engeli
    except Exception:
        # Klasör oluşturulamazsa, sqlite yine de farklı yerde açılabilir ama
        # burada uygulamayı çökertmemek için yutuyoruz.
        return


def _connect(db_path: Path) -> sqlite3.Connection:
    """
    SQLite bağlantısı oluşturur ve temel PRAGMA ayarlarını yapar.
    """
    _ensure_data_dir()  # DÜZELTME: bağlantı öncesi data/ garanti

    conn = sqlite3.connect(
        str(db_path),
        check_same_thread=False,  # DÜZELTME: eşzamanlı thread erişimi hatalarını azaltır
        timeout=30,               # DÜZELTME: kilitli db durumunda bekleme süresi
    )
    conn.row_factory = sqlite3.Row

    # DÜZELTME: Eşzamanlı yazma/okuma için WAL + busy_timeout
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")  # 5 sn bekle
        conn.execute("PRAGMA foreign_keys=ON;")
    except Exception:
        pass

    return conn


def _init_foods_db(conn: sqlite3.Connection) -> None:
    """
    foods tablosunu yoksa oluşturur.
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            calories REAL NOT NULL DEFAULT 0,
            protein REAL NOT NULL DEFAULT 0,
            carbs REAL NOT NULL DEFAULT 0,
            fat REAL NOT NULL DEFAULT 0,
            serving_size REAL NOT NULL DEFAULT 100,
            unit TEXT NOT NULL DEFAULT 'gram'
        )
        """
    )
    # DÜZELTME: aynı isim tekrar eklenmesin diye unique index
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_foods_name ON foods(name);")
    conn.commit()


def _init_logs_db(conn: sqlite3.Connection) -> None:
    """
    logs tablosunu yoksa oluşturur.
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            food_id INTEGER,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL DEFAULT 0,
            calories REAL NOT NULL DEFAULT 0,
            protein REAL NOT NULL DEFAULT 0,
            carbs REAL NOT NULL DEFAULT 0,
            fat REAL NOT NULL DEFAULT 0,
            unit TEXT DEFAULT 'gram'
        )
        """
    )
    conn.commit()


@contextmanager
def foods_db() -> Iterator[sqlite3.Connection]:
    """
    foods.db için context manager bağlantısı döndürür.
    İş bitince bağlantıyı kapatır.
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _connect(FOODS_DB_PATH)
        _init_foods_db(conn)  # DÜZELTME: db dosyası yoksa tablo otomatik oluşur
        yield conn
    finally:
        if conn is not None:
            try:
                conn.close()  # DÜZELTME: bağlantı garanti kapanır
            except Exception:
                pass


@contextmanager
def logs_db() -> Iterator[sqlite3.Connection]:
    """
    logs.db için context manager bağlantısı döndürür.
    İş bitince bağlantıyı kapatır.
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _connect(LOGS_DB_PATH)
        _init_logs_db(conn)  # DÜZELTME: db dosyası yoksa tablo otomatik oluşur
        yield conn
    finally:
        if conn is not None:
            try:
                conn.close()  # DÜZELTME: bağlantı garanti kapanır
            except Exception:
                pass


def ensure_logs_schema() -> None:
    """
    logs.db şemasını güncel tutar (migration).
    - unit kolonu yoksa ekler.
    """
    try:
        with logs_db() as conn:
            cols = conn.execute("PRAGMA table_info(logs);").fetchall()
            col_names = {c["name"] for c in cols}
            if "unit" not in col_names:
                conn.execute("ALTER TABLE logs ADD COLUMN unit TEXT DEFAULT 'gram';")
                conn.commit()
    except Exception:
        return


def seed_foods() -> None:
    """
    Başlangıç Türkçe besin verilerini foods.db'ye ekler.
    INSERT OR IGNORE ile tekrar eklemez.
    """
    foods = [
        # name, calories, protein, carbs, fat, serving_size, unit
        ("Yumurta", 155, 13.0, 1.1, 11.0, 100, "gram"),
        ("Ekmek (beyaz)", 266, 8.5, 49.0, 3.2, 100, "gram"),
        ("Pirinç pilavı", 130, 2.7, 28.0, 0.3, 100, "gram"),
        ("Mercimek çorbası", 60, 3.5, 8.0, 1.5, 100, "gram"),
        ("Tavuk göğsü (haşlama)", 165, 31.0, 0.0, 3.6, 100, "gram"),
        ("Köfte (ızgara)", 250, 17.0, 6.0, 18.0, 100, "gram"),
        ("Beyaz peynir", 260, 14.0, 4.0, 21.0, 100, "gram"),
        ("Süt", 61, 3.2, 4.8, 3.3, 100, "ml"),
        ("Yoğurt", 61, 3.5, 4.7, 3.3, 100, "gram"),
        ("Elma", 52, 0.3, 14.0, 0.2, 100, "gram"),
        ("Muz", 89, 1.1, 23.0, 0.3, 100, "gram"),
        ("Portakal", 47, 0.9, 12.0, 0.1, 100, "gram"),
        ("Zeytinyağı", 884, 0.0, 0.0, 100.0, 100, "gram"),
        ("Makarna (haşlama)", 131, 5.0, 25.0, 1.1, 100, "gram"),
        ("Kuru fasulye", 127, 9.0, 23.0, 0.5, 100, "gram"),
        ("Bulgur pilavı", 120, 3.1, 25.0, 0.2, 100, "gram"),
        ("Ayran", 35, 2.0, 2.0, 2.0, 100, "ml"),
        ("Domates", 18, 0.9, 3.9, 0.2, 100, "gram"),
        ("Salatalık", 15, 0.7, 3.6, 0.1, 100, "gram"),
        ("Ispanak", 23, 2.9, 3.6, 0.4, 100, "gram"),
        ("Patates (haşlama)", 87, 1.9, 20.0, 0.1, 100, "gram"),
        ("Kırmızı mercimek", 352, 25.0, 60.0, 1.1, 100, "gram"),
        ("Nohut", 364, 19.0, 61.0, 6.0, 100, "gram"),
        ("Tost ekmeği", 270, 9.0, 50.0, 3.5, 100, "gram"),
        ("Tereyağı", 717, 0.9, 0.1, 81.0, 100, "gram"),
        ("Bal", 304, 0.3, 82.0, 0.0, 100, "gram"),
        ("Zeytin", 115, 0.8, 6.0, 10.0, 100, "gram"),
        ("Ceviz", 654, 15.0, 14.0, 65.0, 100, "gram"),
        ("Fındık", 628, 15.0, 17.0, 61.0, 100, "gram"),
        ("Tavuk çorbası", 55, 4.0, 5.0, 2.0, 100, "gram"),
        ("Domates çorbası", 45, 1.2, 7.0, 1.5, 100, "gram"),
        ("İzgara balık (levrek)", 124, 23.0, 0.0, 3.0, 100, "gram"),
        ("Sigara böreği", 310, 9.0, 28.0, 18.0, 100, "gram"),
        ("Simit", 330, 10.0, 56.0, 8.0, 100, "gram"),
        ("Çay (şekersiz)", 0, 0.0, 0.0, 0.0, 100, "ml"),
    ]

    try:
        with foods_db() as conn:
            conn.executemany(
                """
                INSERT OR IGNORE INTO foods
                (name, calories, protein, carbs, fat, serving_size, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                foods,
            )
            conn.commit()
    except Exception:
        return
