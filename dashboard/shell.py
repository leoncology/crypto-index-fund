"""Parts shared by every page: cached data, the fixed bottom status bar and the refresh dialog."""

import os
from datetime import datetime, timezone
from html import escape

import streamlit as st

import config
from dashboard import data, fmt, refresh
from dashboard.theme import mode_badge


# ------------------------------------------------------------------ cached reads (cleared after a refresh)
@st.cache_data(show_spinner=False)
def mode_data(mode):
    """All tables for one mode, read from CSV once and kept until a refresh clears the cache."""
    return data.load_mode_data(mode)


@st.cache_data(show_spinner=False)
def api_status(month_key):
    """(requests used this month, last refresh time). month_key makes the count restart each month."""
    log = config.LOG_DIR / "api_calls.csv"
    return data.api_budget_used(log), data.last_refresh(log)


def current():
    """Mode and its data for the page being drawn."""
    mode = data.current_mode()
    return mode, mode_data(mode)


def _month_key():
    now = datetime.now(timezone.utc)
    return f"{now.year}-{now.month:02d}"


# ------------------------------------------------------------------ refresh confirmation dialog
@st.dialog("Refresh data?", width="medium")
def refresh_dialog():
    """Step 1: dry-run plan and budget. Nothing is requested until "Pull N calls" is pressed."""
    st.html('<div class="dl-sub">Planned requests to the data provider (from the update script\'s dry run)</div>')
    if "refresh_plan" not in st.session_state:
        try:
            with st.spinner("Planning the pull (dry run, no requests)..."):
                st.session_state["refresh_plan"] = refresh.plan_refresh()
        except Exception as e:   # the dry run failed: say so, offer only Cancel
            st.html(f'<div class="dl-err">Could not plan the refresh: {escape(str(e))}</div>')
            if st.button("Cancel", key="dlg_cancel_err"):
                st.session_state.pop("refresh_plan", None)
                st.rerun()
            return
    plan = st.session_state["refresh_plan"]
    used, _ = api_status(_month_key())
    limit = config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT
    after = used + plan["total"]

    rows = "".join(f'<div class="dl-row"><span>{escape(n)}</span><span>{c}</span></div>' for n, c in plan["groups"])
    rows += f'<div class="dl-row tot"><span>Total planned calls</span><span>{plan["total"]}</span></div>'
    used_pct = min(used / limit, 1) * 100
    new_pct = min(plan["total"] / limit, 1 - used_pct / 100) * 100
    over = after > limit
    st.html(
        rows
        + f'<div class="dl-budget"><span>Budget after refresh ({datetime.now(timezone.utc):%b})</span>'
          f'<span class="{"loss" if over else ""}">{fmt.count(after)} / {fmt.count(limit)}</span></div>'
        + f'<div class="dl-bar"><i style="width:{used_pct:.1f}%; background:#7B63FF"></i>'
          f'<i style="width:{new_pct:.1f}%; background:{"#FF6B6B" if over else "#9F9AFF"}"></i></div>'
        + f'<div class="dl-sub">Data through {escape(plan.get("through") or "yesterday (UTC)")}. '
          f'The account allows about {config.BLOCKWORKS_CALLS_PER_HOUR} history calls per hour, so this takes '
          f'about {refresh.hours_needed(plan["total"]):.1f} hours ({refresh.hourly_blocks(plan["total"])} hourly '
          f'blocks). It runs in the background; the status bar shows its progress.</div>'
        + '<div class="dl-note">No orders are placed. This only downloads data.</div>')

    problems = refresh.blockers(plan["total"], used)
    if problems:
        st.html("".join(f'<div class="dl-err">{escape(p)}</div>' for p in problems))

    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Cancel", key="dlg_cancel"):
            st.session_state.pop("refresh_plan", None)   # plan again next time
            st.rerun()                                    # closes the dialog; nothing was requested
        if st.button(f"Pull {plan['total']} calls", key="dlg_pull", type="primary", disabled=bool(problems)):
            # The ONLY place a real pull starts: Leon pressed this button himself.
            try:
                refresh.start_real_refresh(plan, used, data.next_rebalance_date())
                st.session_state["refresh_started"] = True
            except Exception as e:
                st.session_state["refresh_error"] = str(e)
            st.session_state.pop("refresh_plan", None)
            st.rerun()


