"""Optional local interface to the same evaluator used by the CLI."""

import json
from html import escape
from pathlib import Path

import streamlit as st

from checker import evaluate

EXAMPLES = Path(__file__).parent / "examples"
CASES = {"Mixed": "answer", "Supported": "supported", "Unsupported": "unsupported", "Custom": None}
COLORS = {"SUPPORTED": "green", "CONTRADICTED": "red", "UNSUPPORTED": "orange", "OFF_TOPIC": "gray"}

st.set_page_config(page_title="GroundCheck", page_icon=":material/fact_check:", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1160px; padding-top: 3.5rem;}
h1 {letter-spacing: -1.6px;}
textarea {line-height: 1.45 !important;}
[data-testid="stMetricValue"] {font-weight: 600; font-size: clamp(1.35rem, 3vw, 1.85rem);}

h1 {padding-block: 0.2rem !important;}
[data-testid="stTextArea"] label p {font-weight: 600;}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stText"] {overflow-wrap:anywhere;}
.st-key-summary [data-testid="stHorizontalBlock"] {
    display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px;
}
.st-key-summary [data-testid="stColumn"] {width:100%; min-width:0;}
@media(max-width:620px) {
    .st-key-summary [data-testid="stHorizontalBlock"] {grid-template-columns:1fr 1fr;}
    .st-key-summary [data-testid="stColumn"]:first-child {grid-column:1/-1;}
}
</style>
""", unsafe_allow_html=True)


def load_case():
    name = CASES[st.session_state.case]
    for key, filename in (("reference", "policy"), ("answer", name)):
        st.session_state[key] = (EXAMPLES / f"{filename}.txt").read_text(encoding="utf-8").strip() if name else ""
    st.session_state.pop("result", None)


st.title("GroundCheck")
st.write("Check each claim in an AI answer against your reference document.")
st.radio("Load an example or start fresh", list(CASES), key="case", horizontal=True, on_change=load_case)
if "reference" not in st.session_state:
    load_case()

left, right = st.columns(2)
reference = left.text_area("Reference document", key="reference", height=225, placeholder="Paste the policy or source text")
answer = right.text_area("AI answer", key="answer", height=225, placeholder="Paste the answer to check")
inputs = (reference, answer)
if st.button("Evaluate claims", icon=":material/fact_check:", type="primary"):
    try:
        st.session_state.result = (inputs, evaluate(*inputs))
    except ValueError as error:
        st.session_state.pop("result", None)
        st.error(str(error))

if "result" not in st.session_state:
    st.stop()
previous, report = st.session_state.result
if previous != inputs:
    st.info("The text has changed. Evaluate again to refresh the report.")
    st.stop()
st.html("<hr style='margin:8px 0;border-color:#8995a444'>")
heading, download = st.columns([2, 1], vertical_alignment="center")
heading.subheader(report["overall_verdict"].replace("_", " ").capitalize())
download.download_button("Download JSON", json.dumps(report, indent=2), "groundcheck.json",
                         "application/json", icon=":material/download:")
if not report["total_claims"]:
    st.info("No claims found. Try a declarative sentence.")
    st.stop()

counts = report["summary"]
with st.container(border=True, key="summary", gap="xxsmall"):
    metrics = st.columns(5)
    metrics[0].metric("Support ratio", f'{report["groundedness_score"]:.0%}')
    for column, (key, color) in zip(metrics[1:], COLORS.items()):
        column.metric(f':{color}[{key.replace("_", " ").title()}]', counts[key.lower()])
    st.progress(report["groundedness_score"])
    st.caption(f'{counts["supported"]} of {report["total_claims"]} claims supported. The percentage shows the share of supported claims.')

st.subheader("Claim review")
for item in report["claims"]:
    verdict = item["verdict"]
    color = COLORS[verdict]
    with st.container(border=True, gap="xsmall"):
        st.markdown(f'**Claim {item["claim_id"]:02}**  :{color}-badge[{verdict.replace("_", " ")}]')
        st.text(item["claim"])
        st.caption(item["reason"])
        if item["evidence"]:
            label = "Related passage" if verdict == "UNSUPPORTED" else "Reference evidence"
            st.markdown(f":{color}[**{label}**]")
            accent = {"green": "#169768", "orange": "#d58b15", "red": "#dc4954"}[color]
            st.html(f'<div style="border-left:4px solid {accent};background:{accent}12;'
                    f'padding:12px 16px;white-space:pre-wrap;overflow-wrap:anywhere">'
                    f'{escape(item["evidence"])}</div>')
