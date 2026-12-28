/* فردا تعطیله؟ — client script (no framework). Built pages work without it; this adds search, «شهر من», share,
   live «… پیش» labels and the client-side freshness warning. Every fetch/dynamic script has an error state + retry. */
(function(){
'use strict';
var D=document,H=D.documentElement,ROOT=H.getAttribute('data-root')||'/';
var V={};try{V=JSON.parse(H.getAttribute('data-v')||'{}')||{}}catch(e){V={}}
function ver(k){return V[k]?'?v='+encodeURIComponent(V[k]):''}
// ی/ي/ى, ک/ك, آ/ا, diacritics; ZWNJ counts as a space («خرم‌آباد» = «خرم آباد»); rank() also matches ignoring spaces («پیامنور»)
function norm(s){return String(s||'').replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/[\u064B-\u065F\u0670]/g,'').replace(/[\u200c\u200d\u00ad]/g,' ').replace(/\s+/g,' ').trim()}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function safeUrl(u){u=String(u||'');return (/^https?:\/\//i.test(u)||(u.charAt(0)==='/'&&u.charAt(1)!=='/'))?u:'#'}
function faNum(n){return String(n).replace(/\d/g,function(x){return '۰۱۲۳۴۵۶۷۸۹'[x]})}
function noop(){}
function getJSON(url){return fetch(url).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status+' '+url);return r.json()})}

/* ---------- data loaders (a failed load is forgotten so «تلاش دوباره» really retries) ---------- */
var geoP=null,stP=null;
function loadGeo(){if(geoP)return geoP;geoP=getJSON(ROOT+'data/geo.json'+ver('geo')).then(function(g){
 if(!g||!g.p||!g.c||!g.b||!g.t)throw new Error('geo.json: bad format');
 g.items=[];g.p.forEach(function(p,pi){g.items.push({n:p[0],k:norm(p[0]),s:'استان',u:p[1],w:0,pi:pi})});
 g.c.forEach(function(c,ci){g.items.push({n:c[0],k:norm(c[0]),s:'شهرستان، استان '+g.p[c[1]][0],u:c[2],w:1,ci:ci})});
 g.t.forEach(function(t){var b=g.b[t[1]];if(!b)return;var ci=b[1],c=g.c[ci];if(!c)return;g.items.push({n:t[0],k:norm(t[0]),s:'شهر، شهرستان '+c[0],u:c[2],w:2,ci:ci})});
 g.b.forEach(function(b){var c=g.c[b[1]];if(!c)return;g.items.push({n:'بخش '+b[0],k:norm(b[0]),s:'بخش، شهرستان '+c[0],u:c[2],w:3,ci:b[1]})});
 (g.u||[]).forEach(function(x,ui){var p=x[1]>=0&&g.p[x[1]];g.items.push({n:x[0],k:norm(x[0]+' '+(x[3]||'')),s:p?'دانشگاه، استان '+p[0]:'دانشگاه، سراسری (همه‌ی استان‌ها)',u:x[2],w:1.5,ui:ui})});
 return g}).catch(function(e){geoP=null;throw e});return geoP}
function loadSt(){if(stP)return stP;stP=getJSON(ROOT+'data/st.json'+ver('st')).then(function(s){if(!s||!s.p||!s.c||!s.cats)throw new Error('st.json: bad format');return s}).catch(function(e){stP=null;throw e});return stP}
function loadScript(src,check){return new Promise(function(res,rej){var s=D.createElement('script');s.src=src;s.async=true;
 s.onload=function(){if(check&&!check()){s.remove();rej(new Error('script ran but gave no data: '+src))}else res()};
 s.onerror=function(){s.remove();rej(new Error('script failed: '+src))};D.head.appendChild(s)})}

/* ---------- freshness (same rules as build.py: aging > data-aging h, stale > data-stale h or target day passed) ---------- */
var FR={level:'fresh',why:''},frEl=D.getElementById('fresh');
function tehranToday(){return new Date(Date.now()+12600000).toISOString().slice(0,10)}  // Iran: UTC+03:30, no DST
function tehranHour(){return new Date(Date.now()+12600000).getUTCHours()}
function dayDiff(a,b){return Math.round((Date.parse(a+'T00:00:00Z')-Date.parse(b+'T00:00:00Z'))/864e5)}
var FMSG={aging:'آخرین بررسی اخبار بیش از ۱۴ ساعت پیش بوده است؛ ممکن است اطلاعیه‌ی تازه‌ای منتشر شده باشد که هنوز اینجا ثبت نشده. پیش از تصمیم، اطلاعیه‌ی رسمی استانت را هم ببین.',
 old:'هشدار: آخرین بررسی اخبار بیش از یک روز پیش بوده و این وضعیت‌ها ممکن است کهنه باشند. به آن‌ها تکیه نکن و اطلاعیه‌ی رسمی استانت را ببین.',
 past:function(f){return 'هشدار: این وضعیت‌ها برای '+f+' بود که گذشته است و برای امروز و فردا هنوز به‌روز نشده‌اند. اطلاعیه‌ی رسمی استانت را ببین.'},
 today:function(){return 'توجه: این وضعیت‌ها برای امروز است و وضعیت فردا هنوز ثبت نشده. کمی بعد دوباره سر بزن.'},
 ahead:function(f){return 'توجه: این وضعیت‌ها برای '+f+' است، نه فردا.'}};
