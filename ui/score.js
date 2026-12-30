'use strict';
const blankItem=()=>({name:'',set:'',rows:[],score:null,role:'',note:'',warnings:[],source:'手动录入'});
const J={item:blankItem(),uid:'',batch:[],batchIndex:-1,result:null,error:'',version:0,calcTimer:null,loading:false,
  text:'',tested:false,planKey:'',rawImage:'',pending:false,refScore:null,saved:false,metaOpen:false,solverOpen:false};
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
function itemInfo(){
 const item=J.item;
 const summaryParts=[item.name,item.set,item.score!=null?'原分 '+fmt(item.score):'',item.note?'含备注':''].filter(Boolean);
 const shouldOpen=J.metaOpen||J.pending||!!reviewMessage(item);
 return `<details class="fold-panel meta-fold" id="metaFold" ${shouldOpen?'open':''}>
   <summary><span><b>声骸名称与套装</b><small>${esc(summaryParts.length?summaryParts.join(' · '):'选填，保存或挑五件时可补充')}</small></span><span class="fold-cue">展开 ${icon('down',12)}</span></summary>
   <div class="fold-body">
     <div class="record-fields"><label>声骸名称<input id="echoName" list="echoNames" autocomplete="off" maxlength="48" placeholder="选填，如 ${esc(team().first||'角')}" value="${esc(item.name)}"></label>
     <label>实际合鸣<select id="echoSet">${option('','未填写套装',item.set)}${item.set&&!sets[item.set]?option(item.set,item.set,item.set):''}
     ${[...Object.keys(sets)].sort((a,b)=>Number(team().parts.some(p=>p.name===b))-Number(team().parts.some(p=>p.name===a))).map(k=>option(k,k+(team().parts.some(p=>p.name===k)?' · 推荐':''),item.set)).join('')}</select></label>
     <label>外部原分<input type="number" step="0.01" min="0" max="10000" id="original" placeholder="选填" value="${esc(item.score)}"></label></div>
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
 if(!byId[p.role].valid[p.cost].includes(p.main)&&p.scheme==='xw')msg.push('小维对该主词条没有权重，分数无法反映配装适配度');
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
    <button class="link" data-a="batchReview">查看清单 · 批量保存</button><button class="icon-btn" data-a="endBatch" title="结束本次导入">${icon('x')}</button></div>`;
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
      <button class="btn" data-a="capture">${icon('scan',15)}读取鸣潮窗口</button>
      <button class="btn" data-a="photo" title="选择本地截图（Ctrl + U），或直接按 Ctrl + V 粘贴剪贴板截图">${icon('pic',15)}导入截图 <kbd class="btn-kbd">Ctrl+V</kbd></button>
      <button class="btn prime" data-a="import">${icon('import',15)}小维 / JSON 导入</button></div></div>
    ${batchBar()}
    <section class="panel meta-panel" style="--el:${elements[role().element]}">${primaryBox()}</section>
    <button class="score-brief" id="brief" data-a="jumpScore"></button>
    <div class="score-grid">
      <section class="panel editor">
        <div class="row"><h3>副词条 <em>${J.item.rows.length} / 5</em></h3><button class="link" data-a="clear">${icon('plus',14)}新建声骸</button></div>
        <div class="stat-table">${visibleRows.map(statSelector).join('')}</div>
        ${!J.item.rows.length?'<div class="quick-paste-hint">'+icon('pic',15)+'<span>懒得手选？直接按 <kbd>Ctrl</kbd> + <kbd>V</kbd> 粘贴游戏截图，或点上方「读取鸣潮窗口」自动填表。</span></div>':''}
        ${itemInfo()}
        <div id="review">${reviewBox()}</div>
        <div class="save-row"><button class="btn" id="saveBtn" data-a="save">${icon('library',15)}${J.uid?'保存修改':'保存到声骸库'}</button></div>
      </section>
      <section class="panel analysis">
        <div class="row"><h3>强化判断</h3><small>Echo Studio</small></div>
        <div id="result"></div>
        <details class="fold-panel solver-fold" id="solverFold" ${J.solverOpen?'open':''}>
          <summary><span><b>评分与策略</b><small id="solverSummary">${esc(model.title.split(' · ')[0])} · 目标 ${S.target} 分 · ${esc(objectives[S.objective])}</small></span><span class="fold-cue">调整 ${icon('down',12)}</span></summary>
          <div class="fold-body">${solverFields()}</div>
        </details>
      </section>
    </div>
    <div class="page-note">${icon('info',14)}<span>分数按满级主词条与已开副词条估算。快捷键：<kbd>Ctrl</kbd> + <kbd>V</kbd> 直接粘贴截图或小维文本上传，<kbd>Ctrl</kbd> + <kbd>U</kbd> 选择本地截图，图像仅在本机离线识别。</span></div>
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
inputs.echoName=el=>{J.item.name=el.value;dirty();$('#review').innerHTML=reviewBox()};
inputs.remark=el=>{J.item.note=el.value;dirty()};
changes.echoSet=el=>{J.item.set=el.value;dirty();$('#review').innerHTML=reviewBox()};
inputs.original=el=>{J.item.score=el.value===''?null:Number(el.value);dirty();paintResult()};
function dirty(){J.saved=false;saveState()}
function saveState(){
 let b=$('#saveBtn');if(!b)return;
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
 if(J.item.rows.some(r=>!r[1])||(!J.item.rows.length&&!force)){paintResult();return}
 J.loading=true;paintResult();
 J.calcTimer=setTimeout(()=>calculate(version),140);
}
async function calculate(version){
 const key=scoreKey(),p=plan(),rows=J.item.rows;
 try{
   const data=await send('score',{plan:p,rows});
   if(version!==J.version||key!==scoreKey())return;
   J.result=data;J.planKey=key;
 }catch(e){
   if(version!==J.version||key!==scoreKey())return;
   J.error=errorText(e);
   try{
     const [q]=await send('compare',{items:[{plan:p,rows}]});
     if(version===J.version&&key===scoreKey())J.result={...q,decision:'review'};
   }catch{}
 }finally{
   if(version===J.version){J.loading=false;if(S.view==='score')paintResult()}
 }
}
function paintResult(){
 const box=$('#result');if(!box)return;
 saveState();
 const r=J.result,raw=J.item.score,q=r?.preview;
 const brief=$('#brief');
 if(brief){
   brief.innerHTML=J.loading?'<i class="spinner"></i>正在计算…':q?
     `<strong>${fmt(q.score)} <small>/ ${selectedModel().value}</small></strong><b class="${r.decision==='abandon'?'caution-text':'yes'}">${esc(decisionText[r.decision])}</b>
     <span>${r.current_probability!=null?'达标概率 '+esc(pct(r.current_probability)):'等待核对'}</span><span>查看详情 ${icon('down',15)}</span>`:
     `<b>${J.error?'暂时无法计算':raw!=null?'外部原分 '+fmt(raw):'等待录入副词条'}</b><span>查看评分规则与目标 ${icon('down',15)}</span>`;
 }
 for(let i=0;i<5;i++){
    const el=$('#contrib-'+i),itemEl=$('#stat-item-'+i),meter=$('#meter-'+i);
    const row=J.item.rows[i],sid=row?.[0],n=q?.contributions?.[i],maxC=sid!=null?q?.maxima?.[sid]:null;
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
 if(J.loading){box.innerHTML='<div class="empty"><i class="spinner"></i>正在计算评分和达标概率…</div>';return}
 if(!r){
   box.innerHTML=`<div class="empty"><div class="echo-symbol">${icon('score',34)}</div>
     <h3>${J.error?'暂时无法计算':J.item.rows.length?'请选择词条的实际档位':raw==null?'这件声骸值得继续吗？':'外部单件原分 '+fmt(raw)}</h3>
     <p>${J.error?esc(J.error):J.item.rows.length?'补齐每条数值后自动评分。':raw==null?'在左侧按顺序填副词条，或直接贴截图导入，这里立刻给出强化裁决。':'缺少副词条，仅保留外部分数。补齐数据后可重评。'}</p>
     ${!J.item.rows.length&&raw==null?'<div class="empty-actions"><button class="btn" data-a="blank">计算零级胚子成本</button><button class="btn subtle" data-a="demo">看示例演示</button></div>':''}
     <span class="muted">${esc(team().name)}　·　${esc(team().sub)}</span></div>`;
   return;
 }
 const cls=r.decision==='abandon'?'neg':r.decision==='keep'?'keep':r.decision==='review'?'review':'';
 const badgeLabel=r.decision==='upgrade'?'策略推荐':r.decision==='keep'?'已达目标':r.decision==='review'?'待核对':'建议止损';
 const full=selectedModel().value,decision=decisionText[r.decision];
 const ratio=Math.max(0,Math.min(1,q.score/full));
 const arcLen=217.82,dashOffset=(arcLen*(1-ratio)).toFixed(2);
 let resource=r.resources;
 let tip=J.error?J.error:r.decision==='keep'?'已达到目标分，可保留并检查套装。':r.decision==='upgrade'?
   (J.item.rows.length===0?'从零级开始，每次只投入一个阶段。':'下一段预计需要 10 个调谐器和 '+[4500,12000,23500,39500,63500][J.item.rows.length].toLocaleString()+' 经验。'):
   J.item.rows.length===5?'已开满五条，未达到当前目标。':q.ceiling+.005<S.target?'即使余下词条全满，也难以达到目标。':'按当前资源偏好，下一步建议换胚。';
 box.innerHTML=`<div class="verdict ${cls}">
     <div class="arc-gauge" aria-label="本地评分 ${fmt(q.score)} / ${full}">
       <svg viewBox="0 0 140 120" aria-hidden="true">
         <path class="arc-ticks" d="M 17.17 96.5 A 61 61 0 1 1 122.83 96.5"/>
         <path class="arc-track" d="M 24.97 92 A 52 52 0 1 1 115.03 92"/>
         <path class="arc-fill" d="M 24.97 92 A 52 52 0 1 1 115.03 92" stroke-dasharray="${arcLen}" stroke-dashoffset="${dashOffset}"/>
       </svg>
       <div class="arc-center"><b>${fmt(q.score)}</b><small>/ ${full} 分</small></div>
     </div>
     <div class="verdict-copy"><span class="verdict-tag"><i></i>${badgeLabel}</span><strong>${esc(decision)}</strong><p>${esc(tip)}</p>
       ${raw!=null?`<span class="orig">外部原分 ${fmt(raw)}</span>`:''}</div></div>
   <div class="metric-row">
     <div><small>主词条分</small><b>${fmt(q.main_score)}</b></div>
     <div><small>本件理论上限</small><b>${fmt(Math.min(q.ceiling,full))}</b></div>
     <div><small>按策略达标概率</small><b>${r.current_probability==null?'—':esc(pct(r.current_probability))}</b></div>
   </div>
   <div class="best"><small>本队副词条优先级</small><b>${esc(team().sub)}</b></div>
   ${resource?`<details class="estimate"><summary>从零级起每出一件达标声骸的平均消耗</summary><p>胚子 ${fmt(resource.echoes,1)} 件　·　调谐器 ${fmt(resource.tuners,1)} 个　·　特级密音筒 ${fmt(resource.tubes,1)} 个</p><small>含失败回收的长期均值，不能作为单轮预算。</small></details>`:''}
   <div class="fit-actions"><button class="link" data-a="formula">查看计分规则 ${icon('chev',13)}</button>
   ${J.item.rows.length?`<button class="link fit-link" data-a="suitable" ${J.pending?'disabled title="请先核对导入词条"':''}>${icon('guide',15)}这件适合谁？</button>`:''}</div>`;
}
actions.blank=()=>queueScore(true);
actions.jumpScore=()=>$('.analysis').scrollIntoView({block:'start',behavior:'smooth'});
actions.formula=()=>{
 const mod=selectedModel();
 const text=S.scheme==='xw'?'按小维角色权重和满级主属性换算到 50 分，固定攻击或生命也计入主词条分。小维版本、舍入、队伍加成等差异会使原分和重评不同。':
    S.scheme==='team'?'本地参考规则。推荐主词条计 10 分。攻略副词条按优先级依次赋予 100、80、60、45、30、20 的相对权重，同档等权。双暴指暴击和暴击伤害，生存指百分比和固定生命、防御。前五种最高权重分配 40 分，未列出的词条权重为零。这是优先级估算，不代表实际伤害。':
    '沿用 Echo Studio 的「'+mod.title+'」预设。不同规则满分不同。纯副词条模型不按主词条额外加分，需另查配装是否适用。';
 const q=S.view==='score'&&J.planKey===scoreKey()?J.result?.preview:null;
 openModal('计分规则 · '+mod.title,`<p>${esc(text)}</p><p>${esc(team().name)}　·　${esc(team().sub)}</p>
   ${q?`<h3>满档副词条分值</h3><div class="maxima">${q.maxima.map((v,i)=>[i,v]).sort((a,b)=>b[1]-a[1]).map(([i,v])=>`<div><span>${statName(i)}</span><b>${fmt(v)}</b></div>`).join('')}</div>`:''}
   <h3>如何读懂判断</h3><p>同一条副词条按实际档位占最高档的比例计分。本件上限按余下位置全部开出未出现的最高分词条估计。达标概率按所选停止策略计算，已考虑中途停止投入。它不能预测下一条是什么。</p>
   <p>目标分越高，通常需要更多材料。更换资源偏好可能改变是否继续的结论，不会改写外部评分。综合消耗的相对权重为胚子 1、调谐器 1、特级密音筒 5。</p>`);
};

