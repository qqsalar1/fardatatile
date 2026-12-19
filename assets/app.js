(function(){
var ROOT=document.documentElement.getAttribute('data-root')||'/';
function norm(s){return (s||'').replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/[\u200c\u064B-\u065F]/g,'').replace(/\s+/g,' ').trim()}
var geo=null,geoP=null;
function loadGeo(){if(geoP)return geoP;geoP=fetch(ROOT+'data/geo.json').then(function(r){return r.json()}).then(function(g){geo=g;
 g.items=[];g.p.forEach(function(p,pi){g.items.push({n:p[0],k:norm(p[0]),s:'استان',u:p[1],w:0,pi:pi})});
 g.c.forEach(function(c,ci){g.items.push({n:c[0],k:norm(c[0]),s:'شهرستان، استان '+g.p[c[1]][0],u:c[2],w:1,ci:ci})});
 g.t.forEach(function(t){var ci=g.b[t[1]][1],c=g.c[ci];g.items.push({n:t[0],k:norm(t[0]),s:'شهر، شهرستان '+c[0],u:c[2],w:2,ci:ci})});
 g.b.forEach(function(b){var c=g.c[b[1]];g.items.push({n:'بخش '+b[0],k:norm(b[0]),s:'شهرستان '+c[0],u:c[2],w:3,ci:b[1]})});
 return g});return geoP}
function render(box,list,q){if(!q){box.classList.remove('show');box.innerHTML='';return}
 if(!list.length){box.innerHTML='<a href="javascript:void 0"><span>چیزی پیدا نشد</span><small>اسم استان، شهرستان، شهر یا بخش را بنویسید</small></a>';box.classList.add('show');return}
 box._list=list.slice(0,30);box.innerHTML=box._list.map(function(i,ix){return '<a href="'+i.u+'" data-ix="'+ix+'"><span>'+i.n+'</span><small>'+i.s+'</small></a>'}).join('');box.classList.add('show')}
function rank(items,q){var a=[],b=[];items.forEach(function(i){if(i.k.indexOf(q)===0)a.push(i);else if(i.k.indexOf(q)>0)b.push(i)});
 function srt(x,y){return x.w-y.w||x.k.length-y.k.length}return a.sort(srt).concat(b.sort(srt))}
function bindSearch(input,box,getItems){var t;input.addEventListener('input',function(){clearTimeout(t);t=setTimeout(function(){var q=norm(input.value);if(q.length<2){render(box,[],'');return}
 Promise.resolve(getItems()).then(function(items){render(box,rank(items,q),q)})},120)});
 input.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();var a=box.querySelector('a[data-ix]');if(!a)return;if(box===document.getElementById('qr')&&document.getElementById('qcard')){a.click()}else{location.href=a.href}}});
 document.addEventListener('click',function(e){if(!box.contains(e.target)&&e.target!==input)box.classList.remove('show')})}