function noYear(f){return String(f||'').replace(/\s\S+$/,'')}
function computeFresh(){if(!frEl)return;var forg=frEl.getAttribute('data-forg'),ck=Date.parse(frEl.getAttribute('data-checked')||''),forL=frEl.getAttribute('data-for')||'';
 var ag=+frEl.getAttribute('data-aging')||14,sl=+frEl.getAttribute('data-stale')||30,today=tehranToday(),lvl='fresh',why='',msg='';
 if(forg&&today>forg){lvl='stale';why='past';msg=FMSG.past(forL)}
 else if(!ck){lvl='stale';why='old';msg=FMSG.old}
 else{var h=(Date.now()-ck)/36e5;if(h>sl){lvl='stale';why='old';msg=FMSG.old}else if(h>ag){lvl='aging';why='old';msg=FMSG.aging}
  // forDate = today after 12:00 Tehran, or more than a day ahead: the page is not answering «فردا» → amber note (2026-12-23)
  else if(forg&&forg===today&&tehranHour()>=12){lvl='aging';why='today';msg=FMSG.today(noYear(forL))}
  else if(forg&&dayDiff(forg,today)>=2){lvl='aging';why='ahead';msg=FMSG.ahead(noYear(forL))}}
 FR={level:lvl,why:why,msg:msg,forg:forg,forL:forL};
 frEl.className='fresh fresh-'+lvl;frEl.setAttribute('data-level',lvl);if(msg){frEl.textContent=msg;frEl.hidden=false}else{frEl.textContent='';frEl.hidden=true}
 H.setAttribute('data-fresh',lvl);
 // relative day words («فردا»/«امروز»/«پس‌فردا») written at build time are corrected for the day the page is read.
 // A span may carry its own day (data-g, e.g. the «پس‌فردا» block); spacing around the word is kept in data-pre/data-suf.
 function relWord(g){var x=g?dayDiff(g,today):null;return x===0?'امروز':x===1?'فردا':x===2?'پس‌فردا':''}
 var rel=relWord(forg);
 var built=frEl.getAttribute('data-rel')||'';
 D.querySelectorAll('.rel').forEach(function(s){var w=relWord(s.getAttribute('data-g')||forg),pre=s.getAttribute('data-pre'),suf=s.getAttribute('data-suf');
  if(suf==null){var tr=/\s$/.test(s.textContent)||s.getAttribute('data-sp')==='1';if(tr)s.setAttribute('data-sp','1');suf=tr?' ':''}
  s.textContent=w?(pre||'')+w+suf:''});
 // «خبر فوری» boxes disappear once their last day has passed
 D.querySelectorAll('.breaking[data-end]').forEach(function(b){b.hidden=today>b.getAttribute('data-end')});
 D.querySelectorAll('.bkwrap').forEach(function(w){w.hidden=!w.querySelector('.breaking:not([hidden])')});
 D.querySelectorAll('.rellabel').forEach(function(s){var short=forL.replace(/\s\S+$/,'');s.textContent=(rel?rel+'، '+short:forL)+(why==='past'?' (گذشته)':'')});
 // fix the day word in <title>, but never the site name «فردا تعطیله؟» itself
 if(built&&built!==rel){var re=new RegExp(built+' (?!تعطیله)');if(re.test(D.title))D.title=D.title.replace(re,rel?rel+' ':'')}}
computeFresh();

/* ---------- header menu on narrow screens (without JS the links simply show) ---------- */
(function(){var nb=D.querySelector('.navbtn'),hd=D.querySelector('header.top');if(!nb||!hd)return;
 function set(o){hd.classList.toggle('open',o);nb.setAttribute('aria-expanded',o?'true':'false')}
 nb.addEventListener('click',function(){set(!hd.classList.contains('open'));if(hd.classList.contains('open')){var a=hd.querySelector('nav a');if(a)a.focus()}});
 D.addEventListener('keydown',function(e){if((e.key==='Escape'||e.key==='Esc')&&hd.classList.contains('open')){set(false);nb.focus()}});
 D.addEventListener('click',function(e){if(hd.classList.contains('open')&&!hd.contains(e.target))set(false)});
 hd.querySelectorAll('nav a').forEach(function(a){a.addEventListener('click',function(){set(false)})})})();

/* ---------- «… پیش» labels ---------- */
function updAgo(){var now=Date.now();D.querySelectorAll('time.ago').forEach(function(t){var d=Date.parse(t.getAttribute('datetime'));if(!d)return;var m=Math.max(0,Math.round((now-d)/60000));
 var txt=m<1?'همین الان':m<60?faNum(m)+' دقیقه پیش':m<1440?faNum(Math.round(m/60))+' ساعت پیش':faNum(Math.round(m/1440))+' روز پیش';t.textContent='('+txt+')'})}
updAgo();setInterval(function(){updAgo();computeFresh()},60000);

/* ---------- toast ---------- */
function toast(t,kind){var old=D.querySelector('.toast');if(old)old.remove();var d=D.createElement('div');d.className='toast'+(kind?' toast-'+kind:'');d.setAttribute('role',kind==='err'?'alert':'status');d.textContent=t;D.body.appendChild(d);setTimeout(function(){d.remove()},kind==='err'?6000:3000)}

/* ---------- combobox search (WAI-ARIA combobox + listbox, aria-activedescendant) ---------- */
function rank(items,q){var a=[],b=[],qn=q.replace(/ /g,'');items.forEach(function(i){var x=i.k.indexOf(q);if(x===0||(i.ui!=null&&x>0&&i.k.charAt(x-1)===' '))a.push(i);else if(x>0)b.push(i);
 else if(qn.length>=2){if(i.kn==null)i.kn=i.k.replace(/ /g,'');var y=i.kn.indexOf(qn);if(y===0)a.push(i);else if(y>0)b.push(i)}});
 function srt(x,y){return x.w-y.w||x.k.length-y.k.length||(x.n<y.n?-1:x.n>y.n?1:0)}return a.sort(srt).concat(b.sort(srt))}
