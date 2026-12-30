'use strict';
const A={pieces:1,tuners:10,xp:4500,tag:false,ready:false,sonata:'',signature:'',ticket:null,expires:0,timer:null,
  history:[],snapshot:null,spent:[0,0,0],message:'',error:false,revision:0,waiting:false,stopping:false,prev:null,
  records:new Map(),lastPlan:null,advOpen:false};
const number=v=>Number(v).toLocaleString('zh-CN');
function resetLimits(){Object.assign(A,{pieces:1,tuners:10,xp:4500,tag:false,ready:false})}
const runParams=()=>A.ready
 ?{plan:plan(),sonata:A.sonata,pieces:A.pieces,tuners:A.tuners,xp:A.xp,ready:true,tag:A.tag}
 :{plan:plan(),sonata:A.sonata,openOnly:true};
const activeMatch=()=>isMatch()&&(S.scheme==='team'||role().valid[S.cost].includes(S.main)||!!selectedModel().cost);
const canRun=()=>activeMatch()&&A.ready&&!S.running&&!A.waiting&&Number.isInteger(A.pieces)&&A.pieces>=1&&A.pieces<=100
 &&Number.isInteger(A.tuners)&&A.tuners>=10&&A.tuners<=5000&&Number.isInteger(A.xp)&&A.xp>=4500&&A.xp<=14300000;
