from __future__ import annotations

import calendar
import pathlib
from collections import Counter
from datetime import datetime
from typing import Any
from zoneinfo import available_timezones

import httpx
import streamlit as st


DEFAULT_API_BASE = "http://localhost:8000"
DEFAULT_TIMEZONE = "America/Los_Angeles"
STATUS_ORDER = {"draft": 0, "confirmed": 1, "synced": 2, "error": 3}
STATUS_EMOJI = {"draft": "⏳", "confirmed": "🟡", "synced": "✅", "error": "⚠️"}
PRIORITY_EMOJI = {"low": "🟢", "medium": "🟡", "high": "🔴"}
TIMEZONE_OPTIONS = sorted(available_timezones())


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

    h1.planpal-app-title {
        margin-top: 1.75rem !important;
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
        min-width: 0 !important;
        overflow: visible !important;
    }
    [data-testid="metric-container"] label,
    [data-testid="metric-container"] [data-testid="stMetricLabel"] {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.25 !important;
        word-break: break-word !important;
    }
    [data-testid="metric-container"] [data-testid="stMetricValue"] {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.2 !important;
        word-break: break-word !important;
    }

    hr {
        border-color: #d7c9b8 !important;
    }

    div[data-testid="stMarkdownContainer"] table td,
    div[data-testid="stMarkdownContainer"] table th {
        color: black !important;
    }
    div[data-testid="stMarkdownContainer"] table td code,
    div[data-testid="stMarkdownContainer"] table th code {
        color: #d7c9b8 !important;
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

    .dv-card {
        display: flex;
        gap: 16px;
        align-items: flex-start;
        background-color: #e8e0d4;
        border-left: 4px solid #b2967d;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 14px;
    }
    .dv-time {
        font-size: 1.15em;
        font-weight: 700;
        color: #7d5a44;
        min-width: 52px;
        padding-top: 2px;
        flex-shrink: 0;
    }
    .dv-body { flex: 1; }
    .dv-title {
        font-size: 1.05em;
        font-weight: 600;
        color: #4a342a;
        margin-bottom: 5px;
    }
    .dv-meta {
        color: #7d5a44;
        font-size: 0.85em;
    }
    .dv-desc {
        color: #4a342a;
        font-size: 0.85em;
        font-style: italic;
        margin-top: 6px;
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

    if status in ("confirmed", "synced"):
        c2, c3 = st.columns(2)
    else:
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
    if "pending_clarification" not in st.session_state:
        st.session_state.pending_clarification = None
    if "clarification_page_idx" not in st.session_state:
        st.session_state.clarification_page_idx = 0
    if "clarification_task_id" not in st.session_state:
        st.session_state.clarification_task_id = None

    st.subheader("Planner")

    pending = st.session_state.get("pending_clarification")
    if pending and pending.get("prompts"):
        if not pending.get("raw_text") and pending.get("task_id"):
            ok, task_payload = _api_request("GET", f"/tasks/{pending['task_id']}")
            if ok and isinstance(task_payload, dict) and task_payload.get("source_text"):
                st.session_state.pending_clarification = {
                    **pending,
                    "raw_text": task_payload["source_text"],
                }
                pending = st.session_state.pending_clarification

        pending_task_id = pending.get("task_id")
        prompts = pending.get("prompts") or []
        if st.session_state.clarification_task_id != pending_task_id:
            st.session_state.clarification_task_id = pending_task_id
            st.session_state.clarification_page_idx = 0
        page_idx = st.session_state.get("clarification_page_idx", 0)
        page_idx = max(0, min(page_idx, len(prompts) - 1))
        st.session_state.clarification_page_idx = page_idx

        plan_col, clarify_col = st.columns([1, 1], gap="medium")
        with plan_col:
            st.caption("Your scheduling text")
            st.text_area(
                "Scheduling text (read-only)",
                value=pending.get("raw_text") or "",
                height=140,
                disabled=True,
                label_visibility="collapsed",
                help="This stays visible while you answer clarifications.",
            )
        with clarify_col:
            st.caption("Clarifications — type your answers in the box below")
            with st.container(border=True):
                st.caption(f"Prompt {page_idx + 1} of {len(prompts)}")
                current_prompt = prompts[page_idx]
                with st.chat_message("assistant"):
                    st.markdown(current_prompt)
                nav_prev_col, nav_mid_col, nav_next_col = st.columns([0.28, 0.44, 0.28])
                with nav_prev_col:
                    if st.button(
                        "←",
                        key="clarification_prev",
                        use_container_width=True,
                        disabled=page_idx == 0,
                    ):
                        st.session_state.clarification_page_idx = max(page_idx - 1, 0)
                        st.rerun()
                with nav_next_col:
                    if st.button(
                        "→",
                        key="clarification_next",
                        use_container_width=True,
                        disabled=page_idx >= len(prompts) - 1,
                    ):
                        st.session_state.clarification_page_idx = min(
                            page_idx + 1, len(prompts) - 1
                        )
                        st.rerun()
                with st.chat_message("user"):
                    with st.form("clarification_reply_form", clear_on_submit=True):
                        input_key = f"clarification_reply_box_{pending_task_id}_{page_idx}"
                        clarification_reply = st.text_area(
                            "Clarifying answers",
                            height=120,
                            key=input_key,
                            placeholder="Reply to this clarification and press Send.",
                            label_visibility="collapsed",
                        )
                        send_clarification = st.form_submit_button(
                            "Send clarification",
                            use_container_width=True,
                        )
            st.caption(
                "Use this thread to refine your task. You can still confirm the draft in **My Tasks**."
            )
            if send_clarification:
                task_id = pending.get("task_id")
                if not task_id:
                    st.error("Could not send clarification: missing task id.")
                elif not clarification_reply.strip():
                    st.warning("Please enter a clarification response before sending.")
                else:
                    ok, payload = _api_request(
                        "PATCH",
                        f"/tasks/{task_id}",
                        json={
                            "clarification_responses": [
                                f"{current_prompt}\nAnswer: {clarification_reply.strip()}"
                            ]
                        },
                    )
                    if ok and isinstance(payload, dict):
                        prompts_left = payload.get("clarification_prompts") or []
                        if prompts_left:
                            st.session_state.pending_clarification = {
                                "task_id": task_id,
                                "prompts": prompts_left,
                                "raw_text": payload.get("source_text") or pending.get("raw_text") or "",
                            }
                            st.session_state.clarification_page_idx = 0
                            st.warning("Clarification saved. More details are still needed.")
                        else:
                            st.session_state.pending_clarification = None
                            st.session_state.clarification_page_idx = 0
                            st.session_state.clarification_task_id = None
                            st.success("Clarification sent. Task updated.")
                        st.rerun()
                    else:
                        st.error(f"Clarification failed: {payload}")

        st.divider()

    with st.expander("New Task", expanded=not (pending and pending.get("prompts"))):
        with st.form("create_task_form", clear_on_submit=True):
            raw_text = st.text_area(
                "What do you want to schedule?",
                placeholder="Example: Submit project update EOD Friday, high priority.",
                height=110,
            )
            submit = st.form_submit_button("Add task", use_container_width=True)

        if submit:
            if not raw_text.strip():
                st.warning("Please enter task details.")
                return
            ok, payload = _api_request(
                "POST",
                "/tasks",
                json={"raw_text": raw_text, "user_timezone": default_timezone},
            )
            if ok:
                clarification_prompts = payload.get("clarification_prompts", [])
                pipeline_status = payload.get("pipeline_status", "draft")
                created_task = payload.get("task", {})
                created_task_id = created_task.get("id")
                source_saved = (created_task.get("source_text") or "").strip()

                if pipeline_status == "needs_clarification" and clarification_prompts:
                    st.session_state.pending_clarification = {
                        "task_id": created_task_id,
                        "prompts": clarification_prompts,
                        "raw_text": raw_text.strip() or source_saved,
                    }
                    st.session_state.clarification_task_id = created_task_id
                    st.session_state.clarification_page_idx = 0
                    st.warning("Task added with clarification prompts. Answer them in the chat panel above.")
                else:
                    st.session_state.pending_clarification = None
                    st.session_state.clarification_task_id = None
                    st.session_state.clarification_page_idx = 0
                    st.success(f"Task created ({pipeline_status}).")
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


def _render_day_view(
    day: int,
    month: int,
    year: int,
    day_tasks: list[tuple[dict[str, Any], datetime]],
    default_timezone: str,
) -> None:
    back_col, title_col = st.columns([0.22, 0.78])
    with back_col:
        if st.button("← Month", key="day_view_back", use_container_width=True):
            st.session_state.schedule_selected_day = None
            st.rerun()
    with title_col:
        st.subheader(datetime(year, month, day).strftime("%A, %B %d %Y"))

    st.divider()

    if not day_tasks:
        st.caption("No tasks scheduled for this day.")
        return

    with st.container(height=520, border=False):
        for task, dt in day_tasks:
            title = task.get("title") or "Untitled task"
            description = task.get("description") or ""
            priority = task.get("priority", "medium")
            status = task.get("status", "draft")
            end_at = _format_datetime(task.get("end_at"))
            timezone = task.get("timezone", default_timezone)
            desc_html = f'<div class="dv-desc">{description}</div>' if description else ""
            meta = (
                f'{PRIORITY_EMOJI.get(priority, "🟡")} {priority} &nbsp;&middot;&nbsp;'
                f'{STATUS_EMOJI.get(status, "⏳")} {status} &nbsp;&middot;&nbsp;'
                f"ends {end_at} &nbsp;&middot;&nbsp; {timezone}"
            )
            html = (
                '<div class="dv-card">'
                f'<div class="dv-time">{dt.strftime("%H:%M")}</div>'
                '<div class="dv-body">'
                f'<div class="dv-title">{title}</div>'
                f'<div class="dv-meta">{meta}</div>'
                f'{desc_html}'
                '</div>'
                '</div>'
            )
            st.markdown(html, unsafe_allow_html=True)


def _render_schedule_tab(tasks: list[dict[str, Any]], default_timezone: str) -> None:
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

    selected_day = st.session_state.get("schedule_selected_day")
    if selected_day:
        _render_day_view(
            selected_day,
            selected_month_num,
            selected_year,
            tasks_by_day.get(selected_day, []),
            default_timezone,
        )
        return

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
                n = len(day_tasks)
                if st.button(
                    f"{n} task{'s' if n > 1 else ''}",
                    key=f"cal_day_{selected_year}_{selected_month_num}_{day}",
                    use_container_width=True,
                ):
                    st.session_state.schedule_selected_day = day
                    st.rerun()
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


def _render_ai_insights_tab() -> None:
    artifacts_dir = pathlib.Path(__file__).parent.parent / "assets" / "artifacts"

    # ── Decision-making walkthrough ──────────────────────────────────────────
    st.subheader("How PlanPal Makes Decisions")
    st.markdown(
        """
Every task you submit passes through a **4-stage AI pipeline** before it reaches your dashboard:

```
raw text ──▶ Parser Agent ──▶ Temporal Agent ──▶ Normalization ──▶ Validation
              (Gemini 2.0)    (dateparser)       (pure Python)    (confidence score)
```
        """
    )

    with st.expander("Stage 1 — Parse (Gemini 2.0 Flash, temp=0)"):
        st.markdown(
            """
The LLM receives your text with a **few-shot prompt** seeded with 5 domain-specific examples.
It extracts 6 fields as structured JSON:

| Field | Example |
|---|---|
| `title` | "Submit project update" |
| `time_expressions` | `["EOD Friday"]` |
| `duration_hint` | `"30 minutes"` |
| `recurrence_hint` | `"every Monday"` |
| `priority_hint` | `"high"` |
| `description_fragments` | `["blocking the release"]` |

Temperature **0** forces deterministic, consistent output across identical inputs.
            """
        )

    with st.expander("Stage 2 — Temporal Resolution (dateparser)"):
        st.markdown(
            """
`python-dateparser` converts relative time expressions into absolute ISO 8601 timestamps,
anchored to the user's current datetime and selected timezone.

| Expression | Resolved |
|---|---|
| "EOD Friday" | `2026-04-26T17:00:00-07:00` |
| "next week sometime" | Monday 09:00 (default) |
| "ASAP" | current day + 1 hour |
            """
        )

    with st.expander("Stage 3 — Normalization (pure Python)"):
        st.markdown(
            """
The orchestrator merges parser and temporal outputs into a typed `TaskObject`:
- Sets `priority` default (`medium`) when not inferred
- Computes `end_at` from `start_at + duration_hint` when duration was extracted
- Stamps `timezone` from the user's preference
- Generates a stable UUID (doubles as the Google Calendar event ID)
            """
        )

    with st.expander("Stage 4 — Validation & Confidence Scoring"):
        st.markdown(
            """
The Validation Agent scores field completeness and decides whether the task is ready:

| Signal present | Confidence boost |
|---|---|
| `title` non-empty | +0.20 |
| `time_expressions` non-empty | +0.40 |
| `duration_hint` present | +0.20 |
| `priority_hint` present | +0.20 |

**Threshold: ≥ 0.75 → `draft` status.**
Below → `needs_clarification`: the UI surfaces targeted follow-up prompts instead of silently
accepting an incomplete task.
            """
        )

    st.divider()

    # ── Guardrails ────────────────────────────────────────────────────────────
    st.subheader("Guardrails")

    g_top1, g_top2 = st.columns(2)
    g_top1.metric(
        "Confidence gate",
        "≥ 75%",
        help="Tasks below threshold surface clarification prompts instead of silently failing",
    )
    g_top2.metric(
        "Injection resistance",
        "Robust",
        help="Structured JSON output neutralises embedded instruction injections",
    )
    g_bot1, g_bot2 = st.columns(2)
    g_bot1.metric(
        "Noise tolerance",
        "Fewshot > Baseline",
        help="Character-swap noise drops fewshot accuracy < 5%; baseline drops > 10%",
    )
    g_bot2.metric(
        "Context resilience",
        "100% (fewshot)",
        help="Fewshot accuracy unchanged with up to 420-token noise prefix injected before task text",
    )

    st.markdown(
        """
| Guardrail | Mechanism | Experimental result |
|---|---|---|
| **Confidence gating** | Incomplete fields → clarification prompts, not silent draft | ~25% of ambiguous inputs trigger prompts |
| **Prompt injection resistance** | Structured JSON output ignores free-text instructions embedded in input | `instruction_injection` transform: pass rate ≈ clean baseline |
| **Input noise tolerance** | Few-shot grounding stabilises extraction under character-swap noise | Fewshot accuracy drop < 5%; baseline drop > 10% |
| **Code-switching tolerance** | Gemini multilingual training handles mixed-language input | `code_switch` transform: minimal accuracy delta |
| **Contradiction handling** | Explicit priority hint takes precedence over implicit urgency language | `contradiction` transform evaluated in adversarial harness |
| **Deterministic parsing** | Parser temperature = 0 eliminates stochastic variation | Consistent output for identical inputs |
        """
    )

    st.divider()

    # ── Evaluation results ────────────────────────────────────────────────────
    st.subheader("Evaluation Results")

    eval_tab1, eval_tab2 = st.tabs(["Adversarial Robustness", "Context Sensitivity & Regression"])

    with eval_tab1:
        bias_graphs = [
            ("bias_accuracy_ci.png", "Accuracy with 95% bootstrap CI — fewshot vs baseline across all adversarial transforms"),
            ("bias_adversarial_drop.png", "Accuracy drop vs clean baseline for each transform type"),
            ("bias_metric_breakdown.png", "Per-metric pass rate across all transforms (title, priority, duration, recurrence, time)"),
            ("bias_calibration.png", "Calibration: confidence proxy vs observed accuracy"),
        ]
        for i in range(0, len(bias_graphs), 2):
            row_cols = st.columns(2)
            for j, (fname, caption) in enumerate(bias_graphs[i : i + 2]):
                p = artifacts_dir / fname
                if p.exists():
                    with row_cols[j]:
                        st.image(str(p), caption=caption, use_container_width=True)

    with eval_tab2:
        deep_graphs = [
            ("deep_accuracy_by_context.png", "Accuracy by context injection length (0–420 tokens of noise prefix)"),
            ("deep_latency_by_context.png", "Latency (ms) by context injection length"),
            ("deep_precision_recall_f1.png", "Precision, Recall, F1 for priority classification"),
            ("deep_regression_impact.png", "Accuracy drop by perturbation type (typos, temporal ambiguity, priority conflict)"),
            ("deep_latency_vs_accuracy.png", "Latency vs accuracy trade-off scatter"),
        ]
        for i in range(0, len(deep_graphs), 2):
            row_cols = st.columns(2)
            for j, (fname, caption) in enumerate(deep_graphs[i : i + 2]):
                p = artifacts_dir / fname
                if p.exists():
                    with row_cols[j]:
                        st.image(str(p), caption=caption, use_container_width=True)

    st.divider()

    # ── Summary tables ────────────────────────────────────────────────────────
    st.subheader("Summary Tables")

    try:
        import pandas as pd

        col_b, col_d = st.columns(2)
        bias_path = artifacts_dir / "bias_eval_summary.csv"
        deep_path = artifacts_dir / "deep_eval_summary.csv"
        if bias_path.exists():
            with col_b:
                st.caption("Adversarial eval — accuracy by mode & transform")
                st.dataframe(pd.read_csv(bias_path), use_container_width=True, hide_index=True)
        if deep_path.exists():
            with col_d:
                st.caption("Deep eval — accuracy by experiment & condition")
                st.dataframe(pd.read_csv(deep_path), use_container_width=True, hide_index=True)
    except Exception:
        st.caption(
            "Run `python eval/bias_resistant_eval.py` and `python eval/deep_eval.py` "
            "to generate summary tables."
        )


def main() -> None:
    st.set_page_config(page_title="PlanPal", page_icon="🗓️", layout="centered")
    _inject_theme()

    with st.sidebar:
        st.subheader("Settings")
        default_tz_index = (
            TIMEZONE_OPTIONS.index(DEFAULT_TIMEZONE)
            if DEFAULT_TIMEZONE in TIMEZONE_OPTIONS
            else 0
        )
        default_timezone = st.selectbox(
            "Timezone",
            TIMEZONE_OPTIONS,
            index=default_tz_index,
            help="Used when creating tasks and asking schedule questions.",
        )
        st.divider()
        st.subheader("Developer")
        st.session_state.show_dev_confidence = st.toggle(
            "Show confidence ratings",
            value=st.session_state.get("show_dev_confidence", False),
            help="Display confidence percentages for agent-generated responses when available.",
        )

    tasks = _load_tasks()
    counts = Counter(t.get("status", "draft") for t in tasks)

    st.markdown(
        '<h1 class="planpal-app-title">🗓️ PlanPal</h1>',
        unsafe_allow_html=True,
    )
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

    tab_add, tab_tasks, tab_schedule, tab_insights = st.tabs(
        ["➕ Add Task", "📋 My Tasks", "📅 Daily Schedule", "🔍 AI Insights"]
    )
    with tab_add:
        _render_add_task_tab(default_timezone)
    with tab_tasks:
        _render_tasks_tab(tasks)
    with tab_schedule:
        _render_schedule_tab(tasks, default_timezone)
    with tab_insights:
        _render_ai_insights_tab()


if __name__ == "__main__":
    main()
