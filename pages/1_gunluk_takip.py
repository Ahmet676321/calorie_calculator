"""
📋 Günlük Öğün Takibi
"""

from __future__ import annotations

from datetime import date as dt_date
from typing import Any, Dict, List

import streamlit as st

from app import load_css
from services.food_service import search_food
from services.log_service import (
    add_log,
    delete_log,
    get_calorie_goal,
    get_daily_summary,
    get_logs_by_date,
    save_calorie_goal,
)

load_css()

MEAL_TYPES = ["kahvaltı", "öğle", "akşam", "atıştırmalık"]


def _quantity_input_config(unit: str) -> tuple[str, int, int, int]:
    """Unit'e göre miktar input ayarı."""
    u = (unit or "gram").strip().lower()
    if u == "adet":
        return "Miktar (adet)", 1, 50, 1
    if u == "ml":
        return "Miktar (ml)", 1, 5000, 10
    return "Miktar (g)", 1, 2000, 1


def _scaled_preview(food: Dict[str, Any], quantity: float) -> Dict[str, float]:
    """Baz değerlerden miktara göre önizleme hesaplar."""
    serving_size = float(food.get("serving_size", 100) or 100)
    if serving_size <= 0:
        serving_size = 100.0
    ratio = float(quantity) / serving_size
    return {
        "calories": float(food.get("calories", 0) or 0) * ratio,
        "protein": float(food.get("protein", 0) or 0) * ratio,
        "carbs": float(food.get("carbs", 0) or 0) * ratio,
        "fat": float(food.get("fat", 0) or 0) * ratio,
    }


