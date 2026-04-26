from __future__ import annotations

import calendar
from collections import Counter
from datetime import datetime
from typing import Any

import httpx
import streamlit as st


DEFAULT_API_BASE = "http://localhost:8000"
DEFAULT_TIMEZONE = "America/Los_Angeles"
STATUS_ORDER = {"draft": 0, "confirmed": 1, "synced": 2, "error": 3}
STATUS_EMOJI = {"draft": "⏳", "confirmed": "🟡", "synced": "✅", "error": "⚠️"}
PRIORITY_EMOJI = {"low": "🟢", "medium": "🟡", "high": "🔴"}


def _format_confidence(value: Any) -> str | None:
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if numeric < 0:
        numeric = 0.0
    if numeric > 1:
        numeric = 1.0
    return f"{numeric * 100:.0f}%"


def _inject_theme() -> None:
    st.markdown(
        """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Mali:ital,wght@0,200;0,300;0,400;0,500;0,600;0,700;1,200;1,300;1,400;1,500;1,600;1,700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Mali', sans-serif !important;
    }

    .stApp, .main .block-container {
        background-color: #F5F1EA !important;
    }

    .block-container {
        max-width: 980px;
        padding-top: 1rem;
    }

    h1, h2, h3, h4, h5, h6 {
        color: #4a342a !important;
        font-family: 'Mali', sans-serif !important;
    }

    label, p, .stCaption p, div[data-testid="stMarkdownContainer"] p {
        color: #4a342a !important;
        font-family: 'Mali', sans-serif !important;
    }

    input, textarea {
        background-color: #d7c9b8 !important;
        color: #4a342a !important;
        border-color: #b2967d !important;
        font-family: 'Mali', sans-serif !important;
    }
    [data-baseweb="select"] * {
        background-color: #d7c9b8 !important;
        color: #4a342a !important;
        font-family: 'Mali', sans-serif !important;
    }

    .stButton > button {
        background-color: #b2967d !important;
        color: #F5F1EA !important;
        border: none !important;
        border-radius: 8px !important;
        font-family: 'Mali', sans-serif !important;
        font-weight: 600 !important;
        padding: 0.4rem 1.1rem !important;
    }
    .stButton > button:hover {
        background-color: #7d5a44 !important;
        color: #F5F1EA !important;
    }

    .stTabs [data-baseweb="tab-list"] {
        background-color: #d7c9b8 !important;
        border-radius: 10px !important;
        padding: 4px !important;
        gap: 4px !important;
        width: 100% !important;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent !important;
        color: #7d5a44 !important;
        font-family: 'Mali', sans-serif !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        flex: 1 !important;
        justify-content: center !important;
    }
    .stTabs [aria-selected="true"] {
        background-color: #b2967d !important;
        color: #F5F1EA !important;
    }

    [data-testid="metric-container"] {
        background-color: #d7c9b8 !important;
        border-radius: 8px !important;
        padding: 8px !important;
    }

    hr {
        border-color: #d7c9b8 !important;
    }

    .task-card {
        background-color: #e8e0d4;
        border-left: 4px solid #b2967d;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 10px;
        font-family: 'Mali', sans-serif;
    }
    .task-card .task-title {
        font-size: 1.05em;
        font-weight: 600;
        color: #4a342a;
        margin-bottom: 4px;
    }
    .task-card .task-meta {
        color: #7d5a44;
        font-size: 0.88em;
    }
    .task-card-actionable {
        border-radius: 8px 8px 0 0 !important;
        margin-bottom: 0 !important;
    }
    .element-container:has(.task-card-actionable) + div[data-testid="stHorizontalBlock"] {
        margin-bottom: 10px !important;
        gap: 2px !important;
    }
    .element-container:has(.task-card-actionable) + div[data-testid="stHorizontalBlock"] .stButton > button {
        border-radius: 0 !important;
    }
    .element-container:has(.task-card-actionable) + div[data-testid="stHorizontalBlock"] [data-testid="column"]:first-child .stButton > button {
        border-bottom-left-radius: 8px !important;
    }
    .element-container:has(.task-card-actionable) + div[data-testid="stHorizontalBlock"] [data-testid="column"]:last-child .stButton > button {
        border-bottom-right-radius: 8px !important;
    }

    /* Chat popup: right aligned trigger + fixed-width popup panel */
    .chat-popover-anchor [data-testid="stPopover"] {
        display: flex !important;
        justify-content: flex-end !important;
    }
    [data-testid="stPopoverContent"] {
        width: 440px !important;
        max-width: 440px !important;
    }
    .calendar-event-details {
        color: #2f2119;
        background-color: #e8e0d4;
        border-left: 3px solid #7d5a44;
        border-radius: 6px;
        padding: 6px 8px;
        margin: 4px 0 8px 0;
        font-size: 0.85em;
    }
</style>
        """,
        unsafe_allow_html=True,
    )


