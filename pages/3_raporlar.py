"""
📊 Raporlar & İstatistikler
"""

from __future__ import annotations

from datetime import timedelta

import plotly.graph_objects as go
import streamlit as st

from app import load_css
from services.report_service import (
    get_calories_by_date_range,
    get_macro_totals,
    get_monthly_summary,
)
from services.log_service import get_calorie_goal
from utils.helpers import today_range_str, parse_yyyy_mm_dd, format_yyyy_mm_dd, this_month_range_str

load_css()


def _last_n_days_range(n_days: int) -> tuple[str, str]:
    """Son N gün aralığını üretir."""
    today_str, _ = today_range_str()
    end = parse_yyyy_mm_dd(today_str)
    start = end - timedelta(days=max(n_days - 1, 0))
    return format_yyyy_mm_dd(start), format_yyyy_mm_dd(end)


def _last_6_months_options() -> list[tuple[int, int, str]]:
    """Son 6 ay seçeneklerini listeler."""
    month_start_str, _ = this_month_range_str()
    cur = parse_yyyy_mm_dd(month_start_str)

    opts: list[tuple[int, int, str]] = []
    for _ in range(6):
        y, m = cur.year, cur.month
        opts.append((y, m, f"{y}-{m:02d}"))
        prev_day = cur - timedelta(days=1)
        cur = prev_day.replace(day=1)
    return opts


def main() -> None:
    st.title("📊 Raporlar & İstatistikler")

    choice = st.radio("Zaman Aralığı", ["Son 7 Gün", "Son 30 Gün"], horizontal=True)
    start_date, end_date = _last_n_days_range(7 if choice == "Son 7 Gün" else 30)

    try:
        goal = int(get_calorie_goal())
    except Exception:
        goal = 0

    with st.spinner("Grafik hazırlanıyor..."):  # DÜZELTME: spinner
        cal_list = get_calories_by_date_range(start_date, end_date)
        macros = get_macro_totals(start_date, end_date)

    st.subheader("Günlük Kalori Takibi")
    if not cal_list:
        st.info("Veri bulunamadı.")  # DÜZELTME: boş veri güvenliği
    else:
        dates = [x["date"] for x in cal_list]
        cals = [float(x["calories"]) for x in cal_list]

        colors = ["#E53935" if goal > 0 and v > goal else "#66BB6A" for v in cals]

        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                x=dates,
                y=cals,
                marker_color=colors,
                hovertemplate="Tarih: %{x}<br>Kalori: %{y:.0f}<extra></extra>",
            )
        )

        if goal > 0:
            fig.add_hline(
                y=goal,
                line_color="#E53935",
                line_width=2,
                annotation_text=f"Hedef: {goal} kcal",
                annotation_position="top left",
            )

        fig.update_layout(
            title="Günlük Kalori Takibi",
            xaxis_title="Tarih",
            yaxis_title="Kalori (kcal)",
            bargap=0.25,
            margin=dict(l=10, r=10, t=50, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Makro Besin Dağılımı")
    total_p = float(macros.get("protein", 0.0))
    total_c = float(macros.get("carbs", 0.0))
    total_f = float(macros.get("fat", 0.0))
    if (total_p + total_c + total_f) <= 0:
        st.info("Veri bulunamadı.")  # DÜZELTME: boş veri güvenliği
    else:
        pie = go.Figure(
            data=[
                go.Pie(
                    labels=["Protein", "Karbonhidrat", "Yağ"],
                    values=[total_p, total_c, total_f],
                    texttemplate="%{label}: %{value:.0f}g (%{percent})",
                    textposition="inside",
                    hovertemplate="%{label}<br>%{value:.1f} g<extra></extra>",
                )
            ]
        )
        pie.update_layout(title="Makro Besin Dağılımı", margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(pie, use_container_width=True)

    st.subheader("Aylık Özet")
    month_opts = _last_6_months_options()
    labels = [x[2] for x in month_opts]
    selected_label = st.selectbox("Ay/Yıl seç (son 6 ay)", options=labels, index=0)
    y, m = next((yy, mm) for (yy, mm, lab) in month_opts if lab == selected_label)

    summary = get_monthly_summary(y, m)

    c1, c2, c3 = st.columns(3)
    c4, c5, c6 = st.columns(3)

    c1.metric("📅 Kayıtlı gün sayısı", f"{summary.get('days_logged', 0)}")
    c2.metric("🔥 Ortalama günlük kalori", f"{summary.get('avg_calories', 0.0):.0f}")

    max_day = summary.get("max_day")
    c3.metric("⬆️ En yüksek kalori günü", f"{max_day['date']} · {max_day['calories']:.0f}" if max_day else "—")

    min_day = summary.get("min_day")
    c4.metric("⬇️ En düşük kalori günü", f"{min_day['date']} · {min_day['calories']:.0f}" if min_day else "—")

    c5.metric("🎯 Hedefe ulaşılan gün", f"{summary.get('days_hit_goal', 0)}")
    c6.metric(
        "🥩/🍞/🧈 Ortalama Makrolar",
        f"P {summary.get('avg_protein', 0.0):.1f}g · "
        f"K {summary.get('avg_carbs', 0.0):.1f}g · "
        f"Y {summary.get('avg_fat', 0.0):.1f}g",
    )


if __name__ == "__main__":
    main()