def _render_colored_progress(current: float, goal: float) -> None:
    """Hedefe göre renkli progress bar."""
    g = float(goal) if goal and goal > 0 else 0.0
    c = float(current) if current and current > 0 else 0.0

    if g <= 0:
        st.info("Kalori hedefi 0 görünüyor. Hedef belirleyince progress çalışır.")
        return

    ratio = c / g
    pct = min(max(ratio * 100.0, 0.0), 200.0)

    if ratio <= 0.85:
        color = "#43A047"
        label = "İyi gidiyor"
    elif ratio <= 1.0:
        color = "#FFA726"
        label = "Hedefe yaklaştın"
    else:
        color = "#E53935"
        label = "Hedef aşıldı"

    st.markdown(
        f"""
        <div style="margin-top:8px;margin-bottom:6px;">
          <div style="display:flex;justify-content:space-between;font-size:0.9rem;">
            <span><b>{int(c)}</b> / <b>{int(g)}</b> kcal</span>
            <span style="font-weight:700;color:{color};">{label} (%{ratio*100:.0f})</span>
          </div>
          <div style="background:#e5e7eb;border-radius:10px;height:14px;overflow:hidden;">
            <div style="width:{pct}%;background:{color};height:14px;"></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _safe_rerun() -> None:
    """
    st.rerun sonsuz döngüye girmesin diye flag kontrolü.
    """
    if "rerun_flag" not in st.session_state:
        st.session_state["rerun_flag"] = True  # DÜZELTME: rerun flag
        st.rerun()


def main() -> None:
    st.title("📋 Günlük Öğün Takibi")

    st.session_state.setdefault("search_results", [])
    st.session_state.setdefault("selected_food", None)

    # DÜZELTME: gelecek tarihe log eklenmesin (max_value=today)
    selected_date_obj = st.date_input("Tarih seç", value=dt_date.today(), max_value=dt_date.today())
    selected_date = selected_date_obj.isoformat()

    logs = get_logs_by_date(selected_date)
    summary = get_daily_summary(selected_date)

    left, right = st.columns([1.15, 0.85], gap="large")

    with left:
        st.subheader("➕ Öğün Ekle")

        query = st.text_input("Yemek adı ara", placeholder="örn: tavuk, yoğurt, simit")

        col_a, col_b = st.columns([0.35, 0.65])
        with col_a:
            if st.button("🔎 Ara", use_container_width=True):
                if not (query or "").strip():
                    st.warning("Lütfen arama için bir yemek adı yaz.")  # DÜZELTME: boş arama uyarı
                else:
                    with st.spinner("Aranıyor..."):  # DÜZELTME: spinner
                        try:
                            st.session_state["search_results"] = search_food(query)
                            st.session_state["selected_food"] = None
                            if not st.session_state["search_results"]:
                                st.warning("Sonuç bulunamadı.")
                        except Exception:
                            st.error("Arama sırasında bir hata oluştu.")
        with col_b:
            st.caption("Sonuç azsa Open Food Facts ile tamamlar.")

        results: List[Dict[str, Any]] = st.session_state.get("search_results") or []
        if results:
            options = []
            for i, r in enumerate(results):
                src = r.get("source", "local")
                options.append(f"{r.get('name','İsimsiz')} · ({src}) · #{i}")

            selected_label = st.selectbox("Sonuçlardan seç", options=options, index=0)
            try:
                idx = int(selected_label.split("#")[-1].strip())
                st.session_state["selected_food"] = results[idx]
            except Exception:
                st.session_state["selected_food"] = None
                st.error("Seçim okunamadı.")

        selected_food = st.session_state.get("selected_food")
        if selected_food:
            name = selected_food.get("name", "İsimsiz")
            unit = (selected_food.get("unit") or "gram").strip().lower()
            serving_size = float(selected_food.get("serving_size", 100) or 100)

            st.markdown(f"**Seçilen:** {name}")
            st.caption(f"Baz: {serving_size:g} {unit}")

            label, min_v, max_v, step = _quantity_input_config(unit)
            default_qty = 1 if unit == "adet" else 100
            quantity = st.number_input(label, min_value=1, max_value=max_v, value=default_qty, step=step)  # DÜZELTME: min=1

            meal_type = st.selectbox("Öğün tipi", options=MEAL_TYPES, index=0)

            prev = _scaled_preview(selected_food, float(quantity))
            st.info(
                f"Önizleme: **{prev['calories']:.0f} kcal**, "
                f"P **{prev['protein']:.1f}g**, K **{prev['carbs']:.1f}g**, Y **{prev['fat']:.1f}g**"
            )

            if st.button("✅ Ekle", type="primary", use_container_width=True):
                with st.spinner("Kaydediliyor..."):  # DÜZELTME: spinner
                    ok = add_log(
                        date=selected_date,
                        meal_type=meal_type,
                        food_id=selected_food.get("id"),
                        food_name=selected_food.get("name", ""),
                        quantity=float(quantity),
                        calories=float(selected_food.get("calories", 0) or 0),
                        protein=float(selected_food.get("protein", 0) or 0),
                        carbs=float(selected_food.get("carbs", 0) or 0),
                        fat=float(selected_food.get("fat", 0) or 0),
                        unit=unit,
                    )
                if ok:
                    st.success("Kayıt eklendi ✅")
                    _safe_rerun()  # DÜZELTME: flag ile rerun
                else:
                    st.error("Kayıt eklenemedi.")

    with right:
        st.subheader("📌 Günlük Özet")

        current_goal = get_calorie_goal()
        goal_input = st.number_input("Günlük kalori hedefi (kcal)", min_value=0, max_value=20000, value=int(current_goal), step=50)

        if st.button("💾 Hedefi Kaydet", use_container_width=True):
            ok = save_calorie_goal(int(goal_input))
            if ok:
                st.success("Hedef kaydedildi ✅")
            else:
                st.error("Hedef kaydedilemedi.")

        _render_colored_progress(float(summary.get("calories", 0.0)), float(goal_input))

        c1, c2, c3 = st.columns(3)
        c1.metric("Protein", f"{summary.get('protein', 0.0):.1f} g")
        c2.metric("Karbonhidrat", f"{summary.get('carbs', 0.0):.1f} g")
        c3.metric("Yağ", f"{summary.get('fat', 0.0):.1f} g")

    st.subheader("🧾 Günlük Kayıtlar")

    if not logs:
        st.info("Bu güne ait kayıt yok.")
        return

    grouped: Dict[str, List[Dict[str, Any]]] = {m: [] for m in MEAL_TYPES}
    for row in logs:
        grouped.setdefault(row.get("meal_type", "diğer"), []).append(row)

    for meal_type in MEAL_TYPES:
        items = grouped.get(meal_type, [])
        if not items:
            continue

        with st.expander(f"🍽️ {meal_type.title()} ({len(items)} kayıt)", expanded=True):
            header = st.columns([2.2, 1.0, 0.9, 0.9, 0.9, 0.9, 0.6])
            header[0].markdown("**Yemek**")
            header[1].markdown("**Miktar**")
            header[2].markdown("**Kalori**")
            header[3].markdown("**Protein**")
            header[4].markdown("**Karb**")
            header[5].markdown("**Yağ**")
            header[6].markdown("**Sil**")

            for r in items:
                cols = st.columns([2.2, 1.0, 0.9, 0.9, 0.9, 0.9, 0.6])
                cols[0].write(r.get("food_name", ""))
                cols[1].write(f"{float(r.get('quantity', 0)):.0f} {r.get('unit','gram')}")
                cols[2].write(f"{float(r.get('calories', 0)):.0f}")
                cols[3].write(f"{float(r.get('protein', 0)):.1f}")
                cols[4].write(f"{float(r.get('carbs', 0)):.1f}")
                cols[5].write(f"{float(r.get('fat', 0)):.1f}")

                key = f"del_{selected_date}_{meal_type}_{r.get('id')}"
                if cols[6].button("🗑️", key=key):
                    with st.spinner("Siliniyor..."):  # DÜZELTME: spinner
                        ok = delete_log(int(r.get("id") or 0))
                    if ok:
                        st.success("Kayıt silindi ✅")
                        _safe_rerun()  # DÜZELTME: flag ile rerun
                    else:
                        # DÜZELTME: çift tıklama / zaten silinmiş olabilir -> sessizce info
                        st.info("Kayıt zaten silinmiş olabilir.")


if __name__ == "__main__":
    main()
