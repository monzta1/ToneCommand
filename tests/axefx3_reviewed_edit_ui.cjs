/* Shipped controller, independent fake DOM/HTTP/clock, no browser or MIDI. */
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8'),scenario=process.argv[3];
const nodes={},calls=[],timers=[];
function element(){return {hidden:false,disabled:false,checked:false,value:'',textContent:'',children:[],
  classList:{add(){}},append(...items){this.children.push(...items);},replaceChildren(){this.children=[];}};}
const node=id=>nodes[id]??(nodes[id]=element());
node('afx3control').value='DISTORT_DRIVE';node('afx3value').value='3.3';node('afx3editbox').hidden=true;
let hold=null,sequence=0,sendError=false;
const context={console,structuredClone,JSON,Promise,Error,Number,String,document:{getElementById:node,
  querySelectorAll:()=>[],createElement:()=>element()},currentPlan:null,stage:'request',stageDone:{},
  gigOn:false,armTimer:null,armLeft:0,planSending:false,planSent:0,planTotal:0,
  esc:String,log(){},renderGigLockWhy(){},planResult(){},sendPhase(){},closeDrawer(){},
  workAnnounce(text,cls){context.workAnnouncement={text,cls};},
  setStage(name){context.stage=name;},showPlan(plan){context.currentPlan=plan;},
  disarmSend(){node('apply').hidden=true;node('armbtn').hidden=false;},
  setInterval(fn){timers.push(fn);return timers.length;},clearInterval(){},
  async fetch(url,options={}){
    const path=url.split('/').pop(),body=options.body?JSON.parse(options.body):null;
    calls.push({path,body});
    if(hold?.path===path){const current=hold;hold=null;await current.promise;}
    if(path==='state'&&scenario==='ai-hint')return {ok:true,json:async()=>({configured:true,available:false,ai_planning:true})};
    if(path==='state'&&scenario==='multi-hint')return {ok:true,json:async()=>({configured:true,available:false,ai_planning:true,batch:true,batch_scope:'amp-delay-reverb',batch_limit:3})};
    if(path==='state'&&scenario==='guitar-hint')return {ok:true,json:async()=>({configured:true,available:false,ai_planning:true,batch:true,batch_scope:'guitar-settings',batch_limit:3})};
    if(path==='state')return {ok:true,json:async()=>({configured:true,available:true,preset:321,scene:1,
      values:{DISTORT_DRIVE:3,DISTORT_MID:5}})};
    if(path==='discard')return {ok:true,json:async()=>({stage:'request'})};
    if(path==='send')return {ok:!sendError,json:async()=>sendError
      ?{error:'Uncertain: keep external audio muted; no retry'}
      :scenario==='batch'?{verified:true,batch:true,sent:2,checked:2,stored:false}
      :['batch-multifamily','batch-guitar'].includes(scenario)?{verified:true,batch:true,sent:3,checked:3,stored:false}
      :{verified:true,sent:!['noop','model-active-noop'].includes(scenario),stored:false}};
    const value={...body,stage:{prepare:'plan',review:'review',confirm:'confirm'}[path]};
    if(path==='prepare')Object.assign(value,{token:'token'+(++sequence),plan_digest:'digest',
      device:{preset:{number:321},scene:{number:1}}});
    return {ok:true,json:async()=>value};
  }};
context.window=context;vm.createContext(context);vm.runInContext(source,context);
const ui=context.AFX3ReviewedEdit;
const III={device:{active:'axefx3'},preset:{number:321},scene:{number:1}};
const count=path=>calls.filter(c=>c.path===path).length;
const wait=()=>new Promise(resolve=>setImmediate(resolve));
function suspend(path){let release;const promise=new Promise(resolve=>{release=resolve;});hold={path,promise};return release;}
async function prepared(){await ui.poll(III);node('afx3value').value='3.3';await ui.prepare();}
async function reviewed(){await prepared();await ui.review();ui.renderConfirm();}
async function armed(){await reviewed();node('ack').checked=true;node('afx3muted').checked=true;await ui.arm();}