function Combo(input,o){var box=D.getElementById(input.id+'r'),msg=D.getElementById(input.id+'m'),live=D.getElementById(input.id+'l');if(!box)return;
 var list=[],act=-1,t=null,seq=0,MAX=30,pend=false;
 function isOpen(){return box.classList.contains('show')}
 function open(v){box.classList.toggle('show',!!v&&list.length>0);input.setAttribute('aria-expanded',isOpen()?'true':'false');if(!isOpen())setAct(-1)}
 function opts(){return box.querySelectorAll('[role="option"]')}
 function setAct(i){var els=opts();if(act>=0&&els[act]){els[act].classList.remove('act');els[act].setAttribute('aria-selected','false')}act=i;
  if(i>=0&&els[i]){els[i].classList.add('act');els[i].setAttribute('aria-selected','true');input.setAttribute('aria-activedescendant',els[i].id);if(els[i].scrollIntoView)els[i].scrollIntoView({block:'nearest'})}else input.removeAttribute('aria-activedescendant')}
 function say(s){if(live){live.textContent='';setTimeout(function(){live.textContent=s},30)}}
 function showMsg(h){if(!msg)return;msg.innerHTML=h||'';msg.hidden=!h}
 function render(items){list=items.slice(0,MAX);act=-1;input.removeAttribute('aria-activedescendant');
  box.innerHTML=list.map(function(it,ix){return '<a role="option" id="'+input.id+'o'+ix+'" aria-selected="false" tabindex="-1" href="'+esc(safeUrl(it.u))+'" data-ix="'+ix+'"><span class="on">'+esc(it.n)+'</span><small>'+esc(it.s)+(it.x?'<em>'+esc(it.x)+'</em>':'')+'</small></a>'}).join('')}
 function run(autoPick){pend=false;clearTimeout(t);var qv=norm(input.value),my=++seq;
  if(qv.length<2){render([]);open(false);showMsg('');if(!qv)say('');return}
  Promise.resolve().then(o.getItems).then(function(items){if(my!==seq)return;var r=rank(items,qv);
   if(!r.length){render([]);open(false);showMsg('<p class="nores"><b>نتیجه‌ای پیدا نشد.</b> '+esc(o.empty)+'</p>');say('نتیجه‌ای پیدا نشد');return}
   showMsg('');render(r);if(autoPick===true){pick(0);return}open(true);say((r.length>MAX?'بیش از '+faNum(MAX):faNum(r.length))+' نتیجه. با کلیدهای بالا و پایین انتخاب کن و Enter بزن.')
  }).catch(function(err){if(my!==seq)return;if(window.console)console.warn('[fardatatile] '+(err&&err.message||err));render([]);open(false);
   showMsg('<p class="err">'+esc(o.errText)+'</p><button type="button" class="retry">تلاش دوباره</button>');say(o.errText)})}
 if(msg)msg.addEventListener('click',function(e){if(e.target.closest('.retry')){showMsg('<p class="loading">در حال تلاش دوباره…</p>');run()}});
 input.addEventListener('input',function(){clearTimeout(t);pend=true;t=setTimeout(run,120)});
 input.addEventListener('focus',function(){Promise.resolve().then(o.getItems).catch(noop);if(list.length&&norm(input.value).length>=2)open(true)});
 input.addEventListener('keydown',function(e){var n=list.length;
  if(e.key==='ArrowDown'||e.key==='Down'){if(!n)return;e.preventDefault();if(!isOpen())open(true);setAct(act<n-1?act+1:0)}
  else if(e.key==='ArrowUp'||e.key==='Up'){if(!n)return;e.preventDefault();if(!isOpen())open(true);setAct(act>0?act-1:n-1)}
  else if(e.key==='Enter'){if(pend){e.preventDefault();run(true);return}if(!n||!isOpen()){if(n){e.preventDefault();open(true)}return}e.preventDefault();pick(act>=0?act:0)}
  else if(e.key==='Escape'||e.key==='Esc'){if(isOpen()){e.preventDefault();open(false)}else if(input.value){e.preventDefault();input.value='';run()}}});
 box.addEventListener('mousedown',function(e){e.preventDefault()});
 box.addEventListener('mousemove',function(e){var a=e.target.closest('[data-ix]');if(a){var i=+a.getAttribute('data-ix');if(i!==act)setAct(i)}});
 box.addEventListener('click',function(e){var a=e.target.closest('[data-ix]');if(!a)return;if(e.ctrlKey||e.metaKey||e.shiftKey||e.button===1)return;e.preventDefault();pick(+a.getAttribute('data-ix'))});
 function pick(i){var it=list[i];if(!it)return;clearTimeout(t);pend=false;seq++;open(false);o.onPick(it,input)}
 D.addEventListener('click',function(e){if(e.target!==input&&!box.contains(e.target))open(false)});
 input.addEventListener('blur',function(){setTimeout(function(){if(D.activeElement!==input)open(false)},150)});
 return {run:run}}

/* ---------- inline status card (home search result and «شهر من») ---------- */
function getMy(){try{var v=JSON.parse(localStorage.getItem('ft_my')||'null');if(v&&(v.t==='c'||v.t==='p')&&/^\d+$/.test(String(v.i)))return v}catch(e){}return null}
function setMy(v){try{v?localStorage.setItem('ft_my',JSON.stringify(v)):localStorage.removeItem('ft_my');return true}catch(e){return false}}
var OPENW=['حضوری','حضوری','باز'];
function word(st,s,i){return s==='open'&&i!=null?OPENW[i]:(st.lab[s]||s)}
function srcA(s,old,cls){if(!s)return '';var w=old?'اطلاعیه‌ی قبلی':'منبع',sh=s[2]||s[0],vis=w+': '+sh;
 return '<a class="'+(cls||'srci')+'" href="'+esc(safeUrl(s[1]))+'" target="_blank" rel="nofollow noopener" aria-label="'+esc(vis+(s[0]&&s[0]!==sh?' — '+s[0]:'')+'، در پنجره‌ی جدید')+'"><span>'+esc(vis)+'</span></a>'}
function srcOf(st,k){return k!==''&&k!=null?st.src[k]:null}
// one announcement behind every row → its «منبع» once under the rows instead of three identical links (2026-12-23)
function sameSrc(cells){if(!cells||!cells.length)return null;var k=cells[0][2],u=cells[0][0]==='unknown';if(k===''||k==null)return null;
 for(var i=1;i<cells.length;i++){if(cells[i][2]!==k||(cells[i][0]==='unknown')!==u)return null}return {k:k,old:u}}
function rowsHtml(st,cells){var one=sameSrc(cells);return (cells||[]).map(function(c,i){var s=srcOf(st,c[2]);
 return '<div class="qrow"><span class="qcat">'+esc(st.cats[i])+'</span><span class="chip '+esc(c[0])+'">'+esc(word(st,c[0],i))+'</span>'+(c[1]?'<small>'+esc(c[1])+'</small>':'')+(one?'':srcA(s,c[0]==='unknown'))+'</div>'}).join('')+
 (one?'<p class="ans-src">'+srcA(srcOf(st,one.k),one.old,'srci')+'</p>':'')}
var SC={c:'closed',r:'remote',o:'open',n:'none',u:'unknown',m:'mixed'};
function relW(g){var x=dayDiff(g,tehranToday());return x===0?'امروز':x===1?'فردا':x===2?'پس‌فردا':''}
function stripHtml(st,code){if(!st.dy||!code||code.length<9)return '';var today=tehranToday(),cols='';
 st.dy.g.forEach(function(g,d){if(g<today)return;var w=relW(g);cols+='<div class="dcol"><div class="dh">'+esc(w||'')+'<small>'+esc(st.dy.lab[d])+'</small></div>'+
  [0,1,2].map(function(i){var s=SC[code.charAt(d*3+i)]||'none';if(s==='unknown')s='none';return '<div class="dc"><span class="dk">'+esc(st.cats[i])+'</span><span class="chip '+s+'">'+esc(s==='none'||s==='unknown'?'ثبت نشده':st.lab[s])+'</span></div>'}).join('')+'</div>'});
 return cols?'<details class="dstrip"><summary>چند روز آینده</summary><div class="dgrid">'+cols+'</div><p class="dnote">«ثبت نشده» یعنی هنوز اطلاعیه‌ای نیامده، نه باز بودن قطعی.</p></details>':''}
