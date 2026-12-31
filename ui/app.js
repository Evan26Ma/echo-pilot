'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const esc=v=>String(v??'').replace(/[<>&"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
const art=p=>'https://art.pilot.local/'+String(p||'').replace(/^art\//,'');
const fmt=(v,n=2)=>v==null?'—':Number(v).toFixed(n);
const pct=v=>v>0&&v<.0001?'< 0.01%':fmt(v*100,2)+'%';
const prettyMain=m=>['生命','攻击','防御'].includes(m)?m+'%':String(m||'').replace('伤害加成','伤害').replace('治疗效果加成','治疗加成');
const statName=i=>D.stats[i].name.replace('百分比','%').replace(/^攻击$/,'固定攻击').replace(/^生命$/,'固定生命').replace(/^防御$/,'固定防御').replace('伤害加成','伤害');
const val=(i,v)=>[5,6,7].includes(i)?String(v):v/10+'%';
const summary=rows=>rows.map(([i,v])=>statName(i)+' '+val(i,v)).join('  ·  ');
const option=(k,v,selected)=>`<option value="${esc(k)}" ${String(k)===String(selected)?'selected':''}>${esc(v)}</option>`;
const choices=(obj,current)=>Object.entries(obj).map(([id,n])=>option(id,n,current)).join('');
const actions={},changes={},inputs={},views={},pending=new Map(),issues=[];
let rid=0, D, byId, sets, toastId, prefTimer;
const S={view:'guide',role:'1213',team:0,slot:0,cost:4,main:'暴击',scheme:'xw',target:35,objective:'tuner',
         q:'',element:'',starOnly:false,starred:[],male:false,teams:{},slotMains:[],busy:'',running:false,
         windowTarget:'local'};
const windowTargets={
  local:{label:'本地鸣潮',detail:'本地客户端 · 可按现有安全流程强化'},
  cloud:{label:'云·鸣潮（只读）',detail:'云端画面 · 仅截图评分，不发送输入'}
};
const windowTargetOptions=(current=S.windowTarget)=>Object.entries(windowTargets)
  .map(([key,value])=>option(key,value.label,key===current)).join('');
const windowTargetLabel=()=>windowTargets[S.windowTarget]?.label||windowTargets.local.label;
const elements={冷凝:'#6fc4f5',热熔:'#f57b62',导电:'#b78bfa',气动:'#5fd4b2',衍射:'#eed078',湮灭:'#e579a8'};
const objectives={tuner:'省调谐器',tube:'省密音筒',base:'省胚子',mix:'综合消耗'};
const paths={
 guide:'M4 19v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2M10 9a3.5 3.5 0 1 0-.01 0M17 4.3a3.5 3.5 0 0 1 0 6.5M18 14q3 0 3 5',
 score:'M3 14a9 9 0 1 1 18 0v4H3zM12 14l5-6M7 10h.1M12 7h.1M17 13h.1',
 library:'M3 6l9-4 9 4-9 4zM3 11l9 4 9-4M3 16l9 4 9-4',
 layers:'M12 2L2 7l10 5 10-5zM2 17l10 5 10-5M2 12l10 5 10-5',
 auto:'M8 5v14l11-7zM4 5v14',
 search:'M16 16l5 5M10.5 18a7.5 7.5 0 1 0-.01 0',
 star:'M12 2l3 6.4 7 .9-5.1 5L18 21l-6-3.2L6 21l1.1-6.7L2 9.3l7-.9z',
 arrow:'M4 12h16m-6-6 6 6-6 6',chev:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',
 health:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8.5 11l2.5 2.5 5-5',
 info:'M12 21a9 9 0 1 1 .01 0M12 11v5m0-9v.2',
 swap:'M4 8h16l-4-4M20 16H4l4 4',x:'M6 6l12 12M6 18L18 6',
 plus:'M4 12h16M12 4v16',minus:'M5 12h14',lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
 pic:'M3 4h18v16H3zM3 16l5-5 5 5 3-3 5 5M16 9a1.25 1.25 0 1 1 .1 0',
 scan:'M3 8V4h5m8 0h5v4m0 8v4h-5M8 20H3v-4M2 12h20',
 import:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
 export:'M12 15V3m-5 5 5-5 5 5M4 16v4h16v-4',
 pen:'M4 15l12-12 5 5L9 20H4zM14 5l5 5',
 bin:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 check:'M4 12l5 5L20 6',clock:'M12 21a9 9 0 1 1 .01 0M12 7v5l4 3',
 bars:'M4 19v-5m5 5V8m6 11V4m5 15v-8',spark:'M12 2q0 10 10 10-10 0-10 10 0-10-10-10Q12 12 12 2',
 stop:'M5 5h14v14H5z',undo:'M9 4L3 10l6 6M3 10h11a6 6 0 0 1 0 12',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',list:'M4 6h16M4 12h16M4 18h16',
 compass:'M12 21a9 9 0 1 1 .01 0M16.2 7.8l-2.1 6.3-6.3 2.1 2.1-6.3z',
 冷凝:'M12 2v20M4 7l16 10M4 17L20 7M9 4l3 3 3-3M9 20l3-3 3 3',
 热熔:'M12 2c2 6-4 6-4 10-2-1-2-2-2-3-6 15 16 17 13 4-1-4-3-7-7-11zM12 13q-5 5 0 8 5-3 0-8',
 导电:'M14 2L4 14h7l-1 8 10-13h-7z',
 气动:'M2 10h11a3 3 0 1 0-3-3M4 14h14a3 3 0 1 0-3-3M6 17h5a2 2 0 1 1-2 2',
 衍射:'M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3zM4 4l2 2M18 6l2-2M6 18l-2 2M18 18l2 2',
 湮灭:'M20 15A9 9 0 1 1 10 3 9 9 0 0 0 20 15zM18 3v7m-3-3.5h6'
};
const icon=(key,px=17)=>`<svg aria-hidden="true" style="width:${px}px;height:${px}px" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]||paths.spark}"/></svg>`;
const logo=`<svg class="logo" aria-hidden="true" viewBox="0 0 48 48" fill="none" stroke="currentColor"><path d="m5 17 19-12 19 12M5 31l19 12 19-12" stroke-width="2.2"/><path d="M2 24h9l4-6 5 15 7-22 4 19 4-6h11" stroke-width="3" stroke-linejoin="round"/></svg>`;
const navs={guide:'角色配装',score:'声骸评分',library:'声骸库',auto:'后台强化'};
const role=()=>byId[S.role], teams=()=>D.plans[S.role].teams, team=()=>teams()[S.team];
const plan=()=>Object.fromEntries(['role','team','slot','cost','main','scheme','target','objective'].map(k=>[k,S[k]]));
const avatar=(c,lazy=false)=>`<img alt="${esc(c.name)}" ${lazy?'loading="lazy"':''} draggable="false" src="${art(S.male&&c.maleAvatar||c.avatar)}">`;
const costBadge=k=>`<b class="cost c${k}">${k}<small>C</small></b>`;
const mainKey=(c,m)=>['攻击','生命','防御'].includes(m)?m+'%':c===3&&m.endsWith('伤害加成')?'属性伤害加成':m;
const mainMax=(c,m)=>D.rolls[c]?.[mainKey(c,m)]+'%';
function send(op,data={}){
  return new Promise((resolve,reject)=>{
    const id=++rid;
    pending.set(id,{resolve,reject});
    try{chrome.webview.postMessage({id,op,data})}catch(e){pending.delete(id);reject(e)}
  });
}
function errorText(e){return e?.message||String(e)}
function report(e){issues.push(errorText(e));flash(errorText(e),true)}
window.addEventListener('error',e=>{if(e.message)report(e.message)});
window.addEventListener('unhandledrejection',e=>report(e.reason));
chrome.webview.addEventListener('message',({data})=>{
  let m=typeof data==='string'?JSON.parse(data):data;
  if(m.event==='progress'){progress(m);return}
  let req=pending.get(m.id);if(!req)return;
  pending.delete(m.id);if(m.error)req.reject(new Error(m.error));else req.resolve(m.data);
});
function flash(msg,bad=false,extra='',delay=3500){
  if($('#modal').open&&bad){
    let warn=$('#dialogError');
    if(!warn){warn=document.createElement('div');warn.id='dialogError';warn.className='notice caution';$('#modal .dialog-head').after(warn)}
    warn.textContent=msg;
    return;
  }
  const el=$('#toast');clearTimeout(toastId);
  el.innerHTML=icon(bad?'info':'check')+'<span>'+esc(msg)+'</span>'+extra;
  el.className='show'+(bad?' warn':'');
  toastId=setTimeout(()=>el.className='',delay);
}
function openModal(title,body,footer='',style=''){
  const el=$('#modal');
  el.className=style;
  el.innerHTML=`<header class="dialog-head"><h2 id="dialogTitle">${esc(title)}</h2><button data-a="close" class="icon-btn" aria-label="关闭">${icon('x',20)}</button></header><article>${body}</article>${footer?'<footer>'+footer+'</footer>':''}`;
  if(!el.open)el.showModal();
}
function closeModal(){const m=$('#modal');m.close();m.innerHTML=''}
actions.close=closeModal;
const modelChoices=(p=plan())=>{
  let t=D.plans[p.role].teams[p.team];
  let ms=byId[p.role].models.filter(x=>!x.cost||(x.cost===p.cost&&x.mains.includes(p.main)));
  if(p.role==='1311')ms=ms.filter(x=>!x.title.includes(t.name.includes('同奏')?'电磁模式':'同奏模式'));
  if(p.role==='1210')ms=ms.filter(x=>!x.title.includes(t.name.includes('聚爆')?'震谐模式':'聚爆模式'));
  const local=exactSlot(p,t)>=0?[{key:'team',title:'配队优先级 · 50 分',value:50,target:35}]:[];
  return [{key:'xw',title:'小维单件评分 · 50 分制',value:50,target:35},...local,...ms];
};
const selectedModel=()=>modelChoices().find(m=>m.key===S.scheme)||modelChoices()[0];
function fixModel(reset=false){
  let model=selectedModel();
  if(reset||S.scheme!==model.key||S.target>model.value||S.target<=0){S.scheme=model.key;S.target=model.target}
}
function remember(){
  clearTimeout(prefTimer);
  prefTimer=setTimeout(()=>{if(S.running)return;send('prefs',{plan:plan(),favorites:S.starred,teams:S.teams,male:S.male}).catch(e=>flash(errorText(e),true))},180);
}
function syncSlot(n=S.slot){
  const t=team();S.slot=n;S.cost=t.slots[n][0];S.main=S.slotMains[n]||t.slots[n][1];
  fixModel();
}
function setTeam(i,reset=true){
  S.team=teams()[i]?i:0;S.teams[S.role]=S.team;
  S.slotMains=team().slots.map(x=>x[1]);
  if(reset){S.scheme='xw';S.target=35}
  syncSlot(team().lead||0);
}
function setRole(id){
  if(!byId[id])return;
  S.role=id;setTeam(S.teams[id]||0);remember();
}
function exactSlot(p,t=D.plans[p.role].teams[p.team]){
  if(Number.isInteger(p.slot)&&t.slots[p.slot]?.[0]===p.cost&&t.options[p.slot].includes(p.main))return p.slot;
  return t.slots.findIndex((s,i)=>s[0]===p.cost&&t.options[i].includes(p.main));
}
function loadPlan(p){
  if(!byId[p.role]||!D.plans[p.role]?.teams[p.team]||!D.mains[p.cost]?.includes(p.main))throw new Error('该配装已失效，请重新选择');
  S.role=p.role;setTeam(p.team);
  for(const k of Object.keys(plan()))if(Object.hasOwn(p,k))S[k]=p[k];
  if(!Number.isInteger(S.slot)||S.slot<0||S.slot>=5)S.slot=team().lead;
  const ix=exactSlot(p);
  if(ix>=0){
    if(team().slots[S.slot][0]!==S.cost||!team().options[S.slot].includes(S.main))S.slot=ix;
    S.slotMains[S.slot]=S.main;
  }
  fixModel();
}
function isMatch(){return team().slots[S.slot][0]===S.cost&&team().options[S.slot].includes(S.main)}
function drawHeader(){
  $('#bar').innerHTML=`<div class="brand">${logo}<div class="brand-title">声骸工坊<span class="brand-tag">2.3.0</span></div></div>
    <nav>${Object.entries(navs).map(([k,n])=>`<button data-a="view" data-v="${k}" aria-current="${S.view===k?'page':'false'}" class="${S.view===k?'on':''}">${icon(k,16)}${n}${k==='library'&&D.library.length?'<em>'+D.library.length+'</em>':''}</button>`).join('')}</nav>
    <div class="tail">${S.running?'<button data-a="stop" class="danger">立即停止 · F8</button>':`<button data-a="tour" class="tour-btn" title="手把手带你走一遍主流程">${icon('compass',14)}<span>新手引导</span></button><span class="online"><i></i>本地引擎</span>`}<button class="icon-btn" title="使用说明与来源" data-a="about">${icon('info',17)}</button></div>`;
}
function show(view=S.view){
  if(S.running&&view!=='auto')return flash('结束当前强化后再切换页面，按 F8 可停止',true);
  if(!Object.hasOwn(views,view))return;
  if(S.view==='score'&&view!=='score')parkDraft();
  if(S.view==='auto'&&view!=='auto')invalidate(true);
  S.view=view;drawHeader();const main=$('#main');
  main.className='page '+view;main.scrollTop=0;views[view]();
}
actions.view=b=>{
  const view=b.dataset.v;
  if(view==='score'&&S.view==='guide'&&hasContent()){syncSlot();return enterSlot()}
  show(view);
};
function roleCards(){
  const key=(S.q||'').trim().toLowerCase();
  const matches=D.roles.filter(c=>(!S.starOnly||S.starred.includes(c.id))&&(!S.element||S.element===c.element)
    &&(!key||[c.name,...c.aliases,c.weapon,c.element].some(v=>v.toLowerCase().includes(key))));
  $('#nRoles').textContent=matches.length;
  $('#tiles').innerHTML=matches.length?matches.map(c=>`<button data-a="role" data-v="${c.id}" class="face ${c.id===S.role?'chosen':''}" style="--el:${elements[c.element]}" title="${esc(c.name+' · '+c.element+' · '+c.weapon)}" aria-pressed="${c.id===S.role}">
    <span class="facepic">${avatar(c,true)}<i>${icon(c.element,14)}</i>${S.starred.includes(c.id)?'<b>★</b>':''}</span>
    <span class="facename ${c.name.length>=5?'long':''}">${esc(c.name)}</span></button>`).join(''):
    `<div class="no-results">${S.starOnly?'点击角色名字旁的星标即可收藏':'没有找到匹配的角色'}<button class="link" data-a="resetSearch">查看全部</button></div>`;
}
function roster(){
  $('#roster').innerHTML=`<div class="side-top"><div class="row"><h2>选择角色 <em id="nRoles"></em></h2><button data-a="stars" class="star-toggle ${S.starOnly?'gold':''}" title="只看收藏">${icon('star',16)}收藏</button></div>
    <div class="searchbox">${icon('search')}<input id="query" placeholder="搜索角色、拼音或别名" autocomplete="off" value="${esc(S.q)}"><button class="clear-q" title="清空筛选" data-a="resetSearch">${icon('x',15)}</button></div>
    <div class="filters">${['',...Object.keys(elements)].map(e=>`<button class="${e===S.element?'active':''}" data-a="element" data-v="${e}" title="${e||'全部属性'}" aria-label="${e||'全部属性'}" style="--el:${elements[e]||'#e2d5b5'}">${e?icon(e,18):'全部'}</button>`).join('')}</div></div>
    <div id="tiles"></div><div class="side-bottom"><span>漂泊者形象</span><button class="link" data-a="rover">${icon('swap',15)}${S.male?'男漂泊者':'女漂泊者'}</button></div>`;
  roleCards();
}
function member(c){
  return `<button class="mate" style="--el:${elements[c.element]}" data-a="member" data-v="${c.id}" title="查看${esc(c.name)}的配装"><span>${avatar(c)}</span>${esc(c.name)}</button>`;
}
function effectText(t){
  return t.parts.flatMap(x=>Object.entries(sets[x.name].effects).filter(([n])=>+n<=x.count)
    .map(([n,desc])=>`<div class="effect-line"><b>${n} 件</b><span>${esc(desc)}</span></div>`)).join('');
}
function showGuide(){
  const c=role(),t=team(),fav=S.starred.includes(c.id);
  const current=S.slot;
  const mates=t.members.filter(id=>id!==S.role).map(id=>member(byId[id])).join('<i class="plus">+</i>');
  const subChips=String(t.sub||'').split(/\s*>\s*/).filter(Boolean).map((item,i)=>`<span class="priority-chip ${i===0?'top':''}">${esc(item)}</span>`).join('<i>›</i>');
  $('#details').innerHTML=`<section class="hero" style="--el:${elements[c.element]}">
    <div class="hero-accent"></div><div class="hero-ruler"></div>
    <img class="portrait" decoding="async" alt="${esc(c.name)}立绘" src="${art(S.male&&c.malePortrait||c.portrait)}">
    <div class="heroText">
      <div class="affinity">${icon(c.element,17)} <b>${c.element}</b><i></i>${esc(c.weapon)}<i></i><span class="stars">${'★'.repeat(c.rarity)}</span></div>
      <div class="title-row"><h1 class="${c.name.length>4?'longname':''}">${esc(c.name)}</h1><button class="icon-btn star ${fav?'gold':''}" data-a="favorite" title="${fav?'取消收藏':'收藏角色'}">${icon('star',18)}</button></div>
      <div class="modes">${teams().map((x,i)=>`<button data-a="team" data-v="${i}" class="${i===S.team?'on':''}" title="${esc(x.members.map(k=>byId[k].name).join(' · '))}">${esc(x.name)}</button>`).join('')}</div>
      <div class="mates"><span>推荐队友</span>${mates||'待补充'}</div>
    </div>
    <button class="cite" data-a="details">${esc(t.source)} ${icon('info',14)}</button>
  </section>
  <div class="guide-body">
    <div class="guide-intro"><div class="reason"><h3>${icon('guide',16)}配队思路</h3><p>${esc(t.why)}</p></div>
      <div class="sonata">${t.firstId?`<div class="orb"><img alt="" src="${art('echoes/'+t.firstId+'.webp')}"></div>`:''}
      <div><h3>${esc(t.set.replaceAll('×',' ×'))}</h3><p>首位　<b>${t.firstCost}C</b> ${esc(t.first)}</p>
      <button class="link" data-a="details">合鸣与技能效果 ${icon('chev',13)}</button></div></div></div>
    <div class="loadout-head"><h2>声骸配置 <em>${t.layout}</em></h2>${S.role==='1213'&&S.team===0?'<button class="link" data-a="practice">'+icon('spark',14)+' 用 7 件样例试配 '+icon('chev',13)+'</button>':'<span>选择要评分或强化的槽位</span>'}</div>
    <div class="slots">${t.slots.map(([k],i)=>`<button data-a="slot" data-v="${i}" class="slot c${k} ${i===t.lead?'lead-slot':''} ${current===i&&isMatch()?'chosen':''}" aria-pressed="${current===i&&isMatch()}">
        <div>${costBadge(k)}<span>${i===t.lead?'首位技能':'槽位 '+(i+1)}</span></div>
        <strong>${esc(prettyMain(S.slotMains[i]))}</strong>
        <small>${t.options[i].filter(m=>m!==S.slotMains[i]).map(prettyMain).map(esc).join(' / ')||'满级 '+mainMax(k,S.slotMains[i])}</small>
      </button>`).join('')}</div>
    <div class="priority"><div><small>副词条优先级</small><b class="priority-trail">${subChips||esc(t.sub)}</b></div>
    <div><small>共鸣效率参考</small><b>${esc(t.energy)}</b></div></div>
  </div>
  <div class="guide-actions"><div class="pick-slot">${costBadge(t.slots[current][0])}
    <select id="slotMain" class="minimal" aria-label="主词条选择">${t.options[current].map(m=>option(m,prettyMain(m),S.slotMains[current])).join('')}</select>
    <span class="muted">+25　${mainMax(t.slots[current][0],S.slotMains[current])}</span></div>
    <button class="btn" data-a="toAuto">${icon('auto',15)}后台强化</button><button class="btn prime" data-a="toScore">${icon('score',15)}声骸评分</button>
  </div>`;
}
views.guide=()=>{
  if(!isMatch())syncSlot(team().lead);
  $('#main').innerHTML='<aside id="roster"></aside><div id="details"></div>';
  roster();showGuide();
  $('#tiles .chosen')?.scrollIntoView({block:'nearest'});
};
actions.element=b=>{S.element=b.dataset.v;roster()};
actions.resetSearch=()=>{S.q=S.element='';S.starOnly=false;roster()};
actions.stars=()=>{S.starOnly=!S.starOnly;roster()};
inputs.query=el=>{S.q=el.value;roleCards()};
actions.role=b=>{setRole(b.dataset.v);roleCards();showGuide();$('#details').scrollTop=0};
actions.member=b=>{
  let prev=S.role,group=team().members;
  setRole(b.dataset.v);
  let good=teams().findIndex(t=>group.every(id=>t.members.includes(id)));
  if(good<0)good=teams().findIndex(t=>t.members.includes(prev));
  if(good>=0)setTeam(good);S.q=S.element='';S.starOnly=false;
  remember();show('guide');
  if(good<0)flash('该队友暂无对应队伍攻略，已展示其常用配队');
};
actions.team=b=>{setTeam(+b.dataset.v);remember();showGuide()};
actions.slot=b=>{syncSlot(+b.dataset.v);remember();showGuide()};
changes.slotMain=el=>{S.slotMains[S.slot]=el.value;syncSlot();remember();showGuide()};
actions.favorite=()=>{
  S.starred=S.starred.includes(S.role)?S.starred.filter(id=>id!==S.role):[...S.starred,S.role];
  remember();roleCards();showGuide();
};
actions.rover=()=>{S.male=!S.male;remember();roleCards();showGuide()};
actions.toScore=()=>{syncSlot();enterSlot()};
actions.toAuto=()=>{syncSlot();show('auto')};
actions.details=()=>{
  const t=team();
  openModal(role().name+' · '+t.name,`<div class="full-teams">${t.members.map(k=>member(byId[k]).replace('data-a="member"','disabled')).join('')}</div>
    <p>${esc(t.why)}</p><h3>${esc(t.set)}</h3>${effectText(t)}
    <h3>首位 · ${t.firstCost}C　${esc(t.first)}</h3><p>${esc(t.skill)}</p>
    <h3>${esc(t.layout)} · 主词条</h3><p>${esc(t.mainText||'')}</p>
    <p>副词条　${esc(t.sub)}<br>共鸣效率　${esc(t.energy)}，以自己的武器和技能循环为准。</p>
    <details><summary>${esc(t.source)}与资料来源</summary><p>${t.inferred?'部分建议由套装效果和队友机制推导。':'来自小维公开攻略图的整理。'} 评分权重来自独立的角色快照，分数不直接计算整队伤害。</p>
    ${t.sources.map(x=>`<p class="source-url">${esc(decodeURI(x))}</p>`).join('')}</details>`);
};
actions.about=()=>openModal('声骸工坊 · Echo Pilot 2.3.0',`<h3>常用快捷键</h3>
<p><kbd>Ctrl + V</kbd> 直接粘贴剪贴板截图（支持 Win+Shift+S / 微信 / QQ / 复制的图片文件）在本地识别并评分，在角色配装、声骸评分、声骸库与导入弹窗均可直接触发；在评分页未选中输入框时也支持直接粘贴小维文本或 JSON。<br>
<kbd>Ctrl + U</kbd> 快速选择本地截图文件上传识别。<br>
<kbd>F8</kbd> 后台强化运行中立即停止后续操作。<br>
<kbd>Esc</kbd> 关闭当前弹窗或新手引导。</p>
<h3>选角色，选配队，再选槽位</h3>
<p>头像区支持中文、拼音、外号、武器搜索，点击星标收藏角色。漂泊者的不同属性单独保存队伍。队友头像可以切过去查看搭配。</p>
<h3>如何判断这件声骸</h3><p>小维单件分按角色与 COST 选择基准，满级主词条、固定属性和每条已开副词条分别截断到两位小数后相加。切队会切换适用套装和主词条，通用权重可能不变。局部有对应流派、共鸣链的 Wuwa 预设，可在评分页切换。目标分与资源偏好交给本机 Echo Studio 引擎求解。只有外部分数时会保留原分。</p>
<h3>后台强化仍属实验功能</h3><p>先按页面说明筛选，检查结果与预算后才能手动启动。客户端可能忽略后台消息。使用第三方自动操作存在资源损失及账号风险，请先了解游戏规则。按住 F8 停止后续操作，已提交的操作无法撤回。</p>
<h3>数据与隐私</h3><p>本地资料快照 2026.12.29 · ${D.roles.length} 个角色形态 · ${Object.values(D.plans).reduce((a,v)=>a+v.teams.length,0)} 套配队。工坊不需要登录，导入图片不写入声骸库。方案和评分保存在程序旁的 user 文件夹，可从声骸库导出备份。</p><p>资料来自 XutheringWavesUID、Echo Studio v3.1.0 和 echo-policy。素材与许可见随附说明。非游戏官方产品。</p>`);
document.addEventListener('click',async e=>{
  const b=e.target.closest('button[data-a]');if(!b||b.disabled)return;
  if(S.running&&b.dataset.a!=='stop')return;
  try{await actions[b.dataset.a]?.(b,e)}catch(err){flash(errorText(err),true, '',6500)}
});
for(const [event,handlers] of [['input',inputs],['change',changes]]){
  document.addEventListener(event,async e=>{
    const el=e.target;
    try{await handlers[el.dataset.change||el.id]?.(el,e)}catch(err){flash(errorText(err),true,'',6000)}
  });
}
document.addEventListener('DOMContentLoaded',async()=>{
  try{
    D=await send('bootstrap');
    byId=Object.fromEntries(D.roles.map(c=>[c.id,c]));sets=Object.fromEntries(Object.values(D.sets).map(s=>[s.name,s]));
    $('#echoNames').innerHTML=D.echoes.map(e=>`<option value="${esc(e.name)}">${e.costHint?(e.cost?'':'推算 ')+e.costHint+'C · ':''}${esc(e.sets.join(' / '))}</option>`).join('');
    D.groups=Array.isArray(D.groups)?D.groups:[];S.starred=D.prefs.favorites||[];S.teams=D.prefs.teams||{};S.male=!!D.prefs.male;
    if(D.prefs.plan)loadPlan(D.prefs.plan);else setTeam(0);
    $('#app').innerHTML='<header id="bar"></header><main id="main"></main>';show('guide');
    if(D.notice)flash(D.notice,true,'',8000);
    window.pilotReady=true;
    if(!D.test&&!tourStoreGet())setTimeout(()=>{if(!S.running&&!$('#modal').open)startTour(0)},450);
  }catch(e){$('#app').innerHTML='<div class="startup">载入失败　'+esc(errorText(e))+'</div>';issues.push(errorText(e))}
});
