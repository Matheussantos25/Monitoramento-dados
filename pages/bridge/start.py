import json
import os
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

session = json.loads(Path('access.json').read_text())
if session.get('demo'):
    os.environ['SOLEM_DEMO'] = '1'
from solem_account import DEFAULTS
if session.get('owner'):
    DEFAULTS['preserved_email'] = session['user']['email'].strip().casefold()

# Serve iframe assets from Pages rather than an absent Streamlit HTTP server.
if not hasattr(components, '_solem_original'):
    components._solem_original = components.declare_component
def declare(name, path=None, url=None, **kwargs):
    if path:
        url = session['origin']+'/components/'+Path(path).name+'/'
    return components._solem_original(name, url=url, **kwargs)
components.declare_component = declare
import solem_workspace_ui as workspace
import supabase
workspace.require_login = supabase.require_login
workspace.logout_private = supabase.logout_private
if 'solem_page' not in st.session_state:
    st.session_state['solem_page'] = session.get('page', 'Visão geral')
if st.session_state.get('_leaving'):
    components.declare_component('leave',path='logout')(key='logout')
    st.stop()
exec(compile(Path('app.py').read_bytes(), 'app.py', 'exec'))
