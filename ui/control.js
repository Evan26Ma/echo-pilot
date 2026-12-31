'use strict';
const A={pieces:1,tuners:10,xp:4500,tag:false,ready:false,sonata:'',signature:'',ticket:null,expires:0,timer:null,
  history:[],snapshot:null,spent:[0,0,0],message:'',error:false,revision:0,waiting:false,stopping:false,prev:null,
  records:new Map(),lastPlan:null,advOpen:false,prepOpen:false,budgetMode:'max',tunerHave:100,tunerKeep:90,tubeHave:20,tubeKeep:19};
const number=v=>Number(v).toLocaleString('zh-CN');
const xpToTubes=xp=>xp>0?Math.max(1,Math.ceil(xp/5000)):0;
const tubesToXp=n=>n<=0?0:n===1?4500:n*5000;
function resetLimits(){
 Object.assign(A,{pieces:1,tuners:10,xp:4500,tag:false,ready:false,budgetMode:'max',
  tunerHave:100,tunerKeep:90,tubeHave:20,tubeKeep:19});
}
function syncKeepBudget(){
 const tAvail=Math.max(0,Math.floor(((Number(A.tunerHave)||0)-(Number(A.tunerKeep)||0))/10)*10);
 const bAvail=Math.max(0,Math.floor((Number(A.tubeHave)||0)-(Number(A.tubeKeep)||0)));
 A.tuners=Math.min(5000,tAvail);
 A.xp=Math.min(14300000,tubesToXp(bAvail));
}
const runParams=()=>A.ready
 ?{plan:plan(),sonata:A.sonata,pieces:A.pieces,tuners:A.tuners,xp:A.xp,ready:true,tag:A.tag,windowTarget:S.windowTarget}
 :{plan:plan(),sonata:A.sonata,openOnly:true,windowTarget:S.windowTarget};
const activeMatch=()=>isMatch()&&(S.scheme==='team'||role().valid[S.cost].includes(S.main)||!!selectedModel().cost);
const canRun=()=>S.windowTarget==='local'&&activeMatch()&&A.ready&&!S.running&&!A.waiting&&Number.isInteger(A.pieces)&&A.pieces>=1&&A.pieces<=100
 &&Number.isInteger(A.tuners)&&A.tuners>=10&&A.tuners<=5000&&Number.isInteger(A.xp)&&A.xp>=4500&&A.xp<=14300000;
