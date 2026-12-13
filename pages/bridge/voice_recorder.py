import streamlit as st
import streamlit.components.v1 as components
from solem_voice import parse_meal, parse_weight, parse_sleep, parse_workout

recorder = components.declare_component('solem_voice_local', path='voice')

def record(key):
    event = recorder(default=None, key=key+'_microphone')
    if isinstance(event, dict) and event.get('id') and event['id'] != st.session_state.get(key+'_seen'):
        st.session_state[key+'_seen'] = event['id']
        st.session_state[key+'_text'] = str(event.get('text',''))[:2000]
