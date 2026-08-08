"""Read-only Streamlit health monitor."""
import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
base = (os.getenv("API_BASE_URL") or "http://127.0.0.1:5000").rstrip("/")
st.set_page_config(page_title="CyberResilience · Monitor")
st.title("Service monitor")
st.caption("CyberResilience · Local records")
st.button("Refresh")
try:
    response = requests.get(base + "/health", timeout=3, allow_redirects=False)
    if response.status_code != 200:
        raise ValueError("Health probe failed")
    info = response.json()
    if not isinstance(info, dict) or info.get("status") != "healthy" or info.get("mode") != "records":
        raise ValueError("Unrecognized service")
    st.success("Records API online")
    st.metric("Version", info["version"])
    st.text("Last check (UTC)  " + info.get("timestamp", "Unavailable"))
except (requests.RequestException, ValueError, KeyError, TypeError):
    st.error("Health check unavailable. Check the API address and database.")
st.caption("This service stores private notes. It does not run assessments or report training progress.")
