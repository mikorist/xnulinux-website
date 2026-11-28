(()=>{const root=document.documentElement;try{const v=localStorage.getItem('xnulinux-theme');if(v==='light'||v==='dark')root.dataset.theme=v}catch{}const theme=document.getElementById('theme');if(theme)theme.addEventListener('click',()=>{const v=root.dataset.theme==='dark'?'light':'dark';root.dataset.theme=v;try{localStorage.setItem('xnulinux-theme',v)}catch{}});const q=document.getElementById('q'),r=document.getElementById('results');if(!q||!r)return;let data;async function search(){const v=q.value.trim().toLowerCase();r.replaceChildren();r.hidden=!v;if(!v)return;try{data??=await fetch('/search-index.json').then(x=>{if(!x.ok)throw Error('search');return x.json()});if(q.value.trim().toLowerCase()!==v)return;const terms=v.split(/\s+/);const hits=data.map(p=>({p,score:terms.reduce((s,t)=>s+(p.title.toLowerCase().includes(t)?5:0)+(p.text.toLowerCase().includes(t)?1:0),0)})).filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,8);for(const {p} of hits){const a=document.createElement('a');a.href=p.url;a.textContent=p.title;r.append(a)}if(!hits.length)r.textContent='No matching pages'}catch{r.textContent='Search temporarily unavailable'}}q.addEventListener('input',search);q.addEventListener('keydown',ev=>{if(ev.key==='Escape'){r.hidden=true;q.value=''}else if(ev.key==='ArrowDown')r.querySelector('a')?.focus()});document.addEventListener('click',ev=>{if(!ev.target.closest('.search'))r.hidden=true});})();

;(()=>{const button=document.getElementById('nav-toggle'),nav=document.getElementById('site-nav');if(!button||!nav)return;const media=matchMedia('(max-width: 700px)');let open=false;function update(){button.hidden=!media.matches;nav.hidden=media.matches&&!open;button.setAttribute('aria-expanded',String(media.matches&&open))}button.addEventListener('click',()=>{open=!open;update()});media.addEventListener('change',()=>{open=false;update()});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&media.matches&&open){open=false;update();button.focus()}});update()})();
/* Optional GA4: basic consent mode, no Google request before opt-in. */
;(()=>{
  if(location.hostname!=='xnulinux.mikorist.com')return;
  const id=document.documentElement.dataset.analyticsId;
  if(!id||!/^G-[A-Z0-9]{6,32}$/.test(id))return;
  const key='xnulinux-analytics-v1',days=180,ttl=days*86400000;
  const notice=document.getElementById('analytics-notice'),accept=document.getElementById('analytics-accept'),reject=document.getElementById('analytics-reject');
  if(!notice||!accept||!reject)return;
  const disable='ga-disable-'+id;
  let started=false;
  window[disable]=true;
  const read=()=>{try{const x=JSON.parse(localStorage.getItem(key));return x&&['allow','deny'].includes(x.choice)&&Number.isFinite(x.at)&&Date.now()-x.at<ttl&&Date.now()>=x.at?x.choice:null}catch{return null}};
  function remember(choice){try{localStorage.setItem(key,JSON.stringify({choice,at:Date.now()}));return true}catch{return false}}
  function clearCookies(){for(const part of document.cookie.split(';')){const name=part.split('=')[0].trim();if(/^xnulinux_ga(?:_|$)/.test(name)){for(const domain of ['', '; Domain='+location.hostname])document.cookie=name+'=; Max-Age=0; Path=/; Secure; SameSite=Lax'+domain}}}
  function start(){
    if(started)return;
    started=true;window[disable]=false;
    window.dataLayer=window.dataLayer||[];
    window.gtag=function(){window.dataLayer.push(arguments)};
    window.gtag('consent','default',{analytics_storage:'denied',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
    window.gtag('consent','update',{analytics_storage:'granted',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
    window.gtag('js',new Date());
    window.gtag('config',id,{cookie_prefix:'xnulinux',cookie_domain:location.hostname,cookie_expires:days*86400,cookie_update:false,allow_google_signals:false,allow_ad_personalization_signals:false});
    const script=document.createElement('script');script.async=true;script.src='https://www.googletagmanager.com/gtag/js?id='+id;document.head.append(script);
  }
  function stop(reload){window[disable]=true;clearCookies();if(started&&reload)location.reload()}
  accept.addEventListener('click',()=>{remember('allow');notice.hidden=true;start()});
  reject.addEventListener('click',()=>{const saved=remember('deny');notice.hidden=true;stop(saved)});
  for(const button of document.querySelectorAll('[data-analytics-settings]')){
    button.hidden=false;
    button.addEventListener('click',()=>{notice.hidden=false;notice.scrollIntoView({block:'center'});reject.focus({preventScroll:true})});
  }
  window.addEventListener('storage',event=>{if(event.key!==key)return;const choice=read();if(choice!=='allow'){stop(true);notice.hidden=choice==='deny'}else{notice.hidden=true;start()}});
  const choice=read();
  if(choice==='allow')start();else{clearCookies();notice.hidden=choice==='deny'}
})();
