const enc=new TextEncoder(),hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
export async function signedEdgeRequest(privateKey,nonce,op,uid,payload,now,endpoint='https://edge.invalid/pilot'){
 const raw=JSON.stringify({v:1,aud:'cikgulaju-main-owner-pilot-v1',op,uid,issued:now,nonce,payload});
 const sig=hex(await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},privateKey,enc.encode(raw)));
 return new Request(endpoint,{method:'POST',headers:{'Content-Type':'application/json','X-Pilot-Signature':sig},body:raw});
}
