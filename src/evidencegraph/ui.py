import os
from typing import Any

import httpx
import streamlit as st

API_URL = os.getenv("EVIDENCEGRAPH_API_URL", "http://127.0.0.1:8000")


def build_payload(question: str, tickers: list[str], periods: str) -> dict[str, Any]:
    return {
        "question": question.strip(),
        "company_tickers": [ticker.strip().upper() for ticker in tickers if ticker.strip()],
        "fiscal_periods": [period.strip() for period in periods.split(",") if period.strip()],
    }


def run() -> None:
    st.set_page_config(page_title="EvidenceGraph", page_icon="📑", layout="wide")
    st.title("EvidenceGraph")
    st.caption("Evidence-grounded investigation of public SEC filings")
    with st.sidebar:
        st.subheader("Scope")
        tickers = st.multiselect(
            "Companies",
            (
                "AAPL",
                "MSFT",
                "GOOGL",
                "AMZN",
                "META",
                "NVDA",
                "TSLA",
                "JPM",
                "BAC",
                "GS",
                "JNJ",
                "PFE",
                "XOM",
                "CVX",
                "WMT",
                "COST",
                "KO",
                "PEP",
                "CAT",
                "BA",
            ),
        )
        periods = st.text_input("Report years or dates", placeholder="FY2025, 2026-09-26")
        readiness = _get("/ready")
        if readiness:
            st.metric("Indexed evidence units", f"{readiness.get('evidence_count', 0):,}")
            st.caption(f"Runtime status: {readiness.get('status', 'unknown')}")

    question = st.text_area(
        "Investigation question",
        placeholder="What cybersecurity risks did Apple disclose in FY2025?",
        height=100,
    )
    if st.button("Investigate", type="primary", disabled=len(question.strip()) < 3):
        payload = build_payload(question, tickers, periods)
        with st.spinner("Retrieving and verifying filing evidence…"):
            result = _post("/v1/investigate", payload)
        if result is None:
            return
        disposition = result["disposition"]
        if disposition == "refused":
            st.warning(result["answer"])
        elif disposition == "qualified":
            st.warning(result["answer"])
        else:
            st.success(result["answer"])
        st.caption(
            f"Disposition: {disposition} · Confidence: {result['confidence']:.3f} · "
            f"Trace: {result['trace_id']}"
        )
        if result["citations"]:
            st.subheader("Verified evidence")
            for number, citation in enumerate(result["citations"], start=1):
                with st.expander(f"Evidence {number}: {citation['evidence_id']}", expanded=True):
                    st.write(citation["quote"])
                    st.caption(citation["supports_claim"])
        with st.expander("Audited tool calls"):
            st.json(result["tool_calls"])


def _get(path: str) -> dict[str, Any] | None:
    try:
        response = httpx.get(f"{API_URL}{path}", timeout=5)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError:
        return None


def _post(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    try:
        response = httpx.post(f"{API_URL}{path}", json=payload, timeout=30)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        st.error(f"EvidenceGraph API request failed: {error}")
        return None


if __name__ == "__main__":
    run()
