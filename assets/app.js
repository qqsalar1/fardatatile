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
function showCard(it){var card=document.getElementById('qcard');if(!card)return false;
 Promise.all([loadGeo(),loadSt()]).then(function(r){var g=r[0],st=r[1],h='';
  if(it.ci!=null){var c=g.c[it.ci],pi=c[1];h='<div class="qhead"><b>'+esc(it.n)+'</b><small>'+esc(it.s)+'</small></div><div class="qsec"><div class="qt">شهرستان '+esc(c[0])+'</div>'+rowsHtml(st,st.c[it.ci])+'</div><div class="qsec"><div class="qt">استان '+esc(g.p[pi][0])+'</div>'+rowsHtml(st,st.p[pi])+'</div><a class="qmore" href="'+c[2]+'">صفحه‌ی کامل شهرستان '+esc(c[0])+' ←</a>'}
  else{h='<div class="qhead"><b>استان '+esc(it.n)+'</b></div><div class="qsec">'+rowsHtml(st,st.p[it.pi])+'</div><a class="qmore" href="'+it.u+'">صفحه‌ی کامل استان '+esc(it.n)+' ←</a>'}
  card.innerHTML='<div class="qfor">وضعیت برای '+esc(st.for)+'</div>'+h;card.hidden=false;card.scrollIntoView({block:'nearest',behavior:'smooth'})});return true}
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
})();
