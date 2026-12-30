'use strict';
const TOUR_KEY='pilot.tour.v1';
const tourSteps=[
 {
  view:'guide',sel:'#roster',
  title:'① 先找你要练的角色',
  body:'左侧支持直接输入中文、拼音首字母（如 sar 找守岸人、anna 找安娜）或按属性筛选，点星标可收藏常用角色。',
  tip:'选中角色后，右侧会立即显示主流配队、首位声骸与共鸣效率参考。'
 },
 {
  view:'guide',sel:'.slots',
  title:'② 点选要养的声骸槽位',
  body:'这五格对应 4C / 3C / 1C 推荐主词条。点中任意一格，再点右下角「声骸评分」或「后台强化」，角色和主词条会自动带过去。',
  tip:'安娜「震谐速切」右上角还提供「7 件样例试配」，无账号也能体验挑五件。'
 },
 {
  view:'score',sel:'.section-head .action-row',
  title:'③ 懒人秘诀：直接贴截图或读窗口',
  body:'评分页不用一个个下拉手填！直接按 Ctrl + V 粘贴游戏截图、点「导入截图」，或用「读取鸣潮窗口」「小维 / JSON 导入」，全部在本机离线识别。',
  tip:'空声骸时左侧只展开 1 行副词条，填完一条再出下一条，更清爽。'
 },
 {
  view:'score',sel:'.panel.analysis',
  title:'④ 一眼看结论：继不继续升？',
  body:'右侧置顶给出当前得分、强化裁决（继续强化 / 达标保留 / 停止投入）与按策略的达标概率。',
  tip:'下方的「评分与策略」和左侧「名称与套装」平时默认折叠，需要调整目标分或权重时再点开。',
  demoAction:true
 },
 {
  view:'library',sel:'.plan-banner .action-row',
  title:'⑤ 存进库后，一键按配队挑五件',
  body:'评分后点「保存到声骸库」留档。攒够几件后，点「按配队挑五件」即可按首位、物种去重、合鸣与共鸣效率下限自动筛出最优五件。',
  tip:'下方工具栏可一键切换「卡片」和「紧凑列表」视图，库存多时更好扫。'
 },
 {
  view:'auto',sel:'#runBox',
  title:'⑥ 后台强化：珍贵材料不动，先 0 消耗试跑',
  body:'左侧锁定保护改副/改主词条珍贵材料，并用「按最多用 / 按至少留」控制密音筒与调谐器硬上限。默认处于冰青「只读安全态」，先点「只读检查」与「只试按一次培养」确认窗口响应。',
  tip:'只有亲自勾选允许消耗常规材料并二次确认预算后才会投入；切回鸣潮或按住 F8 立即停止。'
 }
];
const T={active:false,index:0,origin:'guide',raf:0};
function tourStoreGet(){try{return localStorage.getItem(TOUR_KEY)}catch{return ''}}
function tourStoreSet(){try{localStorage.setItem(TOUR_KEY,'1')}catch{}}

function tourTargetEl(step){
 const el=$(step.sel);
 if(el&&el.getBoundingClientRect().width>0)return el;
 return $('#main');
}

function positionTour(){
 if(!T.active)return;
 const layer=$('#tourLayer'),spot=$('#tourSpot'),card=$('#tourCard');
 if(!layer||!spot||!card)return;
 const step=tourSteps[T.index];
 const target=tourTargetEl(step);
 const r=target.getBoundingClientRect();
 const pad=6,vw=window.innerWidth,vh=window.innerHeight;
 const left=Math.max(4,Math.min(vw-24,r.left-pad));
 const top=Math.max(4,Math.min(vh-24,r.top-pad));
 const right=Math.min(vw-4,r.right+pad);
 const bottom=Math.min(vh-4,r.bottom+pad);
 const width=Math.max(24,right-left);
 const height=Math.max(24,bottom-top);
 spot.style.left=left+'px';
 spot.style.top=top+'px';
 spot.style.width=width+'px';
 spot.style.height=height+'px';

 const cw=card.offsetWidth||348,ch=card.offsetHeight||210,gap=14,m=12;
 const spaces=[
  {side:'right',avail:vw-right-gap-m,x:right+gap,y:top+(height-ch)/2},
  {side:'left',avail:left-gap-m,x:left-gap-cw,y:top+(height-ch)/2},
  {side:'bottom',avail:vh-bottom-gap-m,x:left+(width-cw)/2,y:bottom+gap},
  {side:'top',avail:top-gap-m,x:left+(width-cw)/2,y:top-gap-ch}
 ];
 const fit=spaces.find(s=>(s.side==='right'||s.side==='left'?s.avail>=cw:s.avail>=ch))
   ||spaces.sort((a,b)=>b.avail-a.avail)[0];
 const cx=Math.max(m,Math.min(vw-cw-m,fit.x));
 const cy=Math.max(m,Math.min(vh-ch-m,fit.y));
 card.style.left=Math.round(cx)+'px';
 card.style.top=Math.round(cy)+'px';
}

