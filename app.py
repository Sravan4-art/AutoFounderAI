import os
import re
import streamlit as st

from agents.supervisor import run_business
from memory.sqlite_memory import get_projects
from tools.location_tool import get_current_location


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_default_location() -> str:
    loc = get_current_location()
    if loc == "India":
        st.cache_data.clear()
    return loc


def _clean_display_text(text: str) -> str:
    cleaned = re.sub(r"<br\s*/?>", " · ", str(text or ""), flags=re.IGNORECASE)
    return cleaned.strip()


DEFAULT_MAX_STEPS = 10

OUTPUT_SECTIONS = [
    ("market_research", "market", "Market Research"),
    ("competitor_analysis", "competitor", "Competitor Analysis"),
    ("swot_analysis", "swot", "SWOT Analysis"),
    ("financial_analysis", "finance", "Financial Analysis"),
    ("marketing_plan", "marketing", "Marketing Plan"),
    ("growth_strategy", "strategy", "Growth Strategy"),
    ("investor_review", "investor", "Investor Review"),
    ("agent_collaboration", "collaboration", "Collaboration Audit"),
    ("compare_startups", "comparison", "Startup Comparison"),
]

st.set_page_config(
    page_title="AutoFounder AI",
    page_icon="🚀",
    layout="wide",
)

st.sidebar.title("AutoFounder AI")
st.sidebar.subheader("History")
if st.sidebar.button("Show Previous Startups"):
    projects = get_projects()
    if projects:
        for project in projects:
            st.sidebar.write(f"**{project[1]}**")
            st.sidebar.caption(str(project[2])[:350])
    else:
        st.sidebar.info("No saved startups yet.")

st.title("🚀 AutoFounder AI")
st.caption("Location-aware startup research and analysis")

if "autofounder_location" not in st.session_state:
    st.session_state["autofounder_location"] = _cached_default_location()

business = st.text_input(
    "Business Idea",
    placeholder="Example: Specialty coffee and study cafe",
)

budget = st.number_input(
    "Business Budget (₹)",
    min_value=0.0,
    value=50000.0,
    step=5000.0,
)

location_input = st.text_input(
    "Location (Area / City / Country)",
    key="autofounder_location",
)

if st.button("🚀 Generate Startup", type="primary"):
    if not business.strip():
        st.warning("Please enter a business idea.")
    elif budget <= 0:
        st.warning("Please enter a valid business budget.")
    else:
        status_box = st.empty()
        status_box.info("Running location-aware startup analysis...")

        def on_event(event):
            if event.get("type") == "tool_started":
                status_box.info(f"Working on: {event.get('tool', 'step')}...")

        try:
            result = run_business(
                business.strip(),
                budget,
                max_steps=DEFAULT_MAX_STEPS,
                progress_callback=on_event,
                location=location_input.strip() or None,
            )
            st.session_state["autofounder_result"] = result
            st.session_state["autofounder_business"] = business.strip()
            status_box.success(f"Done in {result.get('execution_seconds', 0)} sec.")
        except Exception as exc:
            status_box.error("Could not complete analysis.")
            st.error(str(exc))

result = st.session_state.get("autofounder_result")
if result:
    st.divider()

    ready_items = []
    step_num = 1
    for tool_name, state_key, label in OUTPUT_SECTIONS:
        content = _clean_display_text(result.get(state_key) or "")
        if content:
            ready_items.append((step_num, tool_name, label, content))
            step_num += 1

    if ready_items:
        for num, tool_name, label, content in ready_items:
            with st.expander(f"Step {num} · {tool_name} — {label}", expanded=False):
                st.write(content)
    else:
        st.info("No completed outputs to display yet.")

    pdf_path = result.get("pdf_file")
    if pdf_path and os.path.exists(pdf_path):
        with open(pdf_path, "rb") as pdf_file:
            st.download_button(
                "Download PDF Proposal",
                data=pdf_file.read(),
                file_name="startup_proposal.pdf",
                mime="application/pdf",
            )