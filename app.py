"""
Airport Fuel Daily Reporting — Streamlit UI.

Run locally: streamlit run app.py
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import compute_report_dataframe, empty_report_message
from export_excel import export_locations_to_excel
from models import (
    DailyEntry,
    SessionConstants,
    constants_to_dict,
    daily_entry_to_dict,
    dict_to_constants,
    dict_to_daily_entry,
)
from session_io import deserialize_session, serialize_session

EXPORTS_DIR = Path(__file__).resolve().parent / "exports"

# Brand: white-first, red + black accents (tuned for contrast; charts match CSS)
_BRAND_RED = "#DC2626"
_BRAND_RED_SOFT = "rgba(220, 38, 38, 0.12)"
_BRAND_BLACK = "#171717"
_BRAND_MUTED = "#52525B"
_CHART_PAPER = "#FFFFFF"
_CHART_GRID = "#E4E4E7"


def _inject_brand_styles() -> None:
    st.markdown(
        f"""
        <style>
            .stApp {{
                background: #FFFFFF;
            }}
            .block-container {{
                padding-top: 2rem;
                max-width: 1200px;
            }}
            h1 {{
                color: {_BRAND_BLACK} !important;
                font-weight: 700 !important;
                letter-spacing: -0.02em;
                border-bottom: 3px solid {_BRAND_RED};
                padding-bottom: 0.35rem;
            }}
            h2, h3 {{
                color: {_BRAND_BLACK} !important;
            }}
            [data-testid="stHeader"] {{
                background: #FFFFFF;
                border-bottom: 1px solid #E4E4E7;
            }}
            [data-testid="stSidebar"] {{
                background: #FAFAFA;
                border-right: 1px solid #E4E4E7;
            }}
            [data-testid="stSidebar"] .stMarkdown h1,
            [data-testid="stSidebar"] .stMarkdown h2,
            [data-testid="stSidebar"] .stMarkdown h3 {{
                color: {_BRAND_BLACK} !important;
            }}
            div[data-baseweb="tab-list"] button {{
                color: {_BRAND_BLACK} !important;
                font-weight: 600 !important;
            }}
            div[data-baseweb="tab-list"] button[aria-selected="true"] {{
                color: {_BRAND_RED} !important;
                border-bottom-color: {_BRAND_RED} !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _plotly_brand_layout(
    fig: go.Figure,
    *,
    title: str,
    yaxis_title: str,
    show_legend: bool = False,
) -> None:
    layout: dict = dict(
        title=dict(text=title, font=dict(color=_BRAND_BLACK, size=17)),
        paper_bgcolor=_CHART_PAPER,
        plot_bgcolor=_CHART_PAPER,
        font=dict(color=_BRAND_BLACK, size=12),
        xaxis=dict(
            title="Date",
            showgrid=True,
            gridcolor=_CHART_GRID,
            zeroline=False,
            linecolor=_CHART_GRID,
        ),
        yaxis=dict(
            title=yaxis_title,
            showgrid=True,
            gridcolor=_CHART_GRID,
            zeroline=False,
        ),
        showlegend=show_legend,
        margin=dict(l=48, r=32, t=56, b=48),
        hovermode="x unified",
    )
    if show_legend:
        layout["legend"] = dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(color=_BRAND_BLACK),
        )
    fig.update_layout(**layout)


def _format_date_mdy_slash(d: Any) -> str:
    """M/D/YYYY, no leading zeros, slashes, no time (for table display)."""
    if d is None or (isinstance(d, float) and pd.isna(d)):
        return ""
    ts = pd.Timestamp(d)
    return f"{ts.month}/{ts.day}/{ts.year}"


def _report_df_display(df: pd.DataFrame) -> pd.DataFrame:
    """Table view: Date as formatted string; charts/export use raw `_report_df()`."""
    if df.empty:
        return df
    out = df.copy()
    if "Date" in out.columns:
        out["Date"] = out["Date"].map(_format_date_mdy_slash)
    return out


def _full_precision_column_config(df: pd.DataFrame) -> dict[str, Any]:
    """Avoid Streamlit default rounding on floats; keep full numeric precision in the table."""
    cfg: dict[str, Any] = {}
    for col in df.columns:
        s = df[col]
        if col == "Date":
            cfg[col] = st.column_config.TextColumn(col)
        elif pd.api.types.is_datetime64_any_dtype(s):
            cfg[col] = st.column_config.DatetimeColumn(col, format="YYYY-MM-DD")
        elif pd.api.types.is_integer_dtype(s):
            cfg[col] = st.column_config.NumberColumn(col, format="%d")
        elif pd.api.types.is_float_dtype(s):
            cfg[col] = st.column_config.NumberColumn(col, format="%.15g")
        else:
            cfg[col] = st.column_config.Column(col)
    return cfg


def _normalize_entry_date(raw: Any) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        return date.fromisoformat(raw[:10])
    return pd.Timestamp(raw).date()


def _entry_dates_sorted(entries: list) -> list[date]:
    dates = [_normalize_entry_date(e["entry_date"]) for e in entries]
    return sorted(dates)


def _get_daily_entry_for_date(entries: list, d: date) -> DailyEntry | None:
    for e in entries:
        if _normalize_entry_date(e["entry_date"]) == d:
            return dict_to_daily_entry(e)
    return None


def _init_state() -> None:
    if "constants" not in st.session_state:
        st.session_state.constants = None
    if "entries" not in st.session_state:
        st.session_state.entries = []


def _pop_session_widget_keys() -> None:
    for k in (
        "daily_entry_date",
        "daily_entry_date_widget",
        "_pending_next_daily_date",
        "_session_upload_hash",
        "_session_upload_hash_start",
        "session_json_upload",
        "session_json_upload_start",
        "upd_pick",
        "_upd_prev_pick",
        "upd_usage",
        "upd_delivery",
        "upd_var",
        "upd_sell",
        "upd_purch",
        "remove_date_pick",
    ):
        st.session_state.pop(k, None)


def _hard_clear_session() -> None:
    st.session_state.constants = None
    st.session_state.entries = []
    st.session_state.pop("_last_export_path", None)
    _pop_session_widget_keys()


def _apply_loaded_session(constants: dict, entries: list) -> None:
    """Restore constants + entries; reset widgets and set a sensible next date for daily entry."""
    st.session_state.constants = constants
    st.session_state.entries = entries
    _pop_session_widget_keys()
    sd = dict_to_constants(constants).start_date
    if entries:
        mx = max(_normalize_entry_date(e["entry_date"]) for e in entries)
        st.session_state.daily_entry_date_widget = mx + timedelta(days=1)
    else:
        st.session_state.daily_entry_date_widget = sd
    st.session_state.pop("_pending_next_daily_date", None)


@st.dialog("New location")
def _dialog_new_location() -> None:
    st.markdown(
        "A **new location** starts a separate session (new Excel sheet name). "
        "**Download the JSON backup** if you want to reopen this report later."
    )
    c = st.session_state.constants
    payload = serialize_session(c, st.session_state.entries)
    loc_safe = "".join(
        ch if ch not in "\\/*?:" else "_" for ch in str(c.get("location", "session"))
    )
    fname = f"fuel_session_{loc_safe}_{date.today().isoformat()}.json"
    st.download_button(
        "Download session backup (.json)",
        data=payload,
        file_name=fname,
        mime="application/json",
        key="dlg_dl_session_json",
    )
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Discard & start new location", type="primary", key="dlg_newloc_go"):
            _hard_clear_session()
            st.rerun()
    with c2:
        if st.button("Cancel", key="dlg_newloc_cancel"):
            st.rerun()


def _render_edit_constants_form() -> None:
    c = st.session_state.constants
    sd0 = c["start_date"]
    if isinstance(sd0, str):
        sd0 = date.fromisoformat(str(sd0)[:10])
    with st.form("edit_constants"):
        loc = st.text_input("Location / Excel sheet name", value=str(c["location"]))
        mvi = st.number_input(
            "MVI Total Fuel Taxes/fees ($/gal)",
            value=float(c["mvi_total_fuel_taxes_per_gallon"]),
            format="%.4f",
        )
        num_tanks = st.number_input(
            "Number of Tanks",
            min_value=1,
            value=int(c["num_tanks"]),
            step=1,
        )
        purch_tax = st.number_input(
            "Purchasing Total Fuel Taxes/fees ($/gal)",
            value=float(c["purchasing_total_fuel_taxes_per_gallon"]),
            format="%.4f",
        )
        tank_size = st.number_input(
            "Tank Size (gallons)",
            min_value=0.0,
            value=float(c["tank_size_gallons"]),
            step=100.0,
        )
        start_d = st.date_input("Start date (anchor)", value=sd0)
        start_bal = st.number_input(
            "Starting Beginning Fuel Balance (gal)",
            value=float(c["starting_beginning_fuel_balance"]),
            step=100.0,
        )
        fuel_cost = st.number_input(
            "Current Fuel Cost ($/gal)",
            min_value=0.0,
            value=float(c["current_fuel_cost_per_gallon"]),
            format="%.4f",
        )
        if st.form_submit_button("Apply settings"):
            if not loc or not str(loc).strip():
                st.error("Location is required.")
                return
            sc = SessionConstants(
                location=str(loc).strip(),
                mvi_total_fuel_taxes_per_gallon=float(mvi),
                num_tanks=int(num_tanks),
                purchasing_total_fuel_taxes_per_gallon=float(purch_tax),
                tank_size_gallons=float(tank_size),
                start_date=start_d,
                starting_beginning_fuel_balance=float(start_bal),
                current_fuel_cost_per_gallon=float(fuel_cost),
            )
            st.session_state.constants = constants_to_dict(sc)
            st.rerun()


def _report_df() -> pd.DataFrame:
    if st.session_state.constants is None:
        return pd.DataFrame()
    c = dict_to_constants(st.session_state.constants)
    entries = [dict_to_daily_entry(e) for e in st.session_state.entries]
    return compute_report_dataframe(c, entries)


def main() -> None:
    st.set_page_config(
        page_title="Fuel Ledger",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_brand_styles()
    _init_state()

    st.title("Fuel Ledger")

    with st.sidebar:
        st.markdown(
            f'<p style="margin:0 0 0.5rem 0;font-size:0.75rem;font-weight:700;'
            f"letter-spacing:0.08em;color:{_BRAND_RED};text-transform:uppercase;\">"
            f"Control</p>",
            unsafe_allow_html=True,
        )
        st.header("Session")
        if st.session_state.constants is not None:
            c = st.session_state.constants
            st.success(f"Active: **{c['location']}**")

            with st.expander("Save & load session", expanded=False):
                loc_safe = "".join(
                    ch if ch not in '\\/*?:' else "_" for ch in str(c.get("location", "session"))
                )
                json_name = f"fuel_session_{loc_safe}_{date.today().isoformat()}.json"
                st.download_button(
                    label="Download session (.json)",
                    data=serialize_session(c, st.session_state.entries),
                    file_name=json_name,
                    mime="application/json",
                    key="dl_session_json_sidebar",
                )
                st.caption("Keeps location, constants, and all daily rows. Load it later from this sidebar or the start screen.")
                up = st.file_uploader(
                    "Load session file (replaces current)",
                    type=["json"],
                    key="session_json_upload",
                    help="Replaces the active session with the file’s constants and daily data.",
                )
                if up is not None:
                    raw = up.getvalue()
                    h = hash(raw)
                    if st.session_state.get("_session_upload_hash") != h:
                        try:
                            c_new, e_new = deserialize_session(raw)
                            st.session_state._session_upload_hash = h
                            _apply_loaded_session(c_new, e_new)
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))

            with st.expander("Session settings (constants)", expanded=False):
                st.caption(
                    "Change taxes, tanks, costs, or location label. **Daily rows are kept** — the table recalculates."
                )
                _render_edit_constants_form()

            if st.button("New location…"):
                _dialog_new_location()

            df_export = _report_df()
            export_name = (
                f"fuel_report_{c['location']}_{date.today().isoformat()}.xlsx"
            )
            export_name = "".join(ch if ch not in '\\/*?:' else "_" for ch in export_name)
            if st.button("Export to Excel", disabled=df_export.empty):
                path = EXPORTS_DIR / export_name
                export_locations_to_excel(
                    {c["location"]: _report_df_display(df_export)},
                    path,
                )
                st.session_state["_last_export_path"] = str(path)
                st.rerun()
            last = st.session_state.get("_last_export_path")
            if last and Path(last).exists():
                with open(last, "rb") as f:
                    st.download_button(
                        label="Download last export",
                        data=f.read(),
                        file_name=Path(last).name,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="sidebar_download_excel",
                    )
            if st.button("Clear session", type="secondary"):
                _hard_clear_session()
                st.rerun()
        else:
            st.info("Start a session or load a saved .json file.")

    if st.session_state.constants is None:
        _render_start_session()
        return

    tab_daily, tab_table, tab_charts = st.tabs(["Daily entry", "Data table", "Charts"])

    with tab_daily:
        _render_daily_entry()
        col_u, col_e = st.columns(2)
        with col_u:
            if st.button("Undo last entry", disabled=len(st.session_state.entries) == 0):
                st.session_state.entries.pop()
                st.rerun()
        with col_e:
            export_name = (
                f"fuel_report_{st.session_state.constants['location']}_{date.today().isoformat()}.xlsx"
            )
            export_name = "".join(c if c not in '\\/*?:' else "_" for c in export_name)
            if st.button("Export to Excel", key="export_daily_tab"):
                df = _report_df()
                if df.empty:
                    st.warning("No rows to export.")
                else:
                    path = EXPORTS_DIR / export_name
                    export_locations_to_excel(
                        {
                            st.session_state.constants["location"]: _report_df_display(
                                df
                            )
                        },
                        path,
                    )
                    st.session_state["_last_export_path"] = str(path)
                    st.rerun()

    with tab_table:
        df = _report_df()
        if df.empty:
            st.info(empty_report_message())
        else:
            disp = _report_df_display(df)
            st.dataframe(
                disp,
                use_container_width=True,
                hide_index=True,
                column_config=_full_precision_column_config(disp),
            )

    with tab_charts:
        _render_charts(_report_df())


