/* Shipped shared renderer, not a copied model-preview decision. No HTTP. */
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const page=fs.readFileSync(process.argv[2],'utf8').replace(/\r\n/g,'\n');
const start=page.indexOf('function renderPlanCards(plan, filter) {');
const end=page.indexOf('\n}\n',start)+3;
assert(start>=0&&end>start);
const output={innerHTML:''};
const ctx={console,Number,String,Map,WeakMap,PLANNED:new WeakMap(),
  $:()=>output,lastState:{values:{}},lastParams:{},deviceState:{label:'Axe-Fx III'},
  currentSceneNumber:1,classifyAction:()=>new Set(['amp']),alsoAffects:()=>'',
  spliceNote:()=>'',describe:a=>'model '+a.type_name,
  esc:v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')};
vm.createContext(ctx);vm.runInContext(page.slice(start,end),ctx);
const action={kind:'set_type',block:'amp',instance:1,type_name:'Brit 800 2204 High'};
const change={model_reset:true,before:'59 Bassguy Bright',after:action.type_name};
const plan={afx3_edit:true,actions:[action],change};
ctx.renderPlanCards(plan,'all');
assert.match(output.innerHTML,/class="reviewbefore"[^>]*>59 Bassguy Bright<\/div>/);
assert.match(output.innerHTML,/class="reviewafter"[^>]*>Brit 800 2204 High<\/div>/);
assert.doesNotMatch(output.innerHTML,/Not read/);
ctx.renderPlanCards({...plan,change:null,afx3_ticket:{change}},'all');
assert.doesNotMatch(output.innerHTML,/Not read/);
ctx.renderPlanCards({...plan,change:{...change,before:'<img src=x onerror=alert(1)>',after:'<script>bad</script>'}},'all');
assert.match(output.innerHTML,/&lt;img/);assert.match(output.innerHTML,/&lt;script&gt;/);
assert.doesNotMatch(output.innerHTML,/<img|<script>/);
ctx.renderPlanCards({...plan,afx3_edit:false},'all');
assert.match(output.innerHTML,/Not read/); // Other-device behavior unchanged.
console.log(JSON.stringify({passed:true,modelPreview:true,escaped:true,noHttp:true}));
