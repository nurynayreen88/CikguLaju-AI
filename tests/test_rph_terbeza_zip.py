import io,zipfile,hashlib,json
from flask import Flask
from unittest.mock import patch
from web import rph_terbeza_zip_contract as contract
from web import rph_terbeza_drive_relay as broker
from web import rph_terbeza_zip as client

def test_private_complete_zip():
    def doc():
     b=io.BytesIO()
     with zipfile.ZipFile(b,'w') as z:
      z.writestr('word/document.xml','x'*1500);z.writestr('[Content_Types].xml','x')
     return b.getvalue()
    def sha(a):return hashlib.sha256(a).hexdigest()
    d=doc();z=io.BytesIO()
    names=['Biasa/001.docx','Terbeza/001.docx']
    with zipfile.ZipFile(z,'w') as f:
     for n in names:f.writestr(n,d)
    archive=z.getvalue();selected={'curriculum':'kssr','year':'3','subject':'BM_SK'}
    e={'selection':selected,'status':'READY','review':{k:True for k in contract.REVIEW|{'complete_coverage'}},'source_coverage_sha256':'1'*64,'label':'BM Tahun 3','coverage':['001'],'pairs':{'001':{'biasa_word':{'name':names[0],'sha256':sha(d)},'terbeza_word':{'name':names[1],'sha256':sha(d)}}},'archive':{'size':len(archive),'sha256':sha(archive),'drive_id':'fakeDriveID111'}}
    e['release_id']=contract._hash(e)
    import pathlib
    class FakePath:
     def __init__(self,*a):pass
     def open(self,*a):return io.BytesIO(json.dumps({'schema':1,'entries':[e]}).encode())
    cat=lambda:contract.load_zip_catalog('fixture')
    key='a'*64
    class Reader:
     def __init__(self,env):pass
     def confirm(self,*a):pass
     def download(self,*a):return archive
    stage=Flask('stage');stage.register_blueprint(broker.make_relay(env={'RENDER_SERVICE_NAME':broker.SERVICE},key=lambda:key,reader=Reader,zip_load=cat))
    sc=stage.test_client()
    class Response:
     def __init__(self,r):self.status=r.status_code;self.headers=r.headers;self.stream=io.BytesIO(r.data)
     def __enter__(self):return self
     def __exit__(self,*a):pass
     def read(self,n):return self.stream.read(n)
    class Relay:
     def call(self,route,payload):
      r=sc.post(broker.ROOT+route,json=payload,headers={'Authorization':'Bearer '+key})
      if r.status_code==404:return None
      return Response(r)
    account={'rakan_pembangun':True,'telegram_user_id':123}
    debits=[]
    prod=Flask('prod');prod.register_blueprint(client.make_zip_blueprint(relay_factory=Relay,get_account=lambda:(account,None),reserve=lambda u:debits.append(u) or True))
    pc=prod.test_client()
    with patch.object(contract,"Path",FakePath):
        assert sc.post(broker.ROOT+'/zip/catalog',json={}).status_code==404
        assert pc.get(client.ROOT+'/catalog').json['entries'][0]['word_count']==2
        assert pc.post(client.ROOT+'/download',json={'selection':selected,'release_id':e['release_id']}).status_code==403
        r=pc.post(client.ROOT+'/download',json={'selection':selected,'release_id':e['release_id']},headers={'Origin':client.ORIGIN})
        assert r.status_code==200,(r.status_code,r.data);assert r.data==archive;assert debits==[123]
        e['status']='HOLD'
        assert pc.get(client.ROOT+'/catalog').json=={'entries':[]}
        r=pc.post(client.ROOT+'/download',json={'selection':selected,'release_id':e['release_id']},headers={'Origin':client.ORIGIN})
        assert r.status_code==404;assert debits==[123]
        e['status']='READY';e['pairs']={}
        try:cat();raise AssertionError('accepted incomplete')
        except ValueError:pass
        account['rakan_pembangun']=False;assert pc.get(client.ROOT+'/catalog').status_code==403