function uniCardHtml(g,st,it){var x=g.u[it.ui],cells=st.u&&st.u[it.ui];if(!x||!cells)throw new Error('unknown university');var p=x[1]>=0?g.p[x[1]][0]:'',lab=st.lab,txt,url=location.origin+x[2];
 var rows=cells.map(function(c,i){var s=srcOf(st,c[2]),note=c[3]==='prov'?'طبق اطلاعیه‌ی '+(p?'استان/کشوری':'کشوری')+'؛ اطلاعیه‌ی جداگانه‌ای برای این دانشگاه ثبت نشده':c[3]==='own'?'اطلاعیه‌ی اختصاصی همین دانشگاه':c[3]==='holiday'?'تعطیل رسمی سراسری؛ برای این روز بر اطلاعیه‌ی خودِ دانشگاه مقدم است':'';
  return '<div class="qrow"><span class="qcat">'+esc(st.ucats[i])+'</span><span class="chip '+esc(c[0])+'">'+esc(c[0]==='open'?'حضوری/باز':(lab[c[0]]||c[0]))+'</span>'+(c[1]?'<small>'+esc(c[1])+'</small>':'')+srcA(s,false)+'</div>'+(note?'<p class="unote">'+esc(note)+'</p>':'')}).join('');
 txt=x[0]+' برای '+st.forShort+': '+cells.map(function(c,i){return st.ucats[i]+': '+(lab[c[0]]||c[0])}).join('؛ ')+'.';
 return '<div class="qfor">وضعیت برای '+esc(st.for)+'</div><div class="qhead"><b>'+esc(x[0])+'</b><small>'+esc(p?'استان '+p:'سراسری، همه‌ی واحدها')+'</small></div><div class="qsec">'+rows+'</div>'+
  '<a class="qmore" href="'+esc(safeUrl(x[2]))+'">جزئیات و متن اطلاعیه ←</a><div class="qacts"><button type="button" class="sharebtn" data-text="'+esc(txt)+'" data-url="'+esc(url)+'" data-img="">اشتراک‌گذاری</button></div>'}
function cardHtml(g,st,it,mine){if(it.ui!=null)return uniCardHtml(g,st,it);var h='',txt='',url='',img='',lab=st.lab;
 function line(cells){return cells.map(function(c,i){return st.cats[i]+': '+(lab[c[0]]||c[0])+(c[1]?' ('+c[1]+')':'')}).join('؛ ')}
 if(it.ci!=null){var c=g.c[it.ci];if(!c)throw new Error('unknown county');var pi=c[1];url=location.origin+c[2];img=st.pimg[pi];txt=c[0]+' برای '+st.forShort+': '+line(st.c[it.ci])+'.';
  h='<div class="qhead">'+(mine?'<span class="mytag">شهر من</span>':'')+'<b>'+esc(it.n)+'</b><small>'+esc(it.s||('شهرستان، استان '+g.p[pi][0]))+'</small></div>'+
   '<div class="qsec"><div class="qt">شهرستان '+esc(c[0])+'</div>'+rowsHtml(st,st.c[it.ci])+'</div><div class="qsec"><div class="qt">استان '+esc(g.p[pi][0])+'</div>'+rowsHtml(st,st.p[pi])+'</div>'+

   '<a class="qmore" href="'+esc(safeUrl(c[2]))+'">صفحه‌ی کامل شهرستان '+esc(c[0])+' ←</a>'}
 else{var p=g.p[it.pi];if(!p)throw new Error('unknown province');url=location.origin+p[1];img=st.pimg[it.pi];txt='استان '+p[0]+' برای '+st.forShort+': '+line(st.p[it.pi])+'.';
  h='<div class="qhead">'+(mine?'<span class="mytag">شهر من</span>':'')+'<b>استان '+esc(p[0])+'</b></div><div class="qsec">'+rowsHtml(st,st.p[it.pi])+'</div>'+'<a class="qmore" href="'+esc(safeUrl(p[1]))+'">صفحه‌ی کامل استان '+esc(p[0])+' ←</a>'}
 var acts='<div class="qacts"><button type="button" class="sharebtn" data-text="'+esc(txt)+'" data-url="'+esc(url)+'" data-img="'+esc(img)+'">اشتراک‌گذاری</button>'+
  (mine?'<button type="button" class="linkbtn" data-act="chg">تغییر شهر</button><button type="button" class="linkbtn" data-act="del">حذف</button>':
   '<button type="button" class="savebtn" data-t="'+(it.ci!=null?'c':'p')+'" data-i="'+(it.ci!=null?it.ci:it.pi)+'" data-n="'+esc(it.n)+'">ذخیره به‌عنوان «شهر من»</button>')+'</div>';
 var nx='';if(st.nx){var nc=it.ci!=null?st.nx.c[it.ci]:st.nx.p[it.pi],nw=FR.forg?(function(x){return x===0?'امروز':x===1?'فردا':x===2?'پس‌فردا':''})(dayDiff(st.nx.forG,tehranToday())):'';
  if(nc)nx='<div class="qsec qnext"><div class="qt">'+esc((nw?nw+'، ':'')+st.nx.forShort)+'</div>'+rowsHtml(st,nc)+'</div>'}
 var bk='';(st.bk||[]).forEach(function(b){var on=it.ci!=null?(b.cc.indexOf(it.ci)>=0):(b.pp.indexOf(it.pi)>=0),today=tehranToday();if(!on||today>b.end)return;
  var x=dayDiff(b.g,today),w=x===0?'امروز':x===1?'فردا':x===2?'پس‌فردا':'',s=st.src[b.s],pn=it.ci!=null?g.p[g.c[it.ci][1]][0]:g.p[it.pi][0],
   sc=b.nat?'همه‌ی ادارات و مراکز دولتی کشور':(b.own&&it.ci!=null?'ادارات شهرستان '+g.c[it.ci][0]:'ادارات استان '+pn);
  bk+='<div class="breaking" aria-label="خبر فوری: تعطیلی ادارات"><p class="bk-top"><span class="bk-pill">خبر فوری</span><span class="bk-day">'+esc((w?w+' ':'')+b.day)+'</span></p>'+
   '<p class="bk-title">'+esc(sc)+' تعطیل است</p>'+(b.det?'<p class="bk-det">'+esc(b.det)+'</p>':'')+srcA(s,false,'bk-src')+'</div>'});
 var warn=warnHtml();
 if(nx)h=h.replace(/(<a class="qmore")/,nx+'$1');
 return bk+'<div class="qfor">وضعیت برای '+esc(st.for)+'</div>'+warn+h+acts}
