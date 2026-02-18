"""
Hesaplama ve tarih yardımcı fonksiyonları.

- Makro hesapları: miktar * birim değer (servis bazlı oranlama ile)
- Tarih aralıkları: bugün / bu hafta / bu ay
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Tuple


@dataclass(frozen=True)
class Nutrients:
    """
    Besin değerlerini tek yerde taşımak için basit veri yapısı.
    """
    calories: float
    protein: float
    carbs: float
    fat: float


def calculate_scaled_nutrients(
    quantity: float,
    serving_size: float,
    per_serving: Nutrients,
) -> Nutrients:
    """
    Girilen miktara göre (quantity) besin değerlerini ölçekler.

    Mantık:
      - per_serving değerleri serving_size miktarı içindir.
      - quantity kadar tüketildiğinde oran = quantity / serving_size
      - sonuç = per_serving * oran

    Örnek:
      serving_size=100 gram için 250 kcal
      quantity=50 gram -> 125 kcal

    Not:
      serving_size 0 olamaz. 0 gelirse ValueError atar.
    """
    if serving_size <= 0:
        raise ValueError("serving_size 0'dan büyük olmalıdır.")
    ratio = quantity / serving_size

    return Nutrients(
        calories=per_serving.calories * ratio,
        protein=per_serving.protein * ratio,
        carbs=per_serving.carbs * ratio,
        fat=per_serving.fat * ratio,
    )


def calculate_macros_from_unit_values(
    quantity: float,
    calories_per_unit: float,
    protein_per_unit: float,
    carbs_per_unit: float,
    fat_per_unit: float,
) -> Nutrients:
    """
    Birim başına değerler verildiyse direkt çarpım yapar.

    Örnek:
      1 adet için 80 kcal
      quantity=2 adet -> 160 kcal
    """
    return Nutrients(
        calories=quantity * calories_per_unit,
        protein=quantity * protein_per_unit,
        carbs=quantity * carbs_per_unit,
        fat=quantity * fat_per_unit,
    )


def today_range_str() -> Tuple[str, str]:
    """
    Bugünün tarih aralığını (başlangıç, bitiş) string olarak döndürür.

    Format: YYYY-MM-DD
    """
    d = date.today()
    s = d.isoformat()
    return s, s


def this_week_range_str(week_start: int = 0) -> Tuple[str, str]:
    """
    Bu haftanın tarih aralığını (başlangıç, bitiş) döndürür.

    week_start:
      - 0: Pazartesi (varsayılan, ISO mantığı)
      - 6: Pazar gibi farklı başlangıç istersen ayarlanabilir

    Dönüş: (YYYY-MM-DD, YYYY-MM-DD)
    """
    today = date.today()
    # Python: Monday=0 ... Sunday=6
    delta = (today.weekday() - week_start) % 7
    start = today - timedelta(days=delta)
    end = start + timedelta(days=6)
    return start.isoformat(), end.isoformat()


def this_month_range_str() -> Tuple[str, str]:
    """
    Bu ayın tarih aralığını (başlangıç, bitiş) döndürür.

    Dönüş: (YYYY-MM-DD, YYYY-MM-DD)
    """
    today = date.today()
    start = today.replace(day=1)

    # Bir sonraki ayın ilk gününü bulup 1 gün geri geliyoruz
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1, day=1)
    else:
        next_month = start.replace(month=start.month + 1, day=1)

    end = next_month - timedelta(days=1)
    return start.isoformat(), end.isoformat()


def parse_yyyy_mm_dd(date_str: str) -> date:
    """
    YYYY-MM-DD formatındaki string'i date tipine çevirir.
    """
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def format_yyyy_mm_dd(d: date) -> str:
    """
    date tipini YYYY-MM-DD formatında string'e çevirir.
    """
    return d.isoformat()