def _render_start_session() -> None:
    st.subheader("Start session")
    up = st.file_uploader(
        "Restore a saved session (.json)",
        type=["json"],
        key="session_json_upload_start",
        help="Reload location, constants, and all daily rows from a file you exported earlier.",
    )
    if up is not None:
        raw = up.getvalue()
        h = hash(raw)
        if st.session_state.get("_session_upload_hash_start") != h:
            try:
                c_new, e_new = deserialize_session(raw)
                st.session_state._session_upload_hash_start = h
                _apply_loaded_session(c_new, e_new)
                st.rerun()
            except ValueError as err:
                st.error(str(err))
    st.divider()
    with st.form("start_session"):
        loc = st.text_input("Location", placeholder="e.g. KATL")
        c1, c2 = st.columns(2)
        with c1:
            mvi = st.number_input(
                "MVI Total Fuel Taxes/fees ($/gal)",
                value=0.0,
                format="%.4f",
            )
            num_tanks = st.number_input("Number of Tanks", min_value=1, value=1, step=1)
            purch_tax = st.number_input(
                "Purchasing Total Fuel Taxes/fees ($/gal)",
                value=0.0,
                format="%.4f",
            )
        with c2:
            tank_size = st.number_input(
                "Tank Size (gallons)",
                min_value=0.0,
                value=10000.0,
                step=100.0,
            )
            start_d = st.date_input("Start Date", value=date.today())
            start_bal = st.number_input(
                "Starting Beginning Fuel Balance (gal)",
                value=0.0,
                step=100.0,
            )
            fuel_cost = st.number_input(
                "Current Fuel Cost ($/gal)",
                min_value=0.0,
                value=2.5,
                format="%.4f",
            )
        submitted = st.form_submit_button("Start session")
        if submitted:
            if not loc or not str(loc).strip():
                st.error("Location is required.")
                return
            sc = SessionConstants(
                location=str(loc).strip(),
                mvi_total_fuel_taxes_per_gallon=float(mvi),
                num_tanks=int(num_tanks),
                purchasing_total_fuel_taxes_per_gallon=float(purch_tax),
                tank_size_gallons=float(tank_size),
                start_date=start_d,
                starting_beginning_fuel_balance=float(start_bal),
                current_fuel_cost_per_gallon=float(fuel_cost),
            )
            st.session_state.constants = constants_to_dict(sc)
            st.session_state.entries = []
            st.session_state.pop("daily_entry_date", None)
            st.session_state.daily_entry_date_widget = start_d
            st.session_state.pop("_pending_next_daily_date", None)
            st.rerun()


