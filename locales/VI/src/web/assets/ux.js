                                                                                 
(() => {
 'use strict';
 const $ = (id) => document.getElementById(id);
 const nav = [...document.querySelectorAll('.ux-nav-link')];
 const sidebar = $('ux-sidebar');
 const menu = $('ux-menu');
 const overlay = $('ux-overlay');
 function toggleMenu(open) {
   sidebar.classList.toggle('open', open);
   overlay.hidden = !open;
   menu.setAttribute('aria-expanded', String(open));
   menu.setAttribute('aria-label', open ? 'Đóng menu' : 'Mở menu');
 }
 menu.addEventListener('click', () => toggleMenu(!sidebar.classList.contains('open')));
 overlay.addEventListener('click', () => toggleMenu(false));
 nav.forEach(link => link.addEventListener('click', () => toggleMenu(false)));
 const topButton = document.createElement('button');
 topButton.type='button'; topButton.className='ux-back-to-top';topButton.textContent='↑';
 topButton.setAttribute('aria-label','Trở lại đầu trang');topButton.title='Lên đầu trang';
 topButton.addEventListener('click', () => window.scrollTo({top:0,behavior:'smooth'}));
 document.body.appendChild(topButton);
 const exitButton = document.createElement('button');
 exitButton.type='button';exitButton.className='ux-presentation-exit';exitButton.textContent='✕ Thoát trình chiếu (Esc)';
 document.body.appendChild(exitButton);
                                                                           
                                                                            
                                                                                
 const present = $('ux-present');
 const PERSIST_KEY='aco-wsn-presentation-mode';
 const deck=nav.map(link=>{
   const url=new URL(link.getAttribute('href'),document.baseURI);
   const caption=link.cloneNode(true);
   caption.querySelector('[aria-hidden="true"]')?.remove();
   return {href:url.pathname+url.hash,path:url.pathname,hash:url.hash,
           label:caption.textContent.trim()};
 }).filter(entry=>entry.path.startsWith('/')&&!entry.path.startsWith('//'));
 let activeStage=0;
 const presentationNav=document.createElement('div');
 presentationNav.className='ux-presentation-nav';
 presentationNav.setAttribute('role','group');
 presentationNav.setAttribute('aria-label','Điều hướng giữa các trang và mục khi trình chiếu');
 const prevStage=document.createElement('button');
 prevStage.type='button';prevStage.className='ux-stage-prev';
 prevStage.textContent='← Trước';prevStage.setAttribute('aria-label','Mục trước trong trình chiếu');
 const stageLabel=document.createElement('span');
 stageLabel.className='ux-stage-label';stageLabel.setAttribute('aria-live','polite');
 const jumpStage=document.createElement('select');
 jumpStage.className='ux-stage-select';
 jumpStage.setAttribute('aria-label','Chuyển đến trang hoặc mục');
 jumpStage.title='Chuyển trang trong chế độ trình chiếu';
 deck.forEach((entry,index)=>{
   const option=document.createElement('option');
   option.value=String(index);option.textContent=entry.label;
   jumpStage.appendChild(option);
 });
 const nextStage=document.createElement('button');
 nextStage.type='button';nextStage.className='ux-stage-next';
 nextStage.textContent='Tiếp →';nextStage.setAttribute('aria-label','Mục tiếp theo trong trình chiếu');
 presentationNav.append(prevStage,stageLabel,jumpStage,nextStage);
 document.body.appendChild(presentationNav);
 function readPresentation(){try{return window.sessionStorage.getItem(PERSIST_KEY)==='1';}catch(e){return false;}}
 function rememberPresentation(enabled){try{if(enabled)window.sessionStorage.setItem(PERSIST_KEY,'1');else window.sessionStorage.removeItem(PERSIST_KEY);}catch(e){                                         }}
 function currentDeckIndex(){
   const here=(window.location.pathname==='/v113'?'/':window.location.pathname)+window.location.hash;
   let index=deck.findIndex(entry=>entry.href===here);
   if(index<0)index=deck.findIndex(entry=>entry.path===(window.location.pathname==='/v113'?'/':window.location.pathname)&&!entry.hash);
   return Math.max(0,index);
 }
 function updateStageLabel(){
   activeStage=currentDeckIndex();
   stageLabel.textContent=`${activeStage+1}/${deck.length}`;
   jumpStage.value=String(activeStage);
   prevStage.disabled=activeStage===0;
   nextStage.disabled=activeStage===deck.length-1;
 }
 function goStage(index){
   if(!document.body.classList.contains('presenting'))return;
   const target=deck[index];if(!target)return;
   if(target.path===(window.location.pathname==='/v113'?'/':window.location.pathname)){
     if(target.hash){
                                                                               
       if(window.location.hash!==target.hash)window.location.hash=target.hash;
       document.querySelector(target.hash)?.scrollIntoView({behavior:'smooth',block:'start'});
     }else{
       if(window.location.hash)window.history.pushState(null,'',target.path);
       window.scrollTo({top:0,behavior:'smooth'});
     }
     const section=target.hash?$(target.hash.slice(1)):$('overview');
     const heading=section?.matches('h1,h2')?section:section?.querySelector('h1,h2');
     if(heading){
       heading.setAttribute('tabindex','-1');
       heading.focus({preventScroll:true});
     }
     updateStageLabel();
     setActive(target.hash.slice(1)||'overview');
   }else{
     rememberPresentation(true);
     window.location.assign(target.href);
   }
 }
 prevStage.addEventListener('click',()=>goStage(activeStage-1));
 nextStage.addEventListener('click',()=>goStage(activeStage+1));
 jumpStage.addEventListener('change',()=>goStage(Number(jumpStage.value)));
 function setPresent(flag){
   document.body.classList.toggle('presenting',flag);
   present.setAttribute('aria-pressed',String(flag));
   present.textContent=flag?'✕ Thoát chế độ trình chiếu':'⛶ Chế độ trình chiếu';
   rememberPresentation(flag);
   if(flag)toggleMenu(false);
   presentationNav.setAttribute('aria-hidden',String(!flag));
   updateStageLabel();
 }
 present.addEventListener('click',()=>setPresent(!document.body.classList.contains('presenting')));
 exitButton.addEventListener('click',()=>setPresent(false));
 window.addEventListener('hashchange',updateStageLabel);
 window.addEventListener('popstate',updateStageLabel);
 window.addEventListener('pageshow',event=>{
   if(event.persisted)setPresent(readPresentation());
 });
 document.addEventListener('keydown',(event)=>{
   const typing=event.target?.closest?.('input,select,textarea,[contenteditable="true"]');
   if(event.key==='Escape'){
     if(document.body.classList.contains('presenting'))setPresent(false);
     else toggleMenu(false);
     return;
   }
   if(typing||event.altKey||event.ctrlKey||event.metaKey)return;
   if(event.key==='p'||event.key==='P'){
     event.preventDefault();setPresent(!document.body.classList.contains('presenting'));return;
   }
   if(!document.body.classList.contains('presenting'))return;
   if(event.key==='ArrowRight'||event.key==='PageDown'){event.preventDefault();goStage(activeStage+1);}
   if(event.key==='ArrowLeft'||event.key==='PageUp'){event.preventDefault();goStage(activeStage-1);}
 });
 if(readPresentation())setPresent(true);
 else updateStageLabel();
 const page=window.location.pathname;
 const setActive = (id) => nav.forEach(link=>{
   const href=link.getAttribute('href');
   const extraPages=['/intel-lab','/bao-cao','/mo-hinh','/aco-tung-buoc','/phan-tich','/kiem-chung-thuat-toan'];
   const active=extraPages.includes(page)?href===page:(href==='/'&&id==='overview'||href==='/#'+id);
   link.classList.toggle('active',active);
   if(active)link.setAttribute('aria-current','location');else link.removeAttribute('aria-current');
 });
 let scrolling=false;
 window.addEventListener('scroll',()=>{
   if(scrolling)return;scrolling=true;
   requestAnimationFrame(()=>{
     topButton.classList.toggle('show',window.scrollY>480);
     const ordered=['overview','validation-section','benchmark-section','seed-coverage-section','simulator-section'];
     let current='overview';
     if(!['/intel-lab','/bao-cao','/mo-hinh','/aco-tung-buoc','/phan-tich','/kiem-chung-thuat-toan'].includes(page)){
       for(const id of ordered){const node=$(id);if(node&&node.getBoundingClientRect().top<window.innerHeight*.38)current=id;}
     }
     setActive(current);scrolling=false;
   });
 },{passive:true});
 const goTo=id=>{
   if(document.body.classList.contains('presenting')){
     const stage=deck.findIndex(entry=>entry.href==='/#'+id);
     if(stage>=0){goStage(stage);return;}
   }
   $(id)?.scrollIntoView({behavior:'smooth',block:'start'});
 };
 document.querySelectorAll('[data-go]').forEach(button=>button.addEventListener('click',()=>{
    switch(button.dataset.go){
      case 'grid7': if($('side')) $('side').value='7';goTo('simulator-section');break;
      case 'intel': window.location.assign('/intel-lab');break;
      case 'benchmark':goTo('benchmark-section');break;
    }
 }));
 setActive(window.location.hash.slice(1)||'overview');
 window.addEventListener('hashchange',()=>setActive(window.location.hash.slice(1)||'overview'));
 fetch('/api/v113/results',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();
   const status=$('ux-status');status.classList.add('ready');
   status.lastChild.textContent=' Dữ liệu / Máy chủ sẵn sàng';
 }).catch(()=>{
   const status=$('ux-status');status.classList.add('error');
   status.lastChild.textContent=' Không thể kết nối máy chủ';
 });
})();