var stP=null;function loadSt(){if(!stP)stP=fetch(ROOT+'data/st.json').then(function(r){return r.json()});return stP}
function esc(x){return String(x||'').replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function rowsHtml(st,cells){return cells.map(function(c,i){var s=c[2]!==''?st.src[c[2]]:null;return '<div class="qrow"><span class="qcat">'+esc(st.cats[i])+'</span><span class="chip '+c[0]+'">'+esc(st.lab[c[0]])+'</span>'+(c[1]?'<small>'+esc(c[1])+'</small>':'')+(s?' <a class="srci" href="'+esc(s[1])+'" target="_blank" rel="nofollow noopener" title="منبع: '+esc(s[0])+'">منبع: '+esc(s[0])+'</a>':'')+'</div>'}).join('')}
function getMy(){try{return JSON.parse(localStorage.getItem('ft_my')||'null')}catch(e){return null}}
function setMy(v){try{v?localStorage.setItem('ft_my',JSON.stringify(v)):localStorage.removeItem('ft_my')}catch(e){}}
function cardHtml(g,st,it,mine){var h='',txt='',url='',img='';
 function line(cells){return cells.map(function(c,i){return st.cats[i]+': '+st.lab[c[0]]+(c[1]?' ('+c[1]+')':'')}).join('؛ ')}
 if(it.ci!=null){var c=g.c[it.ci],pi=c[1];url=location.origin+c[2];img=st.pimg[pi];txt=c[0]+' برای '+st.forShort+': '+line(st.c[it.ci])+'.';
  h='<div class="qhead">'+(mine?'<span class="mytag">شهر من</span>':'')+'<b>'+esc(it.n)+'</b><small>'+esc(it.s||('شهرستان، استان '+g.p[pi][0]))+'</small></div><div class="qsec"><div class="qt">شهرستان '+esc(c[0])+'</div>'+rowsHtml(st,st.c[it.ci])+'</div><div class="qsec"><div class="qt">استان '+esc(g.p[pi][0])+'</div>'+rowsHtml(st,st.p[pi])+'</div><a class="qmore" href="'+c[2]+'">صفحه‌ی کامل شهرستان '+esc(c[0])+' ←</a>'}
 else{var p=g.p[it.pi];url=location.origin+p[1];img=st.pimg[it.pi];txt='استان '+p[0]+' برای '+st.forShort+': '+line(st.p[it.pi])+'.';
  h='<div class="qhead">'+(mine?'<span class="mytag">شهر من</span>':'')+'<b>استان '+esc(p[0])+'</b></div><div class="qsec">'+rowsHtml(st,st.p[it.pi])+'</div><a class="qmore" href="'+p[1]+'">صفحه‌ی کامل استان '+esc(p[0])+' ←</a>'}
 var acts='<div class="qacts"><button type="button" class="sharebtn" data-text="'+esc(txt)+'" data-url="'+esc(url)+'" data-img="'+esc(img)+'">اشتراک‌گذاری</button>'+
  (mine?'<button type="button" class="linkbtn" data-act="chg">تغییر شهر</button><button type="button" class="linkbtn" data-act="del">حذف</button>':'<button type="button" class="savebtn" data-t="'+(it.ci!=null?'c':'p')+'" data-i="'+(it.ci!=null?it.ci:it.pi)+'" data-n="'+esc(it.n)+'">ذخیره به‌عنوان «شهر من»</button>')+'</div>';
 return '<div class="qfor">وضعیت برای '+esc(st.for)+'</div>'+h+acts}
function showCard(it,el,mine){var card=el||document.getElementById('qcard');if(!card)return false;
 Promise.all([loadGeo(),loadSt()]).then(function(r){card.innerHTML=cardHtml(r[0],r[1],it,mine);card.hidden=false;if(!mine)card.scrollIntoView({block:'nearest',behavior:'smooth'})});return true}
function myItem(m){return m.t==='c'?{ci:+m.i,n:m.n}:{pi:+m.i,n:m.n}}
function renderMy(){var el=document.getElementById('mycity');if(!el)return;var m=getMy();if(!m){el.hidden=true;el.innerHTML='';return}showCard(myItem(m),el,true)}
renderMy();
function toast(t){var d=document.createElement('div');d.className='toast';d.textContent=t;document.body.appendChild(d);setTimeout(function(){d.remove()},2200)}
document.addEventListener('click',function(e){
 var sv=e.target.closest('.savebtn');if(sv){setMy({t:sv.getAttribute('data-t'),i:+sv.getAttribute('data-i'),n:sv.getAttribute('data-n')});toast('«'+sv.getAttribute('data-n')+'» شهر تو شد؛ از این به بعد اول صفحه‌ی اصلی نشان داده می‌شود.');renderMy();var q=document.getElementById('qcard');if(q&&document.getElementById('mycity')){q.hidden=true}return}
 var lb=e.target.closest('.linkbtn');if(lb){if(lb.getAttribute('data-act')==='del'){setMy(null);renderMy()}else{var gi2=document.getElementById('q');if(gi2){gi2.focus();gi2.scrollIntoView({block:'center'})}}return}
 var sb=e.target.closest('.sharebtn');if(sb){var text=sb.getAttribute('data-text'),url=sb.getAttribute('data-url'),img=sb.getAttribute('data-img');
  function fallback(){if(navigator.clipboard){navigator.clipboard.writeText(text+'\n'+url).then(function(){toast('متن و لینک کپی شد')},function(){prompt('کپی کن:',text+' '+url)})}else{prompt('کپی کن:',text+' '+url)}}
  if(window.FTApp&&FTApp.share){FTApp.share(text,url,img);return}
  if(!navigator.share){fallback();return}
  var base={title:'فردا تعطیله؟',text:text,url:url};
  fetch(img).then(function(r){return r.blob()}).then(function(b){var f=new File([b],'fardatatile.png',{type:'image/png'});var d={text:text+'\n'+url,files:[f]};
   if(navigator.canShare&&navigator.canShare(d))return navigator.share(d);return navigator.share(base)}).catch(function(err){if(err&&err.name==='AbortError')return;navigator.share(base).catch(function(){})});return}
});
var gi=document.getElementById('q');if(gi){var qr=document.getElementById('qr');
 qr.addEventListener('click',function(e){var a=e.target.closest('a[data-ix]');if(!a||!document.getElementById('qcard'))return;var it=qr._list[+a.getAttribute('data-ix')];if(!it)return;e.preventDefault();qr.classList.remove('show');gi.value=it.n;showCard(it)});gi.addEventListener('focus',loadGeo,{once:true});bindSearch(gi,document.getElementById('qr'),function(){return loadGeo().then(function(g){return g.items})})}
// villages (per province chunk)
var vi=document.getElementById('vq');
if(vi){var pi=+vi.getAttribute('data-p'),vitems=null,vP=null;
 window.FT_VILLAGES=function(p,arr){window['__v'+p]=arr};
 function loadV(){if(vP)return vP;vP=Promise.all([loadGeo(),new Promise(function(res){var s=document.createElement('script');s.src=ROOT+'data/v/p'+(pi<10?'0':'')+pi+'.js';s.onload=res;document.head.appendChild(s)})]).then(function(r){var g=r[0],arr=window['__v'+pi]||[];
  vitems=arr.map(function(v){var b=g.b[v[1]],c=g.c[b[1]];return {n:'روستای '+v[0],k:norm(v[0]),s:'بخش '+b[0]+'، شهرستان '+c[0],u:c[2],w:0}});return vitems});return vP}
 vi.addEventListener('focus',loadV,{once:true});bindSearch(vi,document.getElementById('vr'),loadV)}
var now=Date.now();document.querySelectorAll('time.ago').forEach(function(t){var d=Date.parse(t.getAttribute('datetime'));if(!d)return;var m=Math.round((now-d)/60000),fa=function(n){return String(n).replace(/\d/g,function(x){return '۰۱۲۳۴۵۶۷۸۹'[x]})};
 var txt=m<1?'همین الان':m<60?fa(m)+' دقیقه پیش':m<1440?fa(Math.round(m/60))+' ساعت پیش':fa(Math.round(m/1440))+' روز پیش';t.textContent=' ('+txt+')'});

// ---- app mode (Android app) ----
if(/FardaTatileApp/.test(navigator.userAgent)){
 var ic={home:'<path d="M3 11l9-7 9 7v9a1 1 0 01-1 1h-5v-6h-6v6H4a1 1 0 01-1-1z"/>',find:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',exam:'<path d="M7 3h8l4 4v14H7z"/><path d="M10 12h6M10 16h6"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>'};
 var tabs=[['home','خانه',ROOT],['find','جست‌وجو',ROOT+'#jostoju'],['exam','امتحانات',ROOT+'emtehanat/'],['info','روش کار',ROOT+'ravesh/']];
 var path=decodeURIComponent(location.pathname),act=path.indexOf('/emtehanat/')===0?'exam':path.indexOf('/ravesh/')===0?'info':(location.hash==='#jostoju'?'find':'home');
 var nav=document.createElement('nav');nav.className='tabbar';nav.setAttribute('aria-label','منوی اصلی');
 nav.innerHTML=tabs.map(function(t){return '<a href="'+t[2]+'" data-tab="'+t[0]+'"'+(t[0]===act?' class="on" aria-current="page"':'')+'><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+ic[t[0]]+'</svg><span>'+t[1]+'</span></a>'}).join('');
 document.body.appendChild(nav);
 function focusFind(){var q=document.getElementById('q');if(q){q.scrollIntoView({block:'center'});setTimeout(function(){q.focus()},250);return true}return false}
 nav.addEventListener('click',function(e){var a=e.target.closest('a');if(!a)return;var t=a.getAttribute('data-tab');
  if(t==='find'&&focusFind()){e.preventDefault();nav.querySelectorAll('a').forEach(function(x){x.classList.toggle('on',x===a)})}
  else if(t==='home'&&(path===ROOT||path===ROOT+'index.html')){e.preventDefault();window.scrollTo({top:0,behavior:'smooth'})}});
 if(location.hash==='#jostoju')setTimeout(focusFind,300);
}
})();