const canCheck=()=>A.ready?canRun():activeMatch()&&!S.running&&!A.waiting;
const canTrial=()=>canCheck()&&A.ticket?.openOnly===!A.ready;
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
 const n=estimateStages();
 return `最多 ${A.pieces||0} 胚 · ${A.tuners||0} 调谐器 · ${number(A.xp||0)} 经验${n?'（上限 +'+n*5+'）':''} · 目标 ${S.target} 分`;
}
function autoFields(){
 const t=team(),matched=isMatch();
 return `<div class="heading-row"><h3>① 选择强化对象</h3><button class="link" data-a="details">合鸣与技能 ${icon('chev',14)}</button></div>
 <div class="auto-fields">
   <label>槽位<select id="autoSlot">${matched?'':'<option value="" selected disabled>请重新选槽</option>'}${t.slots.map(([k],i)=>option(i,(i===t.lead?'首位':'第 '+(i+1)+' 格')+' · '+k+'C',matched?S.slot:-1)).join('')}</select></label>
   <label>指定主词条<select id="autoMain" ${matched?'':'disabled'}>${matched?t.options[S.slot].map(m=>option(m,prettyMain(m),S.main)).join(''):'<option>请先选槽</option>'}</select></label>
   <label>单一合鸣<select id="sonata" ${matched?'':'disabled'}>${matched?t.slotSets[S.slot].map(name=>option(name,name,A.sonata)).join(''):'<option>请先选槽</option>'}</select></label>
 </div>
 ${!activeMatch()?`<div class="notice caution">${!matched?'评分页的 '+S.cost+'C · '+esc(prettyMain(S.main))+' 不在这套配装中。请在上方选择强化槽位，原评分草稿会保留。':'该规则不认可所选主词条，请更换主词条或选用「配队优先级」。'}</div>`:''}
 <details class="fold-panel auto-fold" id="autoFold" ${A.advOpen||!activeMatch()?'open':''}>
  <summary><span><b>预算上限与评分规则</b><small id="autoFoldSummary">${esc(autoSummaryText())}</small></span><span class="fold-cue">调整 ${icon('down',12)}</span></summary>
  <div class="fold-body">
   ${solverFields()}
   <div class="heading-row limits"><h3>本轮上限</h3><button class="link" data-a="minimal">重置为只试一段</button></div>
   <div class="auto-fields limits-fields">
    <label>最多胚子<input id="pieces" type="number" min="1" max="100" step="1" value="${A.pieces}"></label>
    <label>调谐器<input id="tuners" type="number" min="10" max="5000" step="10" value="${A.tuners}"></label>
    <label>估算经验<input id="xp" type="number" min="4500" max="14300000" step="500" value="${A.xp}"></label>
   </div>
   <div class="cost-tip" id="stageLimit"></div>
   <label class="tick"><input type="checkbox" id="tag" ${A.tag?'checked':''}>策略建议停止投入时标记弃置（Z）</label>
   <p class="auto-note">达标后自动锁定（C）并结束本轮，不会分解或回收声骸。</p>
  </div>
 </details>
 <div class="notice">推荐顺序：保持右侧不勾选 → 点底部「只读检查」核对背包 → 先「只试按一次培养」确认窗口有响应，再考虑正式强化。</div>`;
}
function windowReport(state){
 const elevation=v=>v===true?'管理员':v===false?'普通':'未知';
 const position=state.background===true?'后台':state.background===false?'前台':'前后台未知';
 const mismatch=state.game===true&&state.pilot===false;
 return `<p><b>鸣潮 · ${esc(position)} · ${esc(state.width)} × ${esc(state.height)}</b></p>
  <p>游戏权限　${elevation(state.game)}<br>工坊权限　${elevation(state.pilot)}</p>
  ${mismatch?'<div class="notice caution">游戏权限高于工坊，后台点击可能被拒绝。可以先用「声骸评分」读取窗口或导入截图。工坊不会自动提权或切到前台代点。</div>':''}
  <p>本次只检查窗口信息，没有截图或发送输入。要识别声骸，请在游戏背包选中声骸后，切回工坊点「只读检查」。只有试按后才能知道游戏是否响应。</p>`;
}
actions.windowStatus=async()=>{
 if(A.waiting||S.running)return;
 openModal('检测鸣潮窗口','<p id="windowProbe">正在核对窗口与权限…</p>');
 const pending=$('#windowProbe');
 try{
   const state=await send('windowStatus');
   if(pending.isConnected)openModal('鸣潮窗口信息',windowReport(state));
 }catch(e){
   if(pending.isConnected)openModal('未能核对窗口','<p>'+esc(errorText(e))+'</p><p>未截图，未发送任何游戏输入。</p>');
 }
};
function steps(){
 return `<div class="heading-row"><h3>② 游戏内准备</h3><button class="link" data-a="windowStatus">检测鸣潮窗口 ${icon('chev',14)}</button></div>
 <ol class="steps">
  <li><b>简中 16:9 窗口，保持后台渲染</b><span>客户区 ≥ 1280 × 720，可被遮挡但不要最小化或移动。</span></li>
  <li><b>背包筛选后点选第一格</b><span>按等级升序筛 <strong>${isMatch()?`${esc(A.sonata)} · ${S.cost}C · ${esc(prettyMain(S.main))}`:'目标槽位'}</strong> 的五星 +0 胚子（未锁/未装/未弃），确保右侧可见「合鸣效果」。${isMatch()&&S.slot===team().lead?'首位限定「'+esc(team().first)+'」。':isMatch()&&S.cost===team().firstCost?'需与首位「'+esc(team().first)+'」不同种。':''}</span></li>
  <li><b>仅正式强化时需要核对材料</b><span>只用密音筒、清空已选材料，开启「阶段放入」与「强化并调谐」，保留 C 锁 / Z 弃 / Esc 返回。</span></li>
 </ol>
 <div class="ready-box"><label class="tick ready"><input type="checkbox" id="ready" ${activeMatch()?'':'disabled'} ${A.ready?'checked':''}>准备正式强化（勾选才允许消耗材料；仅试按「培养」无需勾选）</label></div>`;
}
const autoMode=()=>S.running?'running':A.error?'error':A.ready?'armed':'readonly';
const autoModeLabel=m=>({readonly:'只读安全 · 零消耗',armed:'消耗授权已开启',running:A.trial?'试按运行中':'后台运行中',error:'已安全停机'})[m];
views.auto=()=>{
 const sig=[S.role,S.team,S.slot,S.cost,S.main,S.scheme,S.objective].join('-');
 if(sig!==A.signature){
   resetLimits();A.signature=sig;A.sonata=team().slotSets[S.slot][0];
   A.message='';A.error=false;
   if(A.ticket)invalidate();
 }
 const locked=S.running||A.waiting,mode=autoMode();
 $('#main').innerHTML=`<div class="wrap auto-wrap" data-mode="${mode}">
 <div class="section-head"><div><h2>后台强化 <em>实验功能</em></h2><span class="mode-pill" id="autoModePill"><i></i>${autoModeLabel(mode)}</span></div><span class="muted">切到鸣潮会停止　·　按住 <kbd>F8</kbd> 停止后续操作</span></div>
 ${planBanner(isMatch()?`<div class="currentPick">${costBadge(S.cost)}<b>${esc(prettyMain(S.main))}</b><span>${esc(A.sonata)}</span></div>`:'<span class="caution-text">尚未选择有效槽位</span>')}
 <div class="auto-grid">
  <section class="panel"><fieldset ${locked?'disabled':''}>${autoFields()}</fieldset></section>
  <section class="panel"><fieldset ${locked?'disabled':''}>${steps()}</fieldset></section>
 </div>
 <div id="runBox" class="panel" data-mode="${mode}"></div>
 <section class="panel log-panel" id="timeline"></section>
 </div>`;
 if(locked)$$('.plan-banner button').forEach(b=>b.disabled=true);
 $('#autoFold>summary')?.addEventListener('click',()=>{A.advOpen=!$('#autoFold').open});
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
 el.dataset.mode=mode;
 const pill=$('#autoModePill');if(pill)pill.innerHTML='<i></i>'+autoModeLabel(mode);
 let n=estimateStages();
 const lim=$('#stageLimit');if(lim)lim.textContent=n?'若首件一直建议继续，预算最多到 +'+n*5+'。三项上限先到先停。':'至少需要 10 个调谐器和 4,500 经验。';
 const sum=$('#autoFoldSummary');if(sum)sum.textContent=autoSummaryText();
 const label=S.running?(A.stopping?'正在停止':A.trial?'正在试按培养入口':'正在后台运行'):A.waiting?'正在只读检查':checked?(checked.openOnly?'背包已核对 · 仅试按':'背包已核对 · 待确认消耗'):A.error?'已停止':A.message?'本轮状态':A.ready?'等待检查 · 正式强化模式':'等待只读检查';
 let status=checked?`${checked.name} · ${checked.set} · ${checked.cost}C ${prettyMain(checked.main)}　${checked.info}`:A.message||
  (A.waiting?'连续检查两次背包画面，不发送输入。':A.ready?'核对通过后仍需二次确认消耗。游戏无响应时将自动停止。':'只读检查后可试按一次「培养」。未授权消耗，不会接管鼠标。');
 const signCls=A.error?'bad':busy||checked?'good':A.ready?'armed':'';
 el.innerHTML=`<div class="status-sign ${signCls}">${busy?'<i class="spinner"></i>':icon(A.error?'info':'health',22)}</div>
  <div class="status-copy"><h3>${label} ${checked?'<small id="countdown"></small>':''}</h3><p>${esc(status)}</p></div>
  ${busy?`<button class="danger" data-a="stop" ${A.stopping?'disabled':''}>${icon('stop',15)}立即停止 · F8</button>`:
    `<button class="btn ${!checked?'prime':''}" data-a="preflight" ${canCheck()?'':'disabled'}>${icon('scan',15)}${checked?'重新检查':'只读检查'}</button>
    ${checked?`<button class="btn ${checked.openOnly?'prime':''}" data-a="trial" ${canTrial()?'':'disabled'}>只试按「培养」</button>`:''}
    <button class="btn ${canSpend()?'prime':''}" data-a="confirmRun" ${canSpend()?'':'disabled'}>${icon('auto',15)}确认预算并启动</button>`}`;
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
   <small>选择 ${A.spent[0]} / ${last?.pieces} 件　·　预留调谐器 ${A.spent[1]} / ${last?.tuners}　·　估算经验 ${number(A.spent[2])} / ${number(last?.xp||0)}</small></div>
   ${snap?`<div class="latest"><b>${esc(snap.name)} · +${snap.rows.length*5}</b><strong>${fmt(snap.result.preview.score)} 分</strong><b>${decisionText[snap.result.decision]}</b><span>${esc(summary(snap.rows))}</span></div>`:''}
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
 inputs[id]=el=>{A[id]=el.value===''?'':Number(el.value);invalidate();paintRun()};
 changes[id]=el=>{
   const min=+el.min,max=+el.max;
   if(!Number.isInteger(A[id])||A[id]<min||A[id]>max)flash('请输入 '+number(min)+' 至 '+number(max)+' 的整数',true);
 };
}
inputs.target=()=>{if(S.view==='auto')invalidate()};
changes.ready=el=>{A.ready=el.checked;invalidate();paintRun()};
changes.tag=el=>{A.tag=el.checked;invalidate();paintRun()};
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
  <p>已读到 ${esc(t.name)} · ${esc(t.set)}，+0。按「${esc(schemeName(plan()))}」计算，目标 ${t.target} 分。每次只升五级并调谐一次。</p>
  <div class="metric-row"><div><small>最多胚子</small><b>${t.pieces} 件</b></div><div><small>预留调谐器</small><b>${number(t.tuners)} 个</b></div><div><small>估算经验</small><b>${number(t.xp)}</b></div></div>
  <p>未达标且建议换胚时${t.tag?'会标记弃置（Z）':'不标记弃置'}。达标后自动锁定并结束，不分解。按住 F8 可停止后续动作，已提交的消耗不可撤回。</p>
  <div class="notice caution">将实际消耗游戏材料。请确认只用密音筒，已清空已选材料。背包检查通过不代表游戏支持后台输入。若拒绝响应或画面异常，工坊会停下。</div>
  <label class="tick ready"><input type="checkbox" id="agree">我同意本轮按以上设置强化，已核对材料和预算</label>`,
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