def _render_daily_entry() -> None:
    constants = st.session_state.constants
    sd = dict_to_constants(constants).start_date
    entries = st.session_state.entries

    # Widget uses `daily_entry_date_widget` only — never assign this key after the widget runs.
    # Next-day default is staged in `_pending_next_daily_date` and applied here before `date_input`.
    if "_pending_next_daily_date" in st.session_state:
        st.session_state.daily_entry_date_widget = st.session_state.pop(
            "_pending_next_daily_date"
        )

    if "daily_entry_date_widget" not in st.session_state:
        st.session_state.daily_entry_date_widget = sd

    st.subheader("Add daily entry")
    with st.form("daily_entry"):
        d1, d2 = st.columns(2)
        with d1:
            entry_date = st.date_input(
                "Date",
                min_value=sd,
                key="daily_entry_date_widget",
            )
            usage = st.number_input("Usage (Gallons)", min_value=0.0, value=0.0, step=10.0)
            delivery = st.number_input("Delivery (Gallons)", min_value=0.0, value=0.0, step=10.0)
            daily_var = st.number_input("Daily Variance", value=0.0, step=1.0)
        with d2:
            selling = st.number_input(
                "Selling Price Per Gallon (Before Taxes & Fees)",
                min_value=0.0,
                value=0.0,
                format="%.4f",
            )
            purch_base = st.number_input(
                "Purchasing Price Base",
                min_value=0.0,
                value=0.0,
                format="%.4f",
            )
        add = st.form_submit_button("Add day")
        if add:
            d = entry_date
            existing_dates = {_normalize_entry_date(e["entry_date"]) for e in entries}
            if d in existing_dates:
                st.error(
                    "An entry for this date already exists. Remove that date (see below) or "
                    "use **Update existing day** to replace the numbers."
                )
            elif d < sd:
                st.error("Date cannot be before the session start date.")
            elif existing_dates and d < max(existing_dates):
                mx = max(existing_dates)
                st.error(
                    f"New entries cannot use a date before your latest logged date "
                    f"({_format_date_mdy_slash(pd.Timestamp(mx))}). "
                    f"To correct an earlier day, use **Update existing day**."
                )
            else:
                ent = DailyEntry(
                    entry_date=d,
                    usage_gallons=float(usage),
                    delivery_gallons=float(delivery),
                    daily_variance=float(daily_var),
                    selling_price_per_gallon_before_taxes=float(selling),
                    purchasing_price_base=float(purch_base),
                )
                st.session_state.entries.append(daily_entry_to_dict(ent))
                st.session_state._pending_next_daily_date = d + timedelta(days=1)
                st.rerun()

    with st.expander("Update existing day", expanded=False):
        if not entries:
            st.caption("Add at least one day before updating.")
        else:
            sorted_dates = _entry_dates_sorted(entries)
            if st.session_state.get("upd_pick") not in sorted_dates:
                st.session_state.upd_pick = sorted_dates[0]
                st.session_state._upd_prev_pick = None

            st.selectbox(
                "Date to update",
                options=sorted_dates,
                format_func=lambda x: _format_date_mdy_slash(pd.Timestamp(x)),
                key="upd_pick",
            )
            pick_now = st.session_state.upd_pick
            if st.session_state.get("_upd_prev_pick") != pick_now:
                cur_e = _get_daily_entry_for_date(entries, pick_now)
                if cur_e:
                    st.session_state.upd_usage = float(cur_e.usage_gallons)
                    st.session_state.upd_delivery = float(cur_e.delivery_gallons)
                    st.session_state.upd_var = float(cur_e.daily_variance)
                    st.session_state.upd_sell = float(cur_e.selling_price_per_gallon_before_taxes)
                    st.session_state.upd_purch = float(cur_e.purchasing_price_base)
                st.session_state._upd_prev_pick = pick_now

            with st.form("update_existing_day"):
                u1, u2 = st.columns(2)
                with u1:
                    usage_u = st.number_input(
                        "Usage (Gallons)",
                        min_value=0.0,
                        step=10.0,
                        key="upd_usage",
                    )
                    delivery_u = st.number_input(
                        "Delivery (Gallons)",
                        min_value=0.0,
                        step=10.0,
                        key="upd_delivery",
                    )
                    daily_var_u = st.number_input(
                        "Daily Variance",
                        step=1.0,
                        key="upd_var",
                    )
                with u2:
                    selling_u = st.number_input(
                        "Selling Price Per Gallon (Before Taxes & Fees)",
                        min_value=0.0,
                        format="%.4f",
                        key="upd_sell",
                    )
                    purch_base_u = st.number_input(
                        "Purchasing Price Base",
                        min_value=0.0,
                        format="%.4f",
                        key="upd_purch",
                    )
                if st.form_submit_button("Save update for this day"):
                    pick_save = st.session_state.upd_pick
                    replacement = DailyEntry(
                        entry_date=pick_save,
                        usage_gallons=float(usage_u),
                        delivery_gallons=float(delivery_u),
                        daily_variance=float(daily_var_u),
                        selling_price_per_gallon_before_taxes=float(selling_u),
                        purchasing_price_base=float(purch_base_u),
                    )
                    new_dict = daily_entry_to_dict(replacement)
                    for i, e in enumerate(st.session_state.entries):
                        if _normalize_entry_date(e["entry_date"]) == pick_save:
                            st.session_state.entries[i] = new_dict
                            break
                    st.session_state._upd_prev_pick = None
                    st.rerun()

    with st.expander("Remove a day", expanded=False):
        if not entries:
            st.caption("Nothing to remove yet.")
        else:
            sorted_dates_rm = _entry_dates_sorted(entries)
            rm_pick = st.selectbox(
                "Date to remove",
                options=sorted_dates_rm,
                format_func=lambda x: _format_date_mdy_slash(pd.Timestamp(x)),
                key="remove_date_pick",
            )
            if st.button("Remove this day", key="remove_day_btn"):
                st.session_state.entries = [
                    e
                    for e in st.session_state.entries
                    if _normalize_entry_date(e["entry_date"]) != rm_pick
                ]
                left = _entry_dates_sorted(st.session_state.entries)
                if not left or st.session_state.get("upd_pick") not in left:
                    st.session_state.pop("upd_pick", None)
                    st.session_state._upd_prev_pick = None
                st.rerun()