function myCardHtml(g,st,it){var cells,name,url,code,img,pi,txt;
 if(it.ci!=null){var c=g.c[it.ci];if(!c)throw new Error('unknown county');pi=c[1];cells=st.c[it.ci];name=c[0];url=c[2];code=st.dy&&st.dy.c[it.ci]}
 else{var p=g.p[it.pi];if(!p)throw new Error('unknown province');pi=it.pi;cells=st.p[it.pi];name='استان '+p[0];url=p[1];code=st.dy&&st.dy.p[it.pi]}
 img=st.pimg[pi];
 var one=sameSrc(cells),rows=cells.map(function(c,i){return '<li class="ar '+esc(c[0])+'"><span class="ar-cat">'+esc(st.cats[i])+'</span><span class="chip '+esc(c[0])+'">'+esc(word(st,c[0],i))+'</span><span class="ar-note">'+esc(c[1]||'')+'</span>'+(one?'':srcA(srcOf(st,c[2]),c[0]==='unknown','src'))+'</li>'}).join('');
 txt=name+' برای '+st.forShort+': '+cells.map(function(c,i){return st.cats[i]+': '+word(st,c[0],i)+(c[1]?' ('+c[1]+')':'')}).join('؛ ')+'.';
 var rw=relW(st.forG),bk='';(st.bk||[]).forEach(function(b){var on=it.ci!=null?(b.cc.indexOf(it.ci)>=0):(b.pp.indexOf(it.pi)>=0),today=tehranToday();if(!on||b.nat||today>b.end)return;
  var x=dayDiff(b.g,today),w=x===0?'امروز':x===1?'فردا':x===2?'پس‌فردا':'',sc=b.own&&it.ci!=null?'ادارات شهرستان '+name:'ادارات استان '+g.p[pi][0];
  bk+='<div class="breaking" aria-label="خبر فوری: تعطیلی ادارات"><p class="bk-top"><span class="bk-pill">خبر فوری</span><span class="bk-day">'+esc((w?w+' ':'')+b.day)+'</span></p><p class="bk-title">'+esc(sc)+' تعطیل است</p>'+srcA(st.src[b.s],false,'bk-src')+'</div>'});
 var warn=warnHtml();
 return bk+'<h2 class="ans-h qfor"><span>'+esc((rw?rw+'، ':'')+st.forShort)+'</span><small class="ans-sc"><span class="mytag">شهر من</span><b class="myname">'+esc(name)+'</b></small></h2>'+warn+
  '<ul class="ans-rows">'+rows+'</ul>'+(one?'<p class="ans-src">'+srcA(srcOf(st,one.k),one.old,'src')+'</p>':'')+(code?stripHtml(st,code):'')+
  '<div class="qacts my-acts"><a class="qmore" href="'+esc(safeUrl(url))+'">صفحه‌ی کامل ←</a><button type="button" class="sharebtn small" data-text="'+esc(txt)+'" data-url="'+esc(location.origin+url)+'" data-img="'+esc(img||'')+'">اشتراک‌گذاری</button>'+
  '<button type="button" class="linkbtn" data-act="chg">تغییر شهر</button><button type="button" class="linkbtn" data-act="del">حذف</button></div>'}
function warnHtml(){if(FR.level==='fresh')return '';var t=FR.why==='past'?'این تاریخ گذشته است؛ وضعیت امروز هنوز ثبت نشده.':FR.why==='today'?'این وضعیت امروز است؛ وضعیت فردا هنوز ثبت نشده.':FR.why==='ahead'?'این وضعیت برای '+noYear(FR.forL)+' است، نه فردا.':'ممکن است این اطلاعات کهنه باشد.';return '<p class="qwarn">'+esc(t)+'</p>'}
function natVis(on){var n=D.querySelector('#javab .ans-nat');if(n)n.hidden=!on;H.classList.remove('my')}
function showCard(it,el,mine){var card=el||D.getElementById('qcard');if(!card)return false;
 card.setAttribute('aria-busy','true');
 Promise.all([loadGeo(),loadSt()]).then(function(r){card.innerHTML=mine?myCardHtml(r[0],r[1],it):cardHtml(r[0],r[1],it,mine);card.hidden=false;card.removeAttribute('aria-busy');if(mine)natVis(false);prefetchShare(card);
  if(!mine&&card.scrollIntoView)card.scrollIntoView({block:'nearest',behavior:'smooth'})})
 .catch(function(err){if(window.console)console.warn('[fardatatile] '+(err&&err.message||err));card.removeAttribute('aria-busy');if(mine)natVis(true);
  card._retry=function(){card.innerHTML='<p class="loading">در حال تلاش دوباره…</p>';showCard(it,card,mine)};
  card.innerHTML=(mine?'<div class="qhead"><span class="mytag">شهر من</span><b>'+esc(it.n)+'</b></div>':'')+'<p class="err">وضعیت بارگیری نشد. اتصال اینترنت را بررسی کن.</p><button type="button" class="retry" data-card-retry>تلاش دوباره</button>';card.hidden=false});
 return true}
function myItem(m){return m.t==='c'?{ci:+m.i,n:m.n}:{pi:+m.i,n:m.n}}
function myChip(m){var bar=D.getElementById('qchips');if(!bar)return;var old=bar.querySelector('.qchip.my');if(old)old.remove();if(!m)return;
 var b=D.createElement('button');b.type='button';b.className='qchip my';b.setAttribute('data-my','1');b.textContent='شهر من: '+m.n;bar.insertBefore(b,bar.firstChild)}
function renderMy(){var el=D.getElementById('mycity');var m=getMy();myChip(m);if(!el){H.classList.remove('my');return}if(!m){el.hidden=true;el.innerHTML='';natVis(true);return}showCard(myItem(m),el,true)}
renderMy();

/* ---------- share: success / cancel / error (+ copy fallback) are reported separately ---------- */
var BLOBS={};
function prefetchShare(scope){if(!navigator.canShare||!window.File)return;(scope||D).querySelectorAll('.sharebtn[data-img]').forEach(function(b){var u=b.getAttribute('data-img');if(!u||BLOBS[u])return;BLOBS[u]='…';
 fetch(u).then(function(r){if(!r.ok)throw 0;return r.blob()}).then(function(bl){BLOBS[u]=bl}).catch(function(){delete BLOBS[u]})})}
if(D.readyState!=='loading')setTimeout(prefetchShare,800);else D.addEventListener('DOMContentLoaded',function(){setTimeout(prefetchShare,800)});
function feedback(btn,state,m){btn.setAttribute('data-state',state);toast(m,state==='ok'||state==='copied'?'ok':state==='cancel'?'':'err');
 // the button itself also says what happened for a moment (the toast can be off-screen or missed)
 if(state==='ok'||state==='copied'){if(!btn.hasAttribute('data-lab'))btn.setAttribute('data-lab',btn.textContent);btn.textContent=state==='ok'?'انجام شد':'لینک کپی شد';clearTimeout(btn._ft);btn._ft=setTimeout(function(){btn.textContent=btn.getAttribute('data-lab')},2500)}}
