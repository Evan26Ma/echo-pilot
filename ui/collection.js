'use strict';
const ownerTitles={mine:'我的',reference:'参考',unknown:'未分类'};
const ownerText=a=>[ownerTitles[a.owner]||'未分类',a.label].filter(Boolean).join(' · ');
const ownerBadge=a=>`<span class="owner-tag ${a.owner==='mine'?'mine':a.owner==='reference'?'reference':'unknown'}" title="${esc(ownerText(a))}">${esc(ownerText(a))}</span>`;
const canBatchSave=d=>!d.saved&&!d.uid&&validDraft(d);
let batchSettings={owner:'',label:''};
const selectedBatch=()=>J.batch.filter(d=>canBatchSave(d)&&d.checked);
function updateBatchCount(){
 const count=selectedBatch().length,btn=$('#modal [data-a="saveBatch"]');
 if(!btn)return;
 btn.disabled=!count||count>500||J.saving;
 btn.innerHTML=icon('library')+'保存所选 '+count+' 件';
 $('#batchCount').textContent='已勾选 '+count+' 件 · 每次最多 500 件';
}
function paintReview(start,size,count){
 const ready=J.batch.filter(canBatchSave),left=J.batch.filter(x=>!x.saved&&!validDraft(x));
 openModal('勾选保存 · '+J.batch.length+' 件',`<div id="batchPicker">
  <div class="batch-filters"><span>可新增 <b>${ready.length}</b>　待核对 <b>${left.length}</b></span>
   <button class="link" data-a="batchAll" data-v="page">选本页</button><button class="link" data-a="batchAll" data-v="all">全选可存</button><button class="link" data-a="batchAll" data-v="none">清空勾选</button>
  </div>
  <div class="batch-owner"><span>统一设置</span><select id="batchOwner" aria-label="统一归属">${option('','保留原归属',batchSettings.owner)}${choices(ownerTitles,batchSettings.owner)}</select><input id="batchLabel" maxlength="24" value="${esc(batchSettings.label)}" placeholder="统一标记，留空则保留原值"></div>
  <div class="import-list">${J.batch.slice(start,start+size).map((d,i)=>`<div class="batch-line">
   <label><input type="checkbox" data-change="checkBatch" data-ix="${start+i}" ${!canBatchSave(d)?'disabled':d.checked?'checked':''}></label>
   <button class="import-item" data-a="pickEntry" data-v="${start+i}"><small>${i+1+start}</small>${avatar(byId[d.plan.role],true)}<span><b>${esc(byId[d.plan.role].name)} · ${esc(d.item.name||d.item.set||'未命名')}</b><small>${d.plan.cost}C · ${esc(prettyMain(d.plan.main))} · ${d.item.rows.length} 条${d.item.score!=null?' · 原分 '+fmt(d.item.score):''}</small></span>${ownerBadge(d.item)}<span class="batch-score ${d.saved?'yes':validDraft(d)?'':'caution-text'}"><b>${d.item.rows.length?(d.item.rows.every(row=>row[1])?'小维 —':'待补全'):d.item.score==null?'待补全':'仅原分'}</b><small>${d.saved?'已保存':d.uid?'待单独保存':validDraft(d)?'可保存':'待核对'}</small></span>${icon('chev',14)}</button>
  </div>`).join('')}</div>
  ${count>1?`<div class="pagination"><button class="btn subtle" data-a="batchPage" data-v="-1" ${reviewPage===0?'disabled':''}>上一页</button>${reviewPage+1} / ${count}<button class="btn subtle" data-a="batchPage" data-v="1" ${reviewPage>=count-1?'disabled':''}>下一页</button></div>`:''}
  <p>点击行可核对单件，没有勾选的只保留为草稿。</p></div>`,
  '<span id="batchCount" class="footer-note"></span>'+closeButton+'<button class="btn prime" data-a="saveBatch"></button>','compare-dialog');
 updateBatchCount();
}
changes.batchOwner=el=>{batchSettings.owner=el.value};
inputs.batchLabel=el=>{batchSettings.label=el.value};
changes.checkBatch=el=>{const d=J.batch[+el.dataset.ix];if(!canBatchSave(d)){el.checked=false;return}if(el.checked&&selectedBatch().length>=500){el.checked=false;return flash('一次最多可选 500 件',true)}d.checked=el.checked;updateBatchCount()};
actions.batchAll=b=>{const w=b.dataset.v;let n=0;for(const [i,d] of J.batch.entries()){if(w==='page'&&Math.floor(i/40)!==reviewPage)continue;d.checked=w!=='none'&&canBatchSave(d)&&n++<500}$$('[data-change="checkBatch"]').forEach(e=>e.checked=!!J.batch[+e.dataset.ix].checked);updateBatchCount()};
function importText(text,fromText=false){
 let doc;try{doc=JSON.parse(text)}catch{}
 const items=doc?.format==='EchoPilot/2'?doc.items:doc?.version===2?doc.cards:null;
 const individual=()=>readSource(()=>send('parse',{text}),'正在读取声骸和外部分数…',null,fromText);
 if(!Array.isArray(items)||(!doc.groups?.length&&!items[0]?.uid))return individual();
 openModal('从工坊备份恢复',`<h3>${items.length} 件声骸　·　${Array.isArray(doc.groups)?doc.groups.length:0} 套组合</h3><p>整库追加会保留归属、标记和组合，同名组合自动编号。当前库不会被覆盖。</p><p>只需要几件时，请选勾选单件。</p>`,closeButton+'<button class="btn" id="individual">勾选单件</button><button class="btn prime" id="appendArchive">整库追加</button>');
 $('#individual').onclick=()=>individual().catch(report);
 $('#appendArchive').onclick=async()=>{const b=$('#appendArchive');b.disabled=true;try{const r=await send('appendArchive',{text});D.groups.unshift(...r.groups);updateCards(r.cards);closeModal();clearDraft();show('groups');flash('已追加 '+r.cards.length+' 件声骸、'+r.groups.length+' 套组合')}catch(e){flash(errorText(e),true);b.disabled=false}};
}

