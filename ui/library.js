'use strict';
const L={q:'',role:'',cost:'',owner:'',order:'recent',layout:'grid',page:0,limit:24,items:new Map(),selected:new Set(),strict:false,erMin:0,erKey:''};
const schemeName=p=>p.scheme==='team'?'配队优先级':p.scheme==='xw'?'小维单件评分':modelChoices(p).find(m=>m.key===p.scheme)?.title||'旧版预设';
const findRecord=uid=>D.library.find(c=>c.uid===uid);
const hdate=s=>String(s||'').replace('T',' ').slice(0,16).replaceAll('-','.');
function libraryCard(r){
 const {item:a,plan:p,uid}=r,c=byId[p.role],t=D.plans[p.role].teams[p.team];
 const warn=reviewMessage(a,{...p,scheme:'xw'});
 const score=r.xwScore,grade=score==null?null:xwGrade(score,p);
 const tier=grade?.rank>=4?'tier-s':grade?.rank>=2?'tier-a':'tier-b';
 const pctW=Math.min(100,Math.max(0,(score||0)*2));
 const scoreHtml=grade?`<small>小维 · ${grade.label}</small><strong>${fmt(score)}</strong><div class="score-rail"><i style="width:${pctW}%"></i></div>`:
   `<small>${a.score==null?'待补全':'仅原分'}</small><strong>${fmt(a.score)}</strong>`;
 const picked=L.selected.has(uid);
 return `<article class="vault-card panel ${tier}${picked?' picked':''}">
   <div class="record-head"><label class="select-card" title="勾选以加入组合或批量删除"><input type="checkbox" data-change="libSelect" data-v="${uid}" ${picked?'checked':''} aria-label="选择 ${esc(a.name||'声骸')}"></label><div class="mini" style="--el:${elements[c.element]}">${avatar(c,true)}</div>
     <div class="cut"><b title="${esc(a.name)}">${esc(a.name||c.name+'的声骸')}</b><small>${esc(c.name)} · ${esc(t.name)}</small></div>
     <div class="record-score">${scoreHtml}</div></div>
   <div class="record-sub">${costBadge(p.cost)}<b>${esc(prettyMain(p.main))}</b><span>${esc(a.set||'合鸣未填写')}</span>${ownerBadge(a)}
       ${a.score!=null&&grade?`<em class="raw-tag">原分 ${fmt(a.score)}</em>`:''}
       ${warn?`<i class="caution-text" title="${esc(warn)}">${icon('info',14)}</i>`:''}</div>
   <div class="stat-chips">${a.rows.length?a.rows.map(([i,v])=>`<span class="${i<2?'crit':i===8?'eff':''}">${statName(i)} <b>${val(i,v)}</b></span>`).join(''):'<span>未录入副词条，暂不能重评</span>'}</div>
   <div class="record-score list-score">${scoreHtml}</div>
   ${a.note?`<p class="record-note" title="${esc(a.note)}">${esc(a.note)}</p>`:''}
   <footer title="${esc(a.source+' · '+schemeName(p))}"><small>${esc(hdate(r.created))}</small>
    ${a.rows.length?`<button class="icon-btn" data-a="suitable" data-v="${uid}" title="这件适合谁？" aria-label="查询适用角色">${icon('guide',15)}</button>`:''}
    <button class="link" data-a="rescore" data-v="${uid}" title="按当前角色与配队试算，原记录保留">换角色重评</button>
    <button class="icon-btn" data-a="edit" data-v="${uid}" title="查看或编辑">${icon('pen',15)}</button>
    <button class="icon-btn" data-a="remove" data-v="${uid}" title="移出声骸库">${icon('bin',15)}</button></footer>
 </article>`;
}
function paintSelection(){
 const bar=$('#librarySelection');if(!bar)return;
 for(const id of [...L.selected])if(!findRecord(id))L.selected.delete(id);
 const n=L.selected.size;
 bar.hidden=n===0;
 if(!n)return;
 bar.innerHTML=`<span>已勾选 <b>${n}</b> 件${n>5?' <small class="caution-text">（组合最多选 5 件）</small>':''}</span>
  <button class="btn prime" data-a="selectedGroup" ${n<1||n>5?'disabled':''}>${icon('layers',14)}组合评分</button>
  <button class="danger" data-a="selectedDelete">删除所选</button>
  <button class="link" data-a="clearSelection">取消勾选</button>`;
}
function listCards(reset=false){
 paintSelection();
 const q=cleanName(L.q);
 const list=D.library.filter(c=>{
   if((L.role&&c.plan.role!==L.role)||(L.cost&&c.plan.cost!==+L.cost)||(L.owner&&c.item.owner!==L.owner))return false;
   if(!q)return true;
   const a=c.item,p=c.plan,role=byId[p.role];
   return [role.name,...role.aliases,a.name,a.note,a.set,a.source,p.main,summary(a.rows),schemeName(p)].some(x=>cleanName(x).includes(q));
 });
 if(L.order==='ratio')list.sort((a,b)=>(b.xwScore??-1)-(a.xwScore??-1));
 if(L.order==='raw')list.sort((a,b)=>(b.item.score??-1)-(a.item.score??-1));
 if(L.order==='recent')list.sort((a,b)=>b.created.localeCompare(a.created));
 if(L.order==='cost')list.sort((a,b)=>b.plan.cost-a.plan.cost);
 const pages=Math.ceil(list.length/L.limit);
 L.page=reset?0:Math.max(0,Math.min(L.page,pages-1));
 $('#countResults').textContent='共 '+list.length+' 件';
 $('#vaultGrid').innerHTML=list.length?list.slice(L.page*L.limit,(L.page+1)*L.limit).map(libraryCard).join(''):
   `<div class="empty"><div class="echo-symbol">${icon('library',38)}</div>
   <h3>${D.library.length?'没有符合筛选条件的声骸':'把第一件声骸放进库里'}</h3>
   <p>${D.library.length?'可以换个名字、COST 或角色再试。':'从小维面板、游戏截图或手动录入开始。保存后可对比同一槽位，也可按全队方案筛出五件。'}</p>
   <button class="btn" data-a="${D.library.length?'clearFilters':'view'}" data-v="score">${D.library.length?'全部声骸':'去评分'} ${icon('arrow',16)}</button></div>`;
 $('#libPages').innerHTML=pages>1?`<button class="btn subtle" data-a="libPage" data-v="-1" ${!L.page?'disabled':''}>上一页</button>
 <span>${L.page+1} / ${pages}</span><button class="btn subtle" data-a="libPage" data-v="1" ${L.page>=pages-1?'disabled':''}>下一页</button>`:'';
}
function planBanner(buttons){
 return `<div class="plan-banner panel" style="--el:${elements[role().element]}">
  <div class="mini">${avatar(role())}</div>
  <div class="plan-name"><h3>${esc(role().name)}　<span>${esc(team().name)}</span></h3>
   <small>${esc(team().set)}　·　${team().layout}</small></div>
  <button class="link" data-a="view" data-v="guide">更换配装 ${icon('swap',15)}</button>
  <div class="action-row">${buttons}</div></div>`;
}
views.library=()=>{
 const roles=new Set(D.library.map(r=>r.plan.role));
 if(!roles.has(L.role))L.role='';
 $('#main').innerHTML=`<div class="wrap">
   <div class="section-head"><h2>声骸库 <em>${D.library.length}</em></h2><div class="action-row">
    <button class="btn" data-a="export" ${D.library.length?'':'disabled'}>${icon('export')}导出备份</button>
    <button class="btn" data-a="import">${icon('import')}导入 / 恢复</button><button class="btn" data-a="groupList">${icon('layers')}我的组合</button>
    <button class="btn prime" data-a="clear">${icon('plus')}新建声骸</button></div></div>
   ${planBanner(`<button class="btn" data-a="compare" ${D.library.length?'':'disabled'}>${icon('bars')}对比 ${S.cost}C · ${esc(prettyMain(S.main))}</button>
    <button class="btn prime" data-a="pickFive" ${D.library.length?'':'disabled'}>${icon('spark')}按配队挑五件</button>`)}
   <div class="library-tools"><div class="searchbox">${icon('search')}<input type="search" id="libQ" placeholder="搜索声骸、合鸣、词条或备注" value="${esc(L.q)}"></div>
   <button class="role-select" id="libRole" data-a="filterRole" aria-label="按角色筛选" ${roles.size?'':'disabled'}>${L.role?avatar(byId[L.role]):''}<span>${esc(byId[L.role]?.name||'全部角色')}</span>${icon('down',14)}</button>
   <select id="libOwner" aria-label="按归属筛选">${option('','全部归属',L.owner)}${choices(ownerTitles,L.owner)}</select>
   <select id="libCost" aria-label="按 COST 筛选">${option('','全部 COST',L.cost)}${[4,3,1].map(n=>option(n,n+'C',L.cost)).join('')}</select>
   <select id="libOrder" aria-label="排序方式">${choices({recent:'最近保存',ratio:'小维评分 ↓',raw:'外部原分 ↓',cost:'COST ↓'},L.order)}</select>
   <div class="view-switch" role="group" aria-label="声骸库视图切换"><button data-a="libLayout" data-v="grid" class="${L.layout==='grid'?'on':''}" title="卡片视图" aria-pressed="${L.layout==='grid'}">${icon('grid',14)}<span>卡片</span></button><button data-a="libLayout" data-v="list" class="${L.layout==='list'?'on':''}" title="紧凑列表" aria-pressed="${L.layout==='list'}">${icon('list',14)}<span>列表</span></button></div>
   <span id="countResults" class="muted"></span></div>
   <div class="library-selection" id="librarySelection" hidden></div>
   <div id="vaultGrid" class="${L.layout==='list'?'list-view':''}"></div><div id="libPages" class="pagination"></div>
   <div class="page-note">${icon('info',14)}卡片按各记录的角色显示小维单件分。勾选卡片左侧选框可「组合评分」或批量删除；对比与挑五件使用整个声骸库。</div>
 </div>`;
 listCards();
};
inputs.libQ=el=>{L.q=el.value;listCards(true)};
actions.filterRole=()=>pickFace('filter',L.role);
actions.libLayout=b=>{L.layout=b.dataset.v==='list'?'list':'grid';views.library()};
for(const [id,key] of Object.entries({libCost:'cost',libOrder:'order'})){
 changes[id]=el=>{L[key]=el.value;listCards(true)};
}
changes.libOwner=el=>{L.owner=el.value;listCards(true)};
changes.libSelect=el=>{if(el.checked)L.selected.add(el.dataset.v);else L.selected.delete(el.dataset.v);el.closest('.vault-card')?.classList.toggle('picked',el.checked);paintSelection()};
actions.clearSelection=()=>{L.selected.clear();listCards()};
actions.selectedGroup=()=>{if(L.selected.size<1||L.selected.size>5)return flash('组合请选择 1 至 5 件',true);openNewGroup([...L.selected])};
actions.selectedDelete=()=>{
 const ids=[...L.selected];if(!ids.length)return;
 openModal('删除所选声骸？',`<p>即将从声骸库移出 <b>${ids.length}</b> 件声骸。已保存组合中的对应位置会留下空位，删除后可在提示条上撤销。</p>`,
  closeButton+`<button class="danger" data-a="doSelectedDelete">确认删除 ${ids.length} 件</button>`);
};
actions.doSelectedDelete=async b=>{
 const ids=[...L.selected];if(!ids.length)return;
 b.disabled=true;
 try{
  const r=await send('deleteMany',{uids:ids});
  D.library=D.library.filter(c=>!ids.includes(c.uid));L.selected.clear();
  if(r.groups)D.groups=r.groups;
  closeModal();views.library();
  flash('已删除 '+ids.length+' 件声骸',false,'<button class="link" data-a="undoMany" data-v="'+r.token+'">撤销</button>',9000);
 }finally{b.disabled=false}
};
actions.undoMany=async b=>{const r=await send('restoreMany',{token:b.dataset.v});D.library=[...r.cards,...D.library];D.groups=r.groups;L.selected.clear();views.library();flash('已恢复 '+r.cards.length+' 件声骸')};
actions.clearFilters=()=>{Object.assign(L,{role:'',cost:'',owner:'',q:'',page:0});views.library()};
actions.libPage=b=>{L.page+=+b.dataset.v;listCards();$('#main').scrollTop=0};
function openCard(uid,p=null){
 const card=findRecord(uid);if(!card)return;
 replaceAfterCheck(()=>{
   clearDraft();
   const item={...blankItem(),...duplicate(card.item),main:card.plan.main,cost:card.plan.cost};
   if(p&&!item.role)item.role=byId[card.plan.role].name;
   const savedPlan=card.plan.scheme==='xw'?card.plan:{...card.plan,scheme:'xw',target:35};
   replaceDraft({item,plan:p||savedPlan,uid:p?'':uid,saved:!p});
   if(!p&&card.plan.scheme!=='xw')flash('已按小维重评，库中原方案为「'+schemeName(card.plan)+'」。修改并保存后才会更新。');
   if(p)flash('按'+role().name+'的「'+team().name+'」重新评分，保存将新增一件');
 });
}
actions.edit=b=>openCard(b.dataset.v);
function reeval(p,snapshot=plan()){
 const q={...snapshot,cost:p.cost,main:p.main};
 q.slot=Math.max(0,exactSlot(q));
 if(!modelChoices(q).some(m=>m.key===q.scheme)){q.scheme='xw';q.target=35}
 return q;
}
actions.rescore=b=>rescoreDialog(b.dataset.v,S.role);
function rescoreDialog(uid,roleId){
 const r=findRecord(uid),c=byId[roleId];if(!r||!c)return;
 const preferred=roleId===S.role?S.team:S.teams[roleId]||0;
 const teams=D.plans[roleId].teams;
 openModal('按其他角色重评',`<p>${esc(r.item.name||'未命名声骸')}　·　${r.plan.cost}C　${esc(prettyMain(r.plan.main))}</p>
 <div class="target-role"><label>目标角色<button id="reRole" class="role-select" data-a="rePick" data-v="${uid}" value="${c.id}">${avatar(c)}<span>${esc(c.name)}</span>${icon('search',15)}</button></label>
 <label>目标队伍<select id="reTeam">${teams.map((t,i)=>option(i,t.name,preferred)).join('')}</select></label></div>
 <p>保留声骸的实际 COST、主属性、合鸣及外部原分。在评分页可以更换权重，保存时写入新记录。</p>`,
 closeButton+`<button data-a="openRe" data-v="${uid}" class="btn prime">转到评分 ${icon('arrow')}</button>`);
}
actions.rePick=b=>pickFace('record',b.value,b.dataset.v);
actions.openRe=b=>{
 const uid=b.dataset.v,c=findRecord(uid),role=$('#reRole').value,team=+$('#reTeam').value;
 openCard(uid,reeval(c.plan,{role,team,scheme:'xw',target:35,objective:'tuner'}));
};
actions.remove=b=>{
 const id=b.dataset.v,r=findRecord(id);if(!r)return;
 openModal('移出声骸库？',`<p>${esc(byId[r.plan.role].name)}　·　${esc(r.item.name||'未命名声骸')}　·　${r.plan.cost}C ${esc(prettyMain(r.plan.main))}</p>
  <p>只删除工坊内这一条本地记录。删除后可在提示条上撤销。</p>`,closeButton+`<button data-a="doRemove" data-v="${id}" class="danger">确认移出</button>`);
};
actions.doRemove=async b=>{
 const uid=b.dataset.v;b.disabled=true;
 try{
   await send('delete',{uid});
   D.library=D.library.filter(c=>c.uid!==uid);
   if(J.uid===uid){J.uid='';J.saved=false}
   for(const d of J.batch)if(d.uid===uid){d.uid='';d.saved=false}
   closeModal();show('library');
   flash('已移出声骸库',false,`<button class="link" data-a="undo" data-v="${uid}">${icon('undo',16)}撤销</button>`,9000);
 }finally{b.disabled=false}
};
actions.undo=async b=>{
 b.disabled=true;
 const card=await send('restore',{uid:b.dataset.v});D.library.unshift(card);
 if(S.view==='library')views.library();
 drawHeader();flash('已恢复声骸');
};
actions.export=async()=>{
 const path=await send('export');
 openModal('备份已导出',`<p>已导出 ${D.library.length} 件声骸，文件保存在</p><pre>${esc(path)}</pre>
 <p>可在「导入 / 恢复」中选择这个文件来追加记录。备份含声骸和评分方案，不包含游戏账号信息、导入图片或强化授权。</p>`,
 '<button data-a="close" class="btn prime">完成</button>');
};


