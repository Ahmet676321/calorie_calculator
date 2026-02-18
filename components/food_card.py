"""
Yemek kartı bileşeni.

- Arama sonuçlarını şık kart formatında göstermek için kullanılır.
"""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st


def render_food_card(food: Dict[str, Any]) -> None:
    """
    Tek bir yemeği kart formatında ekrana basar.

    Args:
        food: {
          "name": str,
          "calories": float,
          "protein": float,
          "carbs": float,
          "fat": float,
          "serving_size": float,
          "unit": str,
          "source": "local"|"api"
        }
    """
    name = str(food.get("name", "İsimsiz"))
    calories = float(food.get("calories", 0) or 0)
    protein = float(food.get("protein", 0) or 0)
    carbs = float(food.get("carbs", 0) or 0)
    fat = float(food.get("fat", 0) or 0)
    serving_size = float(food.get("serving_size", 100) or 100)
    unit = str(food.get("unit", "gram") or "gram")
    source = str(food.get("source", "local"))

    source_badge = "Local" if source == "local" else "API"

    st.markdown(
        f"""
        <div class="kalori-card">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px;">
            <div style="font-weight:800; font-size: 1.05rem; color:#1B1B1B;">
              {name}
              <div style="opacity:0.75; font-size:0.85rem; margin-top:2px;">
                Baz: {serving_size:g} {unit} · Kaynak: <b>{source_badge}</b>
              </div>
            </div>
            <div style="text-align:right;">
              <div style="font-size: 1.35rem; font-weight:900; color:#1B5E20;">
                {calories:.0f} kcal
              </div>
            </div>
          </div>

          <div style="margin-top:10px;">
            <span class="badge badge-protein">Protein {protein:.1f}g</span>
            <span class="badge badge-carbs">Karb {carbs:.1f}g</span>
            <span class="badge badge-fat">Yağ {fat:.1f}g</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
