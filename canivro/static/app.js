'use strict';
const $ = (selector, root=document) => root.querySelector(selector);
const $$ = (selector, root=document) => [...root.querySelectorAll(selector)];
const text = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const localDate = () => new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);
const amount = (value,currency) => new Intl.NumberFormat('en',{style:'currency',currency}).format(value/100);
const number = value => new Intl.NumberFormat('en').format(value);
const kinds = {
  receipt:'Stock receipt',issue:'Stock issue',transfer:'Stock transfer',sale:'Sales invoice',purchase:'Purchase invoice',
  'sale-return':'Sales return','purchase-return':'Purchase return',receive:'Customer payment',pay:'Supplier payment',
  'cheque-in':'Cheque received','cheque-out':'Cheque issued','cheque-clear':'Clear cheque','cheque-return':'Return cheque',voucher:'Journal voucher'
};
const stockKinds=['receipt','issue','transfer'];
const lineKinds=[...stockKinds,'sale','purchase','sale-return','purchase-return'];
const contacts=['sale','purchase','sale-return','purchase-return','receive','pay','cheque-in','cheque-out'];
const menu=[
  ['overview','◈','Overview'],['stock','▦','Stock'],['sales','↔','Sales & purchases'],['accounts','▤','Accounts'],
  ['reports','▥','Reports'],['labels','▥','Barcode labels'],['admin','⊙','Administration']
];
let csrf,user,page='overview', catalog={}, accounts={}, docs=[], ledger=[], admin={}, generation=0;
let timeout, previewUrl;
const content=$('#content');
const dialog=$('#dialog');

async function api(url, data, pdf=false) {
  const response=await fetch(url,data===undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(data)});
  if(!response.ok){
    const error=await response.json().catch(()=>({error:'The request could not be completed.'}));
    throw new Error(error.error);
  }
  return pdf ? response.blob() : response.json();
}
function toast(message) {
  const element=$('#toast');
  element.textContent=message;
  element.hidden=false;
  clearTimeout(timeout);
  timeout=setTimeout(()=>element.hidden=true,4800);
}
function showSignIn() { $('#shell').hidden=true; $('#login').hidden=false; }
function showApp() {
  $('#login').hidden=true; $('#shell').hidden=false;
  $('#staff-name').textContent=user.username;
  $('#staff-role').textContent=user.role==='admin'?'Administrator':user.role;
  $('#avatar').textContent=user.username.slice(0,2).toUpperCase();
  $('#today').textContent=new Intl.DateTimeFormat('en',{dateStyle:'long'}).format(new Date());
  navigate('overview');
}
async function login(form){
  $('#login-error').textContent='';
  try {
    ({csrf,user}=await api('/api/login',form));
    showApp();
  } catch(error){$('#login-error').textContent=error.message;}
}
$('#login-form').addEventListener('submit',event=>{event.preventDefault();login(values(event.target));});
$('#demo-login')?.addEventListener('click',()=>login({username:'demo',password:'Canivro-Demo-2026'}));
$('#logout').addEventListener('click',async ()=>{
  try{await api('/api/logout',{});user=null;({csrf}=await api('/api/session'));showSignIn();}
  catch(error){toast(error.message);}
});
api('/api/session').then(result=>{({csrf,user}=result);user?showApp():showSignIn();}).catch(error=>{showSignIn();$('#login-error').textContent=error.message;});

