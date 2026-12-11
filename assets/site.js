(() => {
  const root = document.documentElement;
  const theme = document.getElementById('theme');
  function setTheme(value) {
    root.dataset.theme = value;
    if (theme) {
      const next = value === 'dark' ? 'light' : 'dark';
      theme.title = 'Switch to ' + next + ' theme';
      theme.setAttribute('aria-label', theme.title);
    }
  }
  let initial = root.dataset.theme;
  try {
    const saved = localStorage.getItem('xnulinux-theme');
    if (saved === 'light' || saved === 'dark') initial = saved;
  } catch {}
  setTheme(initial);
  theme?.addEventListener('click', () => {
    setTheme(root.dataset.theme === 'dark' ? 'light' : 'dark');
    try { localStorage.setItem('xnulinux-theme', root.dataset.theme); } catch {}
  });

  const q = document.getElementById('q');
  const results = document.getElementById('results');
  if (!q || !results) return;
  const search = q.closest('.search');
  let pending;
  function closeResults() { results.hidden = true; }
  async function updateResults() {
    const value = q.value.trim().toLowerCase();
    results.replaceChildren();
    results.hidden = !value;
    if (!value) return;
    try {
      pending ??= fetch('/search-index.json').then(response => {
        if (!response.ok) throw Error('search');
        return response.json();
      }).catch(error => { pending = undefined; throw error; });
      const data = await pending;
      if (q.value.trim().toLowerCase() !== value || results.hidden) return;
      const terms = value.split(/\s+/);
      const hits = data.map(p => ({p, score: terms.reduce((score, t) =>
        score + (p.title.toLowerCase().includes(t) ? 5 : 0) +
        (p.text.toLowerCase().includes(t) ? 1 : 0), 0)}))
        .filter(hit => hit.score > 0).sort((a, b) => b.score - a.score).slice(0, 8);
      for (const {p} of hits) {
        const a = document.createElement('a');
        a.href = p.url;
        a.textContent = p.title;
        results.append(a);
      }
      if (!hits.length) results.textContent = 'No matching pages';
    } catch {
      if (q.value.trim().toLowerCase() === value && !results.hidden)
        results.textContent = 'Search temporarily unavailable';
    }
  }
  q.addEventListener('input', updateResults);
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !results.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeResults();
      q.value = '';
      q.focus();
    } else if (event.key === 'ArrowDown' && event.target === q && !results.hidden) {
      const first = results.querySelector('a');
      if (first) { event.preventDefault(); first.focus(); }
    }
  });
  search.addEventListener('focusout', event => {
    if (!search.contains(event.relatedTarget)) closeResults();
  });
  document.addEventListener('click', event => {
    if (!search.contains(event.target)) closeResults();
  });
})();

(() => {
  const button = document.getElementById('nav-toggle');
  const nav = document.getElementById('site-nav');
  if (!button || !nav) return;
  const compact = matchMedia('(max-width: 1100px)');
  let open = false;
  function update() {
    button.hidden = !compact.matches;
    nav.hidden = compact.matches && !open;
    button.setAttribute('aria-expanded', String(compact.matches && open));
  }
  button.addEventListener('click', event => {
    open = !open;
    update();
    if (open && event.detail === 0) nav.querySelector('a')?.focus();
  });
  compact.addEventListener('change', () => {
    const hadNavFocus = nav.contains(document.activeElement);
    open = false;
    update();
    if (compact.matches && hadNavFocus) button.focus();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && compact.matches && open) {
      open = false;
      update();
      button.focus();
    }
  });
  update();
})();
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
