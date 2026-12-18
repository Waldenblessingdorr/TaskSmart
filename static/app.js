const $ = id => document.getElementById(id);
let state = null, view = 'all', editing = null, busy = false;
const form = $('task-form'), dialog = $('task-dialog');
const today = new Date();
$('today').textContent = today.toLocaleDateString(undefined,{weekday:'long',month:'long',day:'numeric'});
const localDate = () => new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);

async function api(path,method='GET',body){
  const response=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});
  let data;
  try { data=await response.json(); } catch { throw Error('Server unavailable. Try again.'); }
  if(!response.ok) throw Error(Array.isArray(data.detail)?data.detail.map(e=>e.msg).join('; '):data.detail||'Request failed');
  return data;
}
function element(tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}
function button(text,fn){
  const b=element('button',text);b.type='button';b.addEventListener('click',fn);return b;
}
function openForm(task=null){
  editing=task?.id??null;
  form.reset();
  $('form-title').textContent=editing?'Edit task':'New task';
  $('form-error').textContent='';
  if(task) for(const key of ['title','notes','priority','minutes','due_date'])form.elements[key].value=task[key]??'';
  dialog.showModal();
}
async function refresh(){
  state=await api('/dashboard');
  draw();
}
async function action(fn){
  if(busy)return;
  busy=true;
  $('notice').textContent='';
  try{await fn();await refresh();}
  catch(e){$('notice').textContent=e.message;try{await refresh();}catch{}}
  finally{busy=false;}
}
function draw(){
  const p=state.progress;
  for(const key of ['total','remaining','completed'])$(key).textContent=p[key];
  $('percent').textContent=p.percent+'%';$('progress').value=p.percent;
  const rec=state.recommended,alt=state.alternative;
  $('rec-title').textContent=rec?rec.title:"What's your next move?";
  $('rec-reason').textContent=rec?'Suggested because of '+rec.reason+'.':p.total?'All tasks completed. Nice work!':'Add a task to get a personalized recommendation.';
  $('rec-done').hidden=!rec;
  $('feedback-box').hidden=!(rec&&alt);
  $('alt-title').textContent=alt?'Alternative: '+alt.title:'';
  $('feedback-count').textContent=state.feedback_count+' preference comparisons saved';
  renderList();
}
function renderList(){
  if(!state)return;
  const list=$('task-list');list.replaceChildren();
  const q=$('search').value.trim().toLowerCase();
  const tasks=state.tasks.filter(t=>(view==='all'||(view==='done'?t.completed:!t.completed))&&[t.title,t.notes].some(x=>x.toLowerCase().includes(q)));
  if(!tasks.length){
    list.append(element('div',q?'No matching tasks.':view==='done'?'No completed tasks yet.':'Nothing here yet. Add a task to get started.','empty'));return;
  }
  for(const t of tasks){
    const row=element('article',undefined,'task'+(t.completed?' done':''));
    const check=element('input');check.type='checkbox';check.className='task-check';check.checked=!!t.completed;check.setAttribute('aria-label','Mark '+t.title+(t.completed?' incomplete':' complete'));
    check.addEventListener('change',()=>action(()=>api('/tasks/'+t.id,'PATCH',{completed:check.checked})));
    const body=element('div',undefined,'task-text');
    body.append(element('div',t.title,'task-title'));
    if(t.notes)body.append(element('div',t.notes,'task-notes'));
    const meta=element('div',undefined,'task-meta');
    meta.append(element('span',['','Low','Medium','High'][t.priority],'pill p'+t.priority),
      element('span',t.minutes+' min'));
    if(t.due_date)meta.append(element('span','Due '+t.due_date,!t.completed&&t.due_date<localDate()?'overdue':''));
    if(state.recommended?.id===t.id)meta.append(element('span','✦ Suggested next'));
    body.append(meta);
    const controls=element('div',undefined,'tools');
    controls.append(button('Edit',()=>openForm(t)),button('Delete',()=>{
      if(confirm('Delete "'+t.title+'"?'))action(()=>api('/tasks/'+t.id,'DELETE'));
    }));
    row.append(check,body,controls);list.append(row);
  }
}
$('new-task').addEventListener('click',()=>openForm());
$('cancel').addEventListener('click',()=>dialog.close());
$('close-dialog').addEventListener('click',()=>dialog.close());
form.addEventListener('submit',async e=>{
  e.preventDefault(); if(busy)return;busy=true;
  const submit=form.querySelector('[type=submit]');submit.disabled=true;
  const f=new FormData(form);
  const data={title:f.get('title'),notes:f.get('notes'),priority:Number(f.get('priority')),minutes:Number(f.get('minutes')),due_date:f.get('due_date')||null};
  try{ await api(editing?'/tasks/'+editing:'/tasks',editing?'PUT':'POST',data);dialog.close();await refresh();}
  catch(err){ if(dialog.open)$('form-error').textContent=err.message;else $('notice').textContent=err.message;}
  finally{busy=false;submit.disabled=false;}
});
$('rec-done').addEventListener('click',()=>{if(state?.recommended)action(()=>api('/tasks/'+state.recommended.id,'PATCH',{completed:true}));});
function compare(preferAlternative){
  const a=state?.recommended,b=state?.alternative;
  if(a&&b)action(()=>api('/feedback','POST',{chosen_id:(preferAlternative?b:a).id,alternative_id:(preferAlternative?a:b).id}));
}
$('prefer-rec').addEventListener('click',()=>compare(false));
$('prefer-alt').addEventListener('click',()=>compare(true));
$('search').addEventListener('input',renderList);
document.querySelectorAll('.nav').forEach(btn=>btn.addEventListener('click',()=>{
  view=btn.dataset.filter;
  document.querySelectorAll('.nav').forEach(b=>b.classList.toggle('active',b===btn));
  $('view-title').textContent={all:'Your tasks',open:'Upcoming tasks',done:'Completed tasks'}[view];
  renderList();
}));
refresh().catch(e=>$('notice').textContent=e.message);
