const assert=require('node:assert/strict');
const fs=require('node:fs');
const {storedZip,kpPlan,schoolPlan}=require('../web_v1_static_preview/rph-word-pack.js');
(async()=>{
 const kp=kpPlan({subject:"MATH_KP2027",group:"A",route:"/api/kp2027/sk/tahun-1/matematik",entries:[{no:3},{no:1}]});
 assert.deepEqual(kp.map(p=>JSON.parse(p.options.body)),[{format:"word",lesson:1,group:"A"},{format:"word",lesson:3,group:"A"}]);
 const native=await schoolPlan({year:"3",subject:"MATH"},async(kind,opts)=>{
  assert.equal(opts.year,"3");
  if(kind==="units")return [{value:"u1",label:"Unit 1"},{value:"u2",label:"Unit 2"}];
  assert.equal(kind,"pdp");
  return opts.unit==="u1"?[{value:"r1",label:"Lesson 1",origin_unit:"exact-u1"},{value:"r2",label:"Lesson 2"}]:
   [{value:"r3",label:"Lesson 3"}];
 });
 assert.deepEqual(native.map(x=>x.id),["r1","r2","r3"]);
 assert.equal(new URL(native[0].url,"https://test.invalid").searchParams.get("unit"),"exact-u1");
 const entries=["first","second"].map((text,i)=>({name:(i+1)+".docx",bytes:new TextEncoder().encode(text)}));
 const output=await storedZip(entries).arrayBuffer();
 if(process.argv[2])fs.writeFileSync(process.argv[2],Buffer.from(output));
})().catch(error=>{console.error(error);process.exitCode=1;});