def _api_request(method: str, path: str, **kwargs: Any) -> tuple[bool, Any]:
    base = st.session_state.get("api_base", DEFAULT_API_BASE).rstrip("/")
    try:
        with httpx.Client(timeout=20.0) as client:
            response = client.request(method, f"{base}{path}", **kwargs)
        if response.status_code >= 400:
            try:
                payload = response.json()
                return False, payload.get("detail", payload)
            except Exception:
                return False, response.text
        if response.status_code == 204:
            return True, {}
        if not response.content:
            return True, {}
        if response.headers.get("content-type", "").startswith("application/json"):
            return True, response.json()
        return True, {}
    except Exception as exc:
        return False, str(exc)


def _format_datetime(value: str | None) -> str:
    if not value:
        return "Unscheduled"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%b %d · %H:%M")
    except Exception:
        return value


def _load_tasks() -> list[dict[str, Any]]:
    ok, payload = _api_request("GET", "/tasks")
    if not ok:
        st.error(f"Could not load tasks: {payload}")
        return []
    tasks = payload if isinstance(payload, list) else []
    tasks.sort(
        key=lambda item: (
            STATUS_ORDER.get(item.get("status", "draft"), 99),
            item.get("start_at") or "",
            item.get("created_at") or "",
        )
    )
    return tasks


