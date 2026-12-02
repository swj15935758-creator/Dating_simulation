import streamlit as st
from css.ui00_design import T

def scores(g):
    a,b=st.columns(T['layout']['score_columns'])
    with a:
        st.metric('호감도',g['affection'])
    with b:
        st.metric('신뢰도',g['trust'])