# ------------------------------------------------------------------ bottom status bar
def _status_html(mode, used, last):
    limit = config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT
    share = used / limit if limit else 0
    over = share >= config.DASHBOARD_BUDGET_WARN_SHARE
    if last is None:
        last_html = '<span class="v">Never</span>'
    elif refresh.stale(last):
        last_html = f'<span class="stale">{last:%Y-%m-%d %H:%M} UTC (stale)</span>'
    else:
        last_html = f'<span class="v">{last:%Y-%m-%d %H:%M} UTC</span>'
    job = refresh.read_status()
    job_html = ""
    if job and job.get("state") == "running":
        job_html = f'<span class="v">Refreshing: {escape(job.get("step", ""))}</span>'
    return (f'<div class="sb"><span class="section-label" style="margin:0">Status</span>{mode_badge(mode, big=True)}'
            f'<span>Last refresh {last_html}</span>'
            f'<span>Next rebalance <span class="v">{data.next_rebalance_date():%Y-%m-%d}</span></span>{job_html}'
            f'<span class="push"><span>API budget · {datetime.now(timezone.utc):%b}</span>'
            f'<span class="bar"><i style="width:{min(share, 1) * 100:.1f}%"></i></span>'
            f'<span class="{"over" if over else ""}">{fmt.count(used)} / {fmt.count(limit)} requests</span></span></div>')


def _check_job():
    """Notice when a background refresh finishes: clear the cache and toast on success."""
    job = refresh.read_status()
    if not job or job.get("state") == "running":
        return
    stamp = job.get("finished_utc")
    if st.session_state.get("job_seen") == stamp:
        return   # already reported this finished job
    first_look = "job_seen" not in st.session_state
    st.session_state["job_seen"] = stamp
    if first_look and not st.session_state.get("refresh_started"):
        return   # a job from an earlier session: don't toast it again
    st.session_state["refresh_started"] = False
    if job.get("state") == "success" and job.get("real"):
        st.cache_data.clear()   # re-read every CSV
        st.toast(f"Data refreshed · {job.get('calls', 0)} calls")
        st.rerun(scope="app")
    elif job.get("state") == "error":
        st.session_state["refresh_error"] = job.get("message", "unknown error")
        st.rerun(scope="app")


def _status_body():
    mode = data.current_mode()
    _check_job()
    used, last = api_status(_month_key())
    with st.container(key="statusbar", horizontal=True, vertical_alignment="center"):
        st.html(_status_html(mode, used, last))
        if os.getenv("DASHBOARD_READONLY"):   # hosted copy (Vercel): show the status, offer no data pull
            return
        running = refresh.is_running()
        label = "Pulling data…" if running else "Refresh data"
        if st.button(label, key="refresh_btn", type="primary", disabled=running):
            st.session_state.pop("refresh_plan", None)   # fresh dry run every time the dialog opens
            refresh_dialog()


def status_bar():
    """Draw the fixed bottom bar. While a refresh runs it re-checks the job every 15 seconds."""
    if st.session_state.get("refresh_error"):
        st.html(f'<div class="banner" style="background:rgba(255,107,107,0.14)"><b>Refresh failed.</b> '
                f'{escape(st.session_state["refresh_error"])} The old data is still shown.</div>')
        if st.button("Dismiss", key="dismiss_err"):
            st.session_state.pop("refresh_error", None)
            st.rerun()
    st.fragment(_status_body, run_every=15 if refresh.is_running() else None)()
