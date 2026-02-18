"""
Rapor servis katmanı.

Bu dosya:
- Tarih aralığında günlük kalori toplamlarını (eksik günler 0 dahil) üretir
- Tarih aralığında makro toplamlarını üretir
- Aylık özet istatistiklerini hesaplar
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from utils.db import logs_db
from utils.helpers import parse_yyyy_mm_dd, format_yyyy_mm_dd
from services.log_service import get_calorie_goal


def _safe_float(x: Any) -> float:
    """
    Güvenli float çevirimi. Hata olursa 0 döndürür.
    """
    try:
        return float(x)
    except Exception:
        return 0.0


def _daterange_inclusive(start_date: str, end_date: str) -> List[str]:
    """
    Başlangıç ve bitiş (dahil) tarihleri arasında tüm günleri listeler.

    Returns:
        ["YYYY-MM-DD", ...]
    """
    start = parse_yyyy_mm_dd(start_date)
    end = parse_yyyy_mm_dd(end_date)
    if end < start:
        start, end = end, start

    days: List[str] = []
    d = start
    while d <= end:
        days.append(format_yyyy_mm_dd(d))
        d += timedelta(days=1)
    return days


def get_calories_by_date_range(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    Tarih aralığında (dahil) her günün toplam kalorisini döndürür.
    Eksik günler 0 olarak dahil edilir.

    Returns:
        [{"date": "2024-01-01", "calories": 1850}, ...]
    """
    # Tüm günleri önce oluştur
    days = _daterange_inclusive(start_date, end_date)
    day_to_cal = {d: 0.0 for d in days}

    try:
        with logs_db() as conn:
            rows = conn.execute(
                """
                SELECT date, COALESCE(SUM(calories), 0) AS calories
                FROM logs
                WHERE date BETWEEN ? AND ?
                GROUP BY date
                ORDER BY date
                """,
                (start_date, end_date),
            ).fetchall()

        for r in rows:
            d = str(r["date"])
            if d in day_to_cal:
                day_to_cal[d] = _safe_float(r["calories"])

    except Exception:
        # Hata olursa 0'lı listeyi döndür
        pass

    return [{"date": d, "calories": float(day_to_cal[d])} for d in days]


def get_macro_totals(start_date: str, end_date: str) -> Dict[str, float]:
    """
    Seçilen aralıktaki toplam protein, karb, yağ değerlerini döndürür.

    Returns:
        {"protein": 245, "carbs": 890, "fat": 312}
    """
    try:
        with logs_db() as conn:
            r = conn.execute(
                """
                SELECT
                    COALESCE(SUM(protein), 0) AS protein,
                    COALESCE(SUM(carbs), 0) AS carbs,
                    COALESCE(SUM(fat), 0) AS fat
                FROM logs
                WHERE date BETWEEN ? AND ?
                """,
                (start_date, end_date),
            ).fetchone()

        return {
            "protein": float(_safe_float(r["protein"])) if r else 0.0,
            "carbs": float(_safe_float(r["carbs"])) if r else 0.0,
            "fat": float(_safe_float(r["fat"])) if r else 0.0,
        }
    except Exception:
        return {"protein": 0.0, "carbs": 0.0, "fat": 0.0}


