from ui_language import tr
import html
import streamlit as st
from css.ui00_design import T


def score_card(label, value):
    # Streamlit 내부 metric DOM에 의존하지 않는 독립 점수 카드
    st.html(f"""
    <div style="box-sizing:border-box;width:100%;min-height:112px;
        padding:12px 20px;border-radius:{T['radius']}px;
        background:{T['surface']};color:{T['text']};font-family:{T['font']};
        display:flex;flex-direction:column;align-items:center;
        justify-content:center;gap:4px;text-align:center;">
        <div style="font-size:18px;font-weight:500;line-height:1.2;">
            {html.escape(str(label))}
        </div>
        <div style="font-size:48px;font-weight:500;line-height:1.1;">
            {html.escape(str(value))}
        </div>
    </div>
    """)


def scores(g, native=False):
    a, b = st.columns(T['layout']['score_columns'])
    with a:
        if native:
            st.metric(tr('호감도'), g['affection'])
        else:
            score_card(tr('호감도'), g['affection'])
    with b:
        if native:
            st.metric(tr('신뢰도'), g['trust'])
        else:
            score_card(tr('신뢰도'), g['trust'])