function renderTourStep(){
 if(!T.active)return;
 const step=tourSteps[T.index];
 if(S.view!==step.view)show(step.view);
 const target=tourTargetEl(step);
 target?.scrollIntoView?.({block:'nearest',inline:'nearest'});
 let layer=$('#tourLayer');
 if(!layer){
  layer=document.createElement('div');
  layer.id='tourLayer';
  layer.setAttribute('role','dialog');
  layer.setAttribute('aria-modal','true');
  layer.setAttribute('aria-label','声骸工坊使用引导');
  document.body.appendChild(layer);
 }
 const dots=tourSteps.map((_,i)=>`<span class="${i===T.index?'on':i<T.index?'done':''}"></span>`).join('');
 const isFirst=T.index===0,isLast=T.index===tourSteps.length-1;
 const canDemo=step.demoAction&&!hasContent();
 layer.innerHTML=`<button type="button" class="tour-blocker" data-a="tourClose" aria-label="关闭引导" tabindex="-1"></button>
  <div class="tour-spot" id="tourSpot"></div>
  <div class="tour-card" id="tourCard">
   <div class="tour-top">
    <span class="tour-badge"><i></i>新手引导 · ${T.index+1} / ${tourSteps.length}</span>
    <div class="tour-dots" aria-hidden="true">${dots}</div>
    <button class="icon-btn" data-a="tourClose" aria-label="关闭引导" title="关闭引导（Esc）">${icon('x',16)}</button>
   </div>
   <h3>${esc(step.title)}</h3>
   <p>${esc(step.body)}</p>
   <div class="tour-tip">${icon('spark',14)}<span>${esc(step.tip)}</span>${canDemo?'<button class="link" data-a="tourDemo">填入示例看看</button>':''}</div>
   <div class="tour-foot">
    <button class="btn subtle" data-a="tourClose">跳过</button>
    <div class="tour-nav">
     ${!isFirst?'<button class="btn subtle" data-a="tourPrev">上一步</button>':''}
     <button class="btn prime" data-a="${isLast?'tourFinish':'tourNext'}">${isLast?'完成引导':'下一步'}</button>
    </div>
   </div>
  </div>`;
 cancelAnimationFrame(T.raf);
 T.raf=requestAnimationFrame(()=>positionTour());
}

function startTour(stepIndex=0){
 if(S.running)return flash('后台强化运行中，请先停止再打开引导',true);
 if($('#modal').open)closeModal();
 T.active=true;
 T.origin=S.view||'guide';
 T.index=Math.max(0,Math.min(tourSteps.length-1,stepIndex));
 renderTourStep();
}

function stopTour(restoreOrigin=false){
 if(!T.active)return;
 T.active=false;
 cancelAnimationFrame(T.raf);
 $('#tourLayer')?.remove();
 tourStoreSet();
 if(restoreOrigin&&S.view!==T.origin&&!S.running)show(T.origin);
}

actions.tour=()=>startTour(0);
actions.tourClose=()=>stopTour(true);
actions.tourFinish=()=>stopTour(true);
actions.tourPrev=()=>{if(T.active&&T.index>0){--T.index;renderTourStep()}};
actions.tourNext=()=>{if(T.active&&T.index<tourSteps.length-1){++T.index;renderTourStep()}};
actions.tourDemo=()=>{
 if(!T.active)return;
 useDemo(0);
 setTimeout(()=>{if(T.active)renderTourStep()},240);
};

window.addEventListener('resize',()=>{if(T.active)positionTour()});
document.addEventListener('keydown',e=>{
 if(!T.active)return;
 if(e.key==='Escape'){e.preventDefault();stopTour(true)}
 else if(e.key==='ArrowRight'){e.preventDefault();if(T.index<tourSteps.length-1)actions.tourNext();else actions.tourFinish()}
 else if(e.key==='ArrowLeft'){e.preventDefault();actions.tourPrev()}
});
