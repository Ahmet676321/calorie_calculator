"""
Öğün kayıt servis katmanı.

Düzeltmeler:
- goals.json yok/bozuksa çökmez (default 2000)
- get_logs_by_date cache (ttl=60)
- add/delete sonrası cache temizlenir
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from utils.db import foods_db, logs_db, ensure_logs_schema

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
GOALS_PATH = DATA_DIR / "goals.json"


def _safe_float(x: Any) -> float:
    """Güvenli float çevirimi."""
    try:
        return float(x)
    except Exception:
        return 0.0


def _ensure_goals_file() -> None:
    """
    goals.json yoksa oluşturur.
    """
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)  # DÜZELTME: data/ yoksa oluştur
        if not GOALS_PATH.exists():
            GOALS_PATH.write_text(
                json.dumps({"calorie_goal": 2000}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    except Exception:
        return


def get_calorie_goal() -> int:
    """
    Kalori hedefini okur.
    - goals.json yoksa 2000 döner
    - JSON bozuksa 2000 döner
    """
    _ensure_goals_file()
    try:
        raw = GOALS_PATH.read_text(encoding="utf-8")
        data = json.loads(raw) if raw else {}
        goal = int(data.get("calorie_goal", 2000))
        return max(goal, 0)
    except Exception:
        return 2000  # DÜZELTME: invalid JSON güvenliği


def save_calorie_goal(goal: int) -> bool:
    """
    Kalori hedefini kaydeder (atomic).
    """
    _ensure_goals_file()
    try:
        goal_int = max(int(goal), 0)
        tmp = GOALS_PATH.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"calorie_goal": goal_int}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(GOALS_PATH)
        return True
    except Exception:
        return False


def _get_food_serving_size_and_unit(food_id: Optional[int]) -> tuple[float, str]:
    """
    food_id varsa foods.db'den serving_size ve unit getirir.
    """
    if not food_id:
        return 100.0, "gram"

    try:
        with foods_db() as conn:
            row = conn.execute(
                "SELECT serving_size, unit FROM foods WHERE id = ?",
                (int(food_id),),
            ).fetchone()
        if not row:
            return 100.0, "gram"
        serving_size = _safe_float(row["serving_size"]) or 100.0
        unit = str(row["unit"] or "gram").strip().lower()
        return serving_size, unit
    except Exception:
        return 100.0, "gram"


def _clear_logs_cache() -> None:
    """
    get_logs_by_date cache temizliği.
    """
    try:
        import streamlit as st
        if hasattr(st, "cache_data"):
            st.cache_data.clear()  # DÜZELTME: ekleme/silme sonrası cache invalidation
    except Exception:
        return


def add_log(
    date: str,
    meal_type: str,
    food_id: Optional[int],
    food_name: str,
    quantity: float,
    calories: float,
    protein: float,
    carbs: float,
    fat: float,
    unit: Optional[str] = None,
) -> bool:
    """
    logs.db'ye öğün kaydı ekler.
    Orantılama serving_size üzerinden yapılır.
    """
    try:
        ensure_logs_schema()

        name = (food_name or "").strip()
        if not name:
            return False

        qty = _safe_float(quantity)
        if qty <= 0:
            return False

        serving_size, db_unit = _get_food_serving_size_and_unit(food_id)
        if serving_size <= 0:
            serving_size = 100.0

        u = (unit or db_unit or "gram").strip().lower()

        ratio = qty / serving_size

        c = _safe_float(calories) * ratio
        p = _safe_float(protein) * ratio
        cb = _safe_float(carbs) * ratio
        f = _safe_float(fat) * ratio

        with logs_db() as conn:
            conn.execute(
                """
                INSERT INTO logs
                (date, meal_type, food_id, food_name, quantity, calories, protein, carbs, fat, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(date),
                    str(meal_type),
                    int(food_id) if food_id is not None else None,
                    name,
                    float(qty),
                    float(c),
                    float(p),
                    float(cb),
                    float(f),
                    u,
                ),
            )
            conn.commit()

        _clear_logs_cache()  # DÜZELTME: cache temizle
        return True
    except Exception:
        return False


# DÜZELTME: cache(ttl=60) -> 20+ öğünde yavaşlamayı azaltır
def get_logs_by_date(date: str) -> List[Dict[str, Any]]:
    """
    Belirtilen güne ait tüm kayıtları getirir.
    Cache'li çalışır (ttl=60).
    """
    ensure_logs_schema()

    try:
        import streamlit as st

        @st.cache_data(ttl=60)
        def _cached(day: str) -> List[Dict[str, Any]]:
            try:
                with logs_db() as conn:
                    rows = conn.execute(
                        """
                        SELECT id, date, meal_type, food_id, food_name, quantity,
                               calories, protein, carbs, fat, unit
                        FROM logs
                        WHERE date = ?
                        ORDER BY meal_type, id DESC
                        """,
                        (str(day),),
                    ).fetchall()

                return [
                    {
                        "id": r["id"],
                        "date": r["date"],
                        "meal_type": r["meal_type"],
                        "food_id": r["food_id"],
                        "food_name": r["food_name"],
                        "quantity": float(r["quantity"]),
                        "calories": float(r["calories"]),
                        "protein": float(r["protein"]),
                        "carbs": float(r["carbs"]),
                        "fat": float(r["fat"]),
                        "unit": (r["unit"] or "gram"),
                    }
                    for r in rows
                ]
            except Exception:
                return []

        return _cached(str(date))
    except Exception:
        # Streamlit yoksa cache'siz fallback
        try:
            with logs_db() as conn:
                rows = conn.execute(
                    """
                    SELECT id, date, meal_type, food_id, food_name, quantity,
                           calories, protein, carbs, fat, unit
                    FROM logs
                    WHERE date = ?
                    ORDER BY meal_type, id DESC
                    """,
                    (str(date),),
                ).fetchall()

            return [
                {
                    "id": r["id"],
                    "date": r["date"],
                    "meal_type": r["meal_type"],
                    "food_id": r["food_id"],
                    "food_name": r["food_name"],
                    "quantity": float(r["quantity"]),
                    "calories": float(r["calories"]),
                    "protein": float(r["protein"]),
                    "carbs": float(r["carbs"]),
                    "fat": float(r["fat"]),
                    "unit": (r["unit"] or "gram"),
                }
                for r in rows
            ]
        except Exception:
            return []


def delete_log(log_id: int) -> bool:
    """
    Log kaydını siler.
    - Kayıt yoksa sessizce False döner (çökmez)
    """
    try:
        ensure_logs_schema()
        with logs_db() as conn:
            cur = conn.execute("DELETE FROM logs WHERE id = ?", (int(log_id),))
            conn.commit()

        _clear_logs_cache()  # DÜZELTME: cache temizle
        return cur.rowcount > 0
    except Exception:
        return False


def get_daily_summary(date: str) -> Dict[str, float]:
    """
    Günlük toplam kalori + makroları döndürür.
    """
    try:
        ensure_logs_schema()
        with logs_db() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(calories), 0) AS calories,
                    COALESCE(SUM(protein), 0) AS protein,
                    COALESCE(SUM(carbs), 0) AS carbs,
                    COALESCE(SUM(fat), 0) AS fat
                FROM logs
                WHERE date = ?
                """,
                (str(date),),
            ).fetchone()

        return {
            "calories": float(row["calories"]) if row else 0.0,
            "protein": float(row["protein"]) if row else 0.0,
            "carbs": float(row["carbs"]) if row else 0.0,
            "fat": float(row["fat"]) if row else 0.0,
        }
    except Exception:
        return {"calories": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0}