let queryRun=0;
let practiceData=null;
actions.practice=async()=>{
 if(S.role!=='1213'||S.team!==0||S.running)return;
 openModal('安娜 · 样例试配','<div class="loadingline" id="practiceLoad"><i class="spinner"></i>从七件样例中挑选五件…</div>');
 const pending=$('#practiceLoad');
 try{
   const data=await send('practice');
   if(!pending.isConnected)return;
   practiceData=data;paintPractice(0);
 }catch(e){
   if(pending.isConnected)openModal('样例暂不可用','<p>'+esc(errorText(e))+'</p>');
 }
};
actions.practiceTab=b=>paintPractice(+b.dataset.v);
function paintPractice(index){
 const {cards,plans}=practiceData,r=plans[index],base=plans[0];
 const chosen=new Set(base.picks.map(x=>x.uid));
 const opts=plans.map((s,i)=>`<button data-a="practiceTab" data-v="${i}" aria-pressed="${i===index}">${s.erMin?'至少 '+s.erMin+'%':'不限效率'}</button>`).join('');
 const pieces=r.picks.map(pick=>{
   const {item,plan:p}=cards.find(c=>c.uid===pick.uid),changed=!chosen.has(pick.uid);
   return `<div class="practice-row${changed?' changed':''}">
    ${costBadge(p.cost)}<div><b>${esc(item.name)} <span>· ${esc(prettyMain(p.main))}</span></b>
      <small>${esc(summary(item.rows))}</small></div>
    <div>${changed?'<span>已替换</span>':''}<strong>${fmt(pick.score)}</strong></div>
   </div>`;
 }).join('');
 const loss=fmt(base.total-r.total);
 const note=r.erMissing>0?`还差 ${r.erMissing}%。这七件里，逆光五件套最多能补 ${r.stats['共鸣效率']}% 共鸣效率。`:
   index===0?'两件莳植熊蜂只能用一件。试试把效率下限调到 20%，看看哪一件会换掉。':
   `换上带共鸣效率的莳植熊蜂，多补 ${r.stats['共鸣效率']-base.stats['共鸣效率']}% 效率，五件总分降低 ${loss} 分。`;
 openModal('安娜 · 逆光跃彩之约 ×5',`<section class="practice">
   <div class="row practice-control"><b>声骸需要补的共鸣效率</b><div class="modes">${opts}</div></div>
   <div class="practice-metrics"><span>小维合计 <b>${fmt(r.total)}</b> / 250</span>
   <span>共鸣效率 <b>+${r.stats['共鸣效率']}%</b></span>
   <span>暴击 <b>+${r.stats['暴击']}%</b></span><span>暴击伤害 <b>+${r.stats['暴击伤害']}%</b></span></div>
   <div class="notice ${r.erMissing>0?'caution':''}" role="status">${esc(note)}</div>
   <div class="practice-list">${pieces}</div>
   <small>7 件模拟样例中，噼啪啪不属于逆光套。按小维逐件计分，只统计声骸属性。试配不写入声骸库，也不操作游戏。</small>
   </section>`,'<button class="btn" data-a="close">返回角色配装</button>','compare-dialog');
 if(index!==0||document.activeElement===document.body)$('#modal [aria-pressed="true"]')?.focus({preventScroll:true});
}
actions.compare=async()=>{
 const src={...plan(),scheme:'xw',target:35},list=D.library.filter(c=>c.plan.cost===src.cost&&c.plan.main===src.main&&c.item.rows.length);
 if(!list.length)return openModal('同槽对比',`<p>库里暂时没有含副词条的 ${src.cost}C · ${esc(prettyMain(src.main))}。选择其他槽位或先导入声骸。</p>`);
 const key=++queryRun;
 openModal('同槽对比','<div class="loadingline"><i class="spinner"></i>按当前角色统一重评…</div>');
 const all=[];
 for(let pos=0;pos<list.length;pos+=500){
   const packet=list.slice(pos,pos+500).map(x=>({plan:src,rows:x.item.rows}));
   const scores=await send('compare',{items:packet});
   if(key!==queryRun||!$('#modal .loadingline'))return;
   scores.forEach((v,i)=>{
      const rec=list[pos+i],a=rec.item;
      all.push({rec,score:v.preview.score,fit:team().parts.some(x=>x.name===a.set),ceiling:v.preview.ceiling});
   });
 }
 all.sort((a,b)=>b.score-a.score);
 L.ranking=all;L.rankPage=0;showComparison();
};
function showComparison(){
 const rows=L.ranking,start=L.rankPage*30,ct=Math.ceil(rows.length/30);
 openModal(role().name+' · '+S.cost+'C '+prettyMain(S.main)+' 对比',`<p>${esc(team().name)} · 小维单件评分，共 ${rows.length} 件，按同一规则下的当前得分排列。绿色标出推荐合鸣。点击一件查看重评。</p>
   ${reviewMessage({})?`<div class="notice caution">${esc(reviewMessage({}))}。</div>`:''}
   <div class="import-list">${rows.slice(start,start+30).map(({rec:r,score,fit,ceiling},i)=>`<button class="import-item ranking" data-a="inspectRank" data-v="${r.uid}">
     <small>${start+i+1}</small>${avatar(byId[r.plan.role],true)}<span><b>${esc(r.item.name||'未命名声骸')} · <span class="${fit?'yes':'muted'}">${esc(r.item.set||'未填套装')}</span></b>
     <small>${esc(summary(r.item.rows))}</small></span>
     <span><b>${fmt(score)}</b><small>${r.item.rows.length===5?'满五条':'上限 '+fmt(ceiling)}</small></span>${icon('chev',14)}</button>`).join('')}</div>
     ${ct>1?`<div class="pagination"><button data-a="rankPage" data-v="-1" class="btn subtle" ${!L.rankPage?'disabled':''}>上一页</button>${L.rankPage+1} / ${ct}<button data-a="rankPage" data-v="1" class="btn subtle" ${L.rankPage===ct-1?'disabled':''}>下一页</button></div>`:''}`,
     '<button class="btn" data-a="close">返回</button>','compare-dialog');
}
actions.rankPage=b=>{L.rankPage+=+b.dataset.v;showComparison()};
actions.inspectRank=b=>openCard(b.dataset.v,{...plan(),scheme:'xw',target:35});
actions.pickFive=async()=>{
 const key=++queryRun,t=team();
 const erKey=S.role+'-'+S.team;
 if(L.erKey!==erKey){L.erMin=0;L.erKey=erKey}
 openModal('按配队挑五件','<div class="loadingline"><i class="spinner"></i>检查五个槽位和合鸣组合…</div>');
 const r=await send('recommend',{plan:plan(),mains:S.slotMains,strict:L.strict,erMin:L.erMin});
 if(key!==queryRun||!$('#modal .loadingline'))return;
 const list=r.picks.map((x,i)=>{
   const rec=x&&findRecord(x.uid);
   const [cost]=t.slots[i],label=i===t.lead?'首位 · '+t.first:'槽位 '+(i+1);
   return `<button class="pick-row" ${rec?'data-a="openFit" data-ix="'+i+'" data-v="'+x.uid+'"':'disabled'}>
     ${costBadge(cost)}<span><small>${esc(label)}</small>
     <b>${rec?esc(rec.item.name+' · '+prettyMain(rec.plan.main)):esc((L.strict?[S.slotMains[i]]:t.options[i]).map(prettyMain).join(' / '))}</b></span>
     <span><small>${r.candidates[i]} 件可选${x?.er?'　·　效率 +'+x.er+'%':''}</small><span>${rec?esc(rec.item.set):'缺少可搭配的声骸'}</span></span>
     <strong>${x?fmt(x.score):'—'}</strong>${icon('chev',14)}</button>`;
 }).join('');
 openModal(role().name+' · '+t.name,`<div class="row"><h3>${r.count===5?'五件齐全':'已匹配 '+r.count+' / 5 件'}</h3>
   <span class="muted">${r.count===5?'小维合计 '+fmt(r.total)+' / 250':'保留空位，不补入冲突件'}</span></div>
   <p>${t.parts.map((p,i)=>esc(p.name)+' '+r.counts[i]+'/'+p.count).join('　·　')}</p>
   <div class="pick-options">
     <label class="tick"><input type="checkbox" id="strictMains" ${L.strict?'checked':''}>仅用已选主词条</label>
     <label title="只填五件声骸需补的效率。例如目标 130%，其他来源已有 110%，填 20。">声骸共鸣效率 ≥ <input type="number" id="minER" step=".1" min="0" max="126" value="${r.erMin}"> %</label>
     <button class="btn subtle" data-a="updateER">重新挑选</button>
   </div>
   <details class="pick-stats">
     <summary>${['暴击','暴击伤害','共鸣效率'].map(k=>`<span>${k} <b>+${r.stats[k]||0}%</b></span>`).join('')}<span>全部词条 ${icon('down',13)}</span></summary>
     <div class="maxima">${Object.entries(r.stats).map(([k,v])=>`<div><span>${esc(k.replace(/%$/,''))}</span><b>+${v}${['攻击','生命','防御'].includes(k)?'':'%'}</b></div>`).join('')||'<p>尚未选出声骸</p>'}</div>
     <p>仅合计已选声骸的满级主词条、固定属性与副词条。没有计入角色基础值、武器、合鸣或首位技能。面板效率参考为 ${esc(t.energy)}。例如目标 130%，其他来源合计 110%，上方填 20。</p>
   </details>
   ${r.erMissing>0?`<p class="caution-text">共鸣效率还差 ${r.erMissing}%。已优先凑齐槽位，并展示能提供最多效率的组合。</p>`:''}
   <div class="import-list pick-list">${list}</div>
   <p>按小维单件评分统一重评。先凑齐五件和首位，再满足效率下限，最后比较总分。每种声骸限一件，须有五条副词条、名称与合鸣。</p>
   ${r.unverified?`<p class="caution-text">有 ${r.unverified} 种名称未收录于图鉴，按录入信息匹配，请核对。</p>`:''}
   ${r.inferred?`<p class="caution-text">候选中有 ${r.inferred} 种声骸的 COST 由图鉴类别推算，请在游戏内核对。</p>`:''}
   <p>${Object.entries(r.skipped).map(([k,n])=>esc(k)+' '+n).join('　·　')}</p>`,
   '<button class="btn" data-a="close">返回声骸库</button>','compare-dialog');
};
actions.updateER=()=>{
 const el=$('#minER');
 if(!el)return;
 if(el.validity.badInput||!el.checkValidity()){
   flash('请填写 0 至 126 之间的数，最多一位小数。只计算声骸本身提供的共鸣效率。',true);
   el.focus();return;
 }
 L.erMin=+el.value;L.strict=$('#strictMains').checked;
 return actions.pickFive();
};
changes.strictMains=()=>actions.updateER();
$('#modal').addEventListener('keydown',e=>{
 if(e.target.id==='minER'&&e.key==='Enter'&&!e.isComposing){
   e.preventDefault();Promise.resolve(actions.updateER()).catch(report);
 }
});
actions.openFit=b=>{
 const c=findRecord(b.dataset.v);if(!c)return;
 openCard(c.uid,{...plan(),slot:+b.dataset.ix,cost:c.plan.cost,main:c.plan.main,scheme:'xw',target:35});
};