const canCheck=()=>A.ready?canRun():activeMatch()&&!S.running&&!A.waiting;
const canTrial=()=>S.windowTarget==='local'&&canCheck()&&A.ticket?.openOnly===!A.ready;
const canSpend=()=>canRun()&&A.ticket?.openOnly===false;
function invalidate(clear=false){
 const need=!!(A.ticket||A.waiting);++A.revision;A.ticket=null;clearInterval(A.timer);
 if(A.waiting){A.waiting=false;send('stop').catch(()=>{})}
 if(need)send('invalidate').catch(()=>{});
 if(clear){A.ready=false;A.message='';A.error=false}
 if(need&&!clear){A.message='设置已变化，请重新检查。';A.error=false}
 if($('#confirmSpend')||$('#confirmTrial'))closeModal();
 if(S.view==='auto'&&!S.running)paintRun();
}
function autoSummaryText(){
 const model=selectedModel();
 return `目标 ${S.target} 分 · ${model.title.split(' · ')[0]} · ${A.tag?'停投按 Z 标弃':'停投不标弃'}`;
}
function bagTargetLine(){
 if(!isMatch())return '请先在上方选择有效槽位与主词条。';
 const leadHint=S.slot===team().lead?`（首位限定 ${team().first}）`:S.cost===team().firstCost?`（需与首位 ${team().first} 不同种）`:'';
 return `${A.sonata} · ${S.cost}C · ${prettyMain(S.main)} · +0 五星胚子${leadHint}`;
}
function targetBlock(){
 const t=team(),matched=isMatch(),c=role();
 return `<section class="panel auto-block">
  <div class="auto-block-head"><h3>① 强化目标</h3><div class="auto-head-tools"><label class="window-kind"><span>窗口</span><select id="windowTarget" class="minimal" aria-label="窗口类型">${windowTargetOptions()}</select></label><button class="link" data-a="details">合鸣与技能 ${icon('chev',13)}</button></div></div>
  <div class="auto-target-row" style="--el:${elements[c.element]}">
   <div class="auto-role-info">
    <div class="mini">${avatar(c)}</div>
    <div class="plan-name"><b>${esc(c.name)}</b><small>${esc(t.name)}</small></div>
    <button class="link" data-a="view" data-v="guide" title="回配装页切换角色或配队">更换</button>
   </div>
   <div class="auto-target-selects">
    <select id="autoSlot" aria-label="强化槽位">${matched?'':'<option value="" selected disabled>请重新选槽</option>'}${t.slots.map(([k],i)=>option(i,(i===t.lead?'首位':'第 '+(i+1)+' 格')+' · '+k+'C',matched?S.slot:-1)).join('')}</select>
    <select id="autoMain" aria-label="主词条" ${matched?'':'disabled'}>${matched?t.options[S.slot].map(m=>option(m,prettyMain(m),S.main)).join(''):'<option>请先选槽</option>'}</select>
    <select id="sonata" aria-label="合鸣套装" ${matched?'':'disabled'}>${matched?t.slotSets[S.slot].map(name=>option(name,name,A.sonata)).join(''):'<option>请先选槽</option>'}</select>
   </div>
  </div>
  ${!activeMatch()?`<div class="notice caution">${!matched?'评分页的 '+S.cost+'C · '+esc(prettyMain(S.main))+' 不在这套配装中，请在上方重选槽位。':'当前规则不认可所选主词条，请换主词条或展开下方高级设置。'}</div>`:''}
  <details class="prep-fold" id="prepFold" ${A.prepOpen?'open':''}>
   <summary><span>游戏背包需选中：<strong>${esc(bagTargetLine())}</strong></span><span class="fold-cue">准备细则 ${icon('down',12)}</span></summary>
    <ol class="prep-list">
    <li><b>简中 16:9 窗口</b>（≥ 1280 × 720），可被遮挡但不要最小化或移动。</li>
    <li><b>背包按等级升序置顶</b>，筛选未锁/未装/未弃的五星 +0 胚子并点选第一格，右侧可见「合鸣效果」。</li>
    <li>${S.windowTarget==='cloud'?'<b>云·鸣潮当前只读</b>。请把云游戏画面铺满窗口客户区，使用「声骸评分」读取或导入截图。后台强化和试按入口会保持关闭。':'<b>正式强化前</b>在游戏内清空已选材料、只用密音筒，开启「阶段放入」和「强化并调谐」，保留 C 锁 / Z 弃 / Esc 返回。'}</li>
   </ol>
  </details>
 </section>`;
}
function budgetControls(){
 const tubes=xpToTubes(A.xp);
 if(A.budgetMode==='keep'){
  return `<div class="keep-grid">
   <div class="keep-row">
    <span class="keep-name"><b>调谐器</b><small>本轮可用 <strong id="keepTunerAvail">${A.tuners||0}</strong> 个</small></span>
    <label>现有<input id="tunerHave" type="number" min="0" max="99999" step="10" value="${A.tunerHave}"></label>
    <label>至少保留<input id="tunerKeep" type="number" min="0" max="99999" step="10" value="${A.tunerKeep}"></label>
   </div>
   <div class="keep-row">
    <span class="keep-name"><b>特级密音筒</b><small>本轮可用 <strong id="keepTubeAvail">${tubes}</strong> 筒</small></span>
    <label>现有<input id="tubeHave" type="number" min="0" max="99999" step="1" value="${A.tubeHave}"></label>
    <label>至少保留<input id="tubeKeep" type="number" min="0" max="99999" step="1" value="${A.tubeKeep}"></label>
   </div>
   <div class="keep-pieces">
    <label>最多强化胚子（件）<input id="pieces" type="number" min="1" max="100" step="1" value="${A.pieces}"></label>
    <button class="link" data-a="minimal">重置只试一段</button>
   </div>
  </div>`;
 }
 return `<div class="auto-fields limits-fields">
  <label>最多胚子（件）<input id="pieces" type="number" min="1" max="100" step="1" value="${A.pieces}"></label>
  <label>最多调谐器（个）<input id="tuners" type="number" min="10" max="5000" step="10" value="${A.tuners}"></label>
  <label>最多特级密音筒（筒）<input id="tubes" type="number" min="1" max="2860" step="1" value="${tubes}"></label>
 </div>`;
}
function budgetBlock(){
 return `<section class="panel auto-block">
  <div class="auto-block-head">
   <h3>② 材料额度</h3>
   <div class="auto-head-tools">
    <div class="view-switch" role="group" aria-label="用量限制方式">
     <button data-a="budgetMode" data-v="max" class="${A.budgetMode==='max'?'on':''}" aria-pressed="${A.budgetMode==='max'}">按最多用</button>
     <button data-a="budgetMode" data-v="keep" class="${A.budgetMode==='keep'?'on':''}" aria-pressed="${A.budgetMode==='keep'}">按至少留</button>
    </div>
    <button class="link" data-a="minimal">只试一段</button>
   </div>
  </div>
  ${budgetControls()}
  <div class="cost-tip" id="stageLimit"></div>
  <div class="guard-strip" aria-label="珍贵材料保护红线">
   <span class="guard-lead">${icon('lock',13)}绝不动：</span>
   <span class="guard-item" title="默认锁死，工坊代码永不触碰">改副词条材料</span>
   <span class="guard-item manual" title="当前版本仅强化已有主词条胚子，需手动使用">改主词条(调频仪·仅手动)</span>
   <span class="guard-item" title="绝不解锁已锁声骸，绝不分解">已锁声骸与分解</span>
  </div>
  <details class="prep-fold" id="autoFold" ${A.advOpen||!activeMatch()?'open':''}>
   <summary><span>高级设置：<small id="autoFoldSummary">${esc(autoSummaryText())}</small></span><span class="fold-cue">展开 ${icon('down',12)}</span></summary>
   <div class="fold-body">
    ${solverFields()}
    <div class="adv-xp-row">
     <label>精确经验上限（1 特级密音筒 = 5,000 经验）<input id="xp" type="number" min="4500" max="14300000" step="500" value="${A.xp}"></label>
    </div>
    <label class="tick perm-sub"><input type="checkbox" id="tag" ${A.tag?'checked':''}>策略建议停投时自动按 Z 标记弃置（达标自动按 C 锁定，绝不分解）</label>
   </div>
  </details>
 </section>`;
}
function windowReport(state){
 const elevation=v=>v===true?'管理员':v===false?'普通':'未知';
 const position=state.background===true?'后台':state.background===false?'前台':'前后台未知';
 const mismatch=state.game===true&&state.pilot===false;
 return `<p><b>${esc(windowTargetLabel())} · ${esc(position)} · ${esc(state.width)} × ${esc(state.height)}</b></p>
  <p>游戏权限　${elevation(state.game)}<br>工坊权限　${elevation(state.pilot)}</p>
  ${mismatch?'<div class="notice caution">游戏权限高于工坊，后台点击可能被拒绝。可以先用「声骸评分」读取窗口或导入截图。工坊不会自动提权或切到前台代点。</div>':''}
  <p>${S.windowTarget==='cloud'?'云·鸣潮模式只检查窗口信息和画面，不会试按、强化或切到前台。':'本次只检查窗口信息，没有截图或发送输入。要识别声骸，请在游戏背包选中声骸后，切回工坊点「只读检查」。只有试按后才能知道游戏是否响应。'}</p>`;
}
actions.windowStatus=async()=>{
 if(A.waiting||S.running)return;
 openModal('检测鸣潮窗口','<p id="windowProbe">正在核对窗口与权限…</p>');
 const pending=$('#windowProbe');
 try{
   const state=await send('windowStatus',{windowTarget:S.windowTarget});
   if(pending.isConnected)openModal('鸣潮窗口信息',windowReport(state));
 }catch(e){
   if(pending.isConnected)openModal('未能核对窗口','<p>'+esc(errorText(e))+'</p><p>未截图，未发送任何游戏输入。</p>');
 }
};
const autoMode=()=>S.running?'running':A.error?'error':A.ready?'armed':'readonly';
const autoModeLabel=m=>({readonly:'只读安全 · 零消耗',armed:'已授权消耗',running:A.trial?'试按中':'运行中',error:'已停机'})[m];
views.auto=()=>{
 const sig=[S.role,S.team,S.slot,S.cost,S.main,S.scheme,S.objective].join('-');
 if(sig!==A.signature){
   resetLimits();A.signature=sig;A.sonata=team().slotSets[S.slot][0];
   A.message='';A.error=false;
   if(A.ticket)invalidate();
 }
 const locked=S.running||A.waiting,mode=autoMode();
 $('#main').innerHTML=`<div class="wrap auto-wrap auto-simple" data-mode="${mode}">
 <div class="section-head">
  <div><h2>后台强化</h2><span class="mode-pill" id="autoModePill"><i></i>${autoModeLabel(mode)}</span></div>
  <div class="auto-head-meta">
   <button class="link" data-a="windowStatus" ${locked?'disabled':''}>检测鸣潮窗口 ${icon('chev',13)}</button>
   <span class="muted">切到鸣潮自动停 · 按住 <kbd>F8</kbd> 急停</span>
  </div>
 </div>
 <fieldset class="auto-stack" ${locked?'disabled':''}>
  ${targetBlock()}
  ${budgetBlock()}
  <section class="panel auto-launch" data-mode="${mode}">
   <div class="ready-strip">
    <label class="tick ready"><input type="checkbox" id="ready" ${activeMatch()&&S.windowTarget==='local'?'':'disabled'} ${A.ready?'checked':''}>${S.windowTarget==='cloud'?'云·鸣潮只读模式已锁定，不发送强化输入':'允许按上方额度消耗「密音筒与调谐器」正式强化（不勾则仅 0 消耗试按培养）'}</label>
   </div>
   <div id="runBox" data-mode="${mode}"></div>
  </section>
 </fieldset>
 <section class="panel log-panel" id="timeline"></section>
 </div>`;
 $('#autoFold>summary')?.addEventListener('click',()=>{A.advOpen=!$('#autoFold').open});
 $('#prepFold>summary')?.addEventListener('click',()=>{A.prepOpen=!$('#prepFold').open});
 paintRun();paintHistory();
};
function estimateStages(){
 let spent=0,n=0;
 for(const cost of [4500,12000,23500,39500,63500]){
   if(spent+cost>A.xp||(n+1)*10>A.tuners)break;
   n++;spent+=cost;
 }
 return n;
}
function paintRun(){
 const el=$('#runBox');if(!el||S.view!=='auto')return;
 const checked=A.ticket,busy=S.running||A.waiting,mode=autoMode();
 const wrap=$('.auto-wrap');if(wrap)wrap.dataset.mode=mode;
 const launch=$('.auto-launch');if(launch)launch.dataset.mode=mode;
 el.dataset.mode=mode;
 const pill=$('#autoModePill');if(pill)pill.innerHTML='<i></i>'+autoModeLabel(mode);
 const n=estimateStages(),tubes=xpToTubes(A.xp);
 const lim=$('#stageLimit');
 if(lim){
  lim.classList.toggle('caution-text',!n);
  lim.textContent=n
   ?`上限折合：最多 ${A.pieces||0} 胚 · ${A.tuners||0} 调谐器 · 约 ${tubes} 筒（${number(A.xp||0)} 经验），单件最多 +${n*5}，先到先停。`
   :'可用额度不足 1 段（至少需要 10 个调谐器和 1 个特级密音筒 / 4,500 经验）。';
 }
 const kta=$('#keepTunerAvail');if(kta)kta.textContent=A.tuners||0;
 const kba=$('#keepTubeAvail');if(kba)kba.textContent=tubes;
 const sum=$('#autoFoldSummary');if(sum)sum.textContent=autoSummaryText();
 const label=S.running?(A.stopping?'正在停止':A.trial?'正在试按培养入口':'正在后台运行'):A.waiting?'正在只读检查':checked?(checked.openOnly?'背包已核对 · 可试按':'背包已核对 · 待确认消耗'):A.error?'已停止':A.message?'本轮状态':A.ready?'等待检查（正式模式）':'等待只读检查';
 let status=checked?`${checked.name} · ${checked.set} · ${checked.cost}C ${prettyMain(checked.main)}　${checked.info}`:A.message||
  (A.waiting?'连续核对两帧背包画面，不发送输入。':A.ready?'检查通过后仍需二次弹窗确认才投入材料。':'0 消耗核对背包，通过后可试按一次「培养」确认响应。');
 const signCls=A.error?'bad':busy||checked?'good':A.ready?'armed':'';
 el.innerHTML=`<div class="status-sign ${signCls}">${busy?'<i class="spinner"></i>':icon(A.error?'info':'health',20)}</div>
  <div class="status-copy"><h3>${label} ${checked?'<small id="countdown"></small>':''}</h3><p>${esc(status)}</p></div>
  ${busy?`<button class="danger" data-a="stop" ${A.stopping?'disabled':''}>${icon('stop',15)}立即停止 · F8</button>`:
    `<button class="btn ${!checked?'prime':''}" data-a="preflight" ${canCheck()?'':'disabled'}>${icon('scan',15)}${checked?'重新检查':'只读检查'}</button>
    ${checked?`<button class="btn ${checked.openOnly?'prime':''}" data-a="trial" ${canTrial()?'':'disabled'}>只试按「培养」</button>`:''}
    <button class="btn ${canSpend()?'prime':''}" data-a="confirmRun" ${canSpend()?'':'disabled'}>${icon('auto',15)}确认并启动</button>`}`;
 if(checked)tickTicket();
}


