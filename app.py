"""Reference entrypoint; back up original app.py before replacing."""
from pathlib import Path
import re
import streamlit as st
st.set_page_config(page_title="Global Earth Digital Twin",layout="wide")
ROOT=Path(__file__).resolve().parent
def home():
    st.title("Global Earth Digital Twin")
    st.write("Select an educational model or live-data page.")
    st.info("Research visualization; not an operational warning service.")
pages=[st.Page(home,title="Home",default=True)]
for path in sorted((ROOT/"pages").glob("[0-9][0-9]_*.py")):
    title=re.sub(r"^\d+_","",path.stem).replace("_"," ")
    pages.append(st.Page(str(path.relative_to(ROOT)),
                         title=title,url_path=path.stem.lower()))
st.navigation(pages).run()
