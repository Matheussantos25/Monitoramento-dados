"""Supabase REST/Storage transport for Solem's Pyodide worker.

The browser owns refresh. This adapter only receives a short-lived user JWT.
No service key, anonymous fallback, retries of mutations, or shared query cache.
"""
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, urlencode


def access():
    return json.loads(Path('access.json').read_text())


def request(method, url, headers, data=None, binary=False):
    from js import XMLHttpRequest, Uint8Array
    from pyodide.ffi import to_js
    req = XMLHttpRequest.new()
    req.open(method, url, False)  # dedicated worker, never the browser UI thread
    req.timeout = 30000
    if binary:
        req.responseType = 'arraybuffer'
    for k, v in headers.items():
        req.setRequestHeader(k, v)
    if isinstance(data, bytes):
        req.send(to_js(memoryview(data)))
    elif data is None:
        req.send()
    else:
        req.send(json.dumps(data, ensure_ascii=False, allow_nan=False))
    if not 200 <= req.status < 300:
        err = RuntimeError('Falha ao acessar os dados. Verifique sua conexão e sessão.')
        err.status = req.status
        if not binary:
            try: err.code = json.loads(req.responseText).get('code')
            except (ValueError, AttributeError): pass
        raise err
    if binary:
        return bytes(Uint8Array.new(req.response).to_py()), req.getResponseHeader('Content-Type').split(';')[0]
    return json.loads(req.responseText) if req.responseText else []


class Query:
    def __init__(self, client, name):
        if name not in {'treinos','solem_activities','solem_health_entries','solem_journey_settings',
                         'solem_creator_items','solem_items','solem_photos'}:
            raise ValueError('Tabela inválida')
        self.client, self.name = client, name
        self.params, self.orders, self.filters = {}, [], {}
        self.method, self.payload = 'GET', None
        self.prefer = 'return=representation'

    def select(self, fields='*'):
        self.params['select'] = fields
        return self

    def eq(self, col, val):
        self.filters[col] = 'eq.' + str(val)
        return self

    def order(self, col, desc=False):
        self.orders.append(col + ('.desc' if desc else '.asc'))
        return self

    def range(self, first, last):
        self.params.update(offset=first, limit=last-first+1)
        return self

    def insert(self, data):
        self.method, self.payload = 'POST', data
        return self

    def update(self, data):
        self.method, self.payload = 'PATCH', data
        return self

    def delete(self):
        self.method = 'DELETE'
        return self

    def upsert(self, rows, on_conflict, ignore_duplicates):
        self.params['on_conflict'] = on_conflict
        self.prefer += ',resolution=' + ('ignore' if ignore_duplicates else 'merge') + '-duplicates'
        return self.insert(rows)

    def execute(self):
        if self.method in ('PATCH','DELETE') and not ('id' in self.filters or
                self.name == 'solem_journey_settings' and 'owner_id' in self.filters):
            raise ValueError('Registro sem identificação.')
        params = dict(self.params, **self.filters)
        if self.orders: params['order'] = ','.join(self.orders)
        headers = {} if self.method == 'GET' else {'Prefer':self.prefer,'Content-Type':'application/json'}
        rows = self.client.call(self.method, '/rest/v1/'+self.name+'?'+urlencode(params), headers, self.payload)
        if not isinstance(rows,list): raise RuntimeError('Resposta inválida.')
        if self.method in ('PATCH','DELETE') and not rows:
            raise RuntimeError('Nenhum registro alterado. Atualize a página e confira seus dados.')
        return SimpleNamespace(data=rows)


class Bucket:
    def __init__(self, client, name):
        if name != 'solem-documents':
            raise ValueError('Pasta indisponível.')
        self.client = client
        self.name = name

    def path(self, path):
        if set(path.split('/')) & {'','.','..'}: raise ValueError('Arquivo inválido.')
        return self.name+'/'+quote(path)

    def upload(self, path, data, options):
        return self.client.call('POST','/storage/v1/object/'+self.path(path),
                                {'Content-Type':options['content-type'],'x-upsert':'false'},data)

    def download(self, path):
        return self.client.call('GET','/storage/v1/object/authenticated/'+self.path(path),{},binary=True)[0]


class Client:
    def __init__(self, account):
        self.owner = account['user']['id']
        self.auth = self.postgrest = self.storage = self

    def from_(self, name): return Bucket(self, name)
    def table(self, name): return Query(self, name)

    def credentials(self):
        conf = access()
        if conf['user']['id'] != self.owner or not conf['token']:
            raise RuntimeError('Sessão alterada. Entre novamente.')
        return conf

    def get_session(self):
        conf = self.credentials()
        return SimpleNamespace(user=SimpleNamespace(**conf['user']),access_token=conf['token'])

    def get_user(self):
        # The worker verified the user with /auth/v1/user. RLS validates every request.
        return self.get_session()

    def __call__(self, token):
        if self.credentials()['token'] != token: raise RuntimeError('Sessão expirada.')

    def call(self, method, path, headers, data=None, binary=False):
        conf = self.credentials()
        return request(method, conf['url']+path, {**headers, 'apikey':conf['publicKey'],
                       'Authorization':'Bearer '+conf['token']}, data, binary)


def require_login(browser=False):
    import streamlit as st
    if 'private_client' not in st.session_state:
        st.session_state.private_client = Client(access())
    return st.session_state.private_client


def logout_private():
    import streamlit as st
    st.session_state.clear()
    st.session_state['_leaving'] = True


def lookup(url, limit=1_500_000):
    conf = access()
    data, mime = request('GET',conf['origin']+'/api/lookup?'+urlencode({'target':url}),
                         {'Authorization':'Bearer '+conf['token']},binary=True)
    if len(data) > limit: raise ValueError('Resposta muito grande.')
    return data, mime


def create_client(*args, **kwargs):
    return require_login()


class ClientOptions:
    def __init__(self, **kwargs):
        pass