(async()=>{
  if(scenario.startsWith('batch')){
    await reviewed();
    const guitar=scenario==='batch-guitar',multi=scenario==='batch-multifamily'||guitar,expectedCount=multi?3:2;
    const change={batch:true,count:expectedCount,family:'BATCH',control:'Measured settings',
      blocks:guitar?['Amp 1/A','Drive 1/A','Chorus 1/A']:multi?['Amp 1/A','Delay 1/A','Reverb 1/A']:['Reverb 1/A']};
    context.currentPlan.change=change;context.currentPlan.afx3_ticket.change=change;
    context.currentPlan.afx3_ticket.actions=[{kind:'set_param',param:'REVERB_TIME',value:2},
      {kind:'set_param',param:'REVERB_MIX',value:17}];
    if(multi)context.currentPlan.afx3_ticket.actions=[{kind:'set_param',param:'DISTORT_DRIVE',value:5.5},
      {kind:'set_param',param:'DELAY_MIX',value:17},{kind:'set_param',param:'REVERB_MIX',value:17}];
    if(guitar)context.currentPlan.afx3_ticket.actions=[{kind:'set_param',param:'DISTORT_DRIVE',value:5.2},
      {kind:'set_param',param:'FUZZ_DRIVE',value:.2},{kind:'set_param',param:'CHORUS_DEPTH',value:37}];
    ui.renderConfirm();assert.match(node('cintro').textContent,/one batch/);
    assert.equal(node('afx3resetwrap').hidden,true);
    node('ack').checked=true;await ui.arm();assert.equal(count('confirm'),0);
    node('ack').checked=true;node('afx3muted').checked=true;await ui.arm();
    assert.equal(count('confirm'),1);assert.equal(calls.find(c=>c.path==='confirm').body.actions.length,expectedCount);
    if(multi){
      const scope=node('cfacts').children.find(n=>n.children[0].textContent==='SCOPE').children[1].textContent;
      assert.match(scope,guitar?/3.*Amp 1\/A.*Drive 1\/A.*Chorus 1\/A/:/3.*Amp 1\/A.*Delay 1\/A.*Reverb 1\/A/);
    }
    if(scenario==='batch-revoke'){
      node('afx3muted').checked=false;ui.consentChanged();await ui.send();assert.equal(count('send'),0);
    }else{
      sendError=scenario==='batch-uncertain';await ui.send();await ui.send();
      assert.equal(count('send'),1);assert.equal(context.currentPlan.afx3_ticket,null);
      assert.equal(node('storeafter').hidden,true);
      assert.equal(context.stageDone.send,scenario==='batch'||multi);
      if(scenario==='batch'||multi){assert.equal(context.planSent,expectedCount);assert.equal(context.planTotal,expectedCount);}
      else assert.match(context.workAnnouncement.text,/UNVERIFIED/);
    }
  }else if(scenario==='guitar-hint'){
    await ui.poll(III);assert.equal(node('afx3editbox').hidden,true);
    assert.match(ui.readonlyNote(),/up to three.*Amp, Drive, Chorus, Delay or Reverb/);
    assert.doesNotMatch(ui.readonlyNote(),/one or two existing Reverb/);
  }else if(scenario==='multi-hint'){
    await ui.poll(III);assert.equal(node('afx3editbox').hidden,true);
    assert.match(ui.readonlyNote(),/up to three.*Amp, Delay or Reverb/);
  }else if(scenario==='ai-hint'){
    await ui.poll(III);
    assert.equal(node('afx3editbox').hidden,true);
    assert.match(ui.readonlyNote(),/request field.*measured current-sound/);
    assert.doesNotMatch(ui.readonlyNote(),/only Amp 1/);
    context.currentPlan={afx3_edit:true,afx3_ticket:null};context.stage='send';context.stageDone.send=true;
    assert.match(ui.readonlyNote(),/request field.*measured current-sound/);
  }else if(scenario==='model-active-noop'){
    await reviewed();
    const change={family:'DISTORT',channel:'A',control:'Model',model_reset:true,
      before:'59 Bassguy Bright',after:'59 Bassguy Bright',leaves_bypassed:false};
    context.currentPlan.change=change;context.currentPlan.afx3_ticket.change=change;
    ui.renderRail();assert.match(node('blastbody').textContent,/already matches.*unchanged/);
    ui.renderConfirm();node('ack').checked=true;node('afx3muted').checked=true;node('afx3reset').checked=true;
    await ui.arm();await ui.send();assert.equal(context.planSent,0);
    assert.match(node('blastbody').textContent,/already matched/);
  }else if(scenario==='model-impact'||scenario==='staged-impact'){
    await reviewed();
    const change={family:'DISTORT',channel:'A',control:'Model',model_reset:true,
      before:'59 Bassguy Bright',after:'Brit 800 2204 High',amp_bypass_staging:scenario==='staged-impact'};
    context.currentPlan.change=change;context.currentPlan.afx3_ticket.change=change;
    context.currentPlan.afx3_ticket.warning='This replaces shared Amp A voicing. The amp stays bypassed.';
    ui.renderConfirm();
    assert.doesNotMatch(node('acklabel').textContent,/acknowledge replacing/);
    assert.equal(node('afx3resetwrap').hidden,false);
    assert.equal(node('afx3reset').checked,false);
    assert.match(node('cblast').textContent,/replaces shared/);
    assert.equal(node('ack').checked,false);
    node('ack').checked=true;node('afx3muted').checked=true;await ui.arm();
    assert.equal(count('confirm'),0); // Target and mute do not grant reset consent.
    node('ack').checked=true;node('afx3muted').checked=true;node('afx3reset').checked=true;await ui.arm();
    assert.equal(calls.find(c=>c.path==='confirm').body.acknowledge_channel_reset,true);
    await ui.send();
    assert.equal(calls.find(c=>c.path==='send').body.acknowledge_channel_reset,true);
    assert.match(node('blastbody').textContent,scenario==='staged-impact'?/bypassed first/:/voicing is replaced.*stays bypassed/);
    assert.equal(node('storeafter').hidden,true);
    assert.equal(node('ack').checked,false);
    assert.equal(node('afx3reset').checked,false);
  }else if(scenario==='ai-restart'){
    await reviewed();context.currentPlan.request='Keep my original musical request';
    node('afx3reset').checked=true;
    await ui.restart('review');
    assert.equal(context.stage,'request');
    assert.equal(node('prompt').value,'Keep my original musical request');
    assert.equal(count('prepare'),1); // No direct re-prepare for an AI ticket.
    assert.equal(context.currentPlan.afx3_ticket,null);
    assert.equal(node('afx3reset').checked,false);
    assert.match(node('afx3editstatus').textContent,/Submit your request again/);
  }else if(scenario==='model-reset-revoked'){
    await reviewed();
    context.currentPlan.change={model_reset:true};
    context.currentPlan.afx3_ticket.change=context.currentPlan.change;
    ui.renderConfirm();node('ack').checked=true;node('afx3muted').checked=true;
    node('afx3reset').checked=true;await ui.arm();
    assert.equal(count('confirm'),1);
    node('afx3reset').checked=false;ui.consentChanged();
    assert.equal(node('apply').hidden,true);assert.equal(node('armbtn').disabled,true);
    await ui.send();assert.equal(count('send'),0);
  }else if(scenario==='scene-impact'||scenario==='bypass-impact'){
    await reviewed();
    const change=scenario==='scene-impact'
      ?{transition:'scene',family:'PRESET',control:'Scene',before:1,after:2}
      :{transition:'bypass',family:'CHORUS',control:'Bypass',before:true,after:false};
    context.currentPlan.change=change;context.currentPlan.afx3_ticket.change=change;
    context.currentPlan.afx3_ticket.warning='SEND includes muted verification scene recalls.';
    ui.renderConfirm();
    assert.equal(node('afx3resetwrap').hidden,true);
    assert.match(node('acklabel').textContent,/verification scene recalls/);
    const scope=node('cfacts').children.find(n=>n.children[0].textContent==='SCOPE').children[1].textContent;
    if(scenario==='scene-impact')assert.equal(scope,'Scene 1 to 2');
    else assert.match(scope,/CHORUS 1\/A: Bypass/);
    node('ack').checked=true;node('afx3muted').checked=true;await ui.arm();await ui.send();
    assert.match(node('blastbody').textContent,/preserved/);
    assert.doesNotMatch(node('blastbody').textContent,/sharing/);
    if(scenario==='scene-impact')assert.match(node('targetbody').textContent,/Scene 2$/);
  }else if(scenario==='lifecycle'){
    await armed();assert.equal(count('send'),0);assert.equal(node('apply').hidden,false);
    await ui.send();assert.equal(count('send'),1);assert.equal(context.currentPlan.afx3_ticket,null);
    assert.equal(node('storeafter').hidden,true);await ui.send();assert.equal(count('send'),1);
    assert.match(context.workAnnouncement.text,/EDIT VERIFIED/);
    assert.match(node('preflightbody').textContent,/was verified/);
  }else if(scenario==='noop'){
    await armed();await ui.send();
    assert.equal(context.planSent,0);assert.equal(context.stageDone.send,true);
    assert.match(context.workAnnouncement.text,/ALREADY MATCHED/);
    assert.match(node('preflightbody').textContent,/No parameter write was needed/);
  }else if(scenario==='sending'){
    await armed();context.stageDone.send=true;
    const release=suspend('send'),pending=ui.send();await wait();
    assert.equal(context.stageDone.send,false);
    assert.match(context.workAnnouncement.text,/checking its readback/);
    assert.match(node('preflightbody').textContent,/checking its readback/);
    release();await pending;
  }else if(scenario==='consent'){
    await reviewed();node('ack').checked=true;await ui.arm();assert.equal(count('confirm'),0);
    node('ack').checked=true;node('afx3muted').checked=true;await ui.arm();assert.equal(count('confirm'),1);
    node('afx3muted').checked=false;ui.consentChanged();assert.equal(node('apply').hidden,true);
    assert.equal(node('armbtn').disabled,true);await ui.send();assert.equal(count('send'),0);
  }else if(scenario==='timeout'){
    await armed();for(let i=0;i<8;i++)timers.at(-1)();assert.equal(node('apply').hidden,true);
    await ui.arm();assert.equal(count('confirm'),1);assert.equal(count('send'),0);
    await ui.restart('review');assert.equal(context.currentPlan.afx3_ticket.stage,'review');
    assert.equal(node('ack').checked,false);assert.equal(node('afx3muted').checked,false);
  }else if(scenario==='queued-discard'){
    await armed();const old=context.currentPlan.afx3_ticket.token;
    const release=suspend('discard');ui.invalidate();await wait();
    const pending=ui.prepare();await wait();assert.equal(count('prepare'),1);
    release();await pending;assert.equal(count('prepare'),2);
    assert.notEqual(context.currentPlan.afx3_ticket.token,old);assert.equal(count('send'),0);
  }else if(scenario==='late-proposal'){
    await prepared();const release=suspend('prepare'),pending=ui.prepare();await wait();
    ui.invalidate();release();await pending;await wait();assert.equal(context.currentPlan.afx3_ticket,null);
    assert.equal(count('send'),0);
  }else if(scenario==='late-state'){
    const release=suspend('state'),pending=ui.poll(III);await wait();
    await ui.poll({device:{active:'fm9'}});release();await pending;
    assert.equal(node('afx3editbox').hidden,true);assert.equal(node('afx3prepare').disabled,true);
    await ui.prepare();assert.equal(count('prepare'),0);
  }else if(scenario==='target'){
    await armed();await ui.poll({...III,preset:{number:322}});
    assert.equal(context.currentPlan.afx3_ticket,null);assert.equal(node('apply').hidden,true);
    await ui.send();assert.equal(count('send'),0);
  }else if(scenario==='uncertain'){
    await armed();sendError=true;await ui.send();await ui.send();
    assert.equal(count('send'),1);assert.equal(context.currentPlan.afx3_ticket,null);
    assert.equal(node('apply').hidden,true);assert.equal(node('storeafter').hidden,true);
    assert.match(context.workAnnouncement.text,/TRANSMISSION UNVERIFIED/);
    assert.match(node('preflightbody').textContent,/Transmission was not verified/);
  }else if(scenario==='dirty-input'){
    await ui.poll(III);node('afx3value').value='3.7';node('afx3value').oninput();
    await ui.poll(III);assert.equal(node('afx3value').value,'3.7');
    node('afx3control').value='DISTORT_MID';node('afx3control').onchange();
    assert.equal(node('afx3value').value,5);
  }else throw Error('Unknown scenario');
  console.log(JSON.stringify({passed:true,scenario,requests:calls.map(c=>c.path)}));
})().catch(error=>{console.error(error);process.exitCode=1;});
