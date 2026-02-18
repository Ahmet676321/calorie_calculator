"""
🔍 Yemek Ara
"""

from __future__ import annotations

import streamlit as st

from app import load_css
from components.food_card import render_food_card
from services.food_service import search_food, save_food_from_api

load_css()


def main() -> None:
    st.title("🔍 Yemek Ara")

    st.session_state.setdefault("search_results", [])

    query = st.text_input("Yemek ara", placeholder="örn: tavuk, yoğurt, simit, cola...")

    c1, c2 = st.columns([0.35, 0.65])
    with c1:
        if st.button("🔎 Ara", use_container_width=True):
            if not (query or "").strip():
                st.warning("Lütfen arama için bir şey yaz.")  # DÜZELTME: boş arama engeli
            else:
                with st.spinner("Aranıyor..."):  # DÜZELTME: spinner
                    try:
                        st.session_state["search_results"] = search_food(query)
                        if not st.session_state["search_results"]:
                            st.info("Veri bulunamadı.")
                    except Exception:
                        st.error("Arama sırasında hata oluştu.")
    with c2:
        st.caption("Local veritabanı öncelikli, azsa Open Food Facts ile tamamlar.")

    results = st.session_state.get("search_results") or []
    if results:
        st.subheader("Sonuçlar")
        for idx, item in enumerate(results):
            render_food_card(item)

            if item.get("source") == "api":
                btn_key = f"save_{idx}_{item.get('name','')}".replace(" ", "_")[:200]
                if st.button("💾 Local'a Kaydet", key=btn_key, use_container_width=True):
                    with st.spinner("Kaydediliyor..."):  # DÜZELTME: spinner
                        ok = save_food_from_api(item)
                    if ok:
                        st.success("Kaydedildi ✅")
                    else:
                        st.error("Kaydetme başarısız.")

            st.write("")


if __name__ == "__main__":
    main()
