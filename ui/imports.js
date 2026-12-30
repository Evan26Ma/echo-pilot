'use strict';
const duplicate=x=>JSON.parse(JSON.stringify(x));
const cleanName=s=>String(s||'').trim().toLowerCase().replace(/[\s·•_.\-]/g,'');
function isSameRole(name,id){
 const c=byId[id],key=cleanName(name);
 return !!(key&&c&&[c.id,c.name,c.preset,...c.aliases].some(n=>cleanName(n)===key));
}
const closeButton='<button class="btn" data-a="close">取消</button>';
function parseDraft(src,asPicture=false){
 const {plan:origin,...from}=src, item={...blankItem(),...from};
 item.warnings=[...(item.warnings||[])];
 if(origin)return {plan:origin,item,pending:false,saved:false};
 const match=D.roles.filter(r=>isSameRole(src.role,r.id));
 const id=match.length===1?match[0].id:S.role;
 if(match.length!==1)item.warnings.push((src.role?'角色「'+src.role+'」没有唯一匹配':'来源未标明角色')+'，暂用'+byId[id].name+'。');
 const teams=D.plans[id].teams;
 const prior=(id===S.role?S.team:S.teams[id])||0;
 const ref=src.name?D.echoes.find(x=>x.name===src.name):null;
 const readCost=D.mains[src.cost]?Number(src.cost):0;
 const candidateCost=readCost||ref?.costHint;
 if(!readCost)item.warnings.push(ref?.costHint?'未读出 COST，已按'+(ref.cost?'图鉴':'类别推算')+'预选 '+ref.costHint+'C，请核对。':'未读出 COST，当前为预选值。');
 if(readCost&&ref?.costHint&&readCost!==ref.costHint)item.warnings.push('导入的 '+readCost+'C 与'+(ref.cost?'图鉴':'图鉴类别推算')+'的 '+ref.costHint+'C 冲突，请核对名称和 COST。');
 if(ref?.sets?.length&&src.set&&!ref.sets.includes(src.set))item.warnings.push('图鉴中没有这个名称与合鸣的组合，请核对。');
 const options=teams.map((t,i)=>{
   const indexes=t.slots.map((_,i)=>i).filter(n=>t.slots[n][0]===candidateCost&&t.options[n].includes(src.main));
   const valid=indexes.filter(n=>(!src.set||t.slotSets[n].includes(src.set))&&(!src.name||(n===t.lead)===(src.name.replace(/^异相·/,'')===t.first)));
   const ix=valid[0]??indexes[0]??-1;
   const fit=(ix>=0?2:0)+(src.set&&t.parts.some(p=>p.name===src.set)?3:0)+(i===prior?1:0)+(valid.length?2:0);
   return {t,i,fit,ix};
 }).sort((a,b)=>b.fit-a.fit);
 const {t,i,ix}=options[0];
 const cost=candidateCost||(id===S.role?S.cost:t.slots[t.lead][0]);
 const first=t.slots.findIndex(([k])=>k===cost);
 const slot=ix>=0?ix:first>=0?first:t.lead;
 const fallback=first>=0?t.slots[slot][1]:byId[id].valid[cost][0]||D.mains[cost][0];
 if(!D.mains[cost].includes(src.main))item.warnings.push('未读出适用的主词条，当前为预选值。');
 const main=D.mains[cost].includes(src.main)?src.main:fallback;
 item.cost=cost;item.main=main;
 const p={role:id,team:i,slot,cost,main,scheme:'xw',target:35,objective:'tuner'};
 item.warnings=[...new Set(item.warnings)];
 return {plan:p,item,pending:asPicture||item.warnings.length>0,saved:false};
}
const hasContent=()=>!!(J.uid||J.item.rows.length||J.item.score!=null||J.item.name||J.item.set||J.item.note||J.item.raw||J.pending);
function cacheDraft(){
 if(!J.batch[J.batchIndex])return;
 Object.assign(J.batch[J.batchIndex],{plan:J.parked||plan(),item:J.item,pending:J.pending,saved:J.saved,uid:J.uid});
}
function parkDraft(){
 if(hasContent()){
   J.item.cost=S.cost;J.item.main=S.main;J.parked=plan();
   cacheDraft();
 }
 ++J.version;clearTimeout(J.calcTimer);J.loading=false;
}
function replaceDraft(draft,idx=-1){
 const {item,plan:p,pending,saved,uid}=draft;
 J.parked=null;J.item=item;J.pending=!!pending;J.saved=!!saved;J.uid=uid||'';J.batchIndex=idx;
 if(p)loadPlan(p);
 J.result=null;J.planKey='';J.error='';
 if($('#modal').open)closeModal();
 show('score');
}
function clearDraft(){
 if(J.rawImage)URL.revokeObjectURL(J.rawImage);
 Object.assign(J,{batch:[],batchIndex:-1,item:blankItem(),uid:'',pending:false,saved:false,parked:null,rawImage:'',result:null,planKey:'',error:''});
}
function replaceAfterCheck(fn){
 cacheDraft();
 const n=J.batch.length?J.batch.filter(b=>!b.saved).length:(!J.saved&&hasContent()?1:0);
 if(!n){return fn()}
 J.afterCheck=fn;
 openModal('保留当前草稿？',`<p>当前有 ${n} 件未保存的声骸。继续将清空这些草稿，库中已保存的记录会保留。</p>`,
 '<button data-a="resume" class="btn">返回草稿</button><button class="danger" data-a="replace">放弃草稿并继续</button>');
}
actions.resume=()=>{J.afterCheck=null;closeModal();if(J.parked)loadPlan(J.parked);show('score')};
actions.replace=async()=>{const fn=J.afterCheck;J.afterCheck=null;closeModal();await fn?.()};
$('#modal').addEventListener('close',()=>{if(!$('#modal').open)J.afterCheck=null});
function enterSlot(){
 if(!hasContent())return show('score');
 const previous=J.parked;
 if(previous&&previous.cost===S.cost&&previous.main===S.main)return show('score');
 openModal('这个槽位有不同的主属性',`<p>当前草稿为 ${esc(J.item.cost)}C · ${esc(prettyMain(J.item.main))}。所选槽位为 ${S.cost}C · ${esc(prettyMain(S.main))}，请选择要评分的声骸。</p>`,
 '<button data-a="resume" class="btn">回到原草稿</button><button data-a="clear" class="btn prime">按所选槽位新建</button>');
}
actions.clear=actions.endBatch=()=>replaceAfterCheck(()=>{clearDraft();closeModal();show('score')});
const demoRows=[[[0,99],[1,174],[7,430],[3,100]],[[0,75],[1,150],[7,430],[3,100]]];
function useDemo(i=0){
 clearDraft();setRole('1311');setTeam(0);syncSlot(0);
 S.objective='tuner';S.scheme='xw';S.target=35;
 replaceDraft({item:{...blankItem(),source:'视频示例 '+(i?'B':'A'),rows:duplicate(demoRows[i]),name:team().first,set:team().parts[0].name,role:role().name}});
}
actions.demo=()=>openModal('同样四条，最后一段还要不要升？',`<p>按心的 4C 暴击主词条、小维单件评分、35 分目标和优先节省调谐器计算。两件声骸只有双暴的档位不同。</p>
 <div class="samples">${demoRows.map((rows,i)=>`<button data-a="useDemo" data-v="${i}"><b>示例 ${i?'B':'A'}</b><span>${summary(rows)}</span>${icon('arrow')}</button>`).join('')}</div><p>选择一个示例载入评分页，不会操作游戏，也不会自动入库。</p>`);
