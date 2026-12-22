"""Generate strictly scoped worker candidates from freshly read original source, never deploy."""
from pathlib import Path
import argparse, hashlib, json
HERE=Path(__file__).resolve().parent
NEW_HASH="bd59a73235cf06c659ffd133bce87d4088cd74148d436b67b92c78a8c4161b3d"
NEW_SIZE=42_697_028

def one(s,a,b):
    if s.count(a)!=1: raise ValueError("Active source does not match expected anchor: "+a[:120])
    return s.replace(a,b,1)

def auth_module():
    core=(HERE/"rakan_telegram_broker.mjs").read_text().replace("export function ","function ")
    http=(HERE/"rakan_telegram_http.mjs").read_text().split("\n",1)[1].replace("export function ","function ").replace("export const ","const ").replace("export async function ","async function ")
    config=r'''function pilotPolicy(env) {
  const owner=env.RAKAN_PILOT_OWNER_SUBJECT, email=env.RAKAN_PILOT_OWNER_EMAIL;
  const pilot=env.RAKAN_PILOT_OWNER_ONLY==='1';
  const general=env.RAKAN_MEMBER_ROLLOUT_VERIFIED==='1';
  // Fail closed when neither explicit owner-only pilot nor post-test release is selected.
  return {enabled:pilot||general, owner:pilot ? (/^[1-9][0-9]{0,17}$/.test(owner||'')?owner:'invalid') : null,
    email:pilot ? (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email||'') ? email.trim().toLowerCase() : '') : null};
}'''
    # Keep the broker's private constants separate from the HTTP adapter's.
    # Both standalone modules declare HEX.
    joined=("const telegramRakanBroker=(()=>{\n"+core+
            "\nreturn telegramRakanBroker;\n})();\n"+http+"\n"+config)
    src="const __rakanTelegramBridge20261222=(()=>{\n"+joined+"\nreturn {rakanTelegramHttp,rakanTelegramReady,focusedTelegramBroker,pilotPolicy};\n})();\n"
    src=one(src,"const key=env.RAKAN_TELEGRAM_ATTEST_KEY;\n return env.RAKAN_TELEGRAM_ENABLED==='1'", "const key=env.RAKAN_TELEGRAM_ATTEST_KEY;\n return pilotPolicy(env).enabled&&env.RAKAN_TELEGRAM_ENABLED==='1'")
    src=one(src,"const proof=await focusedTelegramBroker(env).claimVerifiedTelegram(obj);",
      """const pilot=pilotPolicy(env);if(pilot.owner!==null&&obj.subject!==pilot.owner)return reply(403);
  const proof=await focusedTelegramBroker(env).claimVerifiedTelegram(obj);""")
    return src