function tickTicket(){
 if(!A.ticket)return;
 const left=Math.ceil((A.expires-Date.now())/1000);
 if(left<=0){invalidate();A.message='检查结果已过期，请重新检查背包。';paintRun();return}
 if($('#countdown'))$('#countdown').textContent=left+' 秒内有效';
}
function paintHistory(){
 const log=$('#timeline');
 if(!log)return;
 log.hidden=!A.history.length;if(log.hidden)return;
 const snap=A.snapshot,last=A.prev;
 log.innerHTML=`<div class="row history-head"><h3>${S.running&&!A.trial?'本轮':'上轮'}记录 <small>${esc(last?.role)}　·　${esc(last?.set)}</small></h3>
   <small>选择 ${A.spent[0]} / ${last?.pieces} 件　·　调谐器 ${A.spent[1]} / ${last?.tuners}　·　估算经验 ${number(A.spent[2])} / ${number(last?.xp||0)}</small></div>
   ${snap?`<div class="latest"><b>${esc(snap.name)} · +${snap.rows.length*5}</b><strong>${A.lastPlan?.scheme==='xw'?'小维 ':''}${fmt(snap.result.preview.score)} 分</strong><b>${decisionText[snap.result.decision]}</b><span>${esc(summary(snap.rows))}</span></div>`:''}
   ${A.records.size&&!S.running&&!A.waiting?`<div class="row history-head export-run"><small>仅取每件最后一次通过复核的词条，入库前请再对照游戏。</small><button class="btn" data-a="reviewRun">${icon('score',16)}转到评分核对 ${A.records.size} 件</button></div>`:''}
   <div class="log-body">${A.history.slice(0,100).map(m=>`<p><time>${esc(m.stamp)}</time>${esc(m.text)}</p>`).join('')}</div>`;
}
actions.reviewRun=()=>{
 if(S.running||A.waiting||!A.records.size||!A.lastPlan)return;
 replaceAfterCheck(()=>{
   const records=[...A.records.values()].map(m=>({
     plan:duplicate(A.lastPlan),pending:true,saved:false,
     item:{...blankItem(),name:m.name,set:m.sonata,rows:duplicate(m.rows),role:A.prev.role,
       cost:A.lastPlan.cost,main:A.lastPlan.main,source:'后台强化 · 第 '+m.pieces+' 件',
       warnings:['这是此件最后一次核验的 +'+m.rows.length*5+' 结果，请在游戏内确认。再次保存将新增记录。']}
   }));
   clearDraft();
   if(records.length>1)J.batch=records;
   replaceDraft(records[0],records.length>1?0:-1);
 });
};
function progress(m){
 if(!S.running)return;
 if(m.result){
   A.snapshot=m;
   if(m.name&&m.sonata&&m.rows?.length&&m.pieces>0)A.records.set(m.pieces,m);
 }
 if(m.pieces!==A.spent[0]&&!m.result)A.snapshot=null;
 A.spent=[m.pieces,m.tuners,m.xp];
 A.history.unshift({stamp:m.stamp,text:m.text+(m.result?' · '+fmt(m.result.preview.score)+' 分 · '+decisionText[m.result.decision]:'')});
 if(A.history.length>100)A.history.length=100;
 A.message=m.text;
 paintRun();paintHistory();
}
for(const id of ['pieces','tuners','xp']){
 inputs[id]=el=>{
  A[id]=el.value===''?'':Number(el.value);
  if(id==='xp'&&$('#tubes'))$('#tubes').value=xpToTubes(A.xp);
  invalidate();paintRun();
 };
 changes[id]=el=>{
   const min=+el.min,max=+el.max;
   if(!Number.isInteger(A[id])||A[id]<min||A[id]>max)flash('请输入 '+number(min)+' 至 '+number(max)+' 的整数',true);
 };
}
inputs.tubes=el=>{
 const n=el.value===''?0:Math.floor(Number(el.value));
 A.xp=Number.isFinite(n)&&n>0?Math.min(14300000,tubesToXp(n)):0;
 if($('#xp'))$('#xp').value=A.xp||'';
 invalidate();paintRun();
};
changes.tubes=el=>{
 const n=Number(el.value);
 if(!Number.isInteger(n)||n<1||n>2860)flash('特级密音筒数量应为 1 至 2,860 的整数',true);
};
for(const id of ['tunerHave','tunerKeep','tubeHave','tubeKeep']){
 inputs[id]=el=>{
  A[id]=el.value===''?0:Math.max(0,Math.floor(Number(el.value)||0));
  syncKeepBudget();
  if($('#xp'))$('#xp').value=A.xp||'';
  invalidate();paintRun();
 };
}
actions.budgetMode=b=>{
 const mode=b.dataset.v==='keep'?'keep':'max';
 if(A.budgetMode===mode)return;
 A.budgetMode=mode;
 if(mode==='keep')syncKeepBudget();
 invalidate();views.auto();
};
inputs.target=()=>{if(S.view==='auto'){invalidate();paintRun()}};
changes.ready=el=>{A.ready=el.checked;invalidate();paintRun()};
changes.tag=el=>{A.tag=el.checked;invalidate();paintRun()};
changes.windowTarget=el=>{
 const next=Object.hasOwn(windowTargets,el.value)?el.value:'local';
 if(S.windowTarget===next)return;
 S.windowTarget=next;invalidate(true);
 if(S.view==='auto')views.auto();
};
changes.sonata=el=>{invalidate(true);resetLimits();A.sonata=el.value;views.auto()};
changes.autoSlot=el=>{invalidate(true);syncSlot(+el.value);remember();views.auto()};
changes.autoMain=el=>{invalidate(true);S.slotMains[S.slot]=el.value;syncSlot();remember();views.auto()};
actions.minimal=()=>{invalidate(true);resetLimits();views.auto()};
actions.preflight=async()=>{
 if(!canCheck())return;
 invalidate();
 const rev=++A.revision;
 A.waiting=true;A.stopping=false;A.error=false;A.message='';
 const data=runParams();
 views.auto();
 try{
   const ticket=await send('preflight',data);
   if(rev!==A.revision||S.view!=='auto')return;
   A.ticket=ticket;A.expires=Date.now()+ticket.seconds*1000;
   A.timer=setInterval(tickTicket,1000);
 }catch(e){
   if(rev===A.revision){A.message=errorText(e);A.error=true;A.ready=false}
 }finally{
   if(rev===A.revision){
     A.waiting=false;
     if(S.view==='auto')views.auto();
   }
 }
};
actions.trial=()=>{
 tickTicket();
 if(!canTrial())return;
 const t=A.ticket;
 openModal('只试按一次「培养」',`<p>已核对 ${esc(t.name)} · ${esc(t.set)} · ${t.cost}C ${esc(prettyMain(t.main))}，+0。</p>
 <p>会再次检查背包，随后只向鸣潮窗口发送一次「培养」点击，核对是否进入同一件声骸的强化页。不会放入材料、点强化或发送快捷键。</p>
 <div class="notice">试按后留在游戏当前页面。正式强化前，请手动回到背包，重新做只读检查。试按成功只表示入口有响应。</div>`,
 closeButton+'<button class="btn prime" id="confirmTrial" data-a="tryInput">试按一次，不投材料</button>');
};
actions.tryInput=async()=>{
 tickTicket();
 if(!canTrial()||!$('#confirmTrial'))return;
 const t=A.ticket;closeModal();clearInterval(A.timer);A.ticket=null;
 S.running=true;A.stopping=false;A.trial=true;A.error=false;A.message='只测试培养入口，不发送强化指令。';
 drawHeader();views.auto();
 try{
    const result=await send('tryInput',{token:t.token,openOnly:true});
    A.message='已确认进入「'+result.name+'」强化页，未投材料。请手动返回背包，重新检查后再启动。';
 }catch(e){A.message=errorText(e)+'。请查看游戏当前页面，试按不会重试。';A.error=true}
 finally{
   A.ready=false;S.running=false;A.trial=false;A.stopping=false;drawHeader();views.auto();
 }
};
actions.confirmRun=()=>{
 tickTicket();
 if(!canSpend())return;
 const t=A.ticket;
 openModal('确认本轮实际消耗',`<h3>${esc(t.role)} · ${esc(team().name)}　${t.cost}C ${esc(prettyMain(t.main))}</h3>
  <p>已读到 ${esc(t.name)} · ${esc(t.set)}，+0。目标 ${t.target} 分，每次只升五级并调谐一次。</p>
  <div class="metric-row"><div><small>最多胚子</small><b>${t.pieces} 件</b></div><div><small>最多调谐器</small><b>${number(t.tuners)} 个</b></div><div><small>特级密音筒（估算经验）</small><b>约 ${xpToTubes(t.xp)} 筒 (${number(t.xp)})</b></div></div>
  <p>改主/改副词条珍贵材料完全不动；未达标且建议换胚时${t.tag?'会标记弃置（Z）':'不标记弃置'}；达标后自动锁定并结束，不分解。按住 F8 随时停机。</p>
  <div class="notice caution">将实际消耗密音筒与调谐器。请确认游戏内只用密音筒并已清空已选材料。已提交的消耗不可撤回。</div>
  <label class="tick ready"><input type="checkbox" id="agree">我同意本轮按以上上限强化，已核对材料和游戏筛选</label>`,
  closeButton+'<button class="btn prime" id="confirmSpend" data-a="spend" disabled>启动后台强化</button>');
};
changes.agree=el=>{$('#confirmSpend').disabled=!el.checked};
actions.spend=async()=>{
 if(!$('#agree')?.checked||!canSpend())return;
 tickTicket();if(!canSpend())return;
 const t=A.ticket;
 closeModal();clearInterval(A.timer);A.prev=t;A.ticket=null;
 A.records.clear();A.lastPlan=plan();
 S.running=true;A.stopping=false;A.history=[];A.snapshot=null;A.spent=[0,0,0];
 A.message='正在重新核验目标窗口…';A.error=false;
 drawHeader();views.auto();
 try{
    const result=await send('start',{token:t.token,spend:true});
    A.message=result?.reason||'本轮已结束，请在游戏中核对实际结果。';
 }catch(e){A.message=errorText(e);A.error=true}
 finally{
   A.ready=false;S.running=false;A.stopping=false;drawHeader();views.auto();
 }
};
actions.stop=async()=>{
 if(A.stopping||(!S.running&&!A.waiting))return;
 A.stopping=true;paintRun();
 try{await send('stop')}catch(e){A.stopping=false;paintRun();throw e}
};
document.addEventListener('keydown',e=>{
 if(e.key==='F8'&&(S.running||A.waiting)){e.preventDefault();actions.stop().catch(report)}
});
