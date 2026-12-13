const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const page=fs.readFileSync('web_v1_static_preview/index.html','utf8');
const idx=JSON.parse(fs.readFileSync('web/ppki_pi_t4_release_manifest.json','utf8'));
const selection={curriculum:{value:'ppki'},year:{value:'4'},subject:{value:'PENDIDIKAN_ISLAM_PPKI_T4_JAWI'},kp2027PilotInventory:{catalogMode:'pi-t4-jawi-kssrpk'}};
const ctx=vm.createContext(selection);
vm.runInContext(page.slice(page.indexOf('const piT3Route='),page.indexOf('function streamFor(value)')),ctx);
const data={curriculum:'kssr',stream:'pendidikan-khas',year:4,subject:'Pendidikan Islam',items:idx.items,support_paid:true};
assert.equal(ctx.validPiT4(data),true);
assert.equal(ctx.usesPiT4Bank(),true);
assert.equal(ctx.usesPiT3Bank(),false);
assert.equal(ctx.validPiT4({...data,year:3}),false);
assert.equal(ctx.validPiT4({...data,items:data.items.slice(0,38)}),false);
assert.equal(ctx.validPiT4({...data,items:data.items.map(x=>x.id===39?{...x,id:38}:x)}),false);
selection.year.value='3';assert.equal(ctx.usesPiT4Bank(),false);
selection.subject.value='PENDIDIKAN_ISLAM_PPKI_T3_JAWI';
selection.kp2027PilotInventory.catalogMode='pi-t3-jawi-kssrpk';assert.equal(ctx.usesPiT3Bank(),true);
selection.curriculum.value='kssr';assert.equal(ctx.usesPiT3Bank(),false);
assert.equal(Object.keys(idx.files).length,88);
assert(page.includes('addAvailablePkSubject(piT4Code,"Pendidikan Islam (Jawi)")'));
assert(page.includes('piT4?piT4Route'));
assert(page.includes('if(usesMathT4Bank()){\n  const bbmUrl=mathT4Route'));
for(const match of page.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)){
 if(!match[1].includes('src=')&&(!match[1].includes('type=')||match[1].includes('text/javascript')))new vm.Script(match[2]);
}
console.log('Native PI T4 catalogue isolated from Year3 and Mathematics, 39 items and support contract passed.');