const canStock=()=>user.role!=='accounts';
const canAccount=()=>user.role!=='stock';
const canSee=key=>!(['stock','labels'].includes(key)&&!canStock())&&!(['sales','accounts'].includes(key)&&!canAccount())&&(key!=='admin'||user.role==='admin');
const values=form=>Object.fromEntries(new FormData(form));
const isFinancial=kind=>!stockKinds.includes(kind);
const btn=(label,action,primary=false)=>`<button type="button" class="${primary?'primary':''}" data-action="${text(action)}">${text(label)}</button>`;
const dt=kind=>kinds[kind]||kind;
const pill=(value,low=false)=>`<span class="pill${low?' low':''}">${text(value)}</span>`;
const field=(label,name,value='',type='text',required=true)=>`<label>${text(label)}<input name="${text(name)}" type="${type}" value="${text(value)}" ${type==='number'?'min="0" step="any"':''} ${required?'required':''}></label>`;
const options=entries=>entries.map(entry=>`<option value="${text(entry[0])}">${text(entry[1])}</option>`).join('');
const select=(label,name,entries,selected='',placeholder='')=>`<label>${text(label)}<select name="${text(name)}">${placeholder?`<option value="">${text(placeholder)}</option>`:''}${entries.map(([key,val])=>`<option value="${text(key)}" ${String(key)===String(selected)?'selected':''}>${text(val)}</option>`).join('')}</select></label>`;
const names=data=>data.map(entry=>[entry.id,entry.name]);
const currency=['USD','LBP','EUR'].map(c=>[c,c]);
const table=(headers,records,empty='Nothing has been recorded yet.')=>records.length?`<table><thead><tr>${headers.map(key=>`<th>${text(key)}</th>`).join('')}</tr></thead><tbody>${records.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table>`:`<div class="empty">${text(empty)}</div>`;
const panel=(inner)=>`<div class="panel">${inner}</div>`;
const heading=(title,subtitle,actions='')=>`<div class="heading"><div><h1>${text(title)}</h1><p>${text(subtitle)}</p></div><div class="actions no-print">${actions}</div></div>`;

