'use strict';
const G={uid:'',role:'',team:0,name:'',uids:[],data:null,mode:'new'};
const groupById=uid=>D.groups.find(g=>g.uid===uid);
const groupRole=()=>byId[G.role]||role();
const groupTeam=()=>D.plans[G.role]?.teams[G.team]||team();
const groupReq=()=>({uid:G.uid,name:G.name,role:G.role,team:G.team,uids:G.uids});
function resetGroup(){Object.assign(G,{uid:'',role:S.role,team:S.team,name:role().name+' · 新组合',uids:[],data:null,mode:'new'})}
function groupBack(){return '<button class="btn subtle" data-a="groupBack">返回组合</button>'}
function groupEntry(rec,score){
 const a=rec.item,p=rec.plan;
 return `<div class="group-piece"><span class="group-order">${G.uids.indexOf(rec.uid)+1}</span>${costBadge(p.cost)}<span class="group-piece-info"><b>${esc(a.name||'未命名声骸')}</b><small>${p.cost}C · ${esc(prettyMain(p.main))} · ${esc(a.set||'未填合鸣')}</small></span>${ownerBadge(a)}<strong>${score==null?'—':fmt(score)}</strong><button class="icon-btn" data-a="groupLead" data-v="${rec.uid}" title="设为首位">${icon('star',15)}</button><button class="icon-btn" data-a="groupRemove" data-v="${rec.uid}" title="移除">${icon('x',15)}</button><button class="btn subtle" data-a="groupReplace" data-v="${rec.uid}">换件</button></div>`
}
function paintGroup(data){
 G.data=data;
 const scores=new Map(data.picks.map(x=>[x.uid,x.score])),rows=G.uids.map(findRecord).filter(Boolean);
 const t=groupTeam(),warning=data.warnings?.length?`<div class="notice caution">${data.warnings.map(esc).join('。')}。</div>`:'';
 $('#main').innerHTML=`<div class="wrap group-page"><div class="section-head"><div><h2>${G.mode==='new'?'新建':'编辑'}我的组合</h2><p class="muted">${esc(groupRole().name)} · ${esc(t.name)} · ${G.uids.length} / 5 件</p></div><div class="action-row"><button class="btn" data-a="groupChoose">从声骸库选件</button><button class="btn prime" data-a="groupSave">${G.mode==='new'?'保存组合':'更新组合'}</button></div></div><div class="group-fields panel"><label>组合名称<input id="groupName" maxlength="40" value="${esc(G.name)}" placeholder="如主号 · 深塔"></label><button class="role-select" data-a="groupRole">${avatar(groupRole())}<span>${esc(groupRole().name)}</span>${icon('swap',14)}</button><select id="groupTeam">${D.plans[G.role].teams.map((x,i)=>option(i,x.name,G.team)).join('')}</select></div>${warning}<div class="group-metrics panel"><span>小维${G.uids.length===5?'合计':'已选小计'} <b>${data.total==null?'—':fmt(data.total)}</b></span><span>均分 <b>${data.average==null?'—':fmt(data.average)}</b></span><span>已重评 <b>${data.scored} / ${data.count}</b></span><span>COST <b>${data.cost}</b></span><span>共鸣效率 <b>+${data.stats?.['共鸣效率']||0}%</b></span></div><div class="group-list">${rows.length?rows.map(r=>groupEntry(r,scores.get(r.uid))).join(''):`<div class="empty"><h3>先从声骸库勾选几件</h3><p>少于五件也能保存，删除单件后组合会保留空位。</p></div>`}</div><p class="page-note">组合只保存声骸编号和角色方案。打开时会按最新词条重新评分，替换一件不需要重新截图其他四件。</p></div>`;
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
actions.groupLead=async b=>{const i=G.uids.indexOf(b.dataset.v);if(i>0){G.uids.splice(i,1);paintGroup(await send('groupScore',groupReq()))}};
actions.groupChoose=()=>show('library');
actions.groupReplace=b=>openGroupPicker(b.dataset.v);
function openGroupPicker(remove=''){
 const list=D.library.filter(c=>!G.uids.includes(c.uid)||c.uid===remove);
 openModal('从声骸库换件','<p>选择一件后会替换当前行，其他已选声骸保持不变。</p><div class="group-picker">'+list.map(c=>`<button class="import-item" data-a="pickGroupPiece" data-v="${c.uid}" data-r="${remove}">${costBadge(c.plan.cost)}<span><b>${esc(c.item.name||'未命名')}</b><small>${esc(prettyMain(c.plan.main))} · ${esc(c.item.set||'未填合鸣')}</small></span>${ownerBadge(c)}<strong>${fmt(c.xwScore??c.item.score)}</strong></button>`).join('')+'</div>','<button class="btn" data-a="close">取消</button>','compare-dialog');
}
actions.pickGroupPiece=async b=>{const i=G.uids.indexOf(b.dataset.r);if(i>=0)G.uids[i]=b.dataset.v;else if(G.uids.length<5)G.uids.push(b.dataset.v);closeModal();paintGroup(await send('groupScore',groupReq()))};
views.groups=()=>{$('#main').innerHTML=`<div class="wrap"><div class="section-head"><div><h2>我的组合 <em>${D.groups.length}</em></h2><p>保存的五件方案，随时替换单件再重算。</p></div><button class="btn prime" data-a="newGroup">新建组合</button></div><div class="group-grid">${D.groups.map(g=>`<article class="group-card panel"><div class="group-card-head"><div class="mini">${avatar(byId[g.role])}</div><div><h3>${esc(g.name)}</h3><p>${esc(byId[g.role].name)} · ${esc(D.plans[g.role].teams[g.team].name)} · ${g.uids.length} / 5 件</p></div></div><div class="action-row"><button class="btn" data-a="openGroup" data-v="${g.uid}">打开并重算</button><button class="danger" data-a="deleteGroup" data-v="${g.uid}">删除组合</button></div></article>`).join('')||`<div class="empty"><h3>还没有保存的组合</h3><p>在声骸库勾选几件，点「组合评分」即可保存。</p></div>`}</div></div>`};
actions.deleteGroup=async b=>{const g=groupById(b.dataset.v);if(!g)return;if(!confirm('删除组合「'+g.name+'」？只删除方案，声骸仍保留在库中。'))return;D.groups=await send('deleteGroup',{uid:g.uid});views.groups();flash('组合已删除')};