actions.useDemo=b=>replaceAfterCheck(()=>useDemo(+b.dataset.v));
function updateCards(news,uid=''){
 if(uid)D.library=D.library.map(c=>c.uid===uid?news[0]:c);
 else D.library=[...news,...D.library];
 drawHeader();
}
function cardRequest(d){
 return {plan:d.plan,item:{rows:d.item.rows,name:d.item.name,set:d.item.set,role:d.item.role,score:d.item.score,source:d.item.source,note:d.item.note}};
}
function validDraft(d){
 return !d.pending&&(d.item.rows.length>0||d.item.score!=null)&&d.item.rows.every(r=>r[1])
   &&(d.item.score==null||(Number.isFinite(d.item.score)&&d.item.score>=0&&d.item.score<=10000));
}
actions.save=async()=>{
 if(J.saving||J.saved||J.loading)return;
 if(!validDraft(J))return flash('请先核对词条并填写有效分数',true);
 const ref=J.item,uid=J.uid;
 const req=cardRequest({item:J.item,plan:plan()});
 const old=JSON.stringify(req);
 J.saving=true;saveState();
 try{
   const news=await send('save',{items:[req],uid});
   updateCards(news,uid);
   const entry=J.batch.find(b=>b.item===ref);
   if(entry){entry.uid=news[0].uid;entry.saved=JSON.stringify(cardRequest(entry))===old}
   if(ref===J.item){
     J.uid=news[0].uid;
     J.saved=old===JSON.stringify(cardRequest({item:J.item,plan:J.parked||plan()}));cacheDraft();
     if(S.view==='score')views.score();
   }
   if(S.view==='library')views.library();
   flash(uid?'已更新这件声骸':'已保存到本地声骸库',false,'<button class="link" data-a="view" data-v="library">查看</button>');
 }finally{J.saving=false;saveState()}
};
actions.raw=()=>{
 const a=J.item;
 openModal('核对导入内容',`${J.rawImage?`<img class="reference" src="${esc(J.rawImage)}" alt="导入的原图">`:''}${a.raw?`<pre>${esc(a.raw)}</pre>`:''}<p>来源　${esc(a.source)}。导入原图和原文仅用于当前核对，不写入声骸库。</p>`);
};
actions.reviewed=()=>{
 const zero=!J.item.rows.length&&J.item.score==null&&['鸣潮截图','鸣潮窗口'].includes(J.item.source);
 if(!zero&&!validDraft({item:J.item,pending:false}))return flash('请补全有效词条档位或单件评分',true);
 J.pending=false;J.item.cost=S.cost;J.item.main=S.main;
 J.item.warnings=[];cacheDraft();views.score();
 if(zero)queueScore(true);
};
function selectImport(idx){
 if(!J.batch[idx])return;
 cacheDraft();
 replaceDraft(J.batch[idx],idx);
}
changes.pickImport=el=>selectImport(+el.value);
actions.pickEntry=b=>selectImport(+b.dataset.v);
function putImports(items,picture=null){
 if(!Array.isArray(items)||!items.length)throw new Error('没有读取到单件声骸');
 const entries=items.map(x=>parseDraft(x,!!picture));
 clearDraft();
 if(picture&&picture!==true)J.rawImage=URL.createObjectURL(picture);
 if(entries.length>1)J.batch=entries;
 replaceDraft(entries[0],entries.length>1?0:-1);
 const left=entries.filter(x=>x.pending).length;
 flash('已读入 '+entries.length+' 件'+(left?'，其中 '+left+' 件需核对':'，请查看评分后保存'));
}
const importExample='角色：心\n声骸：共鸣回响·天演溯心\n套装：衔梦照世之心\n4C 主词条：暴击 22%\n副词条：暴击 9.9% 暴击伤害 17.4% 生命 430 防御 10.0%\n单件评分：30.15';
function importDialog(){
 openModal('导入小维评分或 JSON',`<p>粘贴小维机器人的单件结果、角色面板 JSON、Echo Studio 词条，或选择工坊导出的备份。识别后可以逐件核对。</p>
    <div class="row import-row"><b>粘贴内容</b><button data-a="example" class="link">填入示例</button></div>
    <textarea id="pasteArea" rows="8" spellcheck="false" placeholder="${esc(importExample)}"></textarea>
    <div class="row"><span class="muted">UTF-8 文本或 JSON，最大 8 MB</span><button class="link" data-a="selectText">${icon('import',14)}从文件读取</button></div>
    <div class="notice">如果手上只有一张评分卡，可以选择截图或直接按 Ctrl + V 粘贴图片。</div>`,
    '<button class="btn" data-a="selectImage">'+icon('pic')+'导入截图</button><button class="btn prime" data-a="parseText">'+icon('check')+'识别内容</button>','wide');
 $('#pasteArea').focus();
}
actions.import=()=>replaceAfterCheck(importDialog);
actions.example=()=>{$('#pasteArea').value=importExample};
actions.selectText=()=>{$('#textFile').value='';$('#textFile').click()};
actions.selectImage=()=>{$('#imageFile').value='';$('#imageFile').click()};
actions.photo=()=>replaceAfterCheck(actions.selectImage);
function readFile(file){
 return new Promise((resolve,reject)=>{
   const reader=new FileReader();
   reader.onerror=()=>reject(new Error('无法读取文件，请选择本地图片'));
   reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(file);
 });
}
let importNumber=0;
async function readSource(work,msg,picture=null,fromText=false){
 const serial=++importNumber,prev=fromText?$('#pasteArea')?.value:'';
 openModal('本地识别',`<div class="loadingline" id="reading"><i class="spinner"></i>${esc(msg)}</div><p>仅在本机读取。图片不会上传或保存。</p>`,'<button class="btn" data-a="cancelRead">取消</button>');
 $('#modal').querySelector('.dialog-head button').dataset.a='cancelRead';
 try{
    const items=await work();
    if(serial===importNumber&&$('#modal').open)putImports(items,picture);
 }catch(e){
    if(serial!==importNumber||!$('#modal').open)return;
    if(fromText){importDialog();$('#pasteArea').value=prev||'';flash(errorText(e),true)}
    else openModal('未能读出声骸',`<div class="notice caution">${esc(errorText(e))}</div><p>游戏窗口请用简体中文、16:9 窗口或无边框，停在背包详情或强化页。评分卡建议使用清晰原图，通用截图请裁成单件。</p>`,
     '<button class="btn" data-a="close">关闭</button><button class="btn prime" data-a="selectImage">选择截图</button>');
 }
}
actions.cancelRead=()=>{++importNumber;closeModal();send('stop').catch(()=>{})};
$('#modal').addEventListener('cancel',e=>{
 if($('#modal #reading')){e.preventDefault();actions.cancelRead()}
});
actions.parseText=()=>{
 const text=$('#pasteArea').value.trim();
 if(!text)return flash('请先粘贴内容或选择文件',true);
 if(new Blob([text]).size>8*1024*1024)return flash('文件超过 8 MB，请拆分后再导入',true);
 return readSource(()=>send('parse',{text}),'正在读取声骸和外部分数…',null,true);
};
changes.textFile=async el=>{
 const file=el.files[0];if(!file)return;
 if(file.size>8*1024*1024)return flash('文件超过 8 MB，请拆分后再导入',true);
 if(!$('#pasteArea'))return;
 const text=await file.text();if(!$('#pasteArea'))return;
 $('#pasteArea').value=text;
 await actions.parseText();
};
function pictureFile(file){
 if(!file)return;
 if(file.size>20*1024*1024)return flash('图片超过 20 MB，请先裁剪',true);
 return readSource(async()=>send('picture',{base64:await readFile(file),kind:'auto'}),'正在识别图片中的声骸与数值…',file);
}
changes.imageFile=el=>pictureFile(el.files[0]);
function pastedImage(cd){
 const f=[...(cd?.files||[])].find(x=>x.type?.startsWith('image/'));
 if(f)return f;
 for(const it of cd?.items||[]){
   if(it.kind==='file'&&it.type?.startsWith('image/')){const g=it.getAsFile();if(g)return g}
 }
 return null;
}
document.addEventListener('paste',e=>{
 if(!D||S.running||S.busy)return;
 const modal=$('#modal').open;
 if((modal&&!$('#pasteArea'))||(!modal&&!['guide','library','score'].includes(S.view)))return;
 const file=pastedImage(e.clipboardData);
 if(file){
   e.preventDefault();
   if(modal)pictureFile(file);else replaceAfterCheck(()=>pictureFile(file));
   return;
 }
 if(modal||S.view!=='score')return;
 const tag=document.activeElement?.tagName;
 if(tag==='INPUT'||tag==='TEXTAREA'||document.activeElement?.isContentEditable)return;
 const text=(e.clipboardData?.getData('text/plain')||'').trim();
 if(text.length<8)return;
 e.preventDefault();
 if(new Blob([text]).size>8*1024*1024)return flash('粘贴内容超过 8 MB，请拆分后再导入',true);
 replaceAfterCheck(()=>readSource(()=>send('parse',{text}),'正在读取粘贴的声骸内容…'));
});
document.addEventListener('keydown',e=>{
 if(!D||S.running||S.busy||$('#modal').open||e.altKey||e.metaKey||!(e.ctrlKey||e.metaKey))return;
 if(e.key.toLowerCase()==='u'&&['guide','score','library'].includes(S.view)){
   const tag=document.activeElement?.tagName;
   if(tag==='INPUT'||tag==='TEXTAREA')return;
   e.preventDefault();
   actions.photo();
 }
});
actions.capture=()=>replaceAfterCheck(()=>readSource(async()=>(await send('capture')).items,'正在核对鸣潮窗口的两次画面…',true));