async function navigate(next){
  const ticket=++generation;
  page=next;
  const active=menu.find(entry=>entry[0]===page);
  $('#breadcrumb').textContent=active[2];
  $('#nav').innerHTML=menu.filter(([key])=>canSee(key)).map(([key,mark,label])=>`<button data-action="nav:${key}" class="${page===key?'active':''}" ${page===key?'aria-current="page"':''}><span class="nav-icon">${mark}</span>${label}</button>`).join('');
  content.innerHTML='<p>Loading…</p>';
  try {
    const result=await Promise.all([
      api('/api/catalog'),api('/api/documents'),canAccount()?api('/api/accounts'):null,
      page==='reports'&&canAccount()?api('/api/ledger'):null,page==='admin'?api('/api/admin'):null
    ]);
    if(ticket!==generation || !user)return;
    [catalog,docs,accounts,ledger,admin]=result;
    render();
  } catch(error) { if(ticket===generation)content.innerHTML=`<p class="error">${text(error.message)}</p>`; }
}
function documentTable(records){
  return table(['Document','Type','Contact / location','Date','Total',''],records.map(d=>[
    '<b>#'+d.id+'</b>',pill(dt(d.kind)),text(d.party||d.location||'—'),text(d.business_date),
    isFinancial(d.kind)?text(amount(d.total,d.currency)):'—',btn('Open','document:'+d.id)
  ]));
}
function render(){
  if(page==='overview'){
    const units=catalog.items.reduce((sum,item)=>sum+item.qty,0);
    const today=docs.filter(d=>d.business_date===localDate());
    const byCurrency=Object.entries(today.filter(d=>d.kind==='sale').reduce((totals,d)=>{totals[d.currency]=(totals[d.currency]||0)+d.total;return totals;},{}));
    const stat=(icon,label,total)=>`<div class="stat"><span class="symbol">${icon}</span><small>${text(label)}</small><strong>${text(total)}</strong></div>`;
    content.innerHTML=heading('Overview','See today’s activity and current stock.',(user.role==='admin'&&!catalog.items.length?btn('Import Access data','access-import'):'')+(canStock()?btn('Receive stock','post:receipt'):'')+(canAccount()?btn('New sale','post:sale',true):''))+
      `<div class="grid">${stat('▦','Units in stock',number(units))}${stat('◈','Active variants',number(catalog.items.length))}${stat('▤','Documents today',number(today.length))}${canAccount()?stat('$','Sales today',byCurrency.length?byCurrency.map(([c,v])=>amount(v,c)).join(' · '):'—'):''}</div>`+
      panel('<h2>Recent activity</h2>'+documentTable(docs.slice(0,8)));
  }
  if(page==='stock'){
    content.innerHTML=heading('Stock','Manage designs, size and color variants, and warehouse movements.',
      btn('Transfer','post:transfer')+btn('Issue stock','post:issue')+btn('Receive stock','post:receipt')+btn('Add variant','item:new',true))+
      panel(`<div class="toolbar"><input id="filter" placeholder="Search SKU, design, size or barcode" aria-label="Filter variants">${select('Category','category',names(catalog.categories),'','All categories')}${select('Location','location',names(catalog.locations),'','All locations')}</div><div id="listing"></div>`)+
      panel('<h2>Stock movements</h2>'+documentTable(docs.filter(d=>stockKinds.includes(d.kind)).slice(0,15)));
    const filter=()=>{
      const q=$('#filter').value.toLowerCase().trim(), c=$('[name=category]').value, l=$('[name=location]').value;
      $('#listing').innerHTML=table(['Design','Style details','Category','Barcode','On hand',''],catalog.items.filter(i=>
        (!c||i.category_id===Number(c))&&[i.sku,i.design,i.color,i.size,i.barcode].join(' ').toLowerCase().includes(q)).map(i=>{
          const qty=l?(catalog.levels.find(x=>x.item_id===i.id&&x.location_id===Number(l))?.qty||0):i.qty;
          return [`<b>${text(i.design)}</b><br><span class="sku">${text(i.sku)}</span>`,text(i.color+' / '+i.size),text(i.category||'—'),text(i.barcode||'—'),pill(number(qty),qty<=10),btn('Edit','item:'+i.id)];
        }),'No variants match your filters.');
    };
    $('.toolbar',content).addEventListener('input',filter);filter();
  }
  if(page==='sales'){
    content.innerHTML=heading('Sales & purchases','Post invoices and returns, then view or print the document.',
      btn('Purchase return','post:purchase-return')+btn('Sales return','post:sale-return')+btn('New purchase','post:purchase')+btn('New sale','post:sale',true))+
      panel(documentTable(docs.filter(d=>['sale','purchase','sale-return','purchase-return'].includes(d.kind))));
  }
  if(page==='accounts'){
    content.innerHTML=heading('Accounts','Manage contacts, settlements, journal vouchers and cheques.',
      btn('Add contact','party:new')+btn('Journal voucher','post:voucher')+btn('Supplier payment','post:pay')+btn('Customer payment','post:receive',true))+
      panel('<h2>Customers and suppliers</h2>'+table(['Code','Name','Type','Phone',''],accounts.parties.map(p=>[text(p.code),text(p.name),pill(p.kind),text(p.phone||'—'),btn('Edit','party:'+p.id)])))+
      panel('<div class="toolbar"><strong>Cheques</strong>'+btn('Cheque received','post:cheque-in')+btn('Cheque issued','post:cheque-out')+'</div>'+
        table(['Number','Bank','Contact','Due date','Amount','Status',''],accounts.cheques.map(c=>[text(c.number),text(c.bank),text(c.name),text(c.due),text(amount(c.total,c.currency)),pill(c.status),
          c.status==='Pending'?btn('Clear','cheque:cheque-clear:'+c.id)+btn('Return','cheque:cheque-return:'+c.id):''])) )+
      panel('<h2>Payments and vouchers</h2>'+documentTable(docs.filter(d=>isFinancial(d.kind)&&!lineKinds.includes(d.kind)).slice(0,20)));
  }
  if(page==='reports')renderReports();
  if(page==='labels'){
    content.innerHTML=heading('Barcode labels','Print the archived A4 three- or four-across layouts. Use Actual size in your print dialog.')+
      panel(`<form id="label-form"><div class="formgrid">${select('Layout','profile',[['four','Legacy four across'],['three','Legacy three across']])}${field('Copies per variant','copies',1,'number')}${field('Override row height (mm)','height','','number',false)}</div><button class="primary">Print preview</button><p class="error inline"></p></form>
      <div class="toolbar"><input id="label-search" placeholder="Find a variant or scan a barcode" aria-label="Filter barcode labels"></div><div id="label-items"></div>`);
    content.insertAdjacentHTML('beforeend',panel(`<h2>Archived label batches</h2>
      <form id="saved-labels"><div class="formgrid">${select('Saved label format','profile',[['three','Original three across'],['four','Original four across'],['group','Design group labels']])}
      ${field('Group page (optional)','group_page','','number',false)}${field('Override row height (mm)','height','','number',false)}</div>
      <button>Preview saved batch</button><p class="error inline"></p></form>`));
    submit($('#saved-labels'),async form=>{
      const blob=await api('/api/access/labels?'+new URLSearchParams(values(form)),undefined,true);
      showPdf(blob,'Saved Access label batch','canivro-legacy-labels.pdf');
    });
    $('#label-items').innerHTML=table(['Print','Design','SKU','Size','Barcode'],catalog.items.filter(i=>i.barcode).map(i=>[
      `<input type="checkbox" value="${i.id}" aria-label="Print label for ${text(i.sku)}">`,text(i.design),text(i.sku),text(i.size),text(i.barcode)]),'Add barcodes to your variants before printing.');
    $('#label-search').addEventListener('input',event=>$$('#label-items tbody tr').forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(event.target.value.toLowerCase())));
    submit($('#label-form'),async form=>{
      const blob=await api('/api/labels',{...values(form),items:$$('#label-items input:checked').map(i=>i.value)},true);
      showPdf(blob,'Barcode labels','canivro-labels.pdf');
    });
  }
  if(page==='admin'){
    content.innerHTML=heading('Administration','Set up your team, catalog reference data, accounts and backups.',btn('Back up now','backup',true))+
      `<div class="grid">${panel('<h3>Staff account</h3>'+adminForm('users',field('Username','username')+field('Password','password','','password')+select('Role','role',[['stock','Stock'],['accounts','Accounts'],['admin','Administrator']]),'Save staff account'))}
      ${panel('<h3>Catalog setup</h3>'+adminForm('categories',field('Category','name'),'Add category')+adminForm('locations',field('Location','name'),'Add location'))}
      ${panel('<h3>Ledger setup</h3>'+adminForm('chart',field('Account code','code')+field('Ledger account','name'),'Add account'))}</div>`+
      panel('<h2>Staff access</h2>'+table(['Username','Role','Status',''],admin.users.map(u=>[text(u.username),text(u.role),pill(u.active?'Active':'Disabled'),u.active&&u.id!==user.id?btn('Disable','disable:'+u.id):''])))+
      panel('<h2>Taleb Access data</h2><div class="toolbar">'+btn('Import Access database','access-import')+btn('Browse archived tables','access-open')+'</div>')+
      panel('<h2>Verified backups</h2>'+table(['Archive'],admin.backups.map(b=>[text(b)])))+
      panel('<h2>Audit history</h2>'+table(['Action','Staff','Reference','Time (UTC)'],admin.audit.map(a=>[text(a.action),text(a.username),text(a.detail),text(a.created)])));
    $$('form[data-kind]',content).forEach(f=>submit(f,async form=>{await api('/api/setup',{...values(form),kind:form.dataset.kind});toast('Changes saved.');await navigate('admin');}));
  }
}
function adminForm(kind,fields,label){return `<form data-kind="${kind}" class="rows">${fields}<button>${label}</button><p class="error inline"></p></form>`;}
function renderReports(){
  content.innerHTML=heading('Reports','Review stock levels, document activity and the accounting ledger.')+
    panel(`<form id="report-filter" class="actions no-print">${field('From','from','','date',false)}${field('To','to','','date',false)}
      ${canAccount()?select('Report','report',[['journal','Journal'],['trial','Trial balance'],['statement','Contact statement'],['documents','Documents'],['stock','Stock on hand']]):select('Report','report',[['stock','Stock on hand'],['documents','Stock documents']])}

      ${canAccount()?select('Contact','contact',names(accounts.parties),'','All contacts'):''}
      ${select('Paper','layout',[['auto','Automatic'],['portrait','A4 portrait'],['landscape','A4 landscape']])}
      <button>Apply filters</button><button type="button" id="report-pdf">Print preview</button><button type="button" id="report-export">Export CSV</button><p class="error inline"></p></form><div id="report-sheet"></div>`);
  let exported=[];
  const form=$('#report-filter');
  const report=async filters=>{
    const sheet=$('#report-sheet');
    const query=new URLSearchParams({from:filters.from||'',to:filters.to||'',contact:filters.contact||''});
    let headers, records;
    if(filters.report==='stock'){
      headers=['SKU','Design','Color','Size','Location','Units'];
      records=catalog.levels.map(l=>{const i=catalog.items.find(x=>x.id===l.item_id);return [i.sku,i.design,i.color,i.size,catalog.locations.find(x=>x.id===l.location_id)?.name,l.qty];});
    }else if(filters.report==='documents'){
      headers=['Document','Type','Date','Contact','Currency','Total'];
      records=(await api('/api/documents?'+query)).map(d=>[d.id,dt(d.kind),d.business_date,d.party,d.currency,(d.total/100).toFixed(2)]);
    }else {
      const entries=filters.from||filters.to||filters.contact?await api('/api/ledger?'+query):ledger;
      if(filters.report==='trial'){
        const totals=new Map();
        entries.forEach(j=>{const key=j.code+' '+j.currency;const v=totals.get(key)||[j.code,j.name,j.currency,0,0];v[3]+=j.debit;v[4]+=j.credit;totals.set(key,v);});
        headers=['Account','Name','Currency','Debit','Credit','Balance'];
        records=[...totals.values()].sort().map(j=>[...j.slice(0,3),(j[3]/100).toFixed(2),(j[4]/100).toFixed(2),((j[3]-j[4])/100).toFixed(2)]);
      }else{
        headers=['Date','Document','Contact','Account','Currency','Debit','Credit'];
        records=entries.filter(j=>filters.report==='journal'||j.party&&['1100','2000'].includes(j.code))
          .map(j=>[j.business_date,j.id,j.party,j.name,j.currency,(j.debit/100).toFixed(2),(j.credit/100).toFixed(2)]);
      }
    }
    exported=[headers,...records];
    sheet.innerHTML=table(headers,records.map(row=>row.map(text)));
  };
  submit(form,f=>report(values(f)));
  report(values(form)).catch(error=>toast(error.message));
  $('#report-export').addEventListener('click',()=>exportCsv(exported,'canivro-report.csv'));
  $('#report-pdf').addEventListener('click',async ()=>{
    try {
      const query=values(form);
      const blob=await api('/api/reports/pdf?'+new URLSearchParams({...query,type:query.report}),undefined,true);
      showPdf(blob,'Report print preview','canivro-report.pdf');
    } catch(error){$('.inline',form).textContent=error.message;}
  });
}
function exportCsv(data,name){
  const csv=data.map(row=>row.map(value=>{
    const cell=typeof value==='object'&&value!==null?JSON.stringify(value):String(value??'');
    const prefix=/^[=+@-]/.test(cell.trimStart())&&!/^-?\d+(\.\d+)?$/.test(cell)?"'":'';
    return '"'+prefix+cell.replaceAll('"','""')+'"';
  }).join(',')).join('\r\n');
  download(new Blob(['\uFEFF',csv],{type:'text/csv'}),name);
}
function showPdf(blob,title,name){
  if(previewUrl)URL.revokeObjectURL(previewUrl);
  previewUrl=URL.createObjectURL(blob);
  modal(title,`<div class="preview-bar"><small>Use Actual size for labels. The PDF viewer includes print and zoom controls.</small>
      <a class="link-button" href="${previewUrl}" target="_blank" rel="noopener">Open PDF / Print</a>
      <a class="link-button" href="${previewUrl}" download="${text(name)}">Save PDF</a></div>
      <iframe class="pdf-preview" title="${text(title)}" src="${previewUrl}"></iframe>`);
}
dialog.addEventListener('close',()=>{
  if(previewUrl){const previous=previewUrl;previewUrl=null;setTimeout(()=>URL.revokeObjectURL(previous),30000);}
});
async function importAccess(){
  modal('Import Taleb Access data',`<form id="access-import-form" class="rows">
    <p>Choose the data back end from your extracted Taleb archive, typically EstTaleb26T.mdb.</p>
    <label>Access data file <input type="file" name="database" accept=".mdb" required></label>
    <button class="primary">Review database</button><div id="access-review"></div><p class="error inline"></p>
  </form>`);
  const form=$('#access-import-form'), area=$('#access-review');
  let fingerprint='';
  async function upload(action){
    const body=new FormData(form);
    body.append('action',action);body.append('fingerprint',fingerprint);
    const response=await fetch('/api/access/import',{method:'POST',headers:{'X-CSRF-Token':csrf},body});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error);
    return result;
  }
  form.querySelector('input').addEventListener('change',()=>{fingerprint='';area.replaceChildren();});
  submit(form,async ()=>{
    const result=await upload('review');
    const r=result.sha256?result:result.review;
    fingerprint=r.sha256;
    area.innerHTML=`<h3>Import review</h3><p>${number(r.tables)} tables · ${number(r.rows)} source rows</p>
      ${r.opening_error?`<p class="error">${text(r.opening_error)}</p>`:`<p>${number(r.variants)} variants · ${number(r.contacts)} contacts · ${number(r.units)} opening units</p>
       <p>Opening stock posts to Main warehouse. Original accounting entries remain in the read-only archive.</p>
       <button type="button" data-mode="opening" class="primary">Import opening data</button>`}
      <button type="button" data-mode="archive">Keep archive only</button>`;
    $$('[data-mode]',area).forEach(button=>button.addEventListener('click',async ()=>{
      const controls=$$('button',form);
      controls.forEach(control=>control.disabled=true);
      try{await upload(button.dataset.mode);dialog.close();toast('Access data preserved.');await navigate('admin');}
      catch(error){$('.inline',form).textContent=error.message;controls.forEach(control=>control.disabled=false);}
    }));
  });
}
async function browseAccess(){
  const result=await api('/api/access');
  if(!result.source){modal('Archived Access data','<p>Choose Import Access database to preserve your Taleb back end and browse its tables.</p>');return;}
  modal('Archived Access data',`<div class="compound"><p>${text(result.source.filename)} · ${text(result.source.imported)} UTC</p><a href="/api/access/original">Download original MDB</a></div>
    <div class="formgrid">${select('Source table','source_table',result.tables.map(t=>[t.name,t.name+' · '+t.row_count+' rows']))}
    <label>Search rows<input id="archive-search"></label><div><button id="archive-export" type="button">Export table CSV</button></div></div><div id="archive-rows" class="archive-grid"></div>`);
  const picker=$('[name=source_table]',dialog);
  let displayed,current,ticket=0;
  const render=()=>{
    const query=$('#archive-search',dialog).value.toLowerCase();
    const stringify=v=>typeof v==='object'&&v!==null?JSON.stringify(v):String(v??'');
    displayed=current.rows.filter(row=>row.some(value=>stringify(value).toLowerCase().includes(query)));
    $('#archive-rows',dialog).innerHTML=table(current.columns,displayed.slice(0,200).map(row=>row.map(v=>text(stringify(v)))))+
       (displayed.length>200?`<p>Showing 200 of ${number(displayed.length)} rows. CSV includes all matching rows.</p>`:'');
  };
  async function choose(){
    const attempt=++ticket;
    const data=await api('/api/access/table?'+new URLSearchParams({table:picker.value}));
    if(attempt===ticket&&picker.isConnected){current=data;render();}
  }
  picker.addEventListener('change',()=>choose().catch(error=>toast(error.message)));
  $('#archive-search',dialog).addEventListener('input',()=>current&&render());
  $('#archive-export',dialog).addEventListener('click',()=>current&&exportCsv([current.columns,...displayed],picker.value+'.csv'));
  await choose();
}
function download(blob,name){
  const object=URL.createObjectURL(blob);
  const a=document.createElement('a');
  a.href=object;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(object),20000);
}
function modal(title,body){
  $('#dialog-content').innerHTML=`<div class="modal-head"><h2>${text(title)}</h2><button type="button" data-action="close" aria-label="Close dialog">×</button></div>`+body;
  if(!dialog.open)dialog.showModal();
}
function submit(form,action){
  form.addEventListener('submit',async event=>{
    event.preventDefault();
    if(form.dataset.saving)return;
    form.dataset.saving='1';
    const primary=$('button:not([type=button])',form);
    const error=$('.inline',form);
    if(error)error.textContent='';
    if(primary)primary.disabled=true;
    try{await action(form);}catch(issue){if(error)error.textContent=issue.message;else toast(issue.message);}
    finally{delete form.dataset.saving;if(primary)primary.disabled=false;}
  });
}
function editEntity(type,id){
  const item=type==='item';
  const row=(item?catalog.items:accounts.parties).find(x=>String(x.id)===id)||{};
  const form=item?
    field('SKU','sku',row.sku)+field('Design','design',row.design)+field('Color','color',row.color)+field('Size','size',row.size)+
    field('Textile','textile',row.textile,'text',false)+select('Category','category',names(catalog.categories),row.category_id,'No category')+
    field('Barcode','barcode',row.barcode,'text',false)+field('Unit price','price',(row.price||0)/100,'number')+select('Currency','currency',currency,row.currency):
    field('Code','code',row.code)+field('Name','name',row.name)+select('Type','kind',['Customer','Supplier','Both'].map(v=>[v,v]),row.kind)+
    field('Phone','phone',row.phone,'text',false)+field('Address','address',row.address,'text',false);
  modal((row.id?'Edit ':'Add ')+(item?'variant':'contact'),`<form><div class="formgrid">${form}</div><p class="error inline"></p><button class="primary">Save</button></form>`);
  submit($('form',dialog),async f=>{await api(item?'/api/items':'/api/parties',{...values(f),id:row.id});dialog.close();toast('Saved.');await navigate(page);});
}
function uuid(){
  const bytes=crypto.getRandomValues(new Uint8Array(16));bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
  return [...bytes].map((b,i)=>([4,6,8,10].includes(i)?'-':'')+b.toString(16).padStart(2,'0')).join('');
}
function editDocument(kind,cheque){
  const withLines=lineKinds.includes(kind), refund=kind.endsWith('-return')&&withLines;
  const payable=['purchase','purchase-return','pay','cheque-out'].includes(kind);
  const hasCheque=kind==='cheque-in'||kind==='cheque-out';
  const explicitAmount=!withLines&&!cheque;
  const old=docs.filter(d=>d.kind===(kind==='sale-return'?'sale':'purchase'));
  const parties=(accounts?.parties||[]).filter(p=>p.kind==='Both'||p.kind===(payable?'Supplier':'Customer'));
  const chart=(accounts?.chart||[]).map(c=>[c.code,c.code+' · '+c.name]);
  const reference=uuid();
  modal(dt(kind),`<form id="posting"><div class="formgrid">${field('Date','business_date',localDate(),'date')}
    ${cheque?'':select('Currency','currency',currency)}${contacts.includes(kind)?select(payable?'Supplier':'Customer','party',names(parties),'','Select contact'):''}
    ${withLines?select('Location','location',names(catalog.locations)):''}
    ${kind==='transfer'?select('Destination','destination',names(catalog.locations),'','Select destination'):''}
    ${refund?select('Original document','original',old.map(d=>[d.id,'#'+d.id+' '+(d.party||'')]),'','Select invoice'):''}
    ${explicitAmount?field('Amount','amount','','number'):''}${kind==='voucher'?select('Debit account','debit',chart)+select('Credit account','credit',chart):''}
    ${hasCheque?field('Bank','bank')+field('Cheque number','number')+field('Due date','due','','date'):''}
    ${field('Memo','memo','','text',false)}</div>
    ${withLines?`<div id="scan-row" class="compound">${field('Scan barcode or enter SKU','scan','','text',false)}<button type="button" id="scan">Find item</button></div><div id="matched"></div><div id="lines"></div><button type="button" id="add-line">Add line</button>`:''}
    <p class="error inline"></p><button class="primary">Post document</button></form>`);
  const form=$('#posting');
  let originals=[];
  function line(itemId=''){
    const slot=document.createElement('div');
    slot.className='line';
    const available=refund?originals.map(i=>[i.id,i.sku+' · '+i.description]):
      catalog.items.map(i=>[i.id,i.sku+' · '+i.design+' / '+i.color+' / '+i.size]);
    slot.innerHTML=select(refund?'Original item':'Variant','item',available,itemId,'Select variant')+field('Units','qty',1,'number')+
      ((!refund&&['sale','purchase'].includes(kind))?field('Unit price','price','','number',false):'<span></span>')+`<button type="button" aria-label="Remove line">×</button>`;
    const price=$('[name=price]',slot);
    function setPrice(){
      const chosen=catalog.items.find(i=>i.id===Number($('[name=item]',slot).value));
      const selected=$('[name=currency]',form)?.value;
      if(price)price.value=chosen&&selected===chosen.currency?(chosen.price/100).toFixed(2):'';
    }
    $('[name=item]',slot).addEventListener('change',setPrice);setPrice();
    $('button',slot).addEventListener('click',()=>slot.remove());
    $('#lines').append(slot);
  }
  if(withLines){
    $('#add-line').addEventListener('click',()=>line());
    if(refund){
      $('#scan-row').hidden=true;
      $('[name=original]',form).addEventListener('change',async event=>{
        const chosen=event.target.value;
        try{
          const info=chosen?await api('/api/documents/'+chosen):null;
          if(event.target.value!==chosen || !form.isConnected)return;
          originals=info?.lines||[];
          $('#lines').replaceChildren();
          if(info){$('[name=party]',form).value=info.document.party_id;$('[name=currency]',form).value=info.document.currency;line();}
        }catch(error){if(form.isConnected)$('.inline',form).textContent=error.message;}
      });
    }else{
      const scan=()=>{
        const field=$('[name=scan]',form), q=field.value.toLowerCase().trim();
        if(!q)return;
        const aliases=new Set((catalog.aliases||[]).filter(a=>a.barcode.toLowerCase()===q).map(a=>a.item_id));
        const matches=catalog.items.filter(i=>aliases.has(i.id)||i.barcode.toLowerCase()===q||i.sku.toLowerCase()===q);
        $('#matched').replaceChildren();
        if(matches.length===1){line(matches[0].id);field.value='';}
        else if(matches.length){
          $('#matched').textContent='Choose the scanned variant ';
          for(const match of matches){
            const b=document.createElement('button');b.type='button';
            b.textContent=match.design+' · '+match.color+' · '+match.size;
            b.addEventListener('click',()=>{line(match.id);$('#matched').replaceChildren();field.value='';field.focus();});
            $('#matched').append(b);
          }
        }else $('#matched').textContent='No matching SKU or barcode.';
      };
      $('#scan').addEventListener('click',scan);
      $('[name=scan]',form).addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();scan();}});
      line();
    }
  }
  submit(form,async f=>{
    const data=values(f);
    data.lines=$$('.line',f).filter(row=>$('[name=item]',row).value).map(row=>{
      const pick=Number($('[name=item]',row).value);
      return {item:refund?originals.find(r=>r.id===pick)?.item_id:pick,original_line:refund?pick:null,
        qty:$('[name=qty]',row).value,price:$('[name=price]',row)?.value};
    });
    const saved=await api('/api/documents',{...data,kind,reference,cheque,currency:data.currency||'USD'});
    dialog.close();
    toast('Document #'+saved.id+' posted.');
    await navigate(page);
    if(isFinancial(kind))await detail(saved.id);
  });
}
async function detail(id){
  const info=await api('/api/documents/'+id);
  const d=info.document;
  const financial=isFinancial(d.kind);
  const rows=info.lines.map(i=>[text(i.sku),text(i.description),text(i.qty),financial?text(amount(i.price,d.currency)):'—',financial?text(amount(i.price*i.qty,d.currency)):'—']);
  const title=dt(d.kind)+' #'+d.id;
  const markup=`<div class="review"><p>${text(d.business_date)} · ${text(d.party||d.location||'Canivro')}${d.destination?' → '+text(d.destination):''}</p>
    ${d.address?`<p>${text(d.address)}</p>`:''}${d.memo?`<p>${text(d.memo)}</p>`:''}
    ${rows.length?table(['SKU','Item','Units','Unit price','Total'],rows):''}${financial?`<h3>Total ${text(amount(d.total,d.currency))}</h3>`:''}
    ${info.journal.length?table(['Ledger account','Debit','Credit'],info.journal.map(j=>[text(j.name),text(amount(j.debit,d.currency)),text(amount(j.credit,d.currency))])):''}</div>`;
  modal(title,markup+btn('Print preview','print-document',true));
  $('[data-action=print-document]',dialog).addEventListener('click',async ()=>{
    try{
      const blob=await api('/api/documents/'+id+'/pdf',undefined,true);
      showPdf(blob,title,'canivro-document-'+id+'.pdf');
    }catch(error){toast(error.message);}
  });
}

document.addEventListener('click',async event=>{
  const control=event.target.closest('button[data-action]');
  if(!control)return;
  const [type,id,extra]=control.dataset.action.split(':');
  try{
    if(type==='nav')await navigate(id);
    if(type==='item'||type==='party')editEntity(type,id);
    if(type==='post')editDocument(id);
    if(type==='cheque')editDocument(id,extra);
    if(type==='document')await detail(id);
    if(type==='close')dialog.close();
    if(type==='print')$('#report-pdf')?.click();
    if(type==='access-import')await importAccess();
    if(type==='access-open')await browseAccess();
    if(type==='backup'){control.disabled=true;try{const result=await api('/api/backup',{});toast('Verified backup '+result.file);await navigate('admin');}finally{control.disabled=false;}}
    if(type==='disable'&&window.confirm('Disable this staff account?')){await api('/api/setup',{kind:'disable',user:id});await navigate('admin');}
  }catch(error){toast(error.message);}
});