def auth(base):
    assert "export class RakanTransisiEntrypoint" in base
    assert " async beginTelegram(" not in base
    src=base+"\n\n"+auth_module()
    src=one(src,"export default {async fetch(req,env){",
      "export default {async fetch(req,env){\n const telegramClaim=await __rakanTelegramBridge20261222.rakanTelegramHttp(req,env,validKey);\n if(telegramClaim)return telegramClaim;")
    src=one(src,"function rakanBroker({db,enabled=false,lookupEmail,clock",
      "function rakanBroker({db,enabled=false,emailEnabled=enabled,telegramEnabled=false,owner=null,ownerEmail=null,lookupEmail,clock")
    src=one(src,"const now=clock(),ident=await lookupEmail(email);",
      "if(ownerEmail!==null&&email!==ownerEmail)return null;\n  const now=clock(),ident=await lookupEmail(email);")
    src=one(src,"AND (SELECT COUNT(*) FROM \"+authority+\" WHERE identity_digest=?)=1\",d,now+600,ident,ident)",
      """AND (SELECT COUNT(*) FROM "+authority+" WHERE identity_digest=?)=1 AND (? IS NULL OR subject=?)",d,now+600,ident,ident,owner,owner)""")
    src=one(src,"AND (SELECT COUNT(*) FROM '+authority+' WHERE identity_digest=c.identity_digest)=1',d,now+900,p,now,null)",
      "AND (SELECT COUNT(*) FROM '+authority+' WHERE identity_digest=c.identity_digest)=1 AND (? IS NULL OR c.subject=?)',d,now+900,p,now,null,owner,owner)")
    src=one(src,"AND (SELECT COUNT(*) FROM \"+authority+\" WHERE identity_digest=c.identity_digest)=1\",d,now,0)",
      """AND (SELECT COUNT(*) FROM "+authority+" WHERE identity_digest=c.identity_digest)=1 AND (? IS NULL OR c.subject=?)",d,now,telegramEnabled?1:0,owner,owner)""")
    src=one(src," #scope(){return __CikguRakanBroker369af17b.rakanBroker({db:this.env.DB,enabled:this.env.RAKAN_TRANSISI_EMAIL_ENABLED==='1',lookupEmail:email=>emailLookup(this.env.AUTH_LOOKUP_SECRET,email)});}",
      """ #scope(){const p=__rakanTelegramBridge20261222.pilotPolicy(this.env);return __CikguRakanBroker369af17b.rakanBroker({db:this.env.DB,enabled:p.enabled&&(this.env.RAKAN_TRANSISI_EMAIL_ENABLED==='1'||__rakanTelegramBridge20261222.rakanTelegramReady(this.env)),emailEnabled:this.env.RAKAN_TRANSISI_EMAIL_ENABLED==='1',telegramEnabled:__rakanTelegramBridge20261222.rakanTelegramReady(this.env),owner:p.owner,ownerEmail:p.email,lookupEmail:email=>emailLookup(this.env.AUTH_LOOKUP_SECRET,email)});}
 beginTelegram(b){return __rakanTelegramBridge20261222.focusedTelegramBroker(this.env).beginTelegram(b);}
 consumeTelegram(p,b){return __rakanTelegramBridge20261222.focusedTelegramBroker(this.env).consumeTelegram(p,b);}""")
    src=one(src,"  if(!enabled||typeof email!=='string'||email.length>254",
      "  if(!enabled||!emailEnabled||typeof email!=='string'||email.length>254")
    src=one(src,"  if(!enabled||typeof proof!=='string'||!HEX.test(proof))return null;",
      "  if(!enabled||!emailEnabled||typeof proof!=='string'||!HEX.test(proof))return null;")
    return src

