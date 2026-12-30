'use strict';
const G={uid:'',role:'',team:0,name:'',uids:[],data:null,mode:'new'};
const groupById=uid=>D.groups.find(g=>g.uid===uid);
const groupRole=()=>byId[G.role]||role();
const groupTeam=()=>D.plans[G.role]?.teams[G.team]||team();
const groupReq=()=>({uid:G.uid,name:G.name,role:G.role,team:G.team,uids:G.uids});
function resetGroup(){Object.assign(G,{uid:'',role:S.role,team:S.team,name:role().name+' · 新组合',uids:[],data:null,mode:'new'})}
function groupBack(){return '<button class="btn subtle" data-a="groupBack">返回组合</button>'}
function groupEntry(rec,score,idx){
 const a=rec.item,p=rec.plan;
 return `<div class="group-piece${idx===0?' is-lead':''}">
  <span class="group-order">${idx===0?'首位':'0'+(idx+1)}</span>
  ${costBadge(p.cost)}
  <span class="group-piece-info"><b>${esc(a.name||'未命名声骸')}</b><small>${p.cost}C · ${esc(prettyMain(p.main))} · ${esc(a.set||'未填合鸣')}</small></span>
  ${ownerBadge(a)}
  <strong>${score==null?'—':fmt(score)}</strong>
  <span class="group-actions">
   <button class="icon-btn${idx===0?' gold':''}" data-a="groupLead" data-v="${rec.uid}" title="${idx===0?'当前为首位':'设为首位'}" ${idx===0?'disabled':''}>${icon('star',15)}</button>
   <button class="btn subtle" data-a="groupReplace" data-v="${rec.uid}">换件</button>
   <button class="icon-btn" data-a="groupRemove" data-v="${rec.uid}" title="移出组合">${icon('x',15)}</button>
  </span>
 </div>`;
}
function paintGroup(data){
 G.data=data;
 const scores=new Map(data.picks.map(x=>[x.uid,x.score])),rows=G.uids.map(findRecord).filter(Boolean);
 const t=groupTeam(),warning=data.warnings?.length?`<div class="notice caution">${data.warnings.map(esc).join('。')}。</div>`:'';
 $('#main').innerHTML=`<div class="wrap group-page">
  <div class="section-head">
   <div><h2>${G.mode==='new'?'新建':'编辑'}组合</h2><small>${esc(groupRole().name)} · ${esc(t.name)} · ${G.uids.length} / 5 件</small></div>
   <div class="action-row">
    <button class="btn" data-a="groupList">返回列表</button>
    ${G.uids.length<5?'<button class="btn" data-a="groupAdd">'+icon('plus',14)+'添一件</button>':''}
    <button class="btn prime" data-a="groupSave">${icon('check',15)}${G.mode==='new'?'保存组合':'更新组合'}</button>
   </div>
  </div>
  <div class="group-fields panel">
   <label>组合名称<input id="groupName" maxlength="40" value="${esc(G.name)}" placeholder="如：主号 · 深塔"></label>
   <label>评分角色<button class="role-select" data-a="groupRole">${avatar(groupRole())}<span>${esc(groupRole().name)}</span>${icon('swap',14)}</button></label>
   <label>参考配队<select id="groupTeam">${D.plans[G.role].teams.map((x,i)=>option(i,x.name,G.team)).join('')}</select></label>
  </div>
  ${warning}
  <div class="group-metrics panel">
   <div><small>小维${G.uids.length===5?'五件合计':'已选小计'}</small><b>${data.total==null?'—':fmt(data.total)}</b></div>
   <div><small>单件均分</small><b>${data.average==null?'—':fmt(data.average)}</b></div>
   <div><small>已重评</small><b>${data.scored} / ${data.count}</b></div>
   <div><small>总 COST</small><b>${data.cost}</b></div>
   <div><small>声骸共鸣效率</small><b>+${data.stats?.['共鸣效率']||0}%</b></div>
  </div>
  <div class="group-list">${rows.length?rows.map((r,idx)=>groupEntry(r,scores.get(r.uid),idx)).join(''):`<div class="empty panel"><h3>还没有添加声骸</h3><p>点上方「添一件」直接从声骸库挑选，或回到声骸库勾选 1–5 件后点「组合评分」。少于五件也能先保存。</p><button class="btn prime" data-a="groupAdd">${icon('plus',15)}从声骸库选件</button></div>`}</div>
  <p class="page-note">${icon('info',14)}组合只记录声骸编号与角色方案。刷出新件后直接点「换件」即可重算整套分数，不需要重截另外四件。</p>
 </div>`;
}
async function openGroup(uid){
 const g=groupById(uid);if(!g)return;
 Object.assign(G,{uid:g.uid,role:g.role,team:g.team,name:g.name,uids:g.uids.slice(),mode:'edit'});
 try{paintGroup(await send('groupScore',groupReq()))}catch(e){flash(errorText(e),true)}
}
async function openNewGroup(ids=[]){resetGroup();G.uids=[...new Set(ids)].filter(findRecord).slice(0,5);paintGroup(await send('groupScore',groupReq()))}
actions.groupList=()=>show('groups');actions.groupBack=()=>show('groups');actions.openGroup=b=>openGroup(b.dataset.v);actions.newGroup=()=>openNewGroup();actions.batchToGroup=b=>openNewGroup(b.dataset.v.split(','));
actions.savedToGroup=()=>openNewGroup([J.uid]);actions.groupRole=()=>pickFace('group',G.role);
function setGroupRole(v){G.role=v;G.team=D.prefs.teams?.[v]||0;closeModal();send('groupScore',groupReq()).then(paintGroup).catch(e=>flash(errorText(e),true))}
changes.groupTeam=el=>{G.team=+el.value;send('groupScore',groupReq()).then(paintGroup).catch(e=>flash(errorText(e),true))};
actions.groupSave=async()=>{G.name=$('#groupName')?.value.trim()||G.name;if(!G.uids.length)return flash('请先选择声骸',true);try{const g=await send('saveGroup',groupReq());if(G.mode==='new'){G.uid=g.uid;G.mode='edit';D.groups.unshift(g)}else D.groups=D.groups.map(x=>x.uid===g.uid?g:x);show('groups');flash('组合已保存')}catch(e){flash(errorText(e),true)}};
actions.groupRemove=async b=>{G.uids=G.uids.filter(x=>x!==b.dataset.v);paintGroup(await send('groupScore',groupReq()))};
actions.groupLead=async b=>{
 const i=G.uids.indexOf(b.dataset.v);
 if(i>0){const [id]=G.uids.splice(i,1);G.uids.unshift(id);paintGroup(await send('groupScore',groupReq()))}
};
actions.groupChoose=()=>show('library');
actions.groupAdd=()=>openGroupPicker('');
actions.groupReplace=b=>openGroupPicker(b.dataset.v);
function openGroupPicker(remove=''){
 const list=D.library.filter(c=>!G.uids.includes(c.uid)||c.uid===remove);
 openModal(remove?'从声骸库换件':'从声骸库添加声骸',
  list.length?`<p>${remove?'选一件新声骸替换当前行，其余声骸保持不变。':'点选一件加入当前组合（最多 5 件）。'}</p><div class="group-picker">`+list.map(c=>`<button class="import-item" data-a="pickGroupPiece" data-v="${c.uid}" data-r="${remove}">${costBadge(c.plan.cost)}<span><b>${esc(c.item.name||'未命名')}</b><small>${esc(prettyMain(c.plan.main))} · ${esc(c.item.set||'未填合鸣')}</small></span>${ownerBadge(c.item)}<strong>${fmt(c.xwScore??c.item.score)}</strong></button>`).join('')+'</div>':'<p>声骸库里暂时没有其他可选声骸，请先去评分页保存几件。</p>',
  '<button class="btn" data-a="close">取消</button>','compare-dialog');
}
actions.pickGroupPiece=async b=>{const i=G.uids.indexOf(b.dataset.r);if(i>=0)G.uids[i]=b.dataset.v;else if(G.uids.length<5)G.uids.push(b.dataset.v);closeModal();paintGroup(await send('groupScore',groupReq()))};
views.groups=()=>{
 $('#main').innerHTML=`<div class="wrap">
  <div class="section-head">
   <div><h2>我的组合 <em>${D.groups.length}</em></h2><small>保存常用五件方案，刷出新声骸时单件替换即可重算</small></div>
   <div class="action-row">
    <button class="btn" data-a="view" data-v="library">${icon('library',15)}返回声骸库</button>
    <button class="btn prime" data-a="newGroup">${icon('plus',15)}新建组合</button>
   </div>
  </div>
  <div class="group-grid">${D.groups.map(g=>`<article class="group-card panel">
   <div class="group-card-head"><div class="mini" style="--el:${elements[byId[g.role].element]}">${avatar(byId[g.role])}</div>
    <div><h3>${esc(g.name)}</h3><p>${esc(byId[g.role].name)} · ${esc(D.plans[g.role].teams[g.team].name)} · ${g.uids.length} / 5 件</p></div>
   </div>
   <div class="action-row"><button class="btn prime" data-a="openGroup" data-v="${g.uid}">打开并重算</button><button class="btn subtle" data-a="deleteGroup" data-v="${g.uid}">删除</button></div>
  </article>`).join('')||`<div class="empty panel">
   <div class="echo-symbol">${icon('layers',34)}</div>
   <h3>还没有保存的组合</h3>
   <p>把角色正在穿的 5 件声骸存成一个组合。以后只换了 1 件新声骸，打开组合点「换件」就能重算整套小维总分，不用把另外 4 件重新截图。</p>
   <div class="empty-actions"><button class="btn prime" data-a="newGroup">${icon('plus',15)}新建组合</button><button class="btn" data-a="view" data-v="library">去声骸库勾选</button></div>
  </div>`}</div>
 </div>`;
};
actions.deleteGroup=b=>{
 const g=groupById(b.dataset.v);if(!g)return;
 openModal('删除组合？',`<p>确定删除组合「<b>${esc(g.name)}</b>」吗？只会删除组合方案，里面的单件声骸仍保留在声骸库中。</p>`,
  closeButton+`<button class="danger" data-a="doDeleteGroup" data-v="${g.uid}">确认删除</button>`);
};
actions.doDeleteGroup=async b=>{
 const uid=b.dataset.v;b.disabled=true;
 try{D.groups=await send('deleteGroup',{uid});closeModal();views.groups();flash('组合已删除')}
 finally{b.disabled=false}
};