let reviewPage=0;
async function reviewBatch(){
 cacheDraft();
 const ready=J.batch.filter(x=>!x.saved&&!x.uid&&validDraft(x)),left=J.batch.filter(x=>!x.saved&&!validDraft(x));
 const edits=J.batch.filter(x=>!x.saved&&x.uid).length;
 const size=40,n=J.batch.length,count=Math.ceil(n/size),start=reviewPage*size;
 openModal('导入清单 · '+n+' 件',`<p>可新增 ${ready.length} 件　·　待核对或补全 ${left.length} 件　·　已保存 ${J.batch.filter(x=>x.saved).length} 件</p>
 <p>批量保存只新增已核对的记录，每次最多 500 件。${edits?'有 '+edits+' 件已入库的修改需单独保存。':''}点击任一行查看并修改。</p>
 <div class="import-list">${J.batch.slice(start,start+size).map((d,i)=>`<button class="import-item" data-a="pickEntry" data-v="${i+start}">
  <small>${i+1+start}</small>${avatar(byId[d.plan.role],true)}<span><b>${esc(byId[d.plan.role].name)}　·　${esc(d.item.name||d.item.set||'未命名')}</b>
  <small>${d.plan.cost}C　${esc(prettyMain(d.plan.main))}　·　${d.item.rows.length} 条　·　原分 ${fmt(d.item.score)}</small></span>
  <span class="batch-score ${d.saved?'yes':validDraft(d)?'':'caution-text'}"><b>${d.item.rows.length?(d.item.rows.every(row=>row[1])?'小维 —':'待补全'):d.item.score==null?'待补全':'仅原分'}</b><small>${d.saved?'已保存':d.uid?'待单独保存':validDraft(d)?'可保存':'待核对'}</small></span>${icon('chev',14)}</button>`).join('')}</div>
  ${count>1?`<div class="pagination"><button class="btn subtle" data-a="batchPage" data-v="-1" ${reviewPage===0?'disabled':''}>上一页</button>${reviewPage+1} / ${count}<button class="btn subtle" data-a="batchPage" data-v="1" ${reviewPage>=count-1?'disabled':''}>下一页</button></div>`:''}`,
  `${left.length?'<button class="btn" data-a="pendingEntry">下一件待核对</button>':''}<button class="btn prime" data-a="saveBatch" ${!ready.length||J.saving?'disabled':''}>${icon('library')}保存 ${Math.min(500,ready.length)} 件</button>`,'wide');
 const labels=$$('#modal .batch-score b');
 const jobs=J.batch.slice(start,start+size).map((d,i)=>({d,label:labels[i]}))
   .filter(({d})=>d.item.rows.length&&d.item.rows.every(row=>row[1]));
 if(!jobs.length)return;
 try{
   const items=jobs.map(({d})=>({plan:{...d.plan,scheme:'xw',target:35},rows:d.item.rows}));
   const result=await send('compare',{items});
   result.forEach(({preview},i)=>{
     const {d,label}=jobs[i];
     if(label.isConnected)label.textContent=(d.pending?'试算 ':'小维 ')+fmt(preview.score);
   });
 }catch(e){
   if(labels[0]?.isConnected)flash('本页暂时无法重评，'+errorText(e),true);
 }
}
actions.batchReview=()=>{reviewPage=Math.floor(J.batchIndex/40);return reviewBatch()};
actions.batchPage=b=>{reviewPage+=+b.dataset.v;return reviewBatch()};
actions.pendingEntry=()=>{
 const needs=x=>!x.saved&&!validDraft(x);
 const next=J.batch.findIndex((x,i)=>i>J.batchIndex&&needs(x));
 selectImport(next<0?J.batch.findIndex(needs):next);
};
actions.saveBatch=async b=>{
 if(J.saving)return;
 cacheDraft();
 const chosen=J.batch.filter(x=>!x.saved&&!x.uid&&validDraft(x)).slice(0,500);if(!chosen.length)return;
 J.saving=true;b.disabled=true;
 const items=chosen.map(cardRequest);
 const hashes=items.map(x=>JSON.stringify(x));
 try{
   const news=await send('save',{items});
   updateCards(news);
   chosen.forEach((d,i)=>{
     d.uid=news[i].uid;
     d.saved=hashes[i]===JSON.stringify(cardRequest(d));
     if(J.batch[J.batchIndex]===d){J.saved=d.saved;J.uid=d.uid}
   });
   if($('#modal .import-list'))closeModal();
   if(S.view==='score')views.score();
   if(S.view==='library')views.library();
   flash('本次新增 '+news.length+' 件，导入清单中未保存 '+J.batch.filter(x=>!x.saved).length+' 件',false,'<button class="link" data-a="view" data-v="library">查看</button>');
 }finally{J.saving=false;b.disabled=false;saveState()}
};