def get_monthly_summary(year: int, month: int) -> Dict[str, Any]:
    """
    Seçilen ay için özet istatistikleri döndürür.

    İstatistikler:
      - Toplam kayıtlı gün sayısı (0 kcal günler hariç)
      - Ortalama günlük kalori (kayıtlı günler üzerinden)
      - En yüksek kalori günü (tarih + değer)
      - En düşük kalori günü (tarih + değer, 0 olan günler hariç)
      - Kalori hedefine ulaşılan gün sayısı (<= hedef, 0 günler hariç)
      - Ortalama protein/karb/yağ (kayıtlı günler üzerinden)

    Returns:
      dict
    """
    # Ayın başlangıç/bitiş tarihlerini hesapla (formatlamayı helper ile yap)
    try:
        first = parse_yyyy_mm_dd(f"{year:04d}-{month:02d}-01")
    except Exception:
        # Geçersiz yıl/ay gelirse güvenli dönüş
        return {
            "days_logged": 0,
            "avg_calories": 0.0,
            "max_day": None,
            "min_day": None,
            "days_hit_goal": 0,
            "avg_protein": 0.0,
            "avg_carbs": 0.0,
            "avg_fat": 0.0,
        }

    # Bir sonraki ayın ilk günü - 1 gün = bu ayın son günü
    if month == 12:
        next_first = parse_yyyy_mm_dd(f"{year+1:04d}-01-01")
    else:
        next_first = parse_yyyy_mm_dd(f"{year:04d}-{month+1:02d}-01")
    last = next_first - timedelta(days=1)

    start_date = format_yyyy_mm_dd(first)
    end_date = format_yyyy_mm_dd(last)

    # Günlük toplamları çek (kalori + makrolar)
    day_totals: Dict[str, Dict[str, float]] = {}
    try:
        with logs_db() as conn:
            rows = conn.execute(
                """
                SELECT
                    date,
                    COALESCE(SUM(calories), 0) AS calories,
                    COALESCE(SUM(protein), 0) AS protein,
                    COALESCE(SUM(carbs), 0) AS carbs,
                    COALESCE(SUM(fat), 0) AS fat
                FROM logs
                WHERE date BETWEEN ? AND ?
                GROUP BY date
                ORDER BY date
                """,
                (start_date, end_date),
            ).fetchall()

        for r in rows:
            d = str(r["date"])
            day_totals[d] = {
                "calories": float(_safe_float(r["calories"])),
                "protein": float(_safe_float(r["protein"])),
                "carbs": float(_safe_float(r["carbs"])),
                "fat": float(_safe_float(r["fat"])),
            }
    except Exception:
        day_totals = {}

    # Kayıtlı günleri belirle (0 kaloriyi hariç tut)
    logged_days = [(d, v) for d, v in day_totals.items() if v.get("calories", 0.0) > 0]
    days_logged = len(logged_days)

    # Hedef
    goal = 0
    try:
        goal = int(get_calorie_goal())
    except Exception:
        goal = 0

    if days_logged == 0:
        return {
            "days_logged": 0,
            "avg_calories": 0.0,
            "max_day": None,
            "min_day": None,
            "days_hit_goal": 0,
            "avg_protein": 0.0,
            "avg_carbs": 0.0,
            "avg_fat": 0.0,
        }

    # Ortalama kalori
    total_cal = sum(v["calories"] for _, v in logged_days)
    avg_cal = total_cal / days_logged

    # Max / Min gün
    max_item = max(logged_days, key=lambda x: x[1]["calories"])
    min_item = min(logged_days, key=lambda x: x[1]["calories"])

    max_day = {"date": max_item[0], "calories": float(max_item[1]["calories"])}
    min_day = {"date": min_item[0], "calories": float(min_item[1]["calories"])}

    # Hedefe ulaşılan gün sayısı (<= hedef, 0 günler hariç)
    days_hit_goal = 0
    if goal > 0:
        days_hit_goal = sum(1 for _, v in logged_days if v["calories"] <= goal)

    # Makro ortalamaları (kayıtlı günler üzerinden)
    total_p = sum(v["protein"] for _, v in logged_days)
    total_c = sum(v["carbs"] for _, v in logged_days)
    total_f = sum(v["fat"] for _, v in logged_days)

    return {
        "days_logged": int(days_logged),
        "avg_calories": float(avg_cal),
        "max_day": max_day,
        "min_day": min_day,
        "days_hit_goal": int(days_hit_goal),
        "avg_protein": float(total_p / days_logged),
        "avg_carbs": float(total_c / days_logged),
        "avg_fat": float(total_f / days_logged),
    }
