'use strict';
// The score editor keeps the actual item, while role and team can be changed.
function scoreFaces(){
 const grid=$('#faceGrid');
 const q=cleanName($('#faceQuery').value);
 const ids=grid.dataset.mode==='filter'?new Set(D.library.map(r=>r.plan.role)):null;
 const all=D.roles.filter(c=>(!ids||ids.has(c.id))&&[c.name,c.element,c.weapon,...c.aliases].some(x=>cleanName(x).includes(q)));
 all.sort((a,b)=>Number(S.starred.includes(b.id))-Number(S.starred.includes(a.id)));
 grid.innerHTML=all.length?all.map(c=>`<button class="fit-face ${grid.dataset.current===c.id?'chosen':''}" data-a="facePick" data-v="${c.id}" style="--el:${elements[c.element]}">
 ${avatar(c,true)}<span><b>${esc(c.name)}</b><small>${icon(c.element,13)} ${c.element} · ${c.weapon}</small></span>${S.starred.includes(c.id)?'<i>★</i>':''}</button>`).join(''):'<p>没有匹配的角色。</p>';
}
function pickFace(mode='score',current=S.role,uid=''){
 const title={score:'选择评分角色',record:'选择重评角色',filter:'按库中角色筛选',group:'选择组合的评分角色'}[mode];
 openModal(title,`<div class="searchbox">${icon('search')}<input type="search" placeholder="输入中文、拼音或别名，收藏角色排在前面" id="faceQuery"></div><div id="faceGrid" data-mode="${mode}" data-current="${esc(current)}" data-uid="${esc(uid)}"></div>`,
   mode==='filter'?'<button class="btn" data-a="facePick" data-v="">显示全部角色</button>':mode==='group'?groupBack():'','compare-dialog');
 scoreFaces();$('#faceQuery').focus();
}
actions.scoreRole=()=>pickFace();
inputs.faceQuery=scoreFaces;
actions.facePick=b=>{
 const value=b.dataset.v,{mode,uid}=$('#faceGrid').dataset;
 if(mode==='group')return setGroupRole(value);
 if(mode==='record')return rescoreDialog(uid,value);
 closeModal();
 if(mode==='filter'){L.role=value;L.page=0;views.library();return}
 if(value!==S.role)changes.sRole({value});
};
$('#modal').addEventListener('keydown',e=>{
 if(e.target.id==='faceQuery'&&e.key==='Enter'&&!e.isComposing&&$$('.fit-face').length===1){
   e.preventDefault();$('.fit-face').click();
 }
});

let fitResult=null;
$('#modal').addEventListener('close',()=>{if(!$('#modal').open)fitResult=null});
actions.suitable=async b=>{
 const uid=b.dataset.v||'',src=uid?findRecord(uid):{item:J.item,plan:plan()};
 if(!src||!src.item.rows.length||(!uid&&J.pending))return;
 const serial=++queryRun;
 openModal('这件适合谁？','<div class="loadingline" id="fitLoading"><i class="spinner"></i>正在核对角色、配队与槽位…</div>');
 try{
    const result=await send('suitable',cardRequest(src));
    if(serial!==queryRun||!$('#modal').open||!$('#fitLoading'))return;
    fitResult={...result,src:cardRequest(src),uid};
    paintFit();
 }catch(e){
    if(serial===queryRun&&$('#modal').open&&$('#fitLoading'))openModal('请先核对信息',`<p class="notice caution">${esc(errorText(e))}</p>`);
 }
};
function paintFit(){
 const {src,groups,count,known,setKnown}=fitResult;
 const {item:a,plan:p}=src;
 const warnings=[];
 if(!known)warnings.push(a.name?'图鉴未收录该名称，按录入信息筛选':'名称未填，首位物种待核对');
 if(fitResult.inferred)warnings.push('该物种的 COST 由图鉴类别推算，请在游戏内核对');
 if(!setKnown)warnings.push('合鸣未填，需核对实际套装');
 if(a.rows.length<5)warnings.push('当前仅有 '+a.rows.length+' 条，分数会随强化变化');
 const choices=groups.map((g,i)=>{
    const c=byId[g.role];
    return `<div class="fit-group"><div style="--el:${elements[c.element]}">${avatar(c,true)}<b>${esc(c.name)}</b></div>
    <div class="fit-choices">${g.choices.map((x,j)=>{
        const t=D.plans[g.role].teams[x.plan.team],teamNames=t.members.filter(id=>id!==c.id).map(id=>byId[id].name).join(' + ');
        const slot=x.lead?'首位 · '+t.first:'槽位 '+x.slots.filter(n=>n!==t.lead).map(n=>n+1).join(' / ');
        return `<button data-a="openSuitable" data-v="${i}" data-ix="${j}">
           <span><b>${esc(t.name)} <small>${esc(teamNames)}</small></b>
              <small>${esc(t.set)}　·　${esc(slot)}　·　${x.preferred?'首选主词条':'可替换主词条'}${t.inferred?'　·　机制推导':''}</small></span>
           <strong>${fmt(x.score)} <small>/ 50</small></strong>${icon('chev',14)}</button>`;
    }).join('')}</div></div>`;
 }).join('');
 openModal('这件适合谁？',`<h3>${esc(a.name||'未命名声骸')}　${p.cost}C · ${esc(prettyMain(p.main))}　${esc(a.set||'合鸣未填写')}</h3>
    <p>${esc(summary(a.rows))}</p>
    ${warnings.length?`<div class="notice caution">${esc(warnings.join('。'))}。</div>`:''}
    <p>${groups.length} 个角色形态，${count} 套配队。按小维单件评分重算，按各角色最高分排列。点击方案可查看评分副本。</p>
    <div class="fit-list">${choices||'<p class="notice">暂未找到符合条件的配队。请先检查名称、主词条与合鸣。过渡配装仍可单独评分。</p>'}</div>`,
    '<button class="btn" data-a="close">返回</button>','compare-dialog');
}
actions.openSuitable=b=>{
 const {groups,uid}=fitResult;
 const p=groups[+b.dataset.v].choices[+b.dataset.ix].plan;
 if(uid)return openCard(uid,p);
 if(!J.item.role)J.item.role=role().name;
 J.uid='';J.saved=false;
 loadPlan(p);J.item.cost=p.cost;J.item.main=p.main;
 cacheDraft();remember();closeModal();views.score();
 flash('已按'+role().name+'的「'+team().name+'」重评，保存将新增一件');
};
