"""Exercise the browser REST adapter without using a Supabase account."""
import importlib.util
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
import pytest

spec = importlib.util.spec_from_file_location('solem_web_rest', Path(__file__).resolve().parents[1]/'bridge'/'supabase.py')
web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)
account = {'url':'https://example.test','user':{'id':'first'},'token':'test','publicKey':'public'}


def test_legacy_and_personal_queries_use_current_session():
    c = web.Client(account)
    with patch.object(web, 'access', return_value=account), patch.object(web, 'request',return_value=[]) as send:
        for name in ('treinos','solem_activities'):
            c.table(name).select('*').order('id').range(500,999).execute()
            method,url,headers,*_ = send.call_args.args
            assert method == 'GET' and urlsplit(url).path == '/rest/v1/'+name
            assert parse_qs(urlsplit(url).query) == {'offset':['500'],'limit':['500'],'select':['*'],'order':['id.asc']}
            assert headers['Authorization'] == 'Bearer test'
        with patch.object(web,'access',return_value=dict(account,token='renewed')):
            c.table('solem_items').select('*').execute()
            assert send.call_args.args[2]['Authorization'] == 'Bearer renewed'
        with patch.object(web,'access',return_value=dict(account,user={'id':'second'})), pytest.raises(RuntimeError):
            c.table('treinos').select('*').execute()
        assert send.call_count == 3


def test_revision_filters_and_no_unscoped_delete():
    c = web.Client(account)
    with patch.object(web,'access',return_value=account), patch.object(web,'request',return_value=[{'id':2}]) as send:
        with pytest.raises(ValueError): c.table('solem_items').delete().execute()
        with pytest.raises(ValueError): c.table('treinos').update({}).execute()
        data = c.table('solem_items').update({'archived':True}).eq('id',2).eq('revision',4).execute().data
        assert data == [{'id':2}]
        assert parse_qs(urlsplit(send.call_args.args[1]).query)=={'id':['eq.2'],'revision':['eq.4']}
        assert send.call_count==1


def test_private_storage():
    with patch.object(web,'access',return_value=account), patch.object(web,'request',return_value=(b'pdf','application/pdf')) as send:
        bucket=web.Client(account).storage.from_('solem-documents')
        assert bucket.download('first/document.pdf')==b'pdf'
        assert send.call_args.args[1].endswith('/storage/v1/object/authenticated/solem-documents/first/document.pdf')
        with pytest.raises(ValueError): bucket.download('../other')
