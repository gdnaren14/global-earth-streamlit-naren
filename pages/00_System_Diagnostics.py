import streamlit as st
import importlib
import traceback
from pathlib import Path

st.title("System Diagnostics")

BASE = Path(__file__).resolve().parents[1]

st.write("Repository:", str(BASE))

modules = [
    "streamlit",
    "numpy",
    "pandas",
    "plotly",
    "astropy",
    "earth_models",
    "lunar_models"
]

for name in modules:

    try:

        module = importlib.import_module(name)

        version = getattr(
            module,
            "__version__",
            "Local scientific module"
        )

        st.success(
            f"{name}: OK - {version}"
        )

    except Exception:

        st.error(f"{name}: FAILED")

        st.code(
            traceback.format_exc()
        )

st.subheader("Python source files")

for path in sorted(BASE.rglob("*.py")):

    st.write(
        str(path.relative_to(BASE)),
        path.stat().st_size,
        "bytes"
    )
