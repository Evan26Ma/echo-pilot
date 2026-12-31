'use strict';
const blankItem=()=>({name:'',set:'',rows:[],score:null,role:'',note:'',owner:'mine',label:'',warnings:[],source:'手动录入'});
const J={item:blankItem(),uid:'',batch:[],batchIndex:-1,result:null,error:'',version:0,calcTimer:null,loading:false,
  text:'',tested:false,planKey:'',rawImage:'',pending:false,refScore:null,saved:false,metaOpen:false,solverOpen:false};
const gradeLabels=['C','B','A','S','SS','SSS'];
function xwGrade(score,p=plan()){
 const cuts=byId[p.role].grades[p.cost].map(n=>Math.round(n*5000));
 const cents=Math.round(score*100);
 let i=0;
 while(i+1<cuts.length&&cents>=cuts[i+1])i++;
 return {label:gradeLabels[i],rank:i,next:gradeLabels[i+1],gap:(cuts[i+1]-cents)/100};
}
const decisionText={upgrade:'继续强化',keep:'达标保留',abandon:'停止投入',review:'先核对词条'};
const teamOptions=()=>teams().map((t,i)=>option(i,t.name,S.team)).join('');
const mainOptions=(p=plan())=>{
  const group=D.plans[p.role].teams[p.team],best=new Set();
  group.slots.forEach(([k],i)=>{if(k===p.cost)group.options[i].forEach(m=>best.add(m))});
  return [...best,...D.mains[p.cost].filter(m=>!best.has(m))].map(m=>option(m,prettyMain(m)+(best.has(m)?'  · 推荐':''),p.main)).join('');
};
function primaryBox(){
  const c=role();
  return `<div class="profile">
  <button data-a="view" data-v="guide" class="return-avatar" style="--el:${elements[c.element]}" title="返回角色配装">${avatar(c)}</button>
  <label>评分角色<button id="sRole" data-a="scoreRole" class="role-select" title="用头像、拼音或别名找角色"><span>${esc(c.name)} · ${c.element}</span>${icon('search',15)}</button></label>
  <label>配队<select id="sTeam">${teamOptions()}</select></label>
  <label>声骸 COST<div class="seg">${[4,3,1].map(k=>`<button data-a="changeCost" data-v="${k}" class="${k===S.cost?'active':''}">${k}C</button>`).join('')}</div></label>
  <label>主词条<select id="sMain">${mainOptions()}</select></label></div>`;
}
function solverFields(){
  const model=selectedModel();
  return `<div class="solver-fields">
    <label><span>评分规则 <button class="inline-info" data-a="formula" title="查看计分方法">${icon('info',14)}</button></span>
    <select id="scheme">${modelChoices().map(x=>option(x.key,x.title,x.key===S.scheme?x.key:'')).join('')}</select></label>
    <label>目标分 / ${model.value}<input id="target" type="number" min="0.01" step="0.01" max="${model.value}" value="${S.target}"></label>
    <label>优先节省<select id="objective">${choices(objectives,S.objective)}</select></label>
  </div>`;
}
function statSelector(ix){
  const row=J.item.rows[ix]||[], [sid,amount]=row, used=J.item.rows.map(([i])=>i);
  const options=D.stats.map((s,i)=>used.includes(i)&&sid!==i?'':option(i,statName(i),sid)).join('');
  const vals=sid==null?[]:D.stats[sid].values;
  return `<div class="stat-item ${sid==null?'off':''}" id="stat-item-${ix}"><div class="stat-row ${sid==null?'off':''}"><span class="index">0${ix+1}</span>
    <select aria-label="副词条 ${ix+1}" data-change="stat" data-ix="${ix}" ${ix>used.length?'disabled':''}>
    <option value="">${ix>used.length?'尚未开启':'选择副词条'}</option>${options}</select>
    <select aria-label="数值 ${ix+1}" data-change="value" data-ix="${ix}" ${sid==null?'disabled':''}><option value="">选择档位</option>${vals.map(v=>option(v,val(sid,v),amount)).join('')}</select>
    <span class="weight" id="contrib-${ix}">—</span>
    <button class="icon-btn" data-a="dropStat" data-v="${ix}" ${sid==null?'disabled':''} title="移除此条">${icon('x',14)}</button></div>
    <div class="stat-meter"><i id="meter-${ix}"></i></div></div>`;
}
function metaSummaryText(item=J.item){
 const parts=[item.name,item.set,ownerText(item),item.score!=null?'原分 '+fmt(item.score):'',item.note?'含备注':''].filter(Boolean);
 return parts.length?parts.join(' · '):'选填，保存或挑五件时可补充';
}
function itemInfo(){
 const item=J.item;
 const shouldOpen=J.metaOpen||J.pending||!!reviewMessage(item);
 return `<details class="fold-panel meta-fold" id="metaFold" ${shouldOpen?'open':''}>
   <summary><span><b>声骸详情与归属</b><small id="metaSummary">${esc(metaSummaryText(item))}</small></span><span class="fold-cue">展开 ${icon('down',12)}</span></summary>
   <div class="fold-body">
     <div class="record-fields"><label>声骸名称<input id="echoName" list="echoNames" autocomplete="off" maxlength="48" placeholder="选填，如 ${esc(team().first||'角')}" value="${esc(item.name)}"></label>
     <label>实际合鸣<select id="echoSet">${option('','未填写套装',item.set)}${item.set&&!sets[item.set]?option(item.set,item.set,item.set):''}
     ${[...Object.keys(sets)].sort((a,b)=>Number(team().parts.some(p=>p.name===b))-Number(team().parts.some(p=>p.name===a))).map(k=>option(k,k+(team().parts.some(p=>p.name===k)?' · 推荐':''),item.set)).join('')}</select></label>
     <label>外部原分<input type="number" step="0.01" min="0" max="10000" id="original" placeholder="选填" value="${esc(item.score)}"></label></div>
     <div class="owner-fields">
      <label>声骸归属<select id="itemOwner" aria-label="声骸归属">${choices(ownerTitles,item.owner)}</select></label>
      <label>自定义标记<input id="itemLabel" value="${esc(item.label)}" maxlength="24" placeholder="如主号、好友名（选填）" aria-label="自定义标记"></label>
     </div>
     <label class="remark-field">备注（可选）<input id="remark" type="text" maxlength="120" value="${esc(item.note)}" placeholder="记录来源、保留理由等"></label>
   </div>
 </details>`;
}
const reviewMessage=(item,p=plan())=>{
 const t=D.plans[p.role].teams[p.team];
 let msg=[];
 const e=D.echoes.find(x=>x.name===item.name);
 if(e?.cost&&e.cost!==p.cost)msg.push('「'+e.name+'」在图鉴中为 '+e.cost+'C，请核对 COST');
 if(e?.costHint&&!e.cost)msg.push('「'+e.name+'」按图鉴类别推算为 '+e.costHint+'C，请以游戏显示为准');
 if(e?.sets.length&&item.set&&!e.sets.includes(item.set))msg.push('该物种和合鸣组合未在图鉴中找到');
 if(e&&p.cost===t.firstCost&&e.name.replace(/^异相·/,'')!==t.first&&!t.slots.some(([k],i)=>k===p.cost&&i!==t.lead))msg.push('本队首位推荐「'+t.first+'」');
 if(exactSlot(p,t)<0)msg.push('当前队伍没有这个主词条组合');
 if(item.set&&!t.parts.some(x=>x.name===item.set))msg.push('实际合鸣与队伍推荐不同');
 if(p.scheme==='xw'&&!byId[p.role].valid[p.cost].includes(p.main)){
   msg.push(p.cost===3&&p.main.endsWith('伤害加成')&&p.main!==byId[p.role].element+'伤害加成'?
    '属性与角色不符。小维按通用属性伤害计分，请勿仅凭高分配装':'这条主属性的小维权重为零，固定属性和副词条仍计分');
 }
 if(item.role&&!isSameRole(item.role,p.role))msg.push('原角色为'+item.role+'，正按'+byId[p.role].name+'重评');
 return msg.join('。');
};
function reviewBox(){
 let item=J.item,warning=reviewMessage(item),legacy=(item.warnings||[]).length;
 return `${warning?`<div class="notice caution">${esc(warning)}。仅供单件比较。</div>`:''}
   ${legacy||J.pending?`<div class="notice caution">${(item.warnings||[]).map(esc).join('<br>')}${J.pending?'<br>请核对角色、COST、主词条和所有数值后再保存。':''}</div>`:''}
   ${item.source!=='手动录入'||item.raw||legacy||J.pending?`<div class="review-line"><span>${esc(item.source)}${item.raw||J.rawImage?' <button data-a="raw" class="link">查看原文 / 图</button>':''}</span>
     ${J.pending?'<button class="btn subtle" data-a="reviewed">确认已核对</button>':''}</div>`:''}`;
}
function batchBar(){
 const n=J.batch.length;
 if(!n)return '';
 return `<div class="batchbar">${icon('library')}<b>导入清单</b><span>已保存 ${J.batch.filter(x=>x.saved).length} / ${n}</span>
    <select id="pickImport" aria-label="切换导入记录">${J.batch.map((x,i)=>option(i,`${i+1} · ${x.item.role||byId[x.plan.role].name} · ${x.item.name||'未命名'} · ${x.item.cost?x.item.cost+'C':'待核对'} ${x.saved?'✓':x.pending?'待核对':''}`,J.batchIndex)).join('')}</select>
    <button class="link" data-a="batchReview">勾选保存 · 导入清单</button><button class="icon-btn" data-a="endBatch" title="结束本次导入">${icon('x')}</button></div>`;
}
views.score=()=>{
  fixModel();
  if(J.item.cost&&J.item.main&&(J.item.cost!==S.cost||J.item.main!==S.main)){
    S.cost=J.item.cost;S.main=J.item.main;alignScore();
  }
  if(J.parked&&JSON.stringify(J.parked)!==JSON.stringify(plan()))J.saved=false;
  const original=J.uid&&findRecord(J.uid);
  if(original&&original.plan.role!==S.role){
    if(!J.item.role)J.item.role=byId[original.plan.role].name;
    J.uid='';J.saved=false;
    flash('已按新角色创建评分副本，原记录保留');
  }
  J.parked=null;
  const visibleRows=Array.from({length:Math.min(5,J.item.rows.length+1)},(_,i)=>i);
  const model=selectedModel();
  $('#main').innerHTML=`<div class="wrap">
    <div class="section-head"><div><h2>声骸评分</h2>${J.uid?'<small>正在编辑库中声骸</small>':''}</div>
      <div class="action-row"><button class="link" data-a="demo">视频示例</button>
      <label class="window-kind"><span>窗口</span><select id="windowTarget" class="minimal" aria-label="窗口类型">${windowTargetOptions()}</select></label>
      <button class="btn" data-a="capture">${icon('scan',15)}读取窗口</button>
      <button class="btn" data-a="photo" title="选择本地截图（Ctrl + U），或直接按 Ctrl + V 粘贴剪贴板截图">${icon('pic',15)}导入截图 <kbd class="btn-kbd">Ctrl+V</kbd></button>
      <button class="btn prime" data-a="import">${icon('import',15)}小维 / JSON 导入</button></div></div>
    ${batchBar()}
    <section class="panel meta-panel" style="--el:${elements[role().element]}">${primaryBox()}</section>
    <button class="score-brief" id="brief" data-a="jumpScore"></button>
    <div class="score-grid">
      <section class="panel editor">
        <div class="row"><h3>副词条 <em>${J.item.rows.length} / 5</em></h3><button class="link" data-a="clear">${icon('plus',14)}新建声骸</button></div>
        <div class="stat-table">${visibleRows.map(statSelector).join('')}</div>
        ${!J.item.rows.length?'<div class="quick-paste-hint">'+icon('pic',15)+'<span>懒得手选？直接按 <kbd>Ctrl</kbd> + <kbd>V</kbd> 粘贴游戏截图，或点上方「读取所选窗口」自动填表。</span></div>':''}
        ${itemInfo()}
        <div id="review">${reviewBox()}</div>
        <div class="save-row">
          <button class="owner-pill-btn" data-a="openMeta" title="点击修改声骸归属或标记" id="ownerPreview">${ownerBadge(J.item)}</button>
          <div class="save-links">
            ${J.uid?'<button class="link" id="savedToGroup" data-a="savedToGroup">选入组合</button>':''}
            <button class="link" data-a="groupList">我的组合 · ${D.groups.length}</button>
          </div>
          <button class="btn" id="saveBtn" data-a="save">${icon('library',15)}${J.uid?'保存修改':'保存到声骸库'}</button>
        </div>
      </section>
      <section class="panel analysis">
        <div class="row"><h3 id="ruleTitle">${esc(model.title.split(' · ')[0])}</h3><small id="scoreScope"></small></div>
        <div id="result" aria-live="polite"></div>
        <details class="fold-panel solver-fold" id="solverFold" ${J.solverOpen?'open':''}>
          <summary><span><b>评分与策略</b><small id="solverSummary">${esc(model.title.split(' · ')[0])} · 目标 ${S.target} 分 · ${esc(objectives[S.objective])}</small></span><span class="fold-cue">调整 ${icon('down',12)}</span></summary>
          <div class="fold-body">${solverFields()}</div>
        </details>
      </section>
    </div>
    <div class="page-note">${icon('info',14)}<span>分数按满级主词条与已开副词条估算。云·鸣潮按所选窗口目标读取画面，强化页会遵守预算和停止保护。快捷键：<kbd>Ctrl</kbd> + <kbd>V</kbd> 直接粘贴截图或小维文本，<kbd>Ctrl</kbd> + <kbd>U</kbd> 选择本地截图。</span></div>
  </div>`;
  $('#metaFold>summary')?.addEventListener('click',()=>{J.metaOpen=!$('#metaFold').open});
  $('#solverFold>summary')?.addEventListener('click',()=>{J.solverOpen=!$('#solverFold').open});
  queueScore();
};
function alignScore(){
 const ix=exactSlot(plan());
 if(ix>=0){S.slot=ix;S.slotMains[ix]=S.main}
 fixModel();
}
function scoreChanged(){
 alignScore();remember();
 if(S.view==='auto'){invalidate();views.auto();return}
 if(J.item.cost!=null||J.item.main){J.item.cost=S.cost;J.item.main=S.main}
 J.saved=false;views.score();
}
changes.sRole=el=>{
  const {cost,main}=S;setRole(el.value);
  if(J.item.rows.length||J.item.score!=null||J.batch.length){S.cost=cost;S.main=main}
  scoreChanged();
};
changes.sTeam=el=>{
  const {cost,main}=S;setTeam(+el.value);
  if(J.item.rows.length||J.item.score!=null||J.batch.length){S.cost=cost;S.main=main}
  scoreChanged();
};
changes.sMain=el=>{S.main=el.value;scoreChanged()};
actions.changeCost=b=>{
 const k=+b.dataset.v,ix=team().slots.findIndex(s=>s[0]===k);
 if(S.cost===k)return;
 if(ix>=0)syncSlot(ix);
 else{S.cost=k;S.main=role().valid[k][0]||D.mains[k][0]}
 scoreChanged();
};
changes.scheme=el=>{S.scheme=el.value;fixModel(true);scoreChanged()};
changes.objective=el=>{S.objective=el.value;scoreChanged()};
changes.target=el=>{
 const v=Number(el.value);
 if(!Number.isFinite(v)||v<=0||v>selectedModel().value){el.value=S.target;return flash('目标分应大于 0 且不超过本规则满分',true)}
 S.target=Math.round(v*100)/100||.01;el.value=S.target;remember();
 const ss=$('#solverSummary');if(ss)ss.textContent=`${selectedModel().title.split(' · ')[0]} · 目标 ${S.target} 分 · ${objectives[S.objective]}`;
 if(S.view==='auto'){invalidate();return}
 J.saved=false;queueScore();
};
changes.stat=el=>{
 const i=+el.dataset.ix;
 if(el.value==='')J.item.rows.splice(i,1);
 else J.item.rows[i]=[+el.value,null];
 J.saved=false;views.score();
 if(el.value!=='')$('select[data-change="value"][data-ix="'+i+'"]')?.focus();
};
changes.value=el=>{J.item.rows[+el.dataset.ix][1]=+el.value||null;J.saved=false;queueScore()};
actions.dropStat=b=>{J.item.rows.splice(+b.dataset.v,1);J.saved=false;views.score()};
function syncMetaPreview(){
 const s=$('#metaSummary');if(s)s.textContent=metaSummaryText();
 const p=$('#ownerPreview');if(p)p.innerHTML=ownerBadge(J.item);
}
actions.openMeta=()=>{const f=$('#metaFold');if(f){f.open=true;J.metaOpen=true;$('#itemOwner')?.focus()}};
inputs.echoName=el=>{J.item.name=el.value;dirty();syncMetaPreview();$('#review').innerHTML=reviewBox()};
inputs.remark=el=>{J.item.note=el.value;dirty();syncMetaPreview()};
changes.echoSet=el=>{J.item.set=el.value;dirty();syncMetaPreview();$('#review').innerHTML=reviewBox()};
inputs.original=el=>{J.item.score=el.value===''?null:Number(el.value);dirty();syncMetaPreview();paintResult()};
changes.itemOwner=el=>{J.item.owner=el.value;dirty();syncMetaPreview();cacheDraft()};
inputs.itemLabel=el=>{J.item.label=el.value;dirty();syncMetaPreview();cacheDraft()};
function dirty(){J.saved=false;saveState()}
function saveState(){
 let b=$('#saveBtn');if(!b)return;
 if($('#savedToGroup'))$('#savedToGroup').disabled=!J.saved||J.saving;
 b.disabled=!validDraft(J)||J.saved||J.saving||J.loading;
 if(J.saved)b.innerHTML=icon('check')+'已保存';
 else b.innerHTML=icon('library')+(J.uid?'保存修改':'保存到声骸库');
}
const scoreKey=()=>JSON.stringify([plan(),J.item.rows]);
function queueScore(force=false){
 const version=++J.version;
 clearTimeout(J.calcTimer);J.error='';J.loading=false;
 if(!force&&J.result&&J.planKey===scoreKey()){paintResult();return}
 J.result=null;J.planKey='';
 const rows=J.item.rows.filter(r=>r[1]);
 if(!rows.length&&!force){paintResult();return}
 J.loading=true;paintResult();
 J.calcTimer=setTimeout(()=>calculate(version,rows),95);
}
async function calculate(version,rows){
 const key=scoreKey(),p=plan(),partial=rows.length!==J.item.rows.length;
 const current=()=>version===J.version&&key===scoreKey();
 try{
   // Let the exact number render before the more expensive policy search.
   const [q]=await send('compare',{items:[{plan:p,rows}]});
   if(!current())return;
   J.result={...q,decision:'review',partial};
   if(partial){J.planKey=key;return}
   if(q.preview.maximum+1e-7<p.target){
     J.result={...q,decision:'abandon',current_probability:0,impossible:true};
     J.planKey=key;return;
   }
   if(S.view==='score')paintResult();
   const data=await send('score',{plan:p,rows});
   if(!current())return;
   J.result=data;J.planKey=key;
 }catch(e){
   if(!current())return;
   J.error=errorText(e);
 }finally{
   if(current()){J.loading=false;if(S.view==='score')paintResult()}
 }
}
function paintResult(){
 const box=$('#result');if(!box)return;
 saveState();
 const r=J.result,raw=J.item.score,q=r?.preview;
 const brief=$('#brief'),filled=J.item.rows.filter(row=>row[1]).length;
 const isXw=S.scheme==='xw',grade=q&&isXw?xwGrade(q.score):null;
 const tentative=J.pending||r?.partial;
 const decision=tentative?'待核对':J.loading?'计算策略中':r?decisionText[r.decision]:'';
 $('#scoreScope').textContent=role().name+' · '+S.cost+'C · '+filled+' / 5 条';
 if(brief){
   brief.innerHTML=J.loading&&!q?'<i class="spinner"></i>正在计算…':q?
     `<strong>${isXw?'小维 ':''}${fmt(q.score)} <small>/ ${selectedModel().value} ${grade?.label||''}</small></strong><b class="${r.decision==='abandon'?'caution-text':'yes'}">${esc(decision)}</b>
     <span>${!tentative&&r.current_probability!=null?'达标概率 '+esc(pct(r.current_probability)):tentative?'等待核对':J.loading?'计算中…':'暂无法估算'}</span><span>查看详情 ${icon('down',15)}</span>`:
     `<b>${J.error?'暂时无法计算':raw!=null?'外部原分 '+fmt(raw):'等待录入副词条'}</b><span>查看评分规则与目标 ${icon('down',15)}</span>`;
 }
 let entry=0;
 for(let i=0;i<5;i++){
    const el=$('#contrib-'+i),itemEl=$('#stat-item-'+i),meter=$('#meter-'+i);
    const row=J.item.rows[i],sid=row?.[0],n=row?.[1]?q?.contributions?.[entry++]:null,maxC=sid!=null?q?.maxima?.[sid]:null;
    if(el){el.textContent=n==null?'—':'+'+fmt(n);el.classList.toggle('positive',n>0)}
    if(itemEl){
      itemEl.classList.remove('tier-crit','tier-good','tier-dead');
      if(row&&row[1]!=null&&n!=null){
        if(n>0.005)itemEl.classList.add(sid<2?'tier-crit':'tier-good');
        else itemEl.classList.add('tier-dead');
      }
    }
    if(meter){
      const fill=n>0.005&&maxC>0?Math.min(100,Math.max(10,Math.round(n/maxC*100))):0;
      meter.style.width=fill+'%';
    }
 }
 if(J.loading&&!q){box.innerHTML='<div class="empty"><i class="spinner"></i>正在计算评分和达标概率…</div>';return}
 if(!r){
   box.innerHTML=`<div class="empty"><div class="echo-symbol">${icon('score',34)}</div>
     <h3>${J.error?'暂时无法计算':J.item.rows.length?'请选择词条的实际档位':raw==null?'这件声骸值得继续吗？':'外部单件原分 '+fmt(raw)}</h3>
     <p>${J.error?esc(J.error):J.item.rows.length?'补齐每条数值后自动评分。':raw==null?'在左侧按顺序填副词条，或直接贴截图导入，这里会显示单件分数和每条贡献。':'缺少副词条，仅保留外部分数。补齐数据后可重评。'}</p>
     ${!J.item.rows.length&&raw==null?'<div class="empty-actions"><button class="btn" data-a="blank">计算零级胚子成本</button><button class="btn subtle" data-a="demo">看示例演示</button></div>':''}
     <span class="muted">${esc(team().name)}　·　${esc(team().sub)}</span></div>`;
   return;
 }
 const cls=tentative||J.loading||r.decision==='review'?'review':r.decision==='abandon'?'neg':r.decision==='keep'?'keep':'';
 const full=selectedModel().value,resource=tentative?null:r.resources;
 const delta=(Math.round(S.target*100)-Math.round(q.score*100))/100;
 const sub=q.sub_score??q.contributions.reduce((a,b)=>a+b,0);
 const mainDetail=q.main_parts?`${esc(prettyMain(S.main))} ${fmt(q.main_parts[0])} + 固定${S.cost===1?'生命':'攻击'} ${fmt(q.main_parts[1])}`:'按当前规则折算';
 const gap=delta>0?'还差 '+fmt(delta)+' 分':delta<0?'已超 '+fmt(-delta)+' 分':'刚好达标';
 const target=100*S.target/full;
 const ratio=n=>Math.max(0,Math.min(100,n/full*100));
 const tip=r.partial?'仅统计已填完整的词条，补齐档位后再判断。':J.pending?'以上是试算分，核对角色、COST、主词条和档位后再决定。':
   J.error?J.error:J.loading?'正在计算达标概率…':r.impossible?'这套规则下的最高分低于目标，请调整目标。':
   r.decision==='keep'?'已达到目标分，可保留并检查套装。':r.decision==='upgrade'?
   (filled===0?'从零级开始，每次只投入一个阶段。':'下一段需要 10 个调谐器和 '+[4500,12000,23500,39500,63500][filled].toLocaleString()+' 经验。'):
   filled===5?'已开满五条，未达到当前目标。':q.ceiling+.005<S.target?'即使余下词条全满，也达不到目标。':'按当前资源偏好，建议换胚。';
 box.innerHTML=`<div class="points-head">
     <div class="point-value"><b id="singleScore">${fmt(q.score)}</b><small>/ ${full}</small>${grade?`<span class="grade-mark" title="按小维模板分档">${grade.label}</span>`:''}</div>
     <div class="points-goal"><small>目标 ${fmt(S.target)} 分</small><b class="${delta<=0?'yes':''}">${gap}</b></div>
   </div>
   <div class="points-rail" aria-hidden="true"><i style="width:${ratio(q.main_score)}%"></i><i style="width:${ratio(sub)}%"></i><em style="left:${target}%"></em></div>
   <div class="score-sum"><span>满级主词条 <b>${fmt(q.main_score)}</b></span><span>已开副词条 <b>${fmt(sub)}</b></span></div>
   <div class="points-details"><span>${mainDetail}</span>${grade?`<span>${grade.next?'距 '+grade.next+' 还差 '+fmt(grade.gap):'已达最高档'}</span>`:''}</div>
   ${raw!=null?`<span class="orig">外部原分 ${fmt(raw)}${isXw?'　·　重评差值 '+(q.score>raw?'+':'')+fmt(q.score-raw):''}</span>`:''}
   <div class="verdict ${cls}"><div class="verdict-copy"><strong>${esc(decision)}</strong><p>${esc(tip)}</p></div></div>
   <div class="metric-row">
     <div><small>本件理论上限</small><b>${r.partial?'—':fmt(q.ceiling)}</b></div>
     <div><small>剩余可提升</small><b>${r.partial?'—':'+'+fmt(Math.max(0,q.ceiling-q.score))}</b></div>
     <div><small>按策略达标概率</small><b>${tentative||r.current_probability==null?'—':esc(pct(r.current_probability))}</b></div>
   </div>
   <div class="best"><small>本队副词条优先级</small><b>${esc(team().sub)}</b></div>
   ${resource?`<details class="estimate"><summary>从零级起每出一件达标声骸的平均消耗</summary><p>胚子 ${fmt(resource.echoes,1)} 件　·　调谐器 ${fmt(resource.tuners,1)} 个　·　特级密音筒 ${fmt(resource.tubes,1)} 个</p><small>含失败回收的长期均值，不能作为单轮预算。</small></details>`:''}
   <div class="fit-actions"><button class="link" data-a="formula">查看计分规则 ${icon('chev',13)}</button>
   ${J.item.rows.length?`<button class="link fit-link" data-a="suitable" ${tentative?'disabled title="请先核对导入词条"':''}>${icon('guide',15)}这件适合谁？</button>`:''}</div>`;
}
actions.blank=()=>queueScore(true);
actions.jumpScore=()=>$('.analysis').scrollIntoView({block:'start',behavior:'smooth'});
actions.formula=()=>{
 const mod=selectedModel();
 const text=S.scheme==='xw'?'按角色和 COST 选择小维单件基准。每项得分 = 属性值 × 对应权重 × 50 ÷ 基准。主词条和固定属性按 +25 计算，副词条用实际档位，每一项分别截断到小数点后两位，再相加。50 是基准，少数词条组合可超过 50。属性伤害通用计分，元素与配装适用性单独核对。机器人版本、共鸣链或自定义权重可能使原分不同。':
    S.scheme==='team'?'本地参考规则。推荐主词条计 10 分。攻略副词条按优先级依次赋予 100、80、60、45、30、20 的相对权重，同档等权。双暴指暴击和暴击伤害，生存指百分比和固定生命、防御。前五种最高权重分配 40 分，未列出的词条权重为零。这是优先级估算，不代表实际伤害。':
    '沿用 Echo Studio 的「'+mod.title+'」预设。不同规则满分不同。纯副词条模型不按主词条额外加分，需另查配装是否适用。';
 const q=S.view==='score'&&J.planKey===scoreKey()?J.result?.preview:null;
 openModal('计分规则 · '+mod.title,`<p>${esc(text)}</p><p>${esc(team().name)}　·　${esc(team().sub)}</p>
   ${S.scheme==='xw'?`<p>${esc(role().name)} · ${S.cost}C ${q?.base?'基准 '+q.base:''}　${role().grades[S.cost].map((n,i)=>gradeLabels[i]+' ≥ '+fmt(n*50,0)).join('　')}</p>`:''}
   ${q?`<h3>满档副词条分值</h3><div class="maxima">${q.maxima.map((v,i)=>[i,v]).sort((a,b)=>b[1]-a[1]).map(([i,v])=>`<div><span>${statName(i)}</span><b>${fmt(v)}</b></div>`).join('')}</div>`:''}
   <h3>如何读懂判断</h3><p>本件上限按余下位置全部开出未出现的最高分词条估计。达标概率按所选停止策略计算，已考虑中途停止投入。它不能预测下一条是什么。</p>
   <p>目标分越高，通常需要更多材料。更换资源偏好可能改变是否继续的结论，不会改写外部评分。综合消耗的相对权重为胚子 1、调谐器 1、特级密音筒 5。</p>`);
};

