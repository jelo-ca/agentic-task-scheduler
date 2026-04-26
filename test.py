from backend.agents.orchestrator import _resolve_datetime
import pytz

print(_resolve_datetime("tomorrow from 2pm to 3pm", pytz.timezone("America/New_York")))
print(_resolve_datetime("tomorrow 2pm", pytz.timezone("America/New_York")))