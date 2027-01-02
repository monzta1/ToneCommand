/* One experimental manual edit in the existing stages. SEND is click-only. */
'use strict';
window.AFX3ReviewedEdit = (() => {
  const node=id=>document.getElementById(id);
  const tcText=(key,values={})=>window.TCLanguage?.t(key,values)??key.replace(/\{\{(\w+)\}\}/g,(_,k)=>String(values[k]??''));
  let metadata=null, busy=false, polling=false, dirty=false, generation=0, latestContext='';
  let invalidating=Promise.resolve();
  const active=()=>!!currentPlan?.afx3_edit;
  const ticket=()=>currentPlan?.afx3_ticket;
  const detail=()=>ticket()?.change||currentPlan?.change;
  const isBatch=()=>detail()?.batch===true;
  let cabinetSelect=null,cabinetWrap=null;
  const planningChanged=active=>{if(cabinetSelect)cabinetSelect.disabled=active||busy;};
  const cabinetSource=()=>metadata?.batch_scope==='dynacab'?cabinetSelect?.value||'dynacab':null;
  function cabinetChoices(){
    const show=metadata?.batch_scope==='dynacab';
    if(!show&&!cabinetWrap)return;
    if(!cabinetWrap){
      cabinetWrap=document.createElement('div');cabinetWrap.className='afx3cabsource';cabinetWrap.hidden=true;
      const label=document.createElement('label');label.textContent=tcText("Cabinet source");label.htmlFor='afx3cabsource';
      cabinetSelect=document.createElement('select');cabinetSelect.id='afx3cabsource';cabinetSelect.className='devsel';
      const hint=document.createElement('div');hint.className='hint';
      hint.textContent=tcText("Factory IR, User IR and Dyna-Cab are distinct. This caller supports native Dyna-Cab only; other choices ask for clarification, never substitute an IR.");
      cabinetSelect.onchange=()=>{invalidate();clearConsent();};
      cabinetWrap.append(label,cabinetSelect,hint);
      node('prompt').closest('.promptrow').insertAdjacentElement('afterend',cabinetWrap);
    }
    cabinetWrap.hidden=!show;
    if(show&&!cabinetSelect.options.length){
      for(const choice of metadata.cabinet_sources||[]){
        const option=document.createElement('option');option.value=choice.value;
        option.textContent=tcText(choice.label)+(choice.available?'':tcText(" (not enabled in this caller)"));
        cabinetSelect.append(option);
      }
      cabinetSelect.value='dynacab';
    }
    cabinetSelect.disabled=busy||(typeof chatBusy==='boolean'&&chatBusy);
  }
  const impactText=()=>isBatch()
    ?tcText("One reviewed batch on existing channel A; shared scenes use the changed settings.")
    :detail()?.amp_bypass_staging
    ?tcText("Shared Amp A voicing is replaced; this scene's active amp is bypassed first.")
    :detail()?.model_reset&&detail()?.before===detail()?.after&&detail()?.leaves_bypassed===false
      ?tcText("The model already matches; the current amp state is unchanged.")
      :detail()?.model_reset
    ?tcText("Amp A voicing is replaced in every scene sharing A; the amp stays bypassed.")
    :detail()?.transition==='scene'
    ?tcText("Only the active scene changes; scene assignments are preserved.")
    :detail()?.transition==='bypass'
      ?tcText("Only this scene's bypass changes; other scenes are preserved.")
      :tcText("Channel A; shared scenes may change");
  const status=text=>{node('afx3editstatus').textContent=text;};
  function controls(){node('afx3prepare').disabled=busy||!metadata?.available;}
  async function api(path,body){
    const r=await fetch('/api/axefx3/edit/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json();
    if(!r.ok)throw new Error(typeof d.error==='string'?d.error:typeof d.detail==='string'?d.detail:tcText("Reviewed edit refused. Prepare it again."));
    return d;
  }
  async function transition(path,body,revision=generation){
    await invalidating;
    if(revision!==generation)throw new Error(tcText("The device target changed. Prepare a new reviewed edit."));
    const value=await api(path,body);
    if(revision!==generation)throw new Error(tcText("The device target changed. Prepare a new reviewed edit."));
    return value;
  }
  function payload(consent=false){
    const v=ticket();if(!v)throw new Error(tcText("Prepare a new reviewed edit first."));
    const p={};for(const k of ['token','actions','plan_digest','expected_preset','expected_scene'])p[k]=structuredClone(v[k]);
    if(consent){p.target_confirmed=node('ack').checked;p.external_audio_muted=node('afx3muted').checked;
      if(detail()?.model_reset)p.acknowledge_channel_reset=node('afx3reset').checked;}
    return p;
  }
  function clearConsent(){
    node('ack').checked=false;node('afx3muted').checked=false;node('afx3reset').checked=false;
    disarmSend();node('armbtn').disabled=true;
  }
  async function run(work){
    if(busy)return;busy=true;controls();
    try{await work();}
    catch(e){clearConsent();status(e.message);log(e.message,'err');}
    finally{busy=false;controls();}
  }
  function lockCards(){
    document.querySelectorAll('#plancards input,#plancards select,#plancards button').forEach(n=>n.disabled=true);
    document.querySelectorAll('#plancards .reviewimpact').forEach(n=>n.textContent=impactText());
  }
  function display(v){
    const plan={...v,afx3_edit:true,afx3_ticket:structuredClone(v),actions:structuredClone(v.actions)};
    showPlan(plan);setStage('plan',true);lockCards();clearConsent();
    if(typeof renderReadOnlyBlocks==='function')renderReadOnlyBlocks(lastState);
    status(tcText("Proposal ready. Nothing has been sent."));
  }
  async function prepare(){
    return run(async()=>{
      if(!metadata?.available)throw new Error(tcText("This connection cannot prepare a reviewed Amp edit."));
      const v=await transition('prepare',{actions:[{kind:'set_param',block:'amp',instance:1,
        param:node('afx3control').value,value:Number(node('afx3value').value)}],
        expected_preset:metadata.preset,expected_scene:metadata.scene,whole_rig:false});
      display(v);if(typeof closeDrawer==='function')closeDrawer();
    });
  }
  async function review(){
    return run(async()=>{
      if(ticket()?.stage==='plan')currentPlan.afx3_ticket=await transition('review',payload());
      if(ticket()?.stage!=='review')throw new Error(tcText("Prepare and review the edit again."));
      stageDone.plan=true;setStage('review');lockCards();
    });
  }
  async function restart(destination){
    return run(async()=>{
      if(typeof currentPlan?.request==='string'&&currentPlan.request.trim()){
        const prompt=currentPlan.request;
        invalidate();
        node('prompt').value=prompt;
        setStage('request',true);
        status(tcText("The review expired. Submit your request again for a fresh AI proposal."));
        return;
      }
      const old=payload();invalidate();
      const v=await transition('prepare',{actions:old.actions,expected_preset:old.expected_preset,expected_scene:old.expected_scene,whole_rig:false});
      display(v);
      if(destination==='review'){
        currentPlan.afx3_ticket=await transition('review',payload());
        stageDone.plan=true;setStage('review');lockCards();
      }
    });
  }
  function renderConfirm(){
    node('cintro').textContent=isBatch()
      ?tcText("Review these settings as one batch on the Axe-Fx III.")
      :tcText("One reviewed edit on the Axe-Fx III.");
    node('acklabel').textContent=detail()?.transition
      ?tcText("I reviewed the target and the verification scene recalls.")
      :tcText("I reviewed the target and the shared-channel warning.");
    node('afx3mutewrap').hidden=false;
    node('afx3resetwrap').hidden=!detail()?.model_reset;
    node('apply').textContent=tcText("SEND TO AXE-FX III");
    const scope=isBatch()
      ?tcText("Existing settings: {{count}} ({{blocks}})",{count:ticket()?.actions?.length??0,
        blocks:detail()?.blocks?.join(', ')||'Reverb 1/A'})
      :detail()?.transition==='scene'
      ?tcText("Scene {{before}} to {{after}}",{before:detail().before,after:detail().after})
      :ticket()?.change?.family ? `${ticket().change.family} 1/A: ${ticket().change.control}` : tcText("One Amp 1/channel A change");
    const rows=[[tcText("TARGET"),`Axe-Fx III / Preset ${ticket()?.expected_preset} / Scene ${ticket()?.expected_scene}`],
      [tcText("SCOPE"),scope],[tcText("DESTINATION"),tcText("Edit buffer only; not stored")],
      [tcText("RECOVERY"),tcText("No automatic Undo")]];
    node('cfacts').replaceChildren();
    for(const [label,value] of rows){
      const box=document.createElement('div');box.className='cfact';
      const l=document.createElement('div');l.className='cfl';l.textContent=label;
      const v=document.createElement('div');v.className='cfv';v.textContent=value;box.append(l,v);node('cfacts').append(box);
    }
    node('cblast').textContent=ticket()?.change?.family ? ticket().warning : tcText("Other scenes sharing Amp channel A may change. No measured loudness limit or automatic Undo.");
    renderGigLockWhy();clearConsent();
  }
  function consentChanged(){
    const resetReady=!detail()?.model_reset||node('afx3reset').checked;
    if(!node('ack').checked||!node('afx3muted').checked||!resetReady)disarmSend();
    node('armbtn').disabled=busy||gigOn===true||!ticket()||!node('ack').checked||!node('afx3muted').checked||!resetReady;
  }
  async function arm(){
    return run(async()=>{
      if(gigOn===true||!node('ack').checked||!node('afx3muted').checked)throw new Error(tcText("Confirm the target and external audio mute first."));
      if(detail()?.model_reset&&!node('afx3reset').checked)throw new Error(tcText("Acknowledge replacing the shared Amp A voicing separately."));
      if(ticket()?.stage!=='review')throw new Error(tcText("The review expired. Go back to Review for a fresh proposal."));
      currentPlan.afx3_ticket=await transition('confirm',payload(true));
      node('armbtn').hidden=true;node('apply').hidden=false;node('armhint').hidden=false;
      armLeft=8;node('apply').disabled=false;
      node('apply').textContent=tcText("SEND TO AXE-FX III")+' / '+armLeft;
      armTimer=setInterval(()=>{
        armLeft--;if(armLeft<=0){disarmSend();return;}
        node('apply').textContent=tcText("SEND TO AXE-FX III")+' / '+armLeft;
      },1000);
    });
  }
  async function send(){
    return run(async()=>{
      const body=payload(true);
      if(!body.target_confirmed||!body.external_audio_muted||ticket()?.stage!=='confirm')throw new Error(tcText("Confirm the target and external audio mute first."));
      if(detail()?.model_reset&&body.acknowledge_channel_reset!==true)throw new Error(tcText("Acknowledge replacing the shared Amp A voicing separately."));
      currentPlan.afx3_ticket=null;disarmSend();node('apply').disabled=true;
      stageDone.send=false;planSending=true;setStage('send',true);renderRail();
      workAnnounce(isBatch()?tcText("Sending the reviewed batch and checking each setting.")
        :tcText("Sending one edit and checking its readback."),'busy');
      sendPhase(isBatch()?tcText("Sending one reviewed Axe-Fx III batch"):tcText("Sending one reviewed Axe-Fx III edit"));
      try{
        const out=await transition('send',body);
        if(!out.verified)throw new Error(tcText("The edit was not verified. Keep audio muted."));
        if(isBatch()&&(out.batch!==true||!Number.isInteger(out.sent)||out.sent<0||out.sent>body.actions.length||out.checked!==body.actions.length))
          throw new Error(tcText("The batch result was incomplete. Keep audio muted and inspect the device."));
        stageDone.send=true;planSent=out.batch?out.sent:out.sent?1:0;planTotal=body.actions.length;
        planResult(esc(out.sent?tcText("Verified in the edit buffer. Nothing stored; no automatic Undo."):tcText("The value already matched. No write was needed.")),'ok');
        sendPhase(tcText("Axe-Fx III edit verified"));
        document.querySelectorAll('#plancards .plan-card').forEach(n=>n.classList.add('done'));
      }catch(e){
        planResult(esc(isBatch()
          ?tcText("Batch not confirmed. Some settings may have changed; remaining settings were not sent. Keep audio muted. No retry or automatic Undo.")
          :tcText("Transmission not confirmed. Keep audio muted. No retry or automatic Undo."))+' '+esc(e.message),'bad');
        sendPhase(tcText("Stopped. Inspect the device before continuing."));throw e;
      }finally{
        planSending=false;node('sendfoot').hidden=false;node('storeafter').hidden=true;
        node('auditionbtn').textContent=tcText("Back to live context");
        node('apply').disabled=true;clearConsent();renderRail();
        workAnnounce(stageDone.send
          ?planSent>0?tcText("EDIT VERIFIED in the edit buffer. Nothing stored.")
            :tcText("ALREADY MATCHED. No parameter write was needed; nothing stored.")
          :tcText("TRANSMISSION UNVERIFIED. Keep audio muted and inspect the device."),
          stageDone.send?'ok':'bad');
      }
    });
  }
  function invalidate(){
    if(!active())return;
    generation++;
    currentPlan.afx3_ticket=null;clearConsent();
    // Serialize invalidation before a new proposal. A slow old discard must
    // never delete a newer review or let an in-flight response restore it.
    invalidating=invalidating.catch(()=>{}).then(()=>api('discard',{}));
    void invalidating.catch(e=>status(e.message));
  }
  async function poll(s){
    const nextContext=JSON.stringify([s.device?.active,s.preset?.number,s.scene?.number]);
    if(nextContext!==latestContext){metadata=null;node('afx3editbox').hidden=true;controls();}
    latestContext=nextContext;
    if(active()&&ticket()&&(s.device?.active!=='axefx3'||s.preset?.number!==ticket().expected_preset||s.scene?.number!==ticket().expected_scene)){
      invalidate();status(tcText("The device target changed. Prepare a new reviewed edit."));
    }
    if(polling)return;polling=true;
    const context=latestContext;
    try{
      const previous=metadata;
      const value=s.device?.active==='axefx3'?await api('state'):null;
      if(context!==latestContext)return;  // A late response belongs to the old selection.
      metadata=value;
      cabinetChoices();
      if(metadata?.available&&(!dirty||previous?.preset!==metadata.preset||previous?.scene!==metadata.scene)){
        node('afx3value').value=metadata.values[node('afx3control').value];dirty=false;
      }
      node('afx3editbox').hidden=!metadata?.configured||metadata?.ai_planning===true;
      if(metadata?.configured&&!metadata.available)status(metadata.reason||tcText("Reviewed Amp editing is unavailable on this connection."));
      controls();
    }catch(e){metadata=null;controls();status(e.message);}
    finally{polling=false;}
  }
  node('afx3prepare').onclick=prepare;
  node('afx3control').onchange=()=>{
    if(metadata?.values)node('afx3value').value=metadata.values[node('afx3control').value];
    dirty=false;invalidate();
  };
  node('afx3value').oninput=()=>{dirty=true;invalidate();};
  node('afx3muted').onchange=consentChanged;
  node('afx3reset').onchange=consentChanged;
  const railText=confirm=>detail()?.source==='dynacab'
    ?tcText("Review the explicit native Dyna-Cab changes. Other scenes sharing Cab A may change. No Store or automatic Undo.")
    :confirm
    ?tcText("Confirm the exact target and external audio mute. Other scenes may share Amp channel A. No automatic Undo or measured loudness limit.")
    :tcText("Review this one edit before continuing. Nothing has been sent; other scenes may share Amp channel A.");
  function renderRail(){
    const show=!!currentPlan&&stage!=='request';
    for(const id of ['blastcard','preflightcard','reversecard'])node(id).hidden=!show;
    const finished=stage==='send'&&stageDone.send===true;
    const displayedScene=finished&&detail()?.transition==='scene'?detail().after:currentPlan?.device?.scene?.number;
    node('targetbody').textContent=`Axe-Fx III / Preset ${currentPlan?.device?.preset?.number} / Scene ${displayedScene}`;
    node('blastbody').textContent=finished
      ?planSent>0?(detail()?.transition||detail()?.model_reset)?impactText():tcText("This effect channel was edited. Other scenes sharing it use the changed setting.")
        :tcText("The setting already matched; no parameter write was needed.")
      :(detail()?.transition||detail()?.model_reset||isBatch())?impactText():ticket()?.change?.family ? tcText("Channel A; shared scenes may change") : tcText("Other scenes sharing Amp channel A may change.");
    node('preflightbody').textContent=stage!=='send'
      ?ticket()?.change?.family ? ticket().warning : railText(stage==='confirm')
      :finished?planSent>0
        ?tcText("The edit was verified in the edit buffer. Nothing was permanently stored.")
        :tcText("The value already matched. No parameter write was needed; nothing was stored.")
      :planSending?tcText("Sending this one edit and checking its readback. Keep external audio muted.")
        :tcText("Transmission was not verified. Keep external audio muted and inspect the device before continuing.");
    node('reversebody').textContent=tcText("Edit buffer only; nothing is permanently stored. No automatic Undo.");
  }
  const readonlyNote=()=>metadata?.batch_scope==='dynacab'
    ?tcText("Request up to four native Dyna-Cab controls, or one separate explicit mode change. Cab 1/A/IR1 only. Shared scenes may change. No Store or automatic Undo.")
    :metadata?.batch_scope==='guitar-settings'
    ?tcText("General controls remain read-only. Request up to three measured existing Amp, Drive, Chorus, Delay or Reverb settings through one REVIEW, CONFIRM and SEND. No Store or automatic Undo.")
    :metadata?.batch_scope==='amp-delay-reverb'
    ?tcText("General controls remain read-only. Request up to three measured existing Amp, Delay or Reverb settings through one REVIEW, CONFIRM and SEND. No Store or automatic Undo.")
    :metadata?.batch
    ?tcText("General controls remain read-only. Request one or two existing Reverb Time/Mix settings through one REVIEW, CONFIRM and SEND. No Store or automatic Undo.")
    :metadata?.ai_planning
    ?tcText("General controls remain read-only. Use the request field for one measured current-sound adjustment through REVIEW, CONFIRM and SEND. No Store or automatic Undo.")
    :ticket()?.change?.family ? tcText("Edit buffer only; nothing is permanently stored. No automatic Undo.") : tcText("General controls remain read-only. This opt-in proposal edits only Amp 1/channel A Gain or Mid through REVIEW, CONFIRM and SEND. No Store or automatic Undo.");
  const completionNote=()=>tcText(". This edit stays unsaved. There is no automatic Undo.");
  return {active,prepare,review,restart,renderConfirm,consentChanged,arm,send,invalidate,poll,lockCards,renderRail,readonlyNote,completionNote,cabinetSource,planningChanged};
})();