function manualCopy(btn,all){var box=btn.parentNode.querySelector('.copybox');if(!box){box=D.createElement('div');box.className='copybox';btn.parentNode.appendChild(box)}
 box.innerHTML='<label>اشتراک‌گذاری خودکار انجام نشد؛ متن و لینک را از این کادر کپی کن:<textarea readonly rows="3">'+esc(all)+'</textarea></label>';
 var ta=box.querySelector('textarea');ta.focus();ta.select();feedback(btn,'err','اشتراک‌گذاری انجام نشد؛ متن را از کادر کپی کن.')}
function copyFallback(btn,text,url,afterFail){var all=text+'\n'+url;
 if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(all).then(function(){feedback(btn,'copied',afterFail?'اشتراک‌گذاری باز نشد؛ لینک کپی شد.':'لینک کپی شد.')},function(){manualCopy(btn,all)})}
 else manualCopy(btn,all)}
function doShare(btn){var text=btn.getAttribute('data-text')||'',url=btn.getAttribute('data-url')||location.href,img=btn.getAttribute('data-img')||'';
 if(window.FTApp&&typeof window.FTApp.share==='function'){try{window.FTApp.share(text,url,img);btn.setAttribute('data-state','app');return}catch(e){}}
 if(!navigator.share){copyFallback(btn,text,url,false);return}
 var data={title:'فردا تعطیله؟',text:text,url:url},b=BLOBS[img];
 if(b&&b!=='…'){try{var f=new File([b],'fardatatile.png',{type:'image/png'}),d2={text:text+'\n'+url,files:[f]};if(navigator.canShare&&navigator.canShare(d2))data=d2}catch(e){}}
 var p;try{p=navigator.share(data)}catch(e){p=Promise.reject(e)}
 Promise.resolve(p).then(function(){feedback(btn,'ok','اشتراک‌گذاری انجام شد.')},function(err){
  if(err&&err.name==='AbortError'){feedback(btn,'cancel','اشتراک‌گذاری لغو شد.');return}
  copyFallback(btn,text,url,true)})}

/* ---------- clicks ---------- */
D.addEventListener('click',function(e){
 var rt=e.target.closest('[data-card-retry]');if(rt){var c=rt.closest('.qcard,.mycity');if(c&&c._retry)c._retry();return}
 var sv=e.target.closest('.savebtn');if(sv){var n=sv.getAttribute('data-n');if(setMy({t:sv.getAttribute('data-t'),i:+sv.getAttribute('data-i'),n:n})){
   toast('«'+n+'» شهر تو شد؛ از این به بعد اول صفحه‌ی اصلی نشان داده می‌شود.','ok');renderMy();var q=D.getElementById('qcard'),jv=D.getElementById('javab');if(q&&D.getElementById('mycity'))q.hidden=true;if(jv&&jv.scrollIntoView)jv.scrollIntoView({block:'nearest',behavior:'smooth'})}
  else toast('ذخیره نشد: مرورگر اجازه‌ی ذخیره نمی‌دهد (حالت خصوصی؟).','err');return}
 var lb=e.target.closest('.linkbtn');if(lb){if(lb.getAttribute('data-act')==='del'){setMy(null);renderMy();toast('«شهر من» حذف شد.','ok')}else{var gi2=D.getElementById('q');if(gi2){gi2.focus();gi2.scrollIntoView({block:'center'})}}return}
 var sb=e.target.closest('.sharebtn');if(sb){doShare(sb);return}
 var qc=e.target.closest('.qchip');if(qc){if(qc.hasAttribute('data-my')){var mc=D.getElementById('javab')||D.getElementById('mycity');if(mc){mc.scrollIntoView({block:'nearest',behavior:'smooth'});mc.classList.remove('flash');void mc.offsetWidth;mc.classList.add('flash')}return}
  var cpi=qc.getAttribute('data-pi'),cci=qc.getAttribute('data-ci');if((cpi!=null||cci!=null)&&D.getElementById('qcard')&&!(e.ctrlKey||e.metaKey||e.shiftKey)){e.preventDefault();showCard(cci!=null?{ci:+cci,n:qc.textContent}:{pi:+cpi,n:'استان '+qc.textContent})}return}
});

/* ---------- search boxes ---------- */
var gi=D.getElementById('q');
if(gi){Combo(gi,{getItems:function(){return loadGeo().then(function(g){return g.items})},
 empty:'اسم استان، شهرستان، شهر یا بخش را بنویس. برای روستا، صفحه‌ی استانش را باز کن.',
 errText:'فهرست شهرها بارگیری نشد. اتصال اینترنت را بررسی کن و دوباره امتحان کن.',
 onPick:function(it,input){if(D.getElementById('qcard')){input.value=it.n;showCard(it)}else location.href=safeUrl(it.u)}})}
var vi=D.getElementById('vq');
if(vi){var vpi=+vi.getAttribute('data-p'),vP=null,vkey='__v'+vpi;
 window.FT_VILLAGES=function(p,arr){window['__v'+p]=arr};
 var loadV=function(){if(vP)return vP;var src=ROOT+'data/v/p'+(vpi<10?'0':'')+vpi+'.js'+ver('vv');
  vP=Promise.all([loadGeo(),loadSt().catch(function(){return null}),window[vkey]?Promise.resolve():loadScript(src,function(){return !!window[vkey]})]).then(function(r){var g=r[0],st=r[1],bn={},seen={},out=[];
   ((st&&st.bn)||[]).forEach(function(b){bn[b]=1});
   (window[vkey]||[]).forEach(function(v){var b=g.b[v[1]];if(!b)return;var c=g.c[b[1]];if(!c)return;var k=norm(v[0])+'|'+v[1];if(seen[k])return;seen[k]=1;
    out.push({n:'روستای '+v[0],k:norm(v[0]),s:'بخش '+b[0]+'، شهرستان '+c[0],x:bn[v[1]]?' · بخش '+b[0]+' اطلاعیه‌ی جداگانه دارد':' · وضعیتِ شهرستان '+c[0]+' ملاک است',u:c[2],w:0})});
   return out}).catch(function(e){vP=null;throw e});return vP};
 Combo(vi,{getItems:loadV,empty:'این روستا در فهرست روستاهای استان پیدا نشد. اسم را کوتاه‌تر یا با املای دیگر بنویس، یا شهرستانش را از جدول بالا باز کن.',
  errText:'فهرست روستاهای این استان بارگیری نشد. اتصال اینترنت را بررسی کن و دوباره امتحان کن.',
  onPick:function(it){location.href=safeUrl(it.u)}})}