def checkout(base):
    assert "Bright Minds Year 1 Lesson Plans" in base, "Do not overwrite active marketing update"
    assert "BRIGHT_MINDS_TITLEONLY_RELAY_SHA" in base, "Do not overwrite active buyer ZIP"
    src=one(base," isEmailEnabled:__cikguRakanEmailReady,\n rateMail:rakanEmailRate,",
      " isEmailEnabled:__cikguRakanEmailReady,\n isTelegramEnabled:__cikguRakanTelegramReady,\n rateTelegram:rakanTelegramRate,\n rateMail:rakanEmailRate,")
    src=one(src," return env.RAKAN_TRANSISI_EMAIL_ENABLED==='1'&&Boolean(env.RAKAN_TRANSISI_BROKER);",
      " return Boolean(env.RAKAN_TRANSISI_BROKER)&&(env.RAKAN_TRANSISI_EMAIL_ENABLED==='1'||env.RAKAN_TELEGRAM_ENABLED==='1');")
    src=one(src," return __cikguRakanAuthReady(env)&&mailEnabled(env);",
      " return __cikguRakanAuthReady(env)&&env.RAKAN_TRANSISI_EMAIL_ENABLED==='1'&&mailEnabled(env);")
    src=one(src,"function __cikguRakanEmailReady(env){",
      """function __cikguRakanTelegramReady(env){
 return __cikguRakanAuthReady(env)&&env.RAKAN_TELEGRAM_ENABLED==='1';
}
async function rakanTelegramRate(env,req){
 if(!__cikguRakanTelegramReady(env))return false;
 return await rate(env,'rakan-telegram-ip',await rateActor(req,env),6,Date.now());
}
function __cikguRakanEmailReady(env){""")
    src=one(src,"releasedArchives:__CikguRphRelease5f01aa18.releasedArchives,isEnabled",
      "releasedArchives:__CikguRphRelease5f01aa18.forEnv(env),isEnabled")
    src=one(src,"r.format!=='docx-only'||r.state","!['docx-only','full-set'].includes(r.format)||r.state")
    src=one(src,"r.subjek,r.tahun]);","r.subjek,r.tahun,r.format]);")
    src=one(src,"a.documents+' fail Word</span><button name=\"arkib\" value=\"'+a.id+'\" type=\"submit\">Muat turun ZIP Word</button>",
      "a.documents+' fail Word'+(a.format==='full-set'?' + Panduan Guru dan BBM':'')+'</span><button name=\"arkib\" value=\"'+a.id+'\" type=\"submit\">'+(a.format==='full-set'?'Muat turun Set Lengkap':'Muat turun ZIP Word')+'</button>")
    src=one(src,"Pilih aliran, subjek dan tahun. Set mengandungi fail Word sahaja.",
      "Pilih aliran, subjek dan tahun. Pilihan Word dan Set Lengkap dipaparkan secara berasingan.")
    src=one(src,"return {releasedArchives};})();",
      """const full=Object.freeze({id:'sk-kp2027-bi-t1-set',sha256:'"""+NEW_HASH+"""',bytes:"""+str(NEW_SIZE)+""",filename:'CikguLaju - Set Lengkap RPH Terbeza English Bright Minds Tahun 1 SK.zip',aliran:'SK',kurikulum:'KP2027',subjek:'Bahasa Inggeris · Bright Minds',tahun:1,documents:150,format:'full-set',state:'released'});
const forEnv=env=>env.RAKAN_BRIGHT_FULL_VERIFIED_SHA===full.sha256?[...releasedArchives,full]:releasedArchives;
return {releasedArchives,forEnv};})();""")
    src=one(src," if(!rakanRphRenderConfigured(env)||!archive||archive.id!==alias||archive.sha256!==sha||archive.bytes!==bytes)return null;\n const u=hosts[env.RAKAN_RPH_RELAY_TARGET]+'/internal/rakan-rph/'+alias+'/'+sha;",
      """ if(!rakanRphRenderConfigured(env)||!archive)return null;
 const original=archive.id===alias&&archive.sha256===sha&&archive.bytes===bytes;
 const full=archive.id==='sk-kp2027-bi-t1-set'&&archive.sha256==='"""+NEW_HASH+"""'&&archive.bytes==="""+str(NEW_SIZE)+"""&&env.RAKAN_BRIGHT_FULL_VERIFIED_SHA===archive.sha256;
 if(!original&&!full)return null;
 const u=hosts[env.RAKAN_RPH_RELAY_TARGET]+'/internal/rakan-rph/'+archive.id+'/'+archive.sha256;""")
    # When both collections are enabled, land on the existing member hub.
    redirect="__cikguRphReady(env)?ROOT+'/rph':__cikguRakanTransisiZipReady(env)?ROOT+'/muat-turun':ROOT"
    assert src.count(redirect)==2, "Expected one redirect per verification method"
    src=src.replace(redirect, "__cikguRphReady(env)&&__cikguRakanTransisiZipReady(env)?ROOT:"+redirect)
    src=one(src,"Muat turun RPH Terbeza (Word)</a>","Pilih set RPH, termasuk Bright Minds</a>")
    assert "Muat turun Set Transisi" in src, "Existing separately gated Transisi action must remain available"
    before=base.split("/* Bright Minds private checkout module.",1)[-1]
    after=src.split("/* Bright Minds private checkout module.",1)[-1]
    assert after==before, "Buyer routes, checkout, and sample content must remain byte-identical"
    return src

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['auth','checkout'])
    p.add_argument('source',type=Path)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    src=a.source.read_text()
    result=globals()[a.kind](src)
    a.dest.write_text(result)
    print(json.dumps({"kind":a.kind,"source_sha256":hashlib.sha256(src.encode()).hexdigest(),
                      "candidate_sha256":hashlib.sha256(result.encode()).hexdigest(),"bytes":len(result.encode())}))