def _render_task_card(task: dict[str, Any], key_prefix: str = "tasks") -> None:
    status = task.get("status", "draft")
    priority = task.get("priority", "medium")
    title = task.get("title") or "Untitled task"
    start = _format_datetime(task.get("start_at"))
    end = _format_datetime(task.get("end_at"))
    timezone = task.get("timezone", DEFAULT_TIMEZONE)
    meta = (
        f"{PRIORITY_EMOJI.get(priority, '🟡')} {priority} · "
        f"{STATUS_EMOJI.get(status, '⏳')} {status} · "
        f"{start} -> {end} · {timezone}"
    )

    st.markdown(
        f"""
        <div class="task-card task-card-actionable">
            <div class="task-title">{title}</div>
            <div class="task-meta">{meta}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button(
            "✓ Confirm",
            key=f"{key_prefix}_confirm_{task['id']}",
            use_container_width=True,
        ):
            ok, payload = _api_request("POST", f"/tasks/{task['id']}/confirm")
            if ok:
                st.success("Task confirmed.")
                st.rerun()
            else:
                st.error(f"Confirm failed: {payload}")
    with c2:
        if st.button(
            "📅 Sync",
            key=f"{key_prefix}_sync_{task['id']}",
            use_container_width=True,
        ):
            ok, payload = _api_request("POST", f"/tasks/{task['id']}/sync")
            if ok and payload.get("status") == "synced":
                st.success("Task synced.")
                st.rerun()
            elif ok:
                st.warning(f"Sync status: {payload.get('status', 'unknown')}")
            else:
                st.error(f"Sync failed: {payload}")
    with c3:
        if st.button(
            "🗑 Delete",
            key=f"{key_prefix}_delete_{task['id']}",
            use_container_width=True,
        ):
            ok, payload = _api_request("DELETE", f"/tasks/{task['id']}")
            if ok:
                st.success("Task deleted.")
                st.rerun()
            else:
                st.error(f"Delete failed: {payload}")

    if task.get("description"):
        st.caption(task["description"])
    if st.session_state.get("show_dev_confidence", False):
        confidence_display = _format_confidence(task.get("confidence"))
        if confidence_display:
            st.caption(f"Dev: confidence {confidence_display}")
    if task.get("clarification_prompts"):
        st.warning("Clarification needed: " + "; ".join(task["clarification_prompts"]))


def _render_add_task_tab(default_timezone: str) -> None:
    st.subheader("Natural-language planner")
    with st.expander("New Task", expanded=True):
        with st.form("create_task_form", clear_on_submit=True):
            raw_text = st.text_area(
                "What do you want to schedule?",
                placeholder="Example: Submit project update EOD Friday, high priority.",
                height=110,
            )
            user_timezone = st.text_input("Timezone", value=default_timezone)
            submit = st.form_submit_button("Add task", use_container_width=True)

        if submit:
            if not raw_text.strip():
                st.warning("Please enter task details.")
                return
            ok, payload = _api_request(
                "POST",
                "/tasks",
                json={"raw_text": raw_text, "user_timezone": user_timezone},
            )
            if ok:
                st.success(f"Task created ({payload.get('pipeline_status', 'draft')}).")
                st.rerun()
            else:
                st.error(f"Create task failed: {payload}")


def _render_tasks_tab(tasks: list[dict[str, Any]]) -> None:
    st.caption(f"Showing {len(tasks)} task(s)")
    status_filter = st.radio(
        "Filter by status",
        ["all", "draft", "confirmed", "synced", "error"],
        horizontal=True,
    )
    filtered = tasks if status_filter == "all" else [t for t in tasks if t.get("status") == status_filter]
    if not filtered:
        st.info("No matching tasks.")
        return
    for task in filtered:
        _render_task_card(task, key_prefix="tasks_tab")


def _render_schedule_tab(tasks: list[dict[str, Any]]) -> None:
    st.subheader("Daily schedule")
    confirmed = [t for t in tasks if t.get("status") == "confirmed" and t.get("start_at")]

    dated_items: list[tuple[dict[str, Any], datetime]] = []
    for task in confirmed:
        try:
            dt = datetime.fromisoformat(task["start_at"].replace("Z", "+00:00"))
            dated_items.append((task, dt))
        except Exception:
            continue

    now = datetime.now()
    years_with_data = sorted({dt.year for _, dt in dated_items})
    year_options = years_with_data if years_with_data else [now.year]
    if now.year not in year_options:
        year_options.append(now.year)
        year_options.sort()

    month_names = list(calendar.month_name)[1:]
    controls_col_1, controls_col_2 = st.columns(2)
    with controls_col_1:
        selected_year = st.selectbox(
            "Year",
            year_options,
            index=year_options.index(now.year) if now.year in year_options else 0,
        )
    with controls_col_2:
        selected_month_name = st.selectbox(
            "Month",
            month_names,
            index=now.month - 1,
        )
    selected_month_num = month_names.index(selected_month_name) + 1

    tasks_by_day: dict[int, list[tuple[dict[str, Any], datetime]]] = {}
    for task, dt in dated_items:
        if dt.year == selected_year and dt.month == selected_month_num:
            tasks_by_day.setdefault(dt.day, []).append((task, dt))
    for day_tasks in tasks_by_day.values():
        day_tasks.sort(key=lambda item: item[1])

    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for day_name, col in zip(weekday_names, st.columns(7)):
        col.markdown(f"**{day_name}**")

    month_grid = calendar.Calendar(firstweekday=0).monthdayscalendar(
        selected_year, selected_month_num
    )
    for week in month_grid:
        week_cols = st.columns(7)
        for i, day in enumerate(week):
            with week_cols[i]:
                if day == 0:
                    st.markdown(" ")
                    continue
                st.markdown(f"**{day}**")
                day_tasks = tasks_by_day.get(day, [])
                if not day_tasks:
                    st.caption("—")
                    continue
                for task, dt in day_tasks:
                    title = task.get("title") or "Untitled task"
                    task_id = task.get("id", title)
                    event_key = f"schedule_event_open_{task_id}_{dt.isoformat()}"
                    if event_key not in st.session_state:
                        st.session_state[event_key] = False

                    if st.button(
                        f"{dt.strftime('%H:%M')} {title}",
                        key=f"schedule_event_btn_{task_id}_{dt.isoformat()}",
                        use_container_width=True,
                    ):
                        st.session_state[event_key] = not st.session_state[event_key]

                    if st.session_state[event_key]:
                        description = task.get("description") or "No description provided."
                        priority = task.get("priority", "medium")
                        timezone = task.get("timezone", DEFAULT_TIMEZONE)
                        end_at = _format_datetime(task.get("end_at"))
                        st.markdown(
                            f"""
                            <div class="calendar-event-details">
                                <strong>{STATUS_EMOJI.get('confirmed', '🟡')} Confirmed</strong><br/>
                                <strong>Priority:</strong> {priority}<br/>
                                <strong>Ends:</strong> {end_at}<br/>
                                <strong>Timezone:</strong> {timezone}<br/>
                                <strong>Details:</strong> {description}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
    if not tasks_by_day:
        st.caption("No confirmed events this month.")


def _render_chat_tab(default_timezone: str) -> None:
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    st.markdown('<div class="chat-popover-anchor">', unsafe_allow_html=True)
    with st.popover("💬 Open Assistant", use_container_width=False):
        st.subheader("Scheduler assistant")
        st.caption("Ask questions grounded in your schedule.")

        # Fixed-height chat window so the popup stays compact and scrollable.
        chat_window = st.container(height=360, border=True)
        with chat_window:
            if not st.session_state.chat_messages:
                st.caption("No messages yet. Ask your first scheduling question.")
            for message in st.session_state.chat_messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    if st.session_state.get("show_dev_confidence", False):
                        confidence_display = _format_confidence(message.get("confidence"))
                        if confidence_display:
                            st.caption(f"Dev: confidence {confidence_display}")

        with st.form("chat_popup_form", clear_on_submit=True):
            input_col, send_col = st.columns([0.84, 0.16], vertical_alignment="bottom")
            with input_col:
                question = st.text_input(
                    "Ask the assistant",
                    key="chat_popup_input",
                    placeholder="What should I prioritize tomorrow?",
                    label_visibility="collapsed",
                )
            with send_col:
                send = st.form_submit_button("↑", use_container_width=True)

        if not send:
            return
        if not question.strip():
            st.warning("Please enter a question.")
            return

        st.session_state.chat_messages.append({"role": "user", "content": question})
        with st.spinner("Thinking..."):
            ok, payload = _api_request(
                "POST",
                "/chat",
                json={"question": question, "user_timezone": default_timezone},
            )
        if ok:
            answer = payload.get("answer", "No answer returned.")
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": answer,
                    "confidence": payload.get("confidence"),
                }
            )
        else:
            error = f"Chat failed: {payload}"
            st.session_state.chat_messages.append({"role": "assistant", "content": error})
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")
    _inject_theme()

    with st.sidebar:
        st.subheader("Workspace")
        st.session_state.api_base = st.text_input("Backend API URL", value=DEFAULT_API_BASE)
        default_timezone = st.text_input("Default timezone", value=DEFAULT_TIMEZONE)
        st.divider()
        st.subheader("Developer")
        st.session_state.show_dev_confidence = st.toggle(
            "Show confidence ratings",
            value=st.session_state.get("show_dev_confidence", False),
            help="Display confidence percentages for agent-generated responses when available.",
        )
        st.divider()
        st.caption("Start backend:")
        st.code("uvicorn backend.api.app:app --reload")
        st.caption("Start frontend:")
        st.code("streamlit run frontend/streamlit_app.py")

    tasks = _load_tasks()
    counts = Counter(t.get("status", "draft") for t in tasks)

    st.title("🐾 PawPal+")
    st.caption("Your cozy personal scheduler")
    st.divider()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tasks", len(tasks))
    c2.metric("Draft", counts.get("draft", 0))
    c3.metric("Confirmed", counts.get("confirmed", 0))
    c4.metric("Synced", counts.get("synced", 0))

    _, chat_col = st.columns([0.78, 0.22], vertical_alignment="top")
    with chat_col:
        _render_chat_tab(default_timezone)

    tab_add, tab_tasks, tab_schedule = st.tabs(
        ["➕ Add Task", "📋 My Tasks", "📅 Daily Schedule"]
    )
    with tab_add:
        _render_add_task_tab(default_timezone)
    with tab_tasks:
        _render_tasks_tab(tasks)
    with tab_schedule:
        _render_schedule_tab(tasks)


if __name__ == "__main__":
    main()
