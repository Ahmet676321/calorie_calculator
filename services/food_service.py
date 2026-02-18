"""
Besin arama servis katmanı.

Akış:
- Önce local foods.db içinde ara
- Sonuç 3'ten azsa Open Food Facts API ile tamamla
- API hatalarında uygulama çökmez (boş liste / sadece local)

Not:
- API çağrısında timeout=5 kullanılır.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List, Optional

import requests

from utils.db import foods_db


OFF_SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"


def _to_float(value: Any) -> float:
    """None/bozuk değerleri 0'a çevirir."""
    try:
        if value is None:
            return 0.0  # DÜZELTME: None değer güvenliği
        return float(value)
    except Exception:
        return 0.0


def search_food_local(query: str) -> List[Dict[str, Any]]:
    """
    foods.db içinde isme göre arar.
    """
    q = (query or "").strip()
    if not q:
        return []  # DÜZELTME: boş arama engeli

    try:
        with foods_db() as conn:
            rows = conn.execute(
                """
                SELECT id, name, calories, protein, carbs, fat, serving_size, unit
                FROM foods
                WHERE name LIKE ? COLLATE NOCASE
                ORDER BY name
                LIMIT 25
                """,
                (f"%{q}%",),
            ).fetchall()

        return [
            {
                "id": r["id"],
                "name": r["name"],
                "calories": float(r["calories"]),
                "protein": float(r["protein"]),
                "carbs": float(r["carbs"]),
                "fat": float(r["fat"]),
                "serving_size": float(r["serving_size"]),
                "unit": r["unit"],
            }
            for r in rows
        ]
    except Exception:
        return []


@lru_cache(maxsize=256)
def _search_food_api_cached(query_lower: str) -> List[Dict[str, Any]]:
    """
    Open Food Facts API çağrısı (cache'li).
    - timeout=5
    - ConnectionError yakalanır
    """
    q = (query_lower or "").strip()
    if not q:
        return []

    params = {"search_terms": q, "json": 1, "page_size": 10, "lc": "tr"}

    try:
        resp = requests.get(
            OFF_SEARCH_URL,
            params=params,
            timeout=5,  # DÜZELTME: timeout=5
        )
        resp.raise_for_status()
        data = resp.json()

        products = data.get("products", []) or []
        results: List[Dict[str, Any]] = []

        for p in products:
            name = (
                (p.get("product_name") or "").strip()
                or (p.get("product_name_tr") or "").strip()
                or (p.get("generic_name") or "").strip()
                or (p.get("generic_name_tr") or "").strip()
            )
            if not name:
                continue

            nutr = p.get("nutriments", {}) or {}
            results.append(
                {
                    "name": name,
                    "calories": _to_float(nutr.get("energy-kcal_100g")),
                    "protein": _to_float(nutr.get("proteins_100g")),
                    "carbs": _to_float(nutr.get("carbohydrates_100g")),
                    "fat": _to_float(nutr.get("fat_100g")),
                    "serving_size": 100.0,
                    "unit": "gram",
                }
            )
        return results

    except requests.exceptions.ConnectionError:
        return []  # DÜZELTME: internet yoksa çökme yok
    except Exception:
        return []


def search_food_api(query: str) -> List[Dict[str, Any]]:
    """
    API'den arama yapar (cache'li). Hata olursa boş döner.
    """
    q = (query or "").strip()
    if not q:
        return []  # DÜZELTME: boş arama engeli
    return _search_food_api_cached(q.lower())


def search_food(query: str) -> List[Dict[str, Any]]:
    """
    Ana arama:
    - local ara
    - local < 3 ise API ile tamamla
    - source alanı ekler (local/api)
    - isim bazlı tekrarları temizler (local öncelikli)
    """
    q = (query or "").strip()
    if not q:
        return []  # DÜZELTME: boş arama engeli

    local = search_food_local(q)
    for item in local:
        item["source"] = "local"

    combined = list(local)
    seen = {str(i.get("name", "")).strip().lower() for i in local}

    if len(local) < 3:
        api = search_food_api(q)
        for item in api:
            item["source"] = "api"
            key = str(item.get("name", "")).strip().lower()
            if not key or key in seen:
                continue
            combined.append(item)
            seen.add(key)

    return combined


def save_food_from_api(food_data: Dict[str, Any]) -> bool:
    """
    API'den gelen yemeği foods.db'ye kaydeder (INSERT OR IGNORE).
    """
    try:
        name = str(food_data.get("name", "")).strip()
        if not name:
            return False

        with foods_db() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO foods
                (name, calories, protein, carbs, fat, serving_size, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    _to_float(food_data.get("calories")),
                    _to_float(food_data.get("protein")),
                    _to_float(food_data.get("carbs")),
                    _to_float(food_data.get("fat")),
                    _to_float(food_data.get("serving_size")) or 100.0,
                    str(food_data.get("unit", "gram") or "gram").strip(),
                ),
            )
            conn.commit()
        return True
    except Exception:
        return False


def add_custom_food(name, calories, protein, carbs, fat, serving_size, unit) -> bool:
    """
    Kullanıcının kendi yemeğini ekler (INSERT OR IGNORE).
    """
    try:
        n = (name or "").strip()
        if not n:
            return False

        with foods_db() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO foods
                (name, calories, protein, carbs, fat, serving_size, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    n,
                    _to_float(calories),
                    _to_float(protein),
                    _to_float(carbs),
                    _to_float(fat),
                    _to_float(serving_size) or 100.0,
                    str(unit or "gram").strip(),
                ),
            )
            conn.commit()
        return True
    except Exception:
        return False


# DÜZELTME: get_all_foods için cache (ttl=3600)
def get_all_foods_cached(ttl_seconds: int = 3600) -> List[Dict[str, Any]]:
    """
    Tüm local yemekleri cache'li döndürür.
    """
    try:
        import streamlit as st
    except Exception:
        # Streamlit yoksa (test vs.) cache'siz dön
        return get_all_foods()

    @st.cache_data(ttl=ttl_seconds)
    def _cached() -> List[Dict[str, Any]]:
        return get_all_foods()

    return _cached()


def get_all_foods() -> List[Dict[str, Any]]:
    """
    Tüm local yemekleri listeler (cache'siz temel fonksiyon).
    """
    try:
        with foods_db() as conn:
            rows = conn.execute(
                """
                SELECT id, name, calories, protein, carbs, fat, serving_size, unit
                FROM foods
                ORDER BY name
                """
            ).fetchall()

        return [
            {
                "id": r["id"],
                "name": r["name"],
                "calories": float(r["calories"]),
                "protein": float(r["protein"]),
                "carbs": float(r["carbs"]),
                "fat": float(r["fat"]),
                "serving_size": float(r["serving_size"]),
                "unit": r["unit"],
                "source": "local",
            }
            for r in rows
        ]
    except Exception:
        return []


def get_food_by_id(food_id: int) -> Optional[Dict[str, Any]]:
    """
    Tekil yemek getirir.
    """
    try:
        with foods_db() as conn:
            r = conn.execute(
                """
                SELECT id, name, calories, protein, carbs, fat, serving_size, unit
                FROM foods
                WHERE id = ?
                """,
                (int(food_id),),
            ).fetchone()

        if not r:
            return None

        return {
            "id": r["id"],
            "name": r["name"],
            "calories": float(r["calories"]),
            "protein": float(r["protein"]),
            "carbs": float(r["carbs"]),
            "fat": float(r["fat"]),
            "serving_size": float(r["serving_size"]),
            "unit": r["unit"],
            "source": "local",
        }
    except Exception:
        return None
