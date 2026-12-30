'use strict';
// Only --test has a private library and the back-end will reject all real game I/O.
window.pilotIssues=()=>issues;
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function expect(ok,n){if(!ok)throw new Error('自检失败 · '+n)}
async function until(test,label,ms=17500){
 const deadline=Date.now()+ms;
 while(!test()){expect(Date.now()<deadline,'超时：'+label);await pause(50)}
}
async function checkFrame(name){
 await document.fonts.ready;
 await pause(110);
 expect(!issues.length,'渲染错误 '+issues.join(' '));
 for(const selector of ['#bar','#main','#details','#modal[open]','.wrap','.stat-table','.profile','.auto-stack','.auto-target-row','.guard-strip','#runBox','.action-row','.plan-banner','.section-head','.slots','.hero','.guide-actions']){
   const el=$(selector);
   if(el&&el.clientWidth>0)expect(el.scrollWidth<=el.clientWidth+2,name+' 横向溢出 '+selector+' '+el.scrollWidth+'/'+el.clientWidth);
 }
 const imgs=$$('img').filter(x=>x.loading!=='lazy'&&x.getBoundingClientRect().width);
 await until(()=>imgs.every(x=>x.complete),'资源加载',2500);
 expect(imgs.every(x=>x.naturalWidth>0),'图像资源 '+imgs.filter(x=>!x.naturalWidth).map(x=>x.src).join(','));
}
function cleanView(){
 if(typeof stopTour==='function')stopTour(false);
 if($('#modal').open)closeModal();
 clearTimeout(toastId);$('#toast').className='';$('#toast').innerHTML='';
}
function fakeItems(){
 const t=team();
 return ['共鸣回响·天演溯心','绝息魄','解形煞','霁息兽尊·首','玉冥蛇','奇绽傀'].map((name,i)=>{
  const slot=Math.min(i,4),[cost,main]=t.slots[slot];
  const rows=[
   [[0,99],[1,174],[7,430],[3,100],[2,116]],
   [[1,198],[11,86],[5,50],[0,87],[2,101]],
   [[2,94],[8,92],[0,75],[1,186],[9,71]],
   [[4,109],[1,186],[2,116],[0,93],[5,50]],
   [[0,87],[1,174],[8,92],[11,86],[2,94]],
   [[0,75],[12,64],[1,150],[5,40],[4,79]]
  ][i];
  return {plan:{...plan(),cost,main,slot},item:{...blankItem(),name,set:t.parts[0].name,rows,role:'心',source:'本地示例'}};
 });
}
async function testFlow(name){
 cleanView();
 if(name==='verify'&&typeof startTour==='function'){
   startTour(0);
   for(let i=0;i<tourSteps.length;i++){
     await pause(90);
     const card=$('#tourCard'),spot=$('#tourSpot');
     expect(!!card&&!!spot,'引导卡片显示 '+i);
     const cr=card.getBoundingClientRect();
     expect(cr.left>=0&&cr.top>=0&&cr.right<=innerWidth+2&&cr.bottom<=innerHeight+2,'引导卡片超出可视区 '+i);
     if(i<tourSteps.length-1)actions.tourNext();
   }
   actions.tourFinish();
   expect(!$('#tourLayer'),'引导正常关闭');
 }
 if(name==='overview'||name==='verify'){
   if(name==='overview'&&D.test){
     if(!D.prefs.plan)expect(S.role==='1213'&&team().set==='逆光跃彩之约×5','空库首次打开为安娜逆光队');
     for(const c of D.library)await send('delete',{uid:c.uid});
     D.library=[];
     for(const g of D.groups)await send('deleteGroup',{uid:g.uid});D.groups=[];
   }
   S.q='';S.starOnly=false;S.element='';S.starred=[];setRole('1311');setTeam(0);show('guide');
   expect(D.roles.length===63&&Object.values(D.plans).flatMap(x=>x.teams).length===170,'角色库计数');
   expect($$('.face').length===63&&$$('.slot').length===5&&$('#details .chosen'),'角色或槽位');
 }else if(name==='lookup'){
   $('#query').value='sar';$('#query').dispatchEvent(new Event('input',{bubbles:true}));
   expect($$('.face').length===1&&$('.face').dataset.v==='1505','守岸人拼音搜索');
   $('.face').click();$$('.modes button')[1].click();
   expect(S.role==='1505'&&team().firstCost===3&&S.cost===3,'3C 首位');
 }else if(name==='team'){
   S.q='';show('guide');
   $('#query').value='anna';$('#query').dispatchEvent(new Event('input',{bubbles:true}));
   expect($$('.face').length===1&&$('.face').dataset.v==='1213'&&$('.face img'),'拼音定位安娜头像');
   $('.face').click();$$('.modes button')[1].click();
   expect(team().set.includes('血棘权欲之路'),'安娜配队切换');
   $$('.modes button')[0].click();
   expect(team().set==='逆光跃彩之约×5'&&team().name==='震谐速切'&&team().layout==='43311','安娜逆光震谐队');
   expect($$('.slot').map(x=>x.querySelector('strong').textContent).join('/')==='暴击/热熔伤害/热熔伤害/攻击%/攻击%','安娜五格主词条');
   for(const [i,cost] of [[0,4],[1,3],[3,1],[4,1],[2,3]]){
     $$('.slot')[i].click();expect(S.role==='1213'&&S.cost===cost&&S.slot===i&&isMatch(),'安娜点击槽位 '+i);
   }
   $('[data-a="resetSearch"]').click();$('.face.chosen')?.scrollIntoView({block:'nearest'});
 }else if(name==='practice'){
   const before=JSON.stringify([D.library,plan(),L.erMin,J.item]);
   expect(!!$('[data-a="practice"]'),'安娜配装样例入口');
   await actions.practice();
   expect($$('.practice-row').length===5&&$('#modal').innerText.includes('209.08'),'样例默认五件');
   $('[data-a="practiceTab"][data-v="2"]').click();
   expect($('#modal').innerText.includes('还差 5%'),'样例效率缺口');
   $('[data-a="practiceTab"][data-v="1"]').click();
   expect($('#modal').innerText.includes('202.63')&&$$('.practice-row.changed').length===1,'样例更换 1C');
   expect($$('.practice-row .cost').every(e=>e.offsetHeight<38),'样例 COST 不换行');
   expect(before===JSON.stringify([D.library,plan(),L.erMin,J.item]),'试配不改变配装、草稿或库存');
 }else if(name==='score'||name==='smallScore'){
   useDemo(0);
   await until(()=>!J.loading,'计算评分');
   expect(J.result?.decision==='upgrade'&&fmt(J.result.preview.score)==='30.14','示例 A '+(J.error||J.result?.preview.score));
   expect($('#result').innerText.includes('10.46%'),'示例概率');
   expect($('#singleScore').textContent==='30.14'&&$('#ruleTitle').textContent==='小维单件评分','展示具体小维分数');
   expect(['8.55','21.59','6.38','2.17','4.86','37.88'].every(v=>$('#result').innerText.includes(v)),'逐项拆分、目标差距与理论上限');
   expect($('.grade-mark').textContent==='A','模板分档');
   if(name==='score'){
     changes.stat({dataset:{ix:'4'},value:'2'});
     await until(()=>!J.loading,'未填档位时保留完整词条分数');
     expect($('#singleScore').textContent==='30.14'&&J.result.partial&&$('#saveBtn').disabled,'未填档位只试算且禁止保存');
     expect(!$('#brief').textContent.includes('达标概率')&&!$('#result').textContent.includes('10.46%'),'半填词条时不显示达标概率');
     actions.dropStat({dataset:{v:'4'}});
     await until(()=>!J.loading,'撤销未填档位');
     expect($('#singleScore').textContent==='30.14'&&!$('#saveBtn').disabled,'撤销后恢复完整判断');
   }
 }else if(name==='import'){
   useDemo(1);await until(()=>!J.loading,'示例 B');
   expect(J.result?.decision==='abandon','示例 B 结论');
   clearDraft();show('score');importDialog();actions.example();
   const [x]=await send('parse',{text:$('#pasteArea').value});
   expect(x.rows.length===4&&x.cost===4&&x.role==='心'&&x.score===30.15,'识别示例 '+JSON.stringify(x));
   const conflict=parseDraft({...x,name:'惊蛰猎手'});
   expect(parseDraft({...x,name:''},true).pending,'无名称的截图进入人工核对');
   expect(conflict.pending&&!validDraft(conflict)&&conflict.item.warnings.some(s=>s.includes('COST')),'类别推算冲突禁止批量保存');
   const inferred=parseDraft({...x,name:'惊蛰猎手',cost:null,main:'攻击',set:'彻空冥雷'});
   expect(inferred.pending&&inferred.plan.cost===1&&inferred.item.cost===1&&inferred.item.warnings.some(s=>s.includes('推算')),'未读到 COST 时标注推算');
   const lead=parseDraft({...x,role:'守岸人',name:'解形煞',cost:null,main:'共鸣效率',set:'茜染怀想之花'});
   expect(lead.pending&&lead.plan.role==='1505'&&lead.plan.cost===3&&lead.plan.team===1&&lead.plan.slot===1,'导入 3C 首位与合鸣');
 }else if(name==='library'){
   clearDraft();setRole('1311');setTeam(0);
   for(const c of D.library)await send('delete',{uid:c.uid});
   D.library=[];
   const docs=fakeItems();
   const text=JSON.stringify({format:'EchoPilot/2',items:docs});
   const parsed=await send('parse',{text});
   putImports(parsed);await until(()=>!J.loading,'批量导入');
   expect(J.batch.length===6&&!J.pending,'批量导入计划');
   await actions.batchReview();
   expect($$('.batch-score b').length===6&&/小维 \d+\.\d{2}/.test($('.batch-score b').textContent),'批量导入逐件评分');
   actions.batchAll({dataset:{v:"all"}}); await actions.saveBatch($('#modal [data-a="saveBatch"]'));
   expect(D.library.length===6&&J.batch.every(x=>x.saved),'批量保存');
   clearDraft();show('library');
   expect($$('.vault-card').length===6&&$('.record-score strong').textContent===fmt(D.library[0].xwScore),'声骸库卡片显示小维分数');
   expect($('#librarySelection').hidden,'未勾选时隐藏多选操作栏');
   const firstBox=$('[data-change="libSelect"]');firstBox.checked=true;changes.libSelect(firstBox);
   expect(!$('#librarySelection').hidden&&$('#librarySelection').innerText.includes('已勾选 1 件'),'勾选声骸后弹出多选操作栏');
   actions.clearSelection();expect($('#librarySelection').hidden,'取消勾选后收起多选栏');
   $('[data-a="libLayout"][data-v="list"]').click();
   expect($('#vaultGrid').classList.contains('list-view')&&$$('.vault-card').length===6,'声骸库紧凑列表模式');
   expect($('#vaultGrid').scrollWidth<=$('#vaultGrid').clientWidth+2,'声骸库列表横向溢出');
   $('[data-a="libLayout"][data-v="grid"]').click();
   expect(!$('#vaultGrid').classList.contains('list-view'),'声骸库切回卡片模式');
   L.q='解形煞';listCards(true);expect($$('.vault-card').length===1,'库内筛选');
   L.q='';listCards(true);
   await actions.compare();expect($$('.ranking').length===1,'同槽位重评');
   closeModal();cleanView();
   $('#libRole').click();expect($$('.fit-face').length===1,'库内头像筛选');
   $('.fit-face').click();expect(L.role==='1311'&&$('#libRole img'),'已按角色筛选');
   $('#libRole').click();$('#modal footer button').click();expect(!L.role,'清空角色筛选');
   $('[data-a="rescore"]').click();$('#reRole').click();
   $('#faceQuery').value='sar';scoreFaces();$('.fit-face').click();
   expect($('#reRole').value==='1505'&&$('#reTeam').options.length===D.plans['1505'].teams.length&&S.role==='1311','重评弹窗换头像且不改原配装');
   closeModal();cleanView();
 }else if(name==='groups'){
   clearDraft();show('library');L.selected=new Set(D.library.slice(0,5).map(c=>c.uid));listCards();
   actions.selectedGroup();await until(()=>$('.group-page'),'打开组合评分');
   expect($('.group-metrics').innerText.includes('小维'),'组合显示小维统计');
   $('#groupName').value='自检组合';G.name='自检组合';await actions.groupSave();
   expect(S.view==='groups'&&D.groups.length===1,'保存组合');
   await actions.openGroup({dataset:{v:D.groups[0].uid}});
   expect($('.group-page')&&$$('.group-piece').length===5,'打开组合并重算');
   const secondUid=G.uids[1];
   await actions.groupLead({dataset:{v:secondUid}});
   expect(G.uids.length===5&&G.uids[0]===secondUid,'设为首位仅调整顺序不删件');
   const old=D.groups[0].uid;D.groups=await send('deleteGroup',{uid:old});views.groups();
   expect(!D.groups.length&&$('.empty'),'删除组合保留声骸');
 }else if(name==='pick'){
   await actions.pickFive();
   expect($$('.pick-row:enabled').length===5&&$('#modal').innerText.includes('五件齐全'),'挑选五件');
   expect($('.pick-stats').innerText.includes('18.4%'),'五件共鸣效率合计');
   expect($('#minER').parentElement.offsetHeight<45&&$('#minER').offsetWidth<110,'效率条件保持单行');
   $('#minER').value='130';actions.updateER();expect($('#dialogError')&&L.erMin===0,'不接受整套面板代替声骸增量');
   $('#minER').value='20';await actions.updateER();
   expect($('#modal').innerText.includes('还差 1.6%'),'无法满足效率时报告缺口');
   $('#minER').value='0';await actions.updateER();
   expect(!$('#modal').innerText.includes('还差 1.6%')&&!L.erMin,'取消效率下限');
 }else if(name==='fit'){
   await actions.suitable({dataset:{v:D.library[1].uid}});
   expect($$('.fit-group').length>0&&$('.fit-list').innerText.includes('心'),'反查适用角色');
 }else if(name==='faces'){
   const card=D.library[2];
   openCard(card.uid);
   await until(()=>!J.loading,'库中记录评分');
   expect(S.slot===2&&S.cost===3&&J.uid===card.uid,'保留第二个 3C 槽位');
   changes.objective({value:'tube'});expect(S.slot===2,'评分规则调整不跳槽');
   await until(()=>!J.loading,'重评该槽位');
   actions.scoreRole();
   $('#faceQuery').value='sar';scoreFaces();
   expect($$('.fit-face').length===1,'评分页按拼音找角色');
   $('.fit-face').click();
   expect(S.role==='1505'&&S.cost===3&&!J.uid&&card.plan.role==='1311'&&!J.saved,'换角色不覆盖原记录');
   await until(()=>!J.loading,'换角色评分');
   cleanView();actions.scoreRole();
   expect($$('.fit-face').length===D.roles.length,'评分头像库');
 }else if(name==='automation'||name==='smallAuto'){
   clearDraft();S.objective='tuner';
   setRole('1311');setTeam(0);syncSlot(1);show('auto');
   expect(S.cost===3&&A.pieces===1&&A.tuners===10&&A.xp===4500&&!A.tag,'预算和 COST');
   expect(!$('[data-a="preflight"]').disabled&&$('[data-a="confirmRun"]').disabled,'默认只允许无预算检查');
   if(name==='automation'){
     expect(!!$('[data-a="windowStatus"]'),'可单独检测窗口');
     await actions.windowStatus();
     expect($('#modal').innerText.includes('自检禁止')&&!A.ticket,'自检模式不查询游戏窗口');
     closeModal();
     const status=windowReport({width:2560,height:1440,background:true,game:true,pilot:false});
     expect(status.includes('2560 × 1440')&&status.includes('可能被拒绝')&&status.includes('后台'),'窗口权限提示');
     expect(windowReport({width:1280,height:720,background:null,game:null,pilot:false}).includes('未知'),'无法检测时不猜测权限');
     expect(runParams().openOnly===true&&!('ready' in runParams())&&!('tuners' in runParams()),'试按不传材料声明或预算');
     await actions.preflight();
     expect(A.error&&A.message.includes('自检禁止')&&!A.ticket,'试按检查也隔离游戏');
     Object.assign(A,{error:false,message:'',expires:Date.now()+120000,
       ticket:{openOnly:true,name:'绝息魄',set:A.sonata,cost:S.cost,main:S.main,info:'模拟检查',pieces:0,tuners:0,xp:0,role:'心',target:35}});
     views.auto();
     expect(!$('[data-a="trial"]').disabled&&$('[data-a="confirmRun"]').disabled,'未确认材料时仅试按入口');
     actions.confirmRun();expect(!$('#confirmSpend'),'只试按时不显示消耗确认');
     actions.trial();expect($('#confirmTrial')&&!$('#confirmSpend'),'试按无预算且独立确认');closeModal();
     $('#ready').click();expect(!$('[data-a="preflight"]').disabled,'检测条件');
     expect(!A.ticket&&runParams().ready===true&&!('openOnly' in runParams()),'勾选授权不会升级试按凭据');
     await actions.preflight();
     expect(A.error&&A.message.includes('自检禁止')&&!A.ticket,'自检不访问游戏');
     const sim=()=>{
       Object.assign(A,{error:false,ready:true,message:'',expires:Date.now()+120000,
           ticket:{openOnly:false,name:'绝息魄',set:A.sonata,cost:S.cost,main:S.main,info:'模拟检查',pieces:1,tuners:10,xp:4500,role:'心',target:35}});
       views.auto();
     };
     sim();actions.trial();expect($('#confirmTrial')&&!$('#confirmSpend'),'试按独立确认');closeModal();
     actions.confirmRun();expect($('#confirmSpend').disabled,'消耗确认默认关闭');
     $('#agree').click();expect(!$('#confirmSpend').disabled,'二次确认');
     inputs.tuners({value:'20'});expect(!A.ticket&&!$('#modal').open,'改预算撤销凭据和确认');
     A.tuners=10;sim();A.expires=Date.now()-1;tickTicket();
     expect(!A.ticket&&$('[data-a="confirmRun"]').disabled,'过期不可启动');
     Object.assign(A,{pieces:20,tuners:1000,xp:500000,tag:true,ready:true});
     changes.autoSlot({value:'2'});
     expect(A.pieces===1&&A.tuners===10&&A.xp===4500&&!A.tag&&!A.ready,'相同主属性换槽也复位预算');
     changes.autoSlot({value:'1'});
     J.result={preview:{maxima:[1,2,3]}};
     actions.formula();expect(!$('#modal .maxima'),'后台页不沿用旧评分');cleanView();
     S.cost=1;S.main='防御';views.auto();
     expect($('#autoSlot').value===''&&$('#autoMain').disabled&&$('#sonata').disabled&&$('#ready').disabled&&!canRun(),'未匹配的评分组合不能显示错误的强化槽位');
     changes.autoSlot({value:'1'});expect(isMatch()&&S.cost===3&&!A.ready,'重新指定有效槽位');
     A.lastPlan=plan();A.prev={role:role().name,set:A.sonata,pieces:2,tuners:30,xp:21000};
     S.running=true;
     const pushResult=(n,name,rows)=>progress({pieces:n,name,sonata:A.sonata,rows,tuners:10,xp:4500,stamp:'12:00:00',text:'模拟核对',result:{preview:{score:20},decision:'upgrade'}});
     pushResult(1,'绝息魄',[[0,99]]);pushResult(1,'绝息魄',[[0,99],[1,174]]);pushResult(2,'解形煞',[[8,92]]);
     expect(!$('#timeline [data-a="reviewRun"]'),'运行中不可将结果转到评分');
     S.running=false;paintHistory();expect(!!$('#timeline [data-a="reviewRun"]')&&A.records.size===2,'每件只保留一条记录');
     const savedScheme=S.scheme;
     S.scheme=A.lastPlan.scheme==='xw'?'team':'xw';paintHistory();
     expect($('#timeline .latest strong').textContent.includes('小维')===(A.lastPlan.scheme==='xw'),'按上轮方案标记分数');
     S.scheme=savedScheme;
     changes.autoSlot({value:'3'});actions.reviewRun();await until(()=>!J.loading,'核对上轮结果');
     expect(S.view==='score'&&J.batch.length===2&&J.item.name==='绝息魄'&&J.item.rows.length===2&&J.pending&&S.cost===3&&$('#saveBtn').disabled,'核对使用上轮真实槽位与最后词条');
     selectImport(1);await until(()=>!J.loading,'切换上轮第二件');
     expect(J.item.name==='解形煞'&&J.pending&&J.item.rows[0][0]===8&&D.library.length===6,'结果不会自动入库');
     clearDraft();A.records.clear();A.history=[];A.snapshot=null;A.lastPlan=null;A.prev=null;A.spent=[0,0,0];
     setRole('1213');setTeam(0);syncSlot(3);show('auto');cleanView();
     Object.assign(A,{error:false,message:'',ready:false});views.auto();
     expect($('#sonata').value==='逆光跃彩之约'&&S.cost===1&&$('#autoMain').value==='攻击'&&canCheck()&&!canSpend(),'安娜逆光 1C 试按');
     changes.autoSlot({value:'1'});
     expect($('#sonata').value==='逆光跃彩之约'&&S.cost===3&&$('#autoMain').value==='热熔伤害加成'&&!A.ready&&!A.ticket,'安娜 3C 重置授权');
     expect($$('.guard-item').length===3,'珍贵材料红线展示');
     inputs.tubes({value:'4'});expect(A.xp===20000,'特级密音筒按 5000 经验换算');
     $('[data-a="budgetMode"][data-v="keep"]').click();
     inputs.tunerHave({value:'200'});inputs.tunerKeep({value:'150'});
     inputs.tubeHave({value:'30'});inputs.tubeKeep({value:'20'});
     expect(A.tuners===50&&A.xp===50000,'按至少保留自动算可用上限');
     actions.minimal();
     expect(A.budgetMode==='max'&&A.pieces===1&&A.tuners===10&&A.xp===4500,'重置只试一段恢复默认上限');
   }
 }else if(name==='small'){
   setRole('1610');setTeam(0);show('guide');
 }else if(name==='narrow'){
   setRole('1213');setTeam(0);show('guide');await actions.practice();
   expect($$('.practice-row').length===5&&$('#modal article').scrollWidth<=$('#modal article').clientWidth+2,'小窗试配不横向滚动');
   closeModal();
   setRole('1409');setTeam(0);show('guide');
   expect(team().layout==='44111'&&$$('.slot.c4').length===2,'44111');
 }else if(name==='review'){
   setRole('1311');setTeam(0);
   const data=await send('parse',{text:importExample});
   putImports(data,true);await until(()=>!J.loading,'核对图片草稿');
   expect(J.pending&&$('#saveBtn').disabled,'图片必须先核对');
   expect($('#singleScore').textContent==='30.14'&&$('.orig').textContent.includes('30.15')&&$('.orig').textContent.includes('-0.01'),'小维试算与外部原分分别保留');
   expect(!$('#brief').textContent.includes('达标概率')&&!$('#result').textContent.includes('10.46%'),'核对前隐藏概率');
   actions.reviewed();await until(()=>!J.loading,'确认后重评');
   expect(!J.pending&&!$('#saveBtn').disabled&&$('#brief').textContent.includes('10.46%'),'核对后可保存并显示概率');
   await actions.save();await until(()=>!J.loading,'保存后重评');
   expect(J.saved&&$('#saveBtn').disabled,'保存结果显示');
   changes.value({dataset:{ix:'0'},value:'93'});
   await until(()=>!J.loading,'更改数值后重评');
   expect(!J.saved&&!$('#saveBtn').disabled,'更改词条后可保存');
   show('guide');setRole('1505');show('score');
   expect(!J.uid&&S.role==='1505'&&S.cost===4,'跨页切角色生成副本');
   clearDraft();show('score');cleanView();
   actions.scoreRole();$('#faceQuery').value='漂泊';scoreFaces();
   expect($$('.fit-face').length>=4,'小窗头像检索');
 }else if(name==='ocr'){
   clearDraft();setRole('1311');setTeam(0);show('score');
   const canvas=document.createElement('canvas');canvas.width=640;canvas.height=490;
   const ctx=canvas.getContext('2d');ctx.fillStyle='#111927';ctx.fillRect(0,0,640,490);
   ctx.fillStyle='white';ctx.font='32px "Microsoft YaHei"';
   ['4C 主词条 暴击伤害','单件评分 39.85 分','暴击 10.5%','暴击伤害 21.0%','攻击 11.6%','攻击 60','共鸣效率 10.0%']
    .forEach((t,i)=>ctx.fillText(t,24,52+i*63));
   const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
   const file=new File([blob],'clip.png',{type:'image/png'});
   const ev=new Event('paste',{bubbles:true,cancelable:true});
   Object.defineProperty(ev,'clipboardData',{value:{files:[],items:[{kind:'file',type:'image/png',getAsFile:()=>file}]}});
   document.dispatchEvent(ev);
   await until(()=>J.pending&&!J.loading&&!$('#reading'),'剪贴板粘贴截图识别');
   expect(J.pending&&J.item.score===39.85&&J.item.rows.length===5&&S.cost===4&&S.main==='暴击伤害','截图经界面载入原分和五条 '+errorText($('#modal article')?.innerText||JSON.stringify(J.item)));
   expect($('#saveBtn').disabled,'截图识别后必须核对');
   cleanView();actions.raw();await until(()=>$('.reference')?.naturalWidth===640,'截图预览');
 }else throw new Error('未知自检页');
 await checkFrame(name);
}
window.pilotCheck=async name=>{
 if(!D?.test)return;
 window.checkState='busy';
 try{await testFlow(name);window.checkState='ok'}
 catch(e){issues.push(errorText(e)+' '+e.stack);window.checkState='fail'}
};

