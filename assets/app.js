(function(){
var ROOT=document.documentElement.getAttribute('data-root')||'/';
function norm(s){return (s||'').replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/[\u200c\u064B-\u065F]/g,'').replace(/\s+/g,' ').trim()}
var geo=null,geoP=null;
function loadGeo(){if(geoP)return geoP;geoP=fetch(ROOT+'data/geo.json').then(function(r){return r.json()}).then(function(g){geo=g;
 g.items=[];g.p.forEach(function(p){g.items.push({n:p[0],k:norm(p[0]),s:'استان',u:p[1],w:0})});
 g.c.forEach(function(c){g.items.push({n:c[0],k:norm(c[0]),s:'شهرستان، استان '+g.p[c[1]][0],u:c[2],w:1})});
 g.t.forEach(function(t){var c=g.c[g.b[t[1]][1]];g.items.push({n:t[0],k:norm(t[0]),s:'شهر، شهرستان '+c[0],u:c[2],w:2})});
 g.b.forEach(function(b){var c=g.c[b[1]];g.items.push({n:'بخش '+b[0],k:norm(b[0]),s:'شهرستان '+c[0],u:c[2],w:3})});
 return g});return geoP}
function render(box,list,q){if(!q){box.classList.remove('show');box.innerHTML='';return}
 if(!list.length){box.innerHTML='<a href="javascript:void 0"><span>چیزی پیدا نشد</span><small>اسم استان، شهرستان، شهر یا بخش را بنویسید</small></a>';box.classList.add('show');return}
 box.innerHTML=list.slice(0,30).map(function(i){return '<a href="'+i.u+'"><span>'+i.n+'</span><small>'+i.s+'</small></a>'}).join('');box.classList.add('show')}
function rank(items,q){var a=[],b=[];items.forEach(function(i){if(i.k.indexOf(q)===0)a.push(i);else if(i.k.indexOf(q)>0)b.push(i)});
 function srt(x,y){return x.w-y.w||x.k.length-y.k.length}return a.sort(srt).concat(b.sort(srt))}
function bindSearch(input,box,getItems){var t;input.addEventListener('input',function(){clearTimeout(t);t=setTimeout(function(){var q=norm(input.value);if(q.length<2){render(box,[],'');return}
 Promise.resolve(getItems()).then(function(items){render(box,rank(items,q),q)})},120)});
 input.addEventListener('keydown',function(e){if(e.key==='Enter'){var a=box.querySelector('a[href^="/"],a[href^="h"],a[href^="."]');if(a&&a.getAttribute('href').indexOf('javascript')<0){location.href=a.href}}});
 document.addEventListener('click',function(e){if(!box.contains(e.target)&&e.target!==input)box.classList.remove('show')})}
var gi=document.getElementById('q');if(gi){gi.addEventListener('focus',loadGeo,{once:true});bindSearch(gi,document.getElementById('qr'),function(){return loadGeo().then(function(g){return g.items})})}
// villages (per province chunk)
var vi=document.getElementById('vq');
if(vi){var pi=+vi.getAttribute('data-p'),vitems=null,vP=null;
 window.FT_VILLAGES=function(p,arr){window['__v'+p]=arr};
 function loadV(){if(vP)return vP;vP=Promise.all([loadGeo(),new Promise(function(res){var s=document.createElement('script');s.src=ROOT+'data/v/p'+(pi<10?'0':'')+pi+'.js';s.onload=res;document.head.appendChild(s)})]).then(function(r){var g=r[0],arr=window['__v'+pi]||[];
  vitems=arr.map(function(v){var b=g.b[v[1]],c=g.c[b[1]];return {n:'روستای '+v[0],k:norm(v[0]),s:'بخش '+b[0]+'، شهرستان '+c[0],u:c[2],w:0}});return vitems});return vP}
 vi.addEventListener('focus',loadV,{once:true});bindSearch(vi,document.getElementById('vr'),loadV)}
})();
