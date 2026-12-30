'use strict';
const TOUR_KEY='pilot.tour.v2';
const tourSteps=[
 {
  view:'guide',sel:'#roster',short:'找角色',
  title:'① 找角色：搜名字、拼音或外号',
  body:'左侧收录全部 63 个角色形态。可以直接输入中文、拼音首字母（例如 sar 找守岸人、anna 找安娜）或武器名，也可按顶部属性筛选、点星标收藏，左下角切换男女漂泊者。',
  tip:'选中角色后，右侧会自动显示主流配队、首位声骸与推荐共鸣效率。'
 },
 {
  view:'guide',sel:'.slots',short:'选槽位',
  title:'② 看推荐套装，点选要养的槽位',
  body:'上方可切换该角色的不同配队，这 5 格对应 4C / 3C / 1C 推荐主词条（标有「首位技能」的是主动声骸）。点中任意一格，再点右下角「声骸评分」或「后台强化」即可直接带入。',
  tip:'安娜「震谐速切」右上角自带「7 件样例试配」，零数据也能体验自动挑五件。'
 },
 {
  view:'score',sel:'.section-head .action-row',short:'懒人导图',
  title:'③ 3 种懒人录入：推荐直接按 Ctrl + V',
  body:'不用一条条手填！① 截完图（Win+Shift+S / 微信 / QQ）或复制图片后，在任意主页面直接按 Ctrl + V 立即离线识别；② 按 Ctrl + U 快速选本地截图，或点「读取鸣潮窗口」；③ 点「小维 / JSON 导入」粘贴文字或批量导入整套面板（多件支持逐件勾选保存）。',
  tip:'在评分页未选中输入框时，按 Ctrl + V 也能直接解析剪贴板里的小维文本或 JSON。'
 },
 {
  view:'score',sel:'.panel.editor',short:'词条与归属',
  title:'④ 填副词条，并用「归属」分开自己号和参考图',
  body:'左侧副词条填完一条才自动展开下一条：流金条代表双暴、碧绿条代表有效词条、灰条代表零贡献。点开「声骸详情与归属」或左下角归属胶囊，可把这件标为「我的」「参考」（如攻略/好友图）或「未分类」，还能填「主号」「小号」等标记，最后点「保存到声骸库」。',
  tip:'给参考图或示例标上「参考」，在声骸库筛选「我的」时就不会和自己账号混在一起。'
 },
 {
  view:'score',sel:'.panel.analysis',short:'小维明细',
  title:'⑤ 看懂小维单件分、分档与拆解（新功能）',
  body:'右侧置顶显示按角色与 COST 算出的「小维单件分（50 分制）」和 C~SSS 模板分档。双色进度条把分数拆成「满级主词条（主属性 + 固定属性）」与「已开副词条」，竖线标出目标分位置；下方给出「继续强化 / 达标保留 / 停止投入」、理论上限、剩余可提升与达标概率。',
  tip:'底部「评分与策略」可调整目标分或规则；点「这件适合谁？」可反查还能给哪些角色穿。',
  demoAction:true
 },
 {
  view:'library',sel:'.library-tools',short:'库内筛选',
  title:'⑥ 声骸库：按归属筛选与卡片/列表切换',
  body:'所有保存的声骸都会按各自角色的小维单件分展示在这里。上方一排可按关键词、角色、「归属（我的 / 参考）」、COST 筛选，或按小维分高低排序；右侧可一键切换「卡片」与高密度「列表」视图。',
  tip:'卡片左上角复选框用于多选组套或批量删除；鼠标移到卡片底部可换角色重评、反查适用角色或编辑。'
 },
 {
  view:'library',sel:'.plan-banner .action-row',short:'对比挑五件',
  title:'⑦ 同槽对比与一键「按配队挑五件」',
  body:'这里按上方横幅显示的当前角色统一重算全库：「对比当前槽位」会把全库同 COST、同主词条的声骸拉出来排榜；「按配队挑五件」会自动检查首位物种、物种去重、合鸣件数与你设定的共鸣效率下限，直接挑出总分最高的五件。',
  tip:'如果效率下限设高了凑不够，弹窗会明确提示差多少%，绝不会拿错套装凑数。'
 },
 {
  view:'library',sel:'#vaultGrid',short:'勾选建组合',
  title:'⑧ 勾选 1–5 件声骸，发起「组合评分」（新功能）',
  body:'想单独评估手上某几件声骸配在一起的总分？直接勾选卡片左上角的复选框（1 至 5 件），上方会立刻浮现金色操作条，点「组合评分」就能进入组合编辑页保存成套；也能点「删除所选」批量清理（误删可在底部提示条一键撤销）。',
  tip:'平时不勾选时多选栏会自动隐藏，保持界面干净；随时也可点右上角「我的组合」查看已存方案。'
 },
 {
  view:'groups',sel:'#main',short:'我的组合',
  title:'⑨ 「我的组合」：刷出 1 件新声骸只需单件换件（新功能）',
  body:'把角色正在穿的 5 件存成组合（如「主号 · 深塔」）后，以后刷出 1 件更好的新声骸，打开组合只需点那一行的「换件」从库里替换，点星标可设为首位，顶部会立刻重算整套小维合计、均分、总 COST 与共鸣效率——完全不用把另外 4 件重新截图！',
  tip:'少于 5 件也能先保存占位；导出备份时声骸、归属标记和组合会一并保存，恢复时可选整库追加或勾选单件。'
 },
 {
  view:'auto',sel:'.auto-grid',short:'后台强化',
  title:'⑩ 后台强化：珍贵材料红线与 0 消耗安全试跑',
  body:'左侧锁定三道红线：改副词条珍贵材料永久不动、改主词条调频仪暂仅手动不动、已锁声骸与分解永久禁止；常规材料用「按最多用 / 按至少留」限制胚子、调谐器与特级密音筒（1 筒 = 5,000 经验）。默认处于冰青「只读安全态」，先对好右侧 3 步，点底部「只读检查」再「只试按一次培养」验证窗口响应。',
  tip:'只有亲自勾选右侧消耗授权并二次确认预算后才会投入常规材料；运行中切回鸣潮或按住 F8 立即停止。'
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

 const cw=card.offsetWidth||392,ch=card.offsetHeight||248,gap=14,m=12;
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
 const dots=tourSteps.map((s,i)=>`<button type="button" class="${i===T.index?'on':i<T.index?'done':''}" data-a="tourJump" data-v="${i}" title="第 ${i+1} 步：${esc(s.short)}" aria-label="跳到第 ${i+1} 步 ${esc(s.short)}"></button>`).join('');
 const isFirst=T.index===0,isLast=T.index===tourSteps.length-1;
 const canDemo=step.demoAction&&!hasContent();
 layer.innerHTML=`<button type="button" class="tour-blocker" data-a="tourClose" aria-label="关闭引导" tabindex="-1"></button>
  <div class="tour-spot" id="tourSpot"></div>
  <div class="tour-card" id="tourCard">
   <div class="tour-top">
    <span class="tour-badge"><i></i>使用引导 · ${T.index+1} / ${tourSteps.length}</span>
    <div class="tour-dots" role="tablist" aria-label="引导步骤目录">${dots}</div>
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
actions.tourJump=b=>{if(!T.active)return;T.index=Math.max(0,Math.min(tourSteps.length-1,+b.dataset.v||0));renderTourStep()};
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