/* ---------- /daneshgah/: filter the university cards ---------- */
var uq=D.getElementById('uq');
if(uq){var ucards=[].slice.call(D.querySelectorAll('article.uni')),ul=D.getElementById('uql'),none=D.getElementById('unone');
 ucards.forEach(function(a){a._k=norm(a.getAttribute('data-k')||a.textContent)});
 var ufilter=function(){var q=norm(uq.value),n=0;ucards.forEach(function(a){var on=!q||a._k.indexOf(q)>=0;a.hidden=!on;if(on)n++});
  D.querySelectorAll('.ugrid').forEach(function(gr){var vis=!!gr.querySelector('article.uni:not([hidden])');gr.hidden=!vis;var h=gr.previousElementSibling;if(h&&/^H[23]$/.test(h.tagName))h.hidden=!vis});
  if(none)none.hidden=n>0;if(ul)ul.textContent=q?(n?faNum(n)+' دانشگاه پیدا شد.':'دانشگاهی پیدا نشد.'):''};
 uq.addEventListener('input',ufilter);
 uq.addEventListener('keydown',function(e){if(e.key==='Escape'&&uq.value){uq.value='';ufilter()}});
 if(location.hash&&/^#u-/.test(location.hash)){var tg=D.getElementById(decodeURIComponent(location.hash.slice(1)));if(tg){tg.classList.add('flash')}}}

/* ---------- auto-refresh: re-check data/status.json while the page is open ---------- */
var SIG=H.getAttribute('data-sig')||'',CK=H.getAttribute('data-checked')||'',lastPoll=Date.now(),polling=false,newShown=false,POLL=4*60000;
function fmtTeh(iso,short){try{var o={};new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext',{timeZone:'Asia/Tehran',day:'numeric',month:'long',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(iso)).forEach(function(x){o[x.type]=x.value});
 return o.day&&o.month&&o.year?faNum(o.day)+' '+o.month+(short?'':' '+faNum(o.year))+'، ساعت '+faNum(o.hour)+':'+faNum(o.minute):''}catch(e){return ''}}
function showNew(){if(newShown)return;newShown=true;var d=D.createElement('div');d.className='toast toast-new';d.setAttribute('role','status');
 d.innerHTML='<span>اطلاعیه‌ی تازه آمد.</span><button type="button" class="newbtn">به‌روزرسانی</button><button type="button" class="newx" aria-label="بستن">×</button>';D.body.appendChild(d);
 d.querySelector('.newbtn').addEventListener('click',function(){var u=location.pathname+'?r='+Date.now()+location.hash;location.replace(u)});
 d.querySelector('.newx').addEventListener('click',function(){d.remove()})}
function poll(){if(polling||!SIG)return;polling=true;lastPoll=Date.now();
 fetch(ROOT+'data/status.json?t='+Date.now(),{cache:'no-store'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}).then(function(j){
  if(!j||!j.sig)return;
  if(j.sig!==SIG){showNew();return}
  if(j.checkedAt&&j.checkedAt!==CK&&Date.parse(j.checkedAt)>Date.parse(CK||0)){CK=j.checkedAt;H.setAttribute('data-checked',CK);   // same announcements, newer check: refresh «آخرین بررسی»
   if(frEl){frEl.setAttribute('data-checked',CK);computeFresh()}
   D.querySelectorAll('.datebar').forEach(function(db){var t=db.querySelector('time.ago');if(t)t.setAttribute('datetime',CK);var b=db.querySelector('b.nw'),lab=b&&fmtTeh(CK,b.hasAttribute('data-short'));if(b&&lab)b.textContent=lab});updAgo()}
 }).catch(function(e){if(window.console)console.warn('[fardatatile] poll: '+(e&&e.message||e))}).then(function(){polling=false})}
if(SIG&&window.fetch){setInterval(function(){if(!D.hidden)poll()},POLL);
 D.addEventListener('visibilitychange',function(){if(!D.hidden&&Date.now()-lastPoll>90000)poll()});
 if(/[?&]r=\d+/.test(location.search)&&history.replaceState){history.replaceState(null,'',location.pathname+location.hash)}
 window.__ftPoll=poll}

// ---- report form (/gozaresh/): validation, honeypot, JSON POST to api.fardatatile.ir/report (Cloudflare Worker → email), copy/mailto fallback ----
var rf=D.getElementById('rform');
if(rf){
 var $=function(i){return D.getElementById(i)},msg=$('r-msg'),place=$('r-place'),src=$('r-src'),cnt=$('r-cnt'),btn=$('r-send'),stEl=$('r-status'),okEl=$('r-ok'),failEl=$('r-fail');
 var qs={};location.search.replace(/^\?/,'').split('&').forEach(function(kv){if(!kv)return;var i=kv.indexOf('=');var k=i<0?kv:kv.slice(0,i),v=i<0?'':kv.slice(i+1);try{qs[decodeURIComponent(k)]=decodeURIComponent(v.replace(/\+/g,' '))}catch(e){}});
 var from=(qs.az&&qs.az.charAt(0)==='/'&&qs.az.charAt(1)!=='/')?qs.az.slice(0,200):'';
 $('r-from').value=from?location.origin+from:(D.referrer&&D.referrer.indexOf(location.origin)===0?D.referrer.slice(0,300):'');
 var ctx=String(qs.n||'').slice(0,150);
 if(!ctx&&from){var parts=from.replace(/^\/|\/$/g,'').split('/');if(parts[0]==='ostan'&&parts[1]){ctx=(parts[2]?'شهرستان '+parts[2].replace(/-/g,' ')+'، ':'')+'استان '+parts[1].replace(/-/g,' ')}else if(from!==ROOT){ctx='صفحه‌ی '+from}}
 if(ctx)place.value=ctx;
 if(qs.ok==='1'){rf.hidden=true;okEl.hidden=false}else if(qs.err==='1'){$('r-err').hidden=false}
 var mailto=function(body){var a=rf.getAttribute('data-mu'),b=rf.getAttribute('data-md');if(!a||!b)return '';return 'mailto:'+a+'@'+b+'?subject='+encodeURIComponent('گزارش مشکل — فردا تعطیله؟')+'&body='+encodeURIComponent(body.slice(0,1800))};
 var count=function(){cnt.textContent=faNum(msg.value.length)};msg.addEventListener('input',function(){count();if($('r-msg-err').hidden===false&&msg.value.trim().length>=10)showErr('r-msg-err',msg,'')});count();
 var showErr=function(id,el,t){var e=$(id);e.textContent=t;e.hidden=!t;el.setAttribute('aria-invalid',t?'true':'false');if(t)el.setAttribute('aria-describedby',id);else el.removeAttribute('aria-describedby')};
 var setStatus=function(t,cls){stEl.textContent=t;stEl.className='fstatus'+(cls?' '+cls:'');stEl.hidden=!t};
 var data=function(){var o={};Array.prototype.forEach.call(rf.elements,function(el){if(el.name&&el.type!=='submit')o[el.name]=String(el.value||'').trim()});return o};
 var plain=function(o){return ['نوع مشکل: '+o['نوع مشکل'],'صفحه یا شهر: '+(o['صفحه یا شهر']||'—'),'لینک منبع: '+(o['لینک منبع']||'—'),'راه تماس: '+(o['راه تماس']||'—'),'آمده از: '+(o['آمده از صفحه']||'—'),'','متن:',o['متن']].join('\n')};
 var busy=false;
 var fail=function(o){rf.hidden=true;failEl.hidden=false;var t=plain(o);$('r-copytext').value=t;var m=mailto(t);var ma=$('r-mail');if(m){ma.href=m;ma.hidden=false}else ma.hidden=true;try{failEl.focus()}catch(e){}};
 $('r-copy').addEventListener('click',function(){var ta=$('r-copytext'),b=this;var done=function(){b.textContent='کپی شد ✓';setTimeout(function(){b.textContent='کپی متن'},2500)};
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(ta.value).then(done,function(){ta.select();try{D.execCommand('copy');done()}catch(e){}})}else{ta.select();try{D.execCommand('copy');done()}catch(e){}}});
 $('r-retry').addEventListener('click',function(){failEl.hidden=true;rf.hidden=false;setStatus('','');btn.focus()});
 rf.addEventListener('submit',function(ev){ev.preventDefault();if(busy)return;
  var m=msg.value.trim(),s=src.value.trim(),bad=false;
  if(m.length<10){showErr('r-msg-err',msg,m?'متن خیلی کوتاه است؛ کمی بیشتر توضیح بده (حداقل ۱۰ حرف).':'متن گزارش را بنویس.');bad=true}else if(m.length>2000){showErr('r-msg-err',msg,'متن بیشتر از ۲۰۰۰ حرف است؛ کوتاه‌ترش کن.');bad=true}else showErr('r-msg-err',msg,'');
  if(s&&!/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(s)){showErr('r-src-err',src,'لینک باید با http:// یا https:// شروع شود.');bad=true}else showErr('r-src-err',src,'');
  if(bad){setStatus('لطفاً خطاهای بالا را درست کن.','err');(msg.getAttribute('aria-invalid')==='true'?msg:src).focus();return}
  var o=data();
  if(o._honey){rf.hidden=true;okEl.hidden=false;return}   // spam bot: pretend success, send nothing
  var last=0;try{last=+localStorage.getItem('ft_rep_t')||0}catch(e){}
  if(Date.now()-last<30000){setStatus('همین الان یک گزارش فرستادی؛ چند ثانیه‌ی دیگر دوباره امتحان کن.','err');return}
  var ep=rf.getAttribute('action')||'';
  busy=true;btn.disabled=true;btn.textContent='در حال ارسال…';setStatus('','');
  var ctl=window.AbortController?new AbortController():null,tm=setTimeout(function(){if(ctl)ctl.abort()},20000);
  fetch(ep,{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify(o),signal:ctl?ctl.signal:undefined})
  .then(function(r){return r.json().catch(function(){return {success:false,message:'HTTP '+r.status}})})
  .then(function(j){if(!(j&&(j.success===true||j.success==='true')))throw new Error((j&&j.message)||'failed');
   try{localStorage.setItem('ft_rep_t',String(Date.now()))}catch(e){}
   rf.reset();count();rf.hidden=true;okEl.hidden=false;try{okEl.focus()}catch(e){}})
  .catch(function(e){if(window.console)console.warn('[fardatatile] report: '+(e&&e.message||e));fail(o)})
  .then(function(){clearTimeout(tm);busy=false;btn.disabled=false;btn.textContent='ارسال گزارش'})});
}
// ---- app mode (Android app) ----
if(/FardaTatileApp/.test(navigator.userAgent)){
 var ic={uni:'<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5"/>',home:'<path d="M3 11l9-7 9 7v9a1 1 0 01-1 1h-5v-6h-6v6H4a1 1 0 01-1-1z"/>',find:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',exam:'<path d="M7 3h8l4 4v14H7z"/><path d="M10 12h6M10 16h6"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>'};
 var tabs=[['home','خانه',ROOT],['find','جست‌وجو',ROOT+'#jostoju'],['uni','دانشگاه',ROOT+'daneshgah/'],['exam','امتحانات',ROOT+'emtehanat/'],['info','روش کار',ROOT+'ravesh/']];
 var path=decodeURIComponent(location.pathname),act=path.indexOf(ROOT+'emtehanat/')===0?'exam':(path.indexOf(ROOT+'ravesh/')===0||path.indexOf(ROOT+'darbare-ma/')===0||path.indexOf(ROOT+'gozaresh/')===0)?'info':path.indexOf(ROOT+'daneshgah/')===0?'uni':(location.hash==='#jostoju'?'find':'home');
 var nav=D.createElement('nav');nav.className='tabbar';nav.setAttribute('aria-label','منوی اصلی');
 nav.innerHTML=tabs.map(function(t){return '<a href="'+t[2]+'" data-tab="'+t[0]+'"'+(t[0]===act?' class="on" aria-current="page"':'')+'><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+ic[t[0]]+'</svg><span>'+t[1]+'</span></a>'}).join('');
 D.body.appendChild(nav);
 var focusFind=function(){var q=D.getElementById('q');if(q){q.scrollIntoView({block:'center'});setTimeout(function(){q.focus()},250);return true}return false};
 nav.addEventListener('click',function(e){var a=e.target.closest('a');if(!a)return;var t=a.getAttribute('data-tab');
  if(t==='find'&&focusFind()){e.preventDefault();nav.querySelectorAll('a').forEach(function(x){x.classList.toggle('on',x===a)})}
  else if(t==='home'&&(path===ROOT||path===ROOT+'index.html')){e.preventDefault();window.scrollTo({top:0,behavior:'smooth'})}});
 if(location.hash==='#jostoju')setTimeout(focusFind,300);
}
})();