def _render_charts(df: pd.DataFrame) -> None:
    if df.empty:
        st.info(empty_report_message())
        return

    x = df["Date"]

    st.markdown(
        f'<p style="color:{_BRAND_MUTED};margin:0 0 0.75rem 0;font-size:0.95rem;">'
        f"<strong style=\"color:{_BRAND_BLACK};\">Fuel usage</strong> — gallons per reporting day.</p>",
        unsafe_allow_html=True,
    )
    fig_usage = go.Figure()
    fig_usage.add_trace(
        go.Scatter(
            x=x,
            y=df["Usage (Gallons)"],
            name="Fuel usage",
            mode="lines",
            line=dict(color=_BRAND_RED, width=2.5),
            fill="tozeroy",
            fillcolor=_BRAND_RED_SOFT,
        )
    )
    _plotly_brand_layout(fig_usage, title="Fuel usage", yaxis_title="Gallons")
    st.plotly_chart(fig_usage, use_container_width=True)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig1 = go.Figure()
        fig1.add_trace(
            go.Scatter(
                x=x,
                y=df["Ending Fuel Balance"],
                name="Ending balance",
                line=dict(color=_BRAND_BLACK, width=2),
            )
        )
        _plotly_brand_layout(fig1, title="Ending fuel balance", yaxis_title="Gallons")
        fig1.update_layout(showlegend=False)
        st.plotly_chart(fig1, use_container_width=True)
    with c2:
        fig3 = go.Figure()
        fig3.add_trace(
            go.Scatter(
                x=x,
                y=df["Delivery (Gallons)"],
                name="Delivery",
                line=dict(color=_BRAND_RED, width=2),
            )
        )
        _plotly_brand_layout(fig3, title="Delivery", yaxis_title="Gallons")
        fig3.update_layout(showlegend=False)
        st.plotly_chart(fig3, use_container_width=True)

    fig4 = go.Figure()
    fig4.add_trace(
        go.Scatter(
            x=x,
            y=df["Month to Date Variance"],
            name="MTD variance",
            line=dict(color=_BRAND_BLACK, width=2),
        )
    )
    _plotly_brand_layout(fig4, title="Month to date variance", yaxis_title="Gallons")
    fig4.update_layout(showlegend=False)
    st.plotly_chart(fig4, use_container_width=True)

    fig5 = go.Figure()
    fig5.add_trace(
        go.Scatter(
            x=x,
            y=df["Average Days of Fuel on Hand"],
            name="Avg days on hand",
            mode="lines+markers",
            line=dict(color=_BRAND_RED, width=2),
            marker=dict(size=6, color=_BRAND_RED),
            connectgaps=False,
        )
    )
    _plotly_brand_layout(fig5, title="Average days of fuel on hand", yaxis_title="Days")
    fig5.update_layout(showlegend=False)
    st.plotly_chart(fig5, use_container_width=True)


def _running_inside_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx() is not None
    except Exception:
        return False


if __name__ == "__main__":
    if not _running_inside_streamlit():
        raise SystemExit(
            "This app must be started with Streamlit, not plain Python.\n\n"
            "  streamlit run app.py\n\n"
            "Or:\n\n"
            "  python -m streamlit run app.py\n"
        )
    main()
