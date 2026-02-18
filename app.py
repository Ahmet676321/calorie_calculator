"""
Uygulama giriş dosyası.

- Sayfa konfigürasyonu (Ana sayfa)
- CSS yükleme
- Seed
- Sidebar karşılama alanı (Türkçe tarih + hedef)
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from utils.db import seed_foods
from services.log_service import get_calorie_goal


def load_css() -> None:
    """
    assets/style.css dosyasını tüm sayfalara uygular.
    """
    try:
        with open("assets/style.css", "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    except Exception:
        # DÜZELTME: CSS okunamazsa uygulama çökmesin
        pass


def _format_turkish_date(d: date) -> str:
    """
    Tarihi Türkçe formatlar: '18 Şubat 2026 Çarşamba'
    """
    months = {
        1: "Ocak", 2: "Şubat", 3: "Mart", 4: "Nisan", 5: "Mayıs", 6: "Haziran",
        7: "Temmuz", 8: "Ağustos", 9: "Eylül", 10: "Ekim", 11: "Kasım", 12: "Aralık"
    }
    weekdays = {
        0: "Pazartesi", 1: "Salı", 2: "Çarşamba", 3: "Perşembe",
        4: "Cuma", 5: "Cumartesi", 6: "Pazar"
    }
    return f"{d.day} {months[d.month]} {d.year} {weekdays[d.weekday()]}"


def _render_sidebar() -> None:
    """
    Sidebar karşılama alanını render eder (istenen tasarım).
    """
    with st.sidebar:
        # Büyük emoji + başlık
        st.markdown(
            """
            <div style="text-align:center; padding-top: 6px;">
              <div style="font-size: 52px; line-height: 1;">🥗</div>
              <div style="font-size: 22px; font-weight: 800; color: #1B5E20;">
                Kalori Takip
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()  # DÜZELTME: istenen ince ayırıcı çizgi

        st.markdown("### 👋 Hoş geldin!")

        # Bugünün tarihi (Türkçe format)
        today_tr = _format_turkish_date(date.today())
        st.markdown(f"📅 **{today_tr}**")

        # Hedef özeti
        try:
            goal = int(get_calorie_goal())
        except Exception:
            goal = 2000  # DÜZELTME: hedef okunamazsa default

        st.markdown(f"🎯 **Günlük Hedef:** **{goal} kcal**")

        st.divider()

        st.markdown(
            """
            <div style="text-align:center; font-size: 12px; opacity: 0.8;">
              v1.0 • Made with ❤️
            </div>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    """
    Ana sayfa.
    """
    st.set_page_config(
        page_title="🥗 Ana Sayfa",  # DÜZELTME: sayfa adı
        page_icon="🥗",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    load_css()

    # DÜZELTME: Seed işlemi session_state ile sadece 1 kez
    if not st.session_state.get("_seed_done", False):
        try:
            seed_foods()
        except Exception:
            pass
        st.session_state["_seed_done"] = True

    _render_sidebar()

    st.title("🥗 Ana Sayfa")
    st.markdown(
        """
        **Kalori Takip** ile günlük öğünlerini kaydet, hedefini takip et ve raporlarını gör.

        **Neler var?**
        - 📋 Günlük takip (öğün ekle/sil)
        - 🔍 Yemek arama (local + Open Food Facts)
        - 📊 Raporlar (son 7/30 gün + aylık özet)
        """
    )
    st.info("Soldaki menüden sayfalara geçebilirsin.")


if __name__ == "__main__":
    main()
