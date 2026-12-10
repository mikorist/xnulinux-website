#!/usr/bin/env python3
"""Build a static site from public XNULINUX state. No remote code is executed."""
import datetime as dt, html, json, os, pathlib as P, re, shutil, sys, tempfile, urllib.request, zipfile, hashlib, urllib.parse, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from xml.sax.saxutils import escape as xml
from portal import github, fingerprint, doc_catalog, documents, statistics, milestones, checkpoint_label, research_archive_links, request, RAW as PUBLIC_RAW
SRC=P.Path(__file__).resolve().parent
OUT=P.Path(os.environ.get('XNULINUX_OUTPUT',str(SRC/'releases'))).resolve()
OUT.mkdir(parents=True,exist_ok=True)
BASE='https://xnulinux.mikorist.com'
REPO='https://github.com/mikorist/xnulinux-x86_64'
gh=github()
RAW='https://raw.githubusercontent.com/mikorist/xnulinux-x86_64/'+gh['sha']+'/PROJECT-STATE.json'
def e(x): return html.escape(str(x),quote=True)
def link(path,label): return f'<a href="{e(doc_routes.get(path,REPO+"/blob/"+gh["sha"]+"/"+path))}">{e(label)} →</a>'
def read_state():
    req=urllib.request.Request(RAW,headers={'User-Agent':'XNULINUX-site/1.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as r:
        raw=r.read(512001)
    if len(raw)>512000: raise ValueError('manifest too large')
    d=json.loads(raw)
    cp=d['research_checkpoint']; c=d['candidate']; total=c['link_inputs']
    if d.get('schema_version')!=1 or type(cp)!=int or not 875<=cp<1000000 or type(total)!=int or not 0<total<1000000: raise ValueError('unexpected schema')
    valid=[]
    for k,v in c.items():
        m=re.fullmatch(r'regenerated_objects_cp(\d+)',k)
        if m and type(v)==int:
            n=int(m[1]); retained=c.get('retained_objects_cp'+str(n))
            if n<=cp and type(retained)==int and v>=0 and retained>=0 and v+retained==total: valid.append((n,v,retained))
    if not valid: raise ValueError('no validated input totals')
    valid.sort()
    report=d['references']['current_report']
    if not isinstance(report,str) or not re.fullmatch(r'research/[A-Za-z0-9_./-]+\.md',report) or '..' in report.split('/'): raise ValueError('invalid report path')
    old=OUT/'current'/'project-summary.json'
    if old.exists() and json.loads(old.read_text())['research_checkpoint']>cp: raise ValueError('checkpoint rollback rejected')
    return d,valid,report,raw
d,history,report,raw=read_state()
analytics_id=os.environ.get('XNULINUX_GA4_ID','').strip()
if analytics_id and not re.fullmatch(r'G-[A-Z0-9]{6,32}',analytics_id): raise ValueError('Invalid GA4 measurement ID')
digest=hashlib.sha256((fingerprint(SRC,raw,gh)+'\0'+analytics_id).encode()).hexdigest()
previous=OUT/'current'/'project-summary.json'
if previous.exists() and json.loads(previous.read_text()).get('build_fingerprint')==digest and os.environ.get('XNULINUX_FORCE_BUILD')!='1':
    print('No public source, statistics or website source change; current release retained.')
    sys.exit(0)
catalog=doc_catalog(report,d['references'])
mirrors,doc_routes=documents(catalog,gh['sha'])
cp=d['research_checkpoint']; mcp,n,remaining=history[-1]; total=d['candidate']['link_inputs']; pct=100*n/total
current_public_id=checkpoint_label(cp)
interim=d.get('interim_research',{})
if interim.get('status')=='OPEN_SCOPED_OBSERVATION' and interim.get('last_closed_checkpoint')==cp and interim.get('public_id')==checkpoint_label(cp+1):
    current_public_id=interim['public_id']
now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
stamp=now.isoformat().replace('+00:00','Z')
def scoped_gate(key):
    val=d.get('qualification',{}).get(key)
    if isinstance(val,dict):val=val.get('status')
    return val if isinstance(val,str) and re.fullmatch(r'[A-Z][A-Z0-9_]{0,48}',val) else 'See manifest'
gates={k:scoped_gate(k) for k in ['complete_amd_boot','complete_hosted_boot','clean_source_build','source_license_clearance']}
def gate(key):
    value=gates[key]
    style='hold' if value.startswith('HOLD') else 'scoped' if value.startswith('PASS') else 'neutral'
    return f'<span class="pill {style}">{e(value)}</span>'
def target_items():
    names=[('Monterey','Monterey 12.5'),('Tahoe','Tahoe 26'),('GoldenGate','Golden Gate 27')]
    result=[]
    for key,name in names:
        data=d.get('version_targets',{}).get(key,{})
        status=data.get('status','See public manifest')
        pin=data.get('pin') or data.get('source_pin') or data.get('family')
        reference=data.get('reference')
        if isinstance(reference,str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+)+',reference):pin=reference
        detail=('XNU reference '+str(pin)+'. ' if pin else 'Source pin unverified. ')+'Qualification is version- and vendor-specific.'
        if key=='Tahoe':detail+=' Preparation only; implementation requires stable physical Linux-hosted Monterey Intel execution.'
        result.append((str(status).replace('_',' '),name,'/docs/read/versions/',detail))
    return result
def metric():
    return f'''<div class="metric"><div class="metric-top"><span class="kicker">TRACK A · HISTORICAL KERNEL INPUT REPRODUCTION</span><span class="pill scoped">SCOPED EVIDENCE</span></div><div class="metric-value">{n:,}<span> / {total:,} inputs</span></div><progress max="{total}" value="{n}" aria-label="Regenerated historical link inputs">{pct:.2f}%</progress><div class="metric-bottom"><span>{pct:.2f}% regenerated</span><span>{remaining:,} retained</span></div><p class="fine">Last verified object inventory: {checkpoint_label(mcp)}. CP602 reference executable only; not a clean-source build or a percentage of platform completion.</p></div>'''
def desktop_metric():
    data=d.get('desktop_progress')
    if not isinstance(data,dict): return metric()
    stages=data.get('milestones'); baseline=data.get('baseline')
    if not isinstance(stages,list) or not 1<=len(stages)<=30 or not isinstance(baseline,str) or not re.fullmatch(r'DP[0-9]+',baseline): raise ValueError('invalid desktop milestone index')
    if any(not isinstance(x,dict) or not isinstance(x.get('name'),str) or not x['name'].strip() or x.get('status') not in ('COMPLETE','IN_PROGRESS','PENDING') for x in stages): raise ValueError('invalid desktop milestone')
    if len({x['name'] for x in stages})!=len(stages): raise ValueError('duplicate desktop milestone')
    done=sum(x['status']=='COMPLETE' for x in stages); count=len(stages)
    rows=''.join('<tr><td>'+e(x['name'])+'</td><td>'+e(x['status'].replace('_',' ').title())+'</td></tr>' for x in stages)
    return f'''<div class="metric"><div class="metric-top"><span class="kicker">{e(baseline)} · ROAD TO A DESKTOP</span><span class="pill neutral">MILESTONE INDEX</span></div><p>Neither development target is complete. The evidence below records individual scoped milestones, not the completeness of a product.</p><p class="fine">Historical milestone index. Not an estimate of development time, effort or overall OS completeness. Physical and hosted qualification remain separate.</p><details><summary>How we count progress</summary><div class="table-wrap"><table><thead><tr><th>Milestone</th><th>State</th></tr></thead><tbody>{rows}</tbody></table></div><p>{link(report,'Evidence and current report')}</p></details></div>'''
def desktop_context():
    data=d.get('desktop_progress')
    if not isinstance(data,dict): return ''
    stages=data['milestones']; done=sum(x['status']=='COMPLETE' for x in stages); total_stages=len(stages)
    index=data.get('index',report)
    return f'<section class="panel"><p class="kicker">{e(data["baseline"])} · ROAD TO A DESKTOP</p><h2>Latest verified research</h2><p>{e(latest_hosted())}</p><p><strong>Next:</strong> {e(d.get("next","See roadmap"))}</p><p>{link(index,"Desktop roadmap and evidence")} · {link(report,"Latest dated report")} · <a href="/status/">Qualification gates</a></p><p class="fine">Neither development target is complete. Hosted and physical qualification are independent.</p></section>'
def track_note(track,key,fallback):
    value=d.get('development_tracks',{}).get(track,{}).get(key)
    if isinstance(value,str) and value.strip():return value.strip()
    if isinstance(value,dict):
        scope=value.get('scope'); ordinal=value.get('checkpoint')
        if isinstance(scope,str) and scope.strip() and type(ordinal)==int and 1<=ordinal<=cp:
            return checkpoint_label(ordinal)+': '+scope.strip()
    return fallback
def latest_hosted():
    return track_note('hosted_monterey','latest_scoped_component','See the latest published hosted component evidence.')
def latest_functional():
    return track_note('functional_monterey','latest_standalone_scoped_component',track_note('functional_monterey','latest_scoped_candidate','See the latest published functional candidate evidence.'))

def earlier_research(extra=""):
    return '<details class="activity"><summary>Earlier research and engineering history (CP / DP)</summary><p>Previous dated reports and standalone diagnostics. Their original test scope and failures remain in the archive.</p><p><strong>Earlier VM diagnostics:</strong> '+e(latest_functional())+'</p><ul class="archive-list">'+''.join('<li>'+link(path,label)+'</li>' for path,label in archive_links)+'</ul><p>'+link('research/README.md','Complete research journal')+' · '+link('research/monograph/README.md','Research monograph')+' · <a href="/changelog/">Historical reproduction</a> · <a href="/performance/">Performance &amp; latency</a></p>'+extra+'</details>'
def read_archive():
    journal,_=request(PUBLIC_RAW+gh['sha']+'/research/README.md')
    index=d.get('desktop_progress',{}).get('index','')
    dated=b''
    if isinstance(index,str) and re.fullmatch(r'research/20\d{2}-\d{2}/dp\d{3}-interim/README\.md',index):
        dated,_=request(PUBLIC_RAW+gh['sha']+'/'+index)
    return research_archive_links(journal.decode('utf-8'),dated.decode('utf-8'),index,report)
archive_links=read_archive()
AI_METHOD = 'One human maintainer, three paid Pro-level AI services (OpenAI ChatGPT/GPT, Anthropic Claude and xAI Grok), and a distributed engineering lab: local Intel and AMD machines, remote servers, networked tools and Borg backups. GPT and Claude handle assigned engineering and review; Grok provides occasional independent comparisons. The maintainer directs the work and controls builds and publication.'

def ai_method():
    return '<p>'+e(AI_METHOD)+' '+link("AI-METHODOLOGY.md","AI-assisted development")+'</p>'

def latest_update():
    date=d.get('desktop_progress',{}).get('report_date','')
    date_text=('<p class="kicker">'+e(date)+' · '+e(current_public_id)+'</p>') if date else ''
    return '<section class="section current-update"><h2>Research update</h2>'+date_text+'<p>'+e(latest_hosted())+'</p><p><strong>Next:</strong> '+e(d.get('next','See the roadmap.'))+'</p><p>'+link(report,'Read the latest research report')+' · <a href="/status/">Qualification gates</a></p></section>'
def parallel_boot():
    return '<section class="section"><h2>Two development paths</h2><div class="tiles"><article id="hosted"><span class="kicker">XNULINUX HOSTED</span><h3>Darwin on an existing Linux system</h3><p>Following AFK-surf, Linux retains hardware, drivers and resources. FKI connects a separate XNU kernel to the Linux host. Intel and AMD are independent qualification targets.</p></article><article id="fusion"><span class="kicker">XNU FUSION</span><h3>A dedicated dual-kernel system</h3><p>A possible package combining Liquorix Linux, FKI and XNU, started through standard GNU GRUB. It shares the hosted architecture but is not required for XNULINUX Hosted. <a href="/media/shared-deployment-paths.svg">Shared deployment paths</a>.</p></article></div><p>Both paths are developed in parallel with a shared fki.ko and xnu.ko module layout and aim at version-matched Darwin userspace and a compatible graphical environment. QEMU is a development and regression tool, not a mandatory production layer. No complete hosted desktop or installable release is qualified.</p><p><strong>Next functional target:</strong> the existing Darwin PID 1 fixture through the normal AFK-style lifecycle. Hosted component validation is practical first; Fusion development proceeds in parallel.</p></section>'
def shared_architecture_figures():
    return ('<section class="section"><h2>One shared implementation</h2>'
            '<p>Hosted targets an existing Linux installation; Fusion targets a dedicated Liquorix system booted by GNU GRUB. The module sources and Monterey core are shared, with independent target qualification.</p>'
            '<figure class="architecture-figure shared-figure"><a href="/media/shared-deployment-paths.svg"><img src="/media/shared-deployment-paths.svg" alt="Hosted and Fusion candidate startup paths" width="900" height="460" loading="lazy"></a><figcaption>Proposed startup paths; not a demonstrated hosted boot. Select the diagram for its full-size SVG.</figcaption></figure>'
            '<p>Beringia contributes the adapted x86 execution backend and hosted machine layer. The existing AFK-derived and XNULINUX-maintained memory, loader, services and lifecycle retain one service boundary. IHK/McKernel is a lifecycle reference only.</p>'
            '<figure class="architecture-figure shared-figure"><a href="/media/shared-component-provenance.svg"><img src="/media/shared-component-provenance.svg" alt="Beringia contribution and retained common components; IHK lifecycle reference only" width="900" height="490" loading="lazy"></a><figcaption>Component provenance in the December 10 candidate. Neither target has been qualified for hosted execution.</figcaption></figure>'
            '<p><a href="/docs/read/architecture/#shared-components-and-upstream-provenance">Detailed architecture and upstream provenance</a> · <a href="/docs/read/latest/">Build evidence and limits</a></p></section>')
def development_tracks():
    return '<section class="section"><h2>Three independent development tracks</h2><p>Latest published research: <strong>'+current_public_id+'</strong> (CP'+str(cp)+'). Each track answers a different question. Rebuilding an old executable does not make AMD boot or turn a hosted component into a running Darwin system.</p>'+tiles([('TRACK A · REPRODUCTION','Historical CP602 inputs','/status/',f'{n:,} of {total:,} regenerated; {remaining:,} retained. Object inventory: {checkpoint_label(mcp)}. Clean-source build: '+gates['clean_source_build']+'.'),('TRACK B · FUNCTIONAL','Intel and AMD VM diagnostics','/hardware/',latest_functional()+' Full AMD boot: '+gates['complete_amd_boot']+'.'),('TRACK C · HOSTED','Linux-hosted Monterey','/architecture/',latest_hosted()+' Full hosted qualification: '+gates['complete_hosted_boot']+'.')])+'</section>'
def chart():
    h=[(a,b) for a,b,c in history if a>=630]
    if len(h)<2:return ''
    w=660; x0=48; x1=632; y0=17; y1=192
    xmin=h[0][0]; xmax=h[-1][0]
    x=lambda a:x0+(a-xmin)/(xmax-xmin or 1)*(x1-x0)
    y=lambda b:y1-b/total*(y1-y0)
    pts=' '.join(f'{x(a):.1f},{y(b):.1f}' for a,b in h)
    grid=''.join(f'<line x1="{x0}" y1="{y(v):.1f}" x2="{x1}" y2="{y(v):.1f}" stroke="currentColor" opacity=".15"/><text x="4" y="{y(v)+4:.1f}" fill="currentColor" font-size="10">{v:,}</text>' for v in [0,total//2,total])
    dots=''.join(f'<circle cx="{x(a):.1f}" cy="{y(b):.1f}" r="4" fill="#69dbc1"><title>{checkpoint_label(a)}: {b:,} regenerated inputs</title></circle>' for a,b in h)
    return f'''<figure class="chart"><svg viewBox="0 0 {w} 222" role="img" aria-label="Regenerated retained-link inputs by checkpoint, {checkpoint_label(xmin)} to {checkpoint_label(xmax)}">{grid}<polyline points="{pts}" fill="none" stroke="#69dbc1" stroke-width="3.5" stroke-linejoin="round"/>{dots}<text x="{x0}" y="214" fill="currentColor" font-size="11">{checkpoint_label(xmin)}</text><text x="{x1}" y="214" text-anchor="end" fill="currentColor" font-size="11">{checkpoint_label(xmax)}</text></svg><figcaption>Historical CP602 reference-executable input counts from PROJECT-STATE.json. Last object inventory: {checkpoint_label(mcp)}; latest published research: {current_public_id}. Research ordinal axis, not elapsed time or overall completion.</figcaption></figure><details><summary>View numerical data</summary><div class="table-wrap" tabindex="0" role="region" aria-label="Reproduction history table"><table><thead><tr><th>Checkpoint</th><th>Regenerated</th><th>Retained</th></tr></thead><tbody>{''.join(f'<tr id="cp{a}"><td>{checkpoint_label(a)}</td><td>{b:,}</td><td>{c:,}</td></tr>' for a,b,c in history)}</tbody></table></div></details>'''
def tiles(items):
    return '<div class="tiles">'+''.join(f'<article><span class="kicker">{e(k)}</span><h3><a href="{e(u)}">{e(t)} <span aria-hidden="true">↗</span></a></h3><p>{e(s)}</p></article>' for k,t,u,s in items)+'</div>'
def intro(title,desc): return f'<header class="page-intro"><p class="kicker">XNULINUX / x86_64</p><h1>{e(title)}</h1><p class="lead">{e(desc)}</p></header>'
def source_note():
    return f'<p class="source-note">Public research: {current_public_id} · Site generated {e(stamp)} (UTC). Source <a href="{REPO}/commit/{gh["sha"]}">{gh["sha"][:8]}</a>. {link(report,"Latest research report")} · <a href="/project-summary.json">Machine-readable summary</a>. Sync time is not the research publication date.</p>'
def boot_timing_note():
    return '<section class="panel" id="boot-timing"><h2>A word about boot times.</h2><p>The times in our boot test reports are host-side observation times under QEMU TCG software emulation, not native XNU boot times. A screenshot taken 100 seconds into a test tells us when we checked, not when the kernel finished booting.</p><p>We\'re testing whether the thing works, not how fast it boots. So don\'t mistake a 90-second test run for an operating system that takes a minute and a half to start. Native boot performance will be measured separately on real hardware.</p><p>The PID 1 marker is an owned test program, not desktop readiness. Guest kernel timestamps are a separate clock domain, not independent physical wall-clock measurements.</p></section>'
def historical_matrix():
    return f'''<div class="table-wrap"><table><thead><tr><th>Earlier test</th><th>State</th><th>Scope</th></tr></thead><tbody><tr><td>CP627 · Intel-model standalone PID 1</td><td><span class="pill scoped">PASS · SCOPED</span></td><td>CP627: owned Darwin fixture, ordinary console completion in Broadwell-v2 TCG on both development hosts; not launchd or native hosted execution.</td></tr><tr><td>XNU-only QEMU diagnostics (Intel and AMD)</td><td><span class="pill scoped">SCOPED EVIDENCE</span></td><td>{e(latest_functional())} See current published report for exact scope.</td></tr></tbody></table></div>'''
def matrix():
    return f'''<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable data table"><table><thead><tr><th>Qualification</th><th>State</th><th>Scope / evidence</th></tr></thead><tbody><tr><td>AMD-model full boot</td><td>{gate('complete_amd_boot')}</td><td>Independent vendor qualification; the historical native Ryzen KVM component tests are separate evidence.</td></tr><tr><td>Complete Linux-hosted XNU</td><td>{gate('complete_hosted_boot')}</td><td>Scoped evidence does not qualify the full kernel or Darwin userspace.</td></tr><tr><td>Clean-source build</td><td>{gate('clean_source_build')}</td><td>Retained executable input reproduction is not a clean-source build.</td></tr><tr><td>Source licensing clearance</td><td>{gate('source_license_clearance')}</td><td>No blanket rights or binary distribution approval asserted.</td></tr></tbody></table></div>'''
home=f'''<section class="hero"><div class="hero-copy"><p class="kicker"><span class="live-dot"></span> INDEPENDENT OPEN SOURCE RESEARCH · x86_64</p><h1>XNULINUX<span class="accent">.</span></h1><p class="lead"><strong>XNU for the PC.</strong></p><p>Independent XNU and Darwin research on x86_64.</p><p class="lead">A PC is a perfectly good computer. Why make it pretend to be a Mac? We are adapting XNU and Darwin to ordinary Intel and AMD PCs using the AFK-surf Linux/FKI architecture. The hardware stays honest.</p><p><strong>Your PC. Your kernel. Your freedom.</strong></p><div class="actions"><a class="button" href="/docs/">Start here <span>→</span></a><a class="button secondary" href="{REPO}">View source on GitHub ↗</a></div><p class="fine"><span class="pill hold">EXPERIMENTAL</span> Research in progress. No installable OS or working macOS application environment yet.</p><p class="hero-license"><a href="/licensing/">Open source &amp; licensing <span aria-hidden="true">↗</span></a><span>GPL · APSL · MIT · BSD</span></p></div><div class="hero-art"><div class="art-grid"></div><div class="art-label"><span>XNULINUX / x86_64</span><span>R&amp;D</span></div><img src="/logo.svg" alt="XNULINUX project mascot" width="329" height="337" fetchpriority="high"><div class="art-bottom"><span>GenuineIntel</span><span>AuthenticAMD</span></div></div></section>
<div class="fact-strip"><div><span class="kicker">TARGET</span><strong>x86_64</strong><small>Standard PCs</small></div><div><span class="kicker">DEVELOPMENT</span><strong>Intel + AMD</strong><small>Independent qualification lanes</small></div><div><span class="kicker">PUBLIC SNAPSHOT</span><strong>{current_public_id}</strong><small><a href="/status/">Current evidence and gates →</a></small></div></div>
{statistics(gh)}<p class="fine"><a href="/architecture/#hosted">XNULINUX Hosted</a> · <a href="/architecture/#fusion">XNU Fusion</a></p>{parallel_boot()}{shared_architecture_figures()}{latest_update()}{earlier_research()}<section class="section"><h2>One human. Three AI services. A distributed engineering lab.</h2>{ai_method()}</section><section class="section"><div class="sectionhead"><div><p class="kicker">01 / WHY XNULINUX</p><h2>Adapt XNU to the PC.<br>Not the PC to the Mac.</h2></div></div><p class="wide">We started with a kernel, not an installer. First came the compiler, then the linker, then the awkward question of what happens when the CPU actually runs the code. XNU has assumptions about the machine under it. Some are essential; others belong to the hardware it grew up on. Our job is to tell them apart. The x86_64 work builds on the original ARM64 research. Intel and AMD get their own tests. In hosted mode, Linux already knows the hardware; we would rather use that work than duplicate it. Physical CPU and GPU use, low overhead and maintainable code are goals we have to earn with measurements.</p>{tiles([('FOR LINUX USERS','Keep the Linux host','/architecture/','In hosted mode Linux retains hardware ownership; XNU-only QEMU tests remain diagnostic evidence. Physical execution without a mandatory virtual machine is the goal.'),('FOR MAC & HACKINTOSH USERS','A different approach','/about/','The goal is a compatibility platform, not another EFI folder or a macOS installer.'),('FOR DEVELOPERS','Read the evidence','/research/','Read what broke, what we changed, and what the next run actually proved.')])}</section>
<section class="section"><div class="sectionhead"><div><p class="kicker">02 / DEVELOPMENT</p><h2>The machine gets the last word.</h2><p class="fine">DP361 is the kernel baseline; XNU-only QEMU tests remain diagnostic evidence. Historical reproduction and Linux-hosted Monterey remain independent development tracks.</p></div><a href="/status/">Full qualification matrix →</a></div>{desktop_metric()}<p class="wide">RAM and CPU allocations are configurable, subject to available host resources.</p><p class="fine"><a href="/status/">Read the current evidence and qualification gates.</a> · <a href="/devlog/">Full development log</a></p></section>
<section class="section"><div class="sectionhead"><div><p class="kicker">03 / ENGINEERING</p><h2>One platform, multiple targets.</h2></div><a href="/hardware/">Hardware &amp; versions →</a></div>{tiles(target_items())}</section>
<section class="section split"><div><p class="kicker">04 / OPEN RESEARCH</p><h2>Follow the work.<br>Read the source.</h2><p>The monograph follows the work from the first assembly objects to the first strict executable and beyond as chapters are published. We keep the failures, the wrong turns and the reasons for rejecting tempting shortcuts. The reports and source history are there for anyone who wants to check our work. Independent research, derived from AFK-surf/xnulinux.</p><a class="button secondary" href="/docs/read/monograph/">Read the monograph →</a> <a href="/research/">Research archive</a></div><div class="panel"><p class="kicker">FOR JOURNALISTS</p><h2>Press &amp; media</h2><p>Project description, fact sheet, scope boundaries, official repository links and downloadable artwork.</p><a href="/press/">Open press kit →</a></div></section>'''
status=intro('Development status','What runs, what does not, and what we can actually prove. A successful compile is not a boot. A boot is not a desktop.')+latest_update()+desktop_metric()+'<section class="section"><h2>Qualification matrix</h2>'+matrix()+f'<p>{link("docs/qualification-matrix.md","Full qualification matrix")} · {link("PROJECT-STATE.json","Original project state")}</p></section>'+earlier_research(historical_matrix()+development_tracks()+metric()+chart()+boot_timing_note())+source_note()
research=intro('Research & evidence','Here is the work, including the parts that did not work. The monograph tells the story; the reports and manifests let you check it.')+latest_update()+earlier_research()+tiles([('CHRONOLOGY','Research archive',REPO+'/blob/main/research/README.md','Dated reports and checkpoint history.'),('MONOGRAPH','Research monograph',REPO+'/blob/main/research/monograph/README.md','An engineering history: the problems, the reasoning, the failures and the fixes.'),('VALIDATION','Evidence index',REPO+'/blob/main/docs/evidence/README.md','Published evidence and scope boundaries.'),('MATRIX','Qualification matrix',REPO+'/blob/main/docs/qualification-matrix.md','Pass, hold and per-target gates.'),('TESTS','Public tests',REPO+'/blob/main/tests/README.md','Start with documented userspace tests.'),('HISTORY','Source commits',REPO+'/commits/main/','Version history and reviewed changes.')])+source_note()
book=d.get('monograph',{})
if type(book.get('public_chapters')) is int and type(book.get('indexed_source_records')) is int:
    research+='<section class="section"><h2>From the linker to the first instruction</h2><p>Why did we reject an object with the right symbol? Why did a more complete syscall table produce more unresolved names? Those are the sorts of questions the book follows. It is not a list of green check marks.</p><p>'+f'{book["public_chapters"]:,} individual chapters from {book["indexed_source_records"]:,} indexed journal records. The rest of the chronology is available as research reports; indexed does not mean written or independently reproduced.'+'</p><p><a class="button secondary" href="/docs/read/monograph/">Open the research monograph →</a></p></section>'
changelog=intro('Changelog','The latest development result and the historical reproduction record.')+latest_update()+earlier_research(chart()+milestones(history,total))+f'<p><a href="{REPO}/commits/main/">Git history ↗</a></p>'+source_note()
devlog=intro('Development log','The development record, one published batch at a time. The failures stay in the log.')+latest_update()+earlier_research()+'<p><a href="/rss.xml">Subscribe via RSS →</a> · <a href="/research/">Research archive</a> · <a href="/changelog/">Milestone history</a></p>'+source_note()
press=intro('Press & media','Project facts, artwork and links to the evidence. Please read the scope before writing the headline.')+f'''<section class="press-hero"><div><p class="kicker">MEDIA KIT / XNULINUX x86_64</p><h2>XNU for the PC.</h2><p>Independent open-source research into XNU and Darwin on Intel and AMD PCs: existing Linux hosts and a possible dedicated dual-kernel system.</p><p><a class="button" href="/media/xnulinux-press-kit.zip" download>Download press kit ↓</a> <a class="button secondary" href="/media/fact-sheet.txt">Read fact sheet</a></p></div><img src="/media/social.png" alt="XNULINUX project title artwork" width="1200" height="630"></section><section class="section"><h2>In the press</h2><article class="panel"><p class="kicker">THE REGISTER / DECEMBER 3, 2026</p><h3><a href="https://www.theregister.com/applications/2026/12/03/xnu-linux-macos-running-under-arm64-linux/5313707">XNU Linux: macOS running under Arm64 Linux</a></h3><p>By Liam Proven. Coverage of the original ARM64 project, with a mention of XNULINUX x86_64 and a direct link to its GitHub repository.</p></article></section><section class="section"><h2>Suggested project description</h2><div class="panel"><p>XNULINUX x86_64 is an independent experimental open-source project exploring how Apple's XNU kernel and compatible Darwin software could run on standard Intel and AMD PCs through a versioned Linux-hosted FKI interface and a planned dedicated GNU GRUB package containing Linux and XNU. It is derived from the original AFK-surf/xnulinux project. The effort aims to reuse Linux hardware infrastructure rather than require conventional Mac hardware emulation or a traditional Hackintosh installation. Its design goals include physical CPU execution, hardware-accelerated graphics, maximum practical measured performance and a compact, stable implementation supported by cross-vendor regression testing.</p><p>It is a research project, not a finished macOS compatibility layer or installable operating system. The two development targets are XNULINUX Hosted on an existing Linux system and XNU Fusion as a possible dedicated Linux/FKI/XNU boot package. The immediate engineering priority is AFK-style hosted functionality on x86_64. Both follow AFK-surf: Linux retains PC hardware and drivers, FKI connects the separate XNU kernel, and Darwin provides the user environment. This reuses mature drivers, avoids unnecessary kernel changes and keeps the GPL/APSL component boundary explicit; actual distribution rights still require review. The possible Fusion package would use standard GNU GRUB to boot Linux before XNU. Earlier XNU-only QEMU boots remain diagnostic evidence for kernel and userspace regressions, not an installation route or a physical product target. Full hosted execution and distribution remain unqualified. Historical source reproduction, functional Intel/AMD work and hosted integration are separate tracks.</p></div></section><section class="section"><h2>What has been demonstrated?</h2><p>At CP627, an owned Darwin PID 1 fixture completed ordinary standalone execution under Intel-model emulation on both development hosts. Native Ryzen KVM component checks are distinct from full AMD boot. The historical reference inventory is {n:,} of {total:,} regenerated inputs at {checkpoint_label(mcp)}; the current desktop roadmap is separate.</p><p>For current full AMD, hosted, clean-build and runtime qualification, consult the manifest and qualification matrix. The CP627 result is not Apple launchd or macOS application execution. Consult the current <a href="/status/">status</a> and <a href="{REPO}/blob/main/{e(report)}">research report</a> before publication.</p></section><section class="section"><h2>Media assets</h2><div class="tiles"><article><img class="asset-logo" src="/logo.svg" alt="XNULINUX mascot"><h3>Project mascot</h3><p>Original SVG from the x86_64 repository.</p><a href="/logo.svg" download>SVG ↓</a></article><article><img class="asset-image" src="/media/social.png" alt="XNULINUX social artwork" loading="lazy"><h3>Project artwork</h3><p>1200 × 630 PNG, for editorial coverage.</p><a href="/media/social.png" download>PNG ↓</a></article><article><p class="kicker">TEXT</p><h3>Fact sheet</h3><p>Project description, evidence, attribution and source links.</p><a href="/media/fact-sheet.txt" download>TXT ↓</a></article></div><p class="fine">Use artwork to identify the project in editorial coverage; retain attribution and consult upstream notices. No screenshots of a working macOS desktop are supplied.</p></section><section class="section"><h2>Project contact &amp; attribution</h2><p>Project owner: Mikorist (GitHub: <a href="https://github.com/mikorist">@mikorist</a>). For project inquiries, use the <a href="{REPO}">official x86_64 repository</a> or its public issue tracker for technical questions. Upstream: <a href="https://github.com/AFK-surf/xnulinux">AFK-surf/xnulinux</a>. Independent project; not affiliated with Apple Inc.</p></section>'''+source_note()
privacy=intro('Privacy','Analytics are optional. You decide.')+'<h2>Optional website analytics</h2><p>This site uses Google Analytics 4 (GA4) to measure visits, traffic sources and general usage only if you allow analytics. Google may process usage and device/browser information, online identifiers and request metadata. The Google tag is not loaded until you opt in. Advertising personalization and Google signals are disabled in the site configuration.</p><p>Analytics cookies are scoped to this project subdomain and configured to expire after 180 days without automatic extension. Your choice is stored locally for up to 180 days. You can decline or withdraw consent at any time using the Analytics settings button below or in the footer. Withdrawing stops future collection from this browser and removes this site’s analytics cookies; it does not erase data already collected by Google.</p><p><button class="analytics-choice" type="button" data-analytics-settings hidden>Analytics settings</button></p><p><a href="https://policies.google.com/privacy">Google Privacy Policy</a> · <a href="https://policies.google.com/technologies/partner-sites">How Google uses information from sites that use its services</a></p><h2>Essential operation</h2><p>Theme preference and analytics choice are stored locally in the browser. Hosting and Cloudflare may process ordinary request metadata, including IP addresses, for operation and security. External links lead to services governed by their own privacy policies.</p><p>For privacy questions, contact the maintainer via <a href="https://mikorist.com/">Mikorist</a>.</p>'
if not analytics_id:
    privacy=intro('Privacy','This website is intentionally lightweight.')+'<p>Analytics are disabled in this build. Theme preference may be stored locally. Hosting providers may process ordinary request metadata for operation and security. External links lead to services with their own privacy policies.</p>'
custom={'':('Home','XNU for the PC. Independent x86_64 kernel research.',home),'status':('Development status','Public evidence and qualification gates.',status),'research':('Research & evidence','Traceable research, tests and evidence.',research),'changelog':('Changelog','Published reproduction milestones.',changelog),'devlog':('Development log','Public research checkpoints.',devlog),'press':('Press & media','Press kit, project facts and media assets.',press),'privacy':('Privacy','Site privacy information.',privacy)}
nav=[('','Home'),('architecture','Architecture'),('status','Status'),('performance','Performance'),('hardware','Hardware'),('research','Research'),('docs','Docs'),('handbook','AI Handbook'),('downloads','Downloads'),('licensing','Licensing'),('community','Community'),('press','Press')]
class Plain(HTMLParser):
    def __init__(self):super().__init__();self.words=[]
    def handle_data(self,s):self.words.append(s)
def plain(s):
    p=Plain();p.feed(s);return ' '.join(' '.join(p.words).split())
for file in (SRC/'templates').glob('*/index.html'):
    slug=file.parent.name
    if slug in custom:continue
    old=file.read_text()
    b=re.search(r'<main>(.*?)</main>',old,re.S)[1]
    t=re.search(r'<title>(.*?) \|',old)[1]
    title=re.search(r'<h1>(.*?)</h1>',b)[1]
    b=re.sub(r'^.*?</h1>','',b,count=1,flags=re.S)
    custom[slug]=(t,plain(title),intro(plain(title),'')+b)
custom.update(mirrors)
for slug in ("about","credits","press"):
    title,description,body=custom[slug]
    custom[slug]=(title,description,body+'<section class="section"><h2>AI-assisted engineering</h2>'+ai_method()+'</section>')
for slug in ('press',):
    t,desc,body=custom[slug]
    custom[slug]=(t,desc,body+latest_update())

# Only reviewed public assets from the same pinned kernel commit. Never load private drafts.
benchmark_assets={}
BENCHMARK_PATH="research/2026-11/updates-996-1015/benchmarks/"
BENCHMARK_HASHES={
 "dp007-fki-dispatch.svg":"3d8d46283bb17a0f64b9d363d7a7219423736973df6d7a4d1df4b04ebe64131b",
 "dp008-deadline-percentiles.svg":"5cfc03d3bc34f609a48f500a42bd9ee49275a01308e19fbffe968b7655f59c6c",
 "dp008-histograms.svg":"e4565ecbe6541aa8f09a52db78503af3c44e350b615980cd918d3e200f7caec9",
 "dp008-correlated-tails.svg":"9cfadfa35488c02814bf645e0b28427c5a6c4708c836e009c10f9488fdf6b601",
 "measurements.json":"b8943b16baaf09ae14bd83a72a17af9c28c9a9063d9b75a9ebdf380ff5054fa2"}
def performance_page():
    body=intro("Performance & Latency","How much does the interface cost, and what happens when timing goes wrong? Here are the measurements, including the ugly tails.")
    body+='<p class="fine">Looking at boot test times? <a href="/status/#boot-timing">Read what those numbers actually measure.</a></p>'
    if cp < 1015:
        return body+'<p class="panel">The reviewed performance dataset is not yet present in the published kernel snapshot. This page will display it only after the public source is available.</p>'+source_note()
    for name,expected in BENCHMARK_HASHES.items():
        raw,_=request(PUBLIC_RAW+gh["sha"]+"/"+BENCHMARK_PATH+name,limit=256000)
        if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("unreviewed benchmark asset: "+name)
        if name.endswith(".svg"):ET.fromstring(raw)
        benchmark_assets[name]=raw
    data=json.loads(benchmark_assets["measurements.json"])
    rows=data["DP008"]["rows"]
    body+='<p class="panel"><strong>Scope:</strong> isolated QEMU TCG diagnostic guest, not physical hardware or production scheduler performance. DP007 uses sequential batches; DP008 uses matched ABBA blocks. Do not compare the two workloads directly.</p>'
    body+='<section class="section"><h2>DP008 deadline delivery</h2><p>200,000 actual one-shot deliveries, 100,000 per variant. Fresh validation retained after every wake; no busy-wait. Compare within this single run only.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Latency percentiles"><table><thead><tr><th>Metric</th><th>A: fresh sample (us)</th><th>B: paired reuse (us)</th></tr></thead><tbody>'
    for key,label in [("p50","P50"),("p99","P99"),("p9999","P99.99"),("max","Maximum")]:
        a,b=(rows[m]["raw_late"][key]/1000 for m in ("0","1"))
        body+=f"<tr><td>{label}</td><td>{a:,.3f}</td><td>{b:,.3f}</td></tr>"
    body+="</tbody></table></div></section>"
    blocks=data["DP008"]["blocks"]
    counts=[sum(b["calls"] for b in blocks if b["mode"]==m) for m in (0,1)]
    cpu=[sum(b["cpu_ns"] for b in blocks if b["mode"]==m)/1e9 for m in (0,1)]
    body+=f'<p>Elapsed calls: {counts[0]:,} vs {counts[1]:,} (including block setup). Guest task CPU: {cpu[0]:.3f} vs {cpu[1]:.3f} s. These counters do not include all IRQ or host CPU costs.</p>'
    for name,title,caption in [
       ("dp008-deadline-percentiles.svg","Deadline tail latency","Nearest-rank percentiles, logarithmic latency axis. Maximum is an observed extreme, not a bound."),
       ("dp007-fki-dispatch.svg","FKI dispatch overhead","100,000 calls per variant; sequential batches. Guest-task CPU is not total system overhead."),
       ("dp008-histograms.svg","All retained histograms","Exact bucket counts; unequal bins; log10(count + 1), not probability density."),
       ("dp008-correlated-tails.svg","Correlated extremes","Top ten events per variant. Different phase clocks and boundaries; do not add phases or infer full attribution.")]:
        body+=f'<section class="section"><h2>{e(title)}</h2><figure class="performance-figure"><a href="/media/performance/{name}"><img src="/media/performance/{name}" alt="{e(title)}" loading="lazy"></a><figcaption>{e(caption)} <a href="/media/performance/{name}" download>Download SVG</a></figcaption></figure></section>'
    return body+'<p><a href="/media/performance/measurements.json">Machine-readable measurements (JSON)</a> · <a href="'+REPO+'/blob/'+gh["sha"]+'/'+BENCHMARK_PATH+'README.md">Pinned benchmark methodology and evidence</a></p>'+source_note()
custom["performance"]=("Performance & Latency","Measured FKI latency, histograms and extreme events.",performance_page())
t,desc,body=custom[""]
custom[""]=(t,desc,body+'<section class="section"><h2>Performance &amp; Latency</h2><p>Averages are nice until a deadline gets missed. Read the measurements, including the tails, and the exact scope of the guest tests.</p><a class="button secondary" href="/performance/">View benchmark evidence</a></section>')
t,desc,body=custom["devlog"]
custom["devlog"]=(t,desc,body+f'<section class="section"><h2>Research activity</h2><p>Current public record: <strong>{current_public_id}</strong> (CP{cp}). Input reproduction is a separate metric, last measured at {checkpoint_label(mcp)}. Published snapshots may batch multiple records; their cadence is not a measured development rate.</p></section>')

doc_items=[('PUBLIC SOURCE',title,'/docs/read/'+slug+'/',path) for slug,title,path in catalog]
custom['docs']=('Documentation','Read published XNULINUX documents on the project website.',intro('Documentation','Read the source documentation here, or follow the link to the exact GitHub commit. If you want the engineering story rather than a reference manual, start with the monograph.')+tiles(doc_items)+source_note())
t,desc,b=custom['about']
custom['about']=(t,desc,b+'<h2>Design principles</h2><p><strong>Adapt XNU to the PC, not the PC to the Mac.</strong></p><p>Software freedom is an architectural requirement.</p><p>In hosted mode Linux remains the owner of physical hardware. XNU-only QEMU tests remain diagnostic evidence. The intended product runs XNU on the same Intel or AMD processor, without mandatory CPU instruction emulation or a conventional virtual machine. Hardware-accelerated graphics through qualified Linux infrastructure is a long-term goal.</p><p>We aim for maximum practical performance with a compact, maintainable implementation, minimal avoidable overhead and stable operation. Performance and footprint must be measured on comparable physical hardware; bugs found during development inform focused fixes and regression tests. Lossless distribution compression is a separate packaging concern.</p><p>Open-source provenance is equally important: restore verified attribution, replace inadequately licensed components, implement required missing capabilities independently, or remove unnecessary code after review. Unresolved rights remain a release blocker. See the <a href="/licensing/">source remediation policy</a>.</p><p>These are engineering objectives, not claims of current hardware acceleration or a completed product. '+link("docs/project-philosophy.md","Read the project philosophy")+'</p>')
t,desc,b=custom['architecture']
custom['architecture']=(t,desc,b+parallel_boot()+shared_architecture_figures()+'<section class="section"><h2>Architecture under review</h2><p><strong>Adapt XNU to the PC, not the PC to the Mac.</strong> Software freedom is an architectural requirement.</p><p><a href="/status/">Current hosted component evidence and qualification →</a></p><p>The upstream ARM64 FKI gives us something to study, not an x86_64 ABI we can declare correct by renaming it. A shared semantic host-service boundary and architecture-specific adapters are research objectives. The x86 address-space and execution model is still under evaluation; Linux ownership and host integrity remain mandatory. Existing hosted component results do not establish complete hosted XNU execution.</p><p>The first hosted functional milestone is a controlled project-owned Darwin program in a qualified hosted context, before headless runtime, basic desktop, accelerated desktop or seamless applications.</p><p>In hosted mode Linux initializes and owns the physical devices. The intended Desktop presentation can be a primary full-screen session after Linux starts, without a separate kernel for each application. Headless and Seamless share the same runtime. Real GPU acceleration through qualified Linux graphics backends is the long-term goal; software rendering remains useful for bring-up and fallback.</p><p>Use the host services that already work. Avoid needless copying and translation, measure the cost, and do not trade isolation, correctness or recovery for a nicer benchmark. A working Linux GPU driver is useful. It does not magically implement a macOS graphics API.</p><p><a href="/docs/read/architecture/">Read the published architecture and evidence →</a></p></section>')
t,desc,b=custom['press']
custom['press']=(t,desc,b+'<section class="section"><h2>Architecture diagram</h2><figure class="architecture-figure shared-figure"><img src="/media/shared-deployment-paths.svg" alt="Proposed Hosted and Fusion startup paths"><figcaption>Candidate architecture. <a href="/media/shared-deployment-paths.svg" download>Download SVG ↓</a></figcaption></figure><figure class="architecture-figure shared-figure"><img src="/media/shared-component-provenance.svg" alt="Shared component provenance"><figcaption>Upstream reuse and retained components. <a href="/media/shared-component-provenance.svg" download>Download SVG ↓</a></figcaption></figure></section>')
for slug,path,label in [('hardware','docs/hardware-compatibility.md','Current public hardware evidence'),('roadmap','docs/roadmap.md','Current public roadmap'),('build','tests/README.md','Current test documentation'),('downloads','docs/maintainers/distribution-plan.md','Current distribution gates')]:
    t,desc,b=custom[slug]
    custom[slug]=(t,desc,b+'<p class="source-note">'+link(path,label)+'</p>')
custom['hardware']=('Hardware','Intel, AMD and version-specific qualification.',intro('Intel and AMD development lanes','One instruction-set family does not mean one machine. Intel and AMD have their own contracts; neither gets a free pass.')+tiles([('HISTORICAL / CP627','Intel-model standalone PID 1','/docs/read/qualification/','Ordinary standalone Intel-model emulation on both development hosts; not physical XNU execution or hosted XNU.'),('HISTORICAL / CP460','Native Ryzen KVM components','/docs/read/hardware/','Strict component checks on two Linux guest kernels. Not complete AMD boot.')])+'<p><a href="/status/">Current vendor evidence and full qualification matrix →</a></p><section class="section"><h2>Version targets</h2>'+tiles(target_items())+'</section><p class="source-note">'+link('docs/hardware-compatibility.md','Current hardware evidence')+' · '+link('docs/version-targets.md','Version targets')+'</p>')
custom['roadmap']=('Roadmap','Published engineering priorities and qualification gates.',intro('Qualification before distribution','What we need to solve next, and why. The order follows technical dependencies, not a release calendar.')+parallel_boot()+'<p><a href="/architecture/">The product architecture</a> · <a href="/status/">Three development tracks and qualification gates</a></p>'+f'<div class="panel"><p class="kicker">NEXT PUBLISHED STEP / {current_public_id}</p><p>{e(d.get("next","See public roadmap"))}</p><p>{link("docs/roadmap.md","Read the full current roadmap")}</p></div><p>As the functional stages mature, qualify physical CPU and GPU execution, measure performance and resource footprint, and retain focused cross-vendor regression tests. Compactness and lossless distribution packaging must not compromise stability or diagnostics. These objectives do not delay the first hosted Darwin program.</p>'+source_note())
for slug,(t,desc,b) in list(custom.items()):
    if slug.startswith('docs/read/'):continue
    for path,url in doc_routes.items():
        b=b.replace(REPO+'/blob/main/'+path,url)
    custom[slug]=(t,desc,b)
t,desc,b=custom['licensing']
custom['licensing']=(t,desc,b+f'<div class="panel next-step"><span class="kicker">PUBLIC SOURCE LICENSE CLEARANCE / {current_public_id}</span><p>{gate("source_license_clearance")} <a href="/status/">Current qualification and release boundaries →</a></p><p class="fine">The status reflects the published manifest. A scoped result does not by itself authorize redistribution.</p></div>'+source_note())
for slug in ("", "docs", "build"):
    title,description,body=custom[slug]
    custom[slug]=(title,description,body+'<section class="section"><h2>AI Kernel Engineering Handbook</h2><p>Learn to connect an agent, inspect evidence, run a first reviewed test and preserve a reproducible result. The method is worth sharing even if the kernel never reaches every goal.</p><a class="button secondary" href="/handbook/">Read the practical handbook</a></section>')
boot_assets={}
boot_figures=[]
for item in interim.get('screenshots',[]):
    path=item['file']; expected=item['sha256']; caption=item['caption']
    if not re.fullmatch(r'research/[A-Za-z0-9_./-]+\.png',path) or '..' in path.split('/') or not re.fullmatch(r'[a-f0-9]{64}',expected): raise ValueError('invalid boot screenshot identity')
    name=P.Path(path).name
    if name in boot_assets: raise ValueError('duplicate boot screenshot')
    raw,_=request(PUBLIC_RAW+gh['sha']+'/'+path,limit=512000)
    if hashlib.sha256(raw).hexdigest()!=expected or not raw.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('boot screenshot mismatch')
    boot_assets[name]=raw
    boot_figures.append(f'<figure class="performance-figure"><a href="/media/boot/{e(name)}"><img src="/media/boot/{e(name)}" alt="{e(caption)}" loading="lazy"></a><figcaption>{e(caption)}. Original console capture.</figcaption></figure>')
if boot_figures:
    panel='<section class="section"><h2>One kernel, two development hosts</h2><p>Owned PID 1 under QEMU TCG, not bare-metal or original launchd. See the pinned report for scope and hashes.</p>'+boot_figures[0]+'<p>The console does not identify the CPU vendor. One representative capture is shown; the original captures and recorded Intel/AMD configurations remain in the <a href="'+e(REPO+'/blob/'+gh['sha']+'/'+d.get('desktop_progress',{}).get('index',report))+'">boot evidence report</a>.</p></section>'
    for slug in ('hardware','research','docs/read/latest'):
        if slug in custom:
            title,description,body=custom[slug];custom[slug]=(title,description,body+panel)
if d.get('desktop_progress'):
    for slug in ('architecture','hardware','docs','handbook','about','build','faq','downloads'):
        title,description,body=custom[slug]
        # Insert immediately following the existing introduction where available.
        close=body.find('</header>')
        context=desktop_context()
        if close>=0: body=body[:close+9]+context+body[close+9:]
        else: body=context+body
        custom[slug]=(title,description,body)
    title,description,body=custom['roadmap']
    close=body.find('</header>')+9
    custom['roadmap']=(title,description,body[:close]+desktop_metric()+body[close:])
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: an allocation passes, a pin times out</h2><p>Keep the initial failure. Add markers immediately before and after the allocator, shared VMA access and long-term pin. Run a bounded instrumented guest and preserve both serial logs and exit receipts. A missing return marker localizes a call boundary, not the underlying cause. A forced stop does not demonstrate clean teardown. Never weaken Linux memory protections to turn a timeout into a pass.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-05-xnu-fusion-memory-context.md','DP361 results 11-20')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: an address is not a reservation</h2><p>Compare the actual read-only NX mapping with the link address. Inspect the relocation records and instruction bytes independently. A successful rebase does not change a native literal or grant address-space ownership. Preserve a modpost rejection and do not disable host protections to run a foreign payload.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-05-xnu-fusion-address-entry.md','DP361 results 21-30')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: one clock domain at a time</h2><p>Record the TSC flags, frequency and Linux stability decision separately. Compare ordered logical-clock samples without forcing CPU capabilities. Audit the foreign kernel consumers before changing units. A partial link is not foreign execution, and a compiled execmem probe is not a working executable mapping.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-05-xnu-fusion-linux-owns-machine.md','DP361 results 31-40')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: stop before you free</h2><p>Trace the real upstream caller. Close admission, cancel the pending request, drain execution and check the last reference. A synchronous IPI is not an asynchronous completion receipt. Tag your own network packet and wait for its callback. Record every temporary checker and its removal path; keep the laboratory outside the product.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-05-xnu-fusion-stop-before-free.md','DP361 results 41-50')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: code is not its owner</h2><p>Pin the original object and linked image. Check the bytes, relocations and permitted instruction changes. Use real loader ownership and actual unwind metadata for a native carrier. Separately mapped bytes do not inherit that ownership. Keep the negative admission test and distinguish reference calculations from actual foreign instructions. Capture an NMI inside the original code when testing unwind.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-05-xnu-fusion-code-and-ownership.md','DP361 results 51-60')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: preserve the boot sequence</h2><p>Read the original machine entry and its consumers. Trace the boot CPU, per-CPU data, first thread and stack separately. A NULL current thread can be correct before thread bootstrap. Check actual callback entries, relocations, native returns and unwind metadata. Never borrow the host CPU register base or advance the startup phase by hand.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-06-xnu-fusion-toward-bootstrap.md','DP361 earlier development snapshot')+'</p></section>')
title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: the compiler flag is not the instruction</h2><p>Pin the compiler and actual object. Compare generated constructor attributes with an ordinary function, then inspect instructions and relocations. Trace the missing attribute to the source condition. Rebuild the affected compiler unit in an isolated candidate and check explicit keep and extern overrides. Check the original late-const write and lockdown boundary separately. A link, offline rebase, host objtool and foreign runtime are different evidence.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-06-xnu-fusion-building-the-kernel.md','DP361 results 61-70')+'</p></section>')






title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: an unwind row is not an entry permit</h2><p>Pin actual linked instructions, verify reconstructed bytes and external branch destinations. Keep undefined ORC gaps and check callback ownership separately. A userspace sort is not kernel startup. </p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-06-xnu-fusion-the-bootstrap-boundary.md','DP361 results 71-80')+'</p></section>')

title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: distinguish a link from a return</h2><p>Keep a known-good baseline, original refusal controls, exact build identity, and independent runtime evidence. Preserve implementation and review provenance. A successful checked entry is not an entire operating system boot.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-08-xnu-fusion-the-first-bootstrap-return.md','DP361 extraordinary results 81-87')+'</p></section>')

title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: a module build is not an execution test</h2><p>Keep candidate and integrated source identities separate. Preserve actual MODPOST output, distinguish cloud and local targets, and retain the failing input before correcting a data contract. A clean module build does not qualify the kernel lifecycle.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-09-shared-monterey-module-integration.md','DP361 results 88-90')+'</p></section>')

title,description,body=custom['handbook']
custom['handbook']=(title,description,body+'<section class="section"><h2>Exercise: a retained build is not a fresh build</h2><p>Compare the candidate manifest with the actual files, and distinguish a reduced build stage from the original source tree. Reconcile changed header consumers before a new link; retain failed attempts and warning policy. Verify the real target artifacts, not just their import names. Keep standalone regression, hosted execution and clean-source reconstruction separate.</p><p>'+link('research/2026-12/dp361-interim/reports/2026-12-10-first-complete-shared-monterey-build.md','December 10 shared Monterey build')+'</p></section>')

asset_version=hashlib.sha256((SRC/'assets'/'style.css').read_bytes()+(SRC/'assets'/'site.js').read_bytes()).hexdigest()[:12]

# Search metadata is separate from visible page/navigation labels.
SEO = {
    'handbook': ('AI Kernel Engineering Handbook', 'Learn practical AI-assisted kernel development: workspace setup, MCP, first prompts, evidence, tests, independent review and reproducible handoffs.'),
    '': (
        'XNULINUX x86_64 | XNU and Darwin on Intel & AMD PCs',
        'Open-source research into XNU and Darwin on Intel and AMD PCs: existing Linux hosts and a possible dedicated dual-kernel system. Neither target is complete.',
    ),
    'status': (
        'Development status and qualification',
        'Follow published XNULINUX kernel research, Intel and AMD qualification, reproducible build progress and the remaining Linux-hosted execution gates.',
    ),
    'research': (
        'Research and evidence',
        'Explore traceable XNU and Darwin research, reproducible experiments, regression tests, negative results and source evidence for the x86_64 platform.',
    ),
    'changelog': (
        'Research changelog',
        'Track published XNULINUX research milestones, changes to kernel input reproduction and the scope of verified Intel and AMD results.',
    ),
    'devlog': (
        'Development log',
        'Follow the XNULINUX development journal and published research records for the Linux/FKI-hosted XNU/Darwin platform and isolated VM diagnostics.',
    ),
    'press': (
        'Press and media kit',
        'Find XNULINUX project facts, architecture artwork, press resources and evidence-backed information about experimental XNU on Linux PCs.',
    ),
    'privacy': (
        'Privacy and analytics',
        'Read the XNULINUX website privacy notice and how optional analytics consent is handled.',
    ),
    'credits': (
        'Credits and attribution',
        'Read XNULINUX upstream acknowledgements, project credits and attribution for the independent x86_64 research platform.',
    ),
    'build': (
        'Build and public component tests',
        'Explore XNULINUX build requirements, reviewed public userspace tests and the current boundaries of reproducible kernel builds on Linux.',
    ),
    'architecture': (
        'XNU for the PC: platform architecture',
        'Explore the intended XNULINUX architecture, shared XNU source base, Linux-hosted FKI and dedicated dual-kernel GRUB boot, with independent Intel and AMD qualification.',
    ),
    'hardware': (
        'Intel and AMD hardware compatibility',
        'Review evidence for Intel and AMD x86_64 CPU models, hardware qualification, Linux hosts and the limits of current XNULINUX compatibility.',
    ),
    'faq': (
        'FAQ: XNU, Darwin and macOS on Linux',
        'Answers to common questions about XNULINUX, Intel and AMD PCs, Hackintosh alternatives, experimental builds and planned macOS compatibility.',
    ),
    'downloads': (
        'Downloads and release status',
        'Check whether public XNULINUX experimental packages are available, what can be tested now and which release qualification gates remain.',
    ),
    'licensing': (
        'Open-source licensing and provenance',
        'Learn how XNULINUX reviews source provenance, replaces restricted dependencies and separates licensing clearance from technical qualification.',
    ),
    'roadmap': (
        'Development roadmap and milestones',
        'Explore the XNULINUX roadmap for Monterey, Tahoe, Intel and AMD support, Linux-hosted execution, dedicated GRUB packaging and independent Intel/AMD qualification.',
    ),
    'docs': (
        'Technical documentation',
        'Read XNULINUX technical documentation on architecture, hardware, testing, build reproduction, licensing and published research evidence.',
    ),
    'about': (
        'About the XNULINUX project',
        'Learn why XNULINUX explores adapting XNU to ordinary Intel and AMD PCs rather than making a PC imitate a Mac.',
    ),
    'community': (
        'Community and contributions',
        'Find ways to follow XNULINUX, contribute documentation, report reproducible test results and help with independent hardware testing.',
    ),
    'performance': (
        'FKI performance and latency research',
        'Explore measured Foreign Kernel Interface latency, histograms and extreme events, with explicit experimental scope and performance limitations.',
    ),
    'docs/read/getting-started': (
        'Getting started: developer guide',
        'Start exploring the XNULINUX research tree, public Linux userspace tests and current limitations for macOS, Hackintosh and Linux users.',
    ),
    'docs/read/architecture': (
        'Architecture reference',
        'Read the published technical architecture reference for XNU, Darwin, FKI and Linux host integration on Intel and AMD PCs.',
    ),
    'docs/read/hardware': (
        'Hardware qualification reference',
        'Read the published hardware evidence and qualification boundaries for XNULINUX CPU models, Linux hosts and physical Intel and AMD systems.',
    ),
    'docs/read/qualification': (
        'Qualification matrix',
        'Read the published XNULINUX qualification matrix distinguishing scoped PASS, HOLD and planned functionality across research milestones.',
    ),
    'docs/read/roadmap': (
        'Technical roadmap reference',
        'Read the published engineering roadmap, acceptance criteria and independent development tracks for XNULINUX.',
    ),
    'docs/read/versions': (
        'XNU version targets',
        'Read the published XNULINUX version strategy for Monterey, Tahoe and later research targets, with separate compatibility and qualification gates.',
    ),
    'docs/read/faq': (
        'Technical FAQ reference',
        'Read detailed answers from the published XNULINUX FAQ about architecture, supported research scope, tests and release limitations.',
    ),
    'docs/read/tests': (
        'Public test suites',
        'Read instructions for the reviewed Mach-O structural validator and replay evidence verifier, runnable without root or Apple system images.',
    ),
    'docs/read/evidence': (
        'Evidence index reference',
        'Find the published XNULINUX evidence index linking scoped experiments, primary results and qualification records.',
    ),
    'docs/read/research': (
        'Research chronology reference',
        'Follow the chronological published XNULINUX research record, including successful experiments, failures and unresolved qualification boundaries.',
    ),
    'docs/read/monograph': (
        'Research monograph',
        'Read the XNULINUX research monograph documenting the technical investigation, experimental decisions and evidence behind the x86_64 project.',
    ),
    'docs/read/latest': (
        'Latest research report',
        'Read the latest published XNULINUX research report and its scoped results, remaining blockers and links to reproducible evidence.',
    ),
    'docs/read/distribution': (
        'Distribution plan reference',
        'Read the XNULINUX distribution plan for research tools, experimental packages and release gates, including source and licensing requirements.',
    ),
    'docs/read/publication': (
        'Publication workflow reference',
        'Read the published XNULINUX evidence review and documentation workflow, including technical accuracy, source clearance and release boundaries.',
    ),
}

def seo_meta(slug,title,desc):
    title,desc=SEO.get(slug,(title,desc))
    return (title if not slug else title+" | XNULINUX x86_64"),desc

def seo_schema():
    return {"@context":"https://schema.org","@graph":[{"@type":"WebSite","@id":BASE+"/#website","name":"XNULINUX x86_64","url":BASE+"/","description":SEO[""][1],"inLanguage":"en","sameAs":[REPO],"about":{"@id":BASE+"/#source"}},{"@type":"SoftwareSourceCode","@id":BASE+"/#source","name":"XNULINUX x86_64","description":SEO[""][1],"url":BASE+"/","codeRepository":REPO,"runtimePlatform":"x86_64 PC (experimental Linux/FKI hosted research)","keywords":"XNU, Darwin, Linux, Intel, AMD, x86_64, macOS compatibility, kernel research"}]}

# Track significant main-content changes, not sync time or pinned-link churn.
def seo_content_hash(body):
    body=re.sub(r'<p class="source-note">.*?</p>', "", body, flags=re.S)
    body=re.sub(r'PUBLIC DOCUMENT / [0-9a-f]{8}', "PUBLIC DOCUMENT", body)
    body=re.sub(r'(/(?:blob|commit)/)[0-9a-f]{40}', r'\1PIN', body)
    return hashlib.sha256(plain(body).encode()).hexdigest()

def sitemap_for(stage):
    old_path=OUT/"current"/"seo-page-history.json"
    old=json.loads(old_path.read_text()) if old_path.exists() else {}
    if not isinstance(old,dict): raise ValueError("invalid SEO page history")
    history={}
    root=ET.Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for slug,(_,_,body) in custom.items():
        digest=seo_content_hash(body)
        entry=old.get(slug,{})
        if entry.get("hash")==digest:
            date=entry.get("lastmod")
        elif slug in old or not (OUT/"current"/slug/"index.html").exists():
            date=now.date().isoformat()
        else:
            date=None  # Existing page without verified prior content history.
        history[slug]={"hash":digest,"lastmod":date}
        item=ET.SubElement(root,"url")
        ET.SubElement(item,"loc").text=BASE+"/"+(slug+"/" if slug else "")
        if date: ET.SubElement(item,"lastmod").text=date
    (stage/"seo-page-history.json").write_text(json.dumps(history,sort_keys=True)+"\n")
    ET.ElementTree(root).write(stage/"sitemap.xml",encoding="utf-8",xml_declaration=True)

def render(slug,title,desc,body):
    url=BASE+'/'+(slug+'/' if slug else '')
    title,desc=seo_meta(slug,title,desc)
    navhtml=''.join(f'<a href="/{s+"/" if s else ""}"'+(' aria-current="page"' if s==slug else '')+f'>{e(t)}</a>' for s,t in nav)
    return f'''<!doctype html><html lang="en" data-theme="dark" data-analytics-id="{e(analytics_id)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><meta name="theme-color" content="#0a1118"><title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}"><link rel="icon" href="/logo.svg" type="image/svg+xml"><link rel="stylesheet" href="/style.css?v={asset_version}"><link rel="alternate" type="application/rss+xml" title="XNULINUX research" href="/rss.xml"><link rel="alternate" type="application/atom+xml" title="XNULINUX research" href="/atom.xml"><meta property="og:type" content="website"><meta property="og:locale" content="en_US"><meta property="og:site_name" content="XNULINUX x86_64"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}/media/social.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="XNULINUX x86_64 project artwork"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{BASE}/media/social.png"><meta name="twitter:image:alt" content="XNULINUX x86_64 project artwork"><script src="/site.js?v={asset_version}" defer></script><script type="application/ld+json">{json.dumps(seo_schema())}</script></head><body><a class="skip" href="#main">Skip to content</a><header class="site-header"><div class="wrap"><div class="headerline"><a class="brand" href="/"><img src="/logo.svg" alt="" width="44" height="44"><span>XNULINUX <small>x86_64</small></span></a><div class="header-actions"><div class="search"><input type="search" id="q" aria-label="Search website" placeholder="Search site…"><div id="results" aria-live="polite" hidden></div></div><button class="theme-toggle" id="theme" aria-label="Switch color theme" title="Switch color theme">◐</button><a class="github" href="{REPO}">GitHub ↗</a></div></div><button type="button" id="nav-toggle" class="nav-toggle" aria-expanded="false" aria-controls="site-nav" hidden><span aria-hidden="true">☰</span> Menu</button><nav id="site-nav" aria-label="Main navigation">{navhtml}</nav></div></header><section id="analytics-notice" class="analytics-notice" aria-label="Analytics preferences" hidden><div class="wrap analytics-inner"><div><strong>Optional analytics</strong><p>Allow Google Analytics to help us understand how this site is used? <a href="/privacy/">Privacy details</a>.</p></div><div class="analytics-actions"><button type="button" class="analytics-choice" id="analytics-reject">Decline</button><button type="button" class="analytics-choice" id="analytics-accept">Allow analytics</button></div></div></section><main id="main" class="wrap">{body}</main><footer><div class="wrap"><div class="footer-grid"><div><a class="brand" href="/"><img src="/logo.svg" alt="" width="44" height="44"><span>XNULINUX <small>x86_64</small></span></a><p>Independent experimental research.<br>Adapt XNU to the PC, not the PC to the Mac.</p><p>GNU&#39;s Not Unix. XNU&#39;s Not Unix.<br>XNU is not Linux. Hence XNULINUX.<br><strong>🐃 Paranoia is a feature.</strong></p></div><div><h3>Project</h3><a href="/about/">About</a><a href="/roadmap/">Roadmap</a><a href="/hardware/">Hardware</a><a href="/downloads/">Downloads</a></div><div><h3>Development</h3><a href="/build/">Build &amp; test</a><a href="/handbook/">AI Handbook</a><a href="/research/">Research</a><a href="/performance/">Performance &amp; Latency</a><a href="/changelog/">Changelog</a><a href="/devlog/">Devlog</a><a href="/rss.xml">RSS feed</a><a href="/atom.xml">Atom feed</a></div><div><h3>Information</h3><a href="/press/">Press &amp; media</a><a href="/faq/">FAQ</a><a href="/licensing/">Licensing</a><a href="/credits/">Credits &amp; attribution</a><a href="/privacy/">Privacy</a><button type="button" class="analytics-settings" data-analytics-settings hidden>Analytics settings</button><a href="https://github.com/mikorist/xnulinux-website">Website source ↗</a></div></div><div class="donation"><p>Donations made to support XNULINUX go back into the project. Use the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</p><a class="donate-button" href="https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&amp;hosted_button_id=AEXH39XRNHZQ2&amp;currency_code=EUR" rel="noopener noreferrer"><span class="paypal-mark" aria-hidden="true">P</span> Donate via PayPal</a></div><p class="fine" style="margin:16px 0;text-align:center"><em>If you’re in a hurry, remember: The compiler may ignore copyright. We don't.</em></p><div class="footer-bottom"><span>Hosted by <a href="https://mikorist.com">Mikorist</a>. Not affiliated with Apple Inc.</span><span>Public research {current_public_id} · <a href="{REPO}">Source ↗</a></span></div></div></footer></body></html>'''
stage=P.Path(tempfile.mkdtemp(prefix='build-',dir=OUT))
try:
    os.chmod(stage,0o755)
    for slug,(t,desc,b) in custom.items():
        p=stage/slug/'index.html';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(render(slug,t,desc,b))
    for asset in ['logo.svg','404.html','robots.txt']:
        shutil.copyfile(SRC/'templates'/asset,stage/asset)
    for asset in ['style.css','site.js']:
        shutil.copyfile(SRC/'assets'/asset,stage/asset)
    (stage/'media').mkdir()
    if boot_assets:
        target=stage/'media'/'boot';target.mkdir()
        for name,raw in boot_assets.items():(target/name).write_bytes(raw)
    if benchmark_assets:
        target=stage/'media'/'performance'
        target.mkdir()
        for name,raw in benchmark_assets.items():(target/name).write_bytes(raw)

    shutil.copyfile(SRC/'assets'/'social.png',stage/'media'/'social.png')
    shutil.copyfile(SRC/'assets'/'architecture.svg',stage/'media'/'architecture.svg')
    shutil.copyfile(SRC/'assets'/'parallel-boot.svg',stage/'media'/'parallel-boot.svg')
    for name in ('shared-deployment-paths.svg','shared-component-provenance.svg'):
        shutil.copyfile(SRC/'assets'/name,stage/'media'/name)
    facts=f"""XNULINUX x86_64 | PRESS FACT SHEET
XNULINUX is an independent x86_64 XNU and Darwin project following AFK-surf. It explores two development paths: XNULINUX Hosted targets an existing Linux system; XNU Fusion is a possible dedicated system combining Liquorix Linux, FKI and XNU. Both use Linux-owned hardware and drivers, a separate XNU payload and a version-matched Darwin user environment. Neither a complete hosted desktop nor an installable Fusion release has been qualified.
Project and integration: XNULINUX / Mikorist. Linux platform: Liquorix / damentz (Steven Barrett) and Linux contributors. FKI and hosted reference: AFK-surf. Darwin kernel: Apple XNU and its contributors. Preserve original component names, notices and licenses; attribution is not endorsement. Product name clearance and distribution rights remain open.
Latest public research {current_public_id} (CP{cp}); historical object inventory {checkpoint_label(mcp)}. Synced {stamp}.
Website: {BASE}
Source: {REPO}
Upstream: https://github.com/AFK-surf/xnulinux

XNULINUX x86_64 is an independent experimental open-source project
exploring Linux-hosted XNU/Darwin and a possible dedicated dual-kernel package on Intel and AMD PCs.
It is not an installable operating system or a qualified macOS runtime.

Development paths: XNULINUX Hosted on existing Linux (Intel and AMD);
XNU Fusion as a possible dedicated GNU GRUB package with Linux, FKI and XNU.
XNU-only QEMU tests remain diagnostic evidence. No custom bootloader required.
These are architecture objectives, not complete qualification.
Design goals: physical CPU execution, real GPU acceleration through
qualified Linux graphics infrastructure, maximum practical measured
performance, compact implementation and regression-driven stability.
These are objectives, not demonstrated capabilities.

Published evidence:
- CP627: owned Darwin PID 1 fixture completed ordinary standalone
  Intel-model emulation on both development hosts, not Apple launchd.
- {checkpoint_label(mcp)}: {n:,} regenerated and {remaining:,} retained of {total:,} link inputs.
  This is input-level reproduction, not project completion.
- Latest hosted evidence: {latest_hosted()}
- Latest functional evidence: {latest_functional()}
- Full AMD boot: {gates['complete_amd_boot']}; physical hosted execution: {gates['complete_hosted_boot']}.
- Clean-source build: {gates['clean_source_build']}; source licensing clearance: {gates['source_license_clearance']}.
- Performance evidence: {BASE}/performance/ (isolated QEMU TCG; not physical performance).
- The CP627 fixture is not evidence of macOS application execution; consult the latest qualification matrix.

Evidence: {REPO}/blob/main/{report}
Status: {BASE}/status/
Contact: project owner Mikorist, via public project repository.
Attribution: derived from AFK-surf/xnulinux; not affiliated with Apple.
Artwork identifies the project; retain attribution and review source notices.
"""
    (stage/'media'/'fact-sheet.txt').write_text(facts)
    with zipfile.ZipFile(stage/'media'/'xnulinux-press-kit.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name,arc in [('logo.svg','xnulinux-logo.svg'),('media/social.png','xnulinux-social.png'),('media/fact-sheet.txt','fact-sheet.txt'),('media/shared-deployment-paths.svg','xnulinux-shared-deployment-paths.svg'),('media/shared-component-provenance.svg','xnulinux-shared-component-provenance.svg')]:z.write(stage/name,arc)
    (stage/'project-summary.json').write_text(json.dumps({'source':REPO+'/blob/main/PROJECT-STATE.json','research_checkpoint':cp,'public_id':current_public_id,'metrics_checkpoint':mcp,'metrics_public_id':checkpoint_label(mcp),'regenerated':n,'retained':remaining,'total':total,'qualification_gates':gates,'desktop_progress':d.get('desktop_progress'),'product':d.get('product'),'development_tracks':{'historical_reproduction':{'reference_checkpoint':602,'inventory_checkpoint':mcp,'regenerated':n,'retained':remaining,'total':total},'functional_monterey':{'latest_published_evidence':latest_functional()},'hosted_monterey':{'latest_published_evidence':latest_hosted()}},'synchronized_at':stamp,'report':report,'build_fingerprint':digest,'source_commit':gh['sha'],'github':gh},indent=2)+'\n')
    (stage/'search-index.json').write_text(json.dumps([{'url':'/'+(s+'/' if s else ''),'title':t,'description':desc,'text':plain(b)[:35000]} for s,(t,desc,b) in custom.items()],ensure_ascii=False))
    sitemap_for(stage)
    previous_feed=OUT/'current'/'feed-history.json'
    entries=json.loads(previous_feed.read_text()) if previous_feed.exists() else []
    if not entries or entries[0]['cp']!=cp or entries[0].get('report')!=report or entries[0].get('report_id')!=d.get('desktop_progress',{}).get('report_id'):
        entries.insert(0,{'cp':cp,'metrics_cp':mcp,'n':n,'remaining':remaining,'total':total,'sha':gh['sha'],'report':report,'date':gh['commit_date'],'public_id':current_public_id,'report_date':d.get('desktop_progress',{}).get('report_date'),'report_id':d.get('desktop_progress',{}).get('report_id'),'standalone':latest_functional(),'hosted':latest_hosted()})
    entries=entries[:30]
    # Keep historical feed identities and evidence, correct the superseded product wording.
    for entry in entries:
        if isinstance(entry.get("standalone"), str):
            entry["standalone"]=entry["standalone"].replace("DP361 is our baseline for the road to a standalone desktop.", "DP361 is our kernel baseline for the hosted desktop; QEMU provides isolated kernel and userspace diagnostics.")
    (stage/'feed-history.json').write_text(json.dumps(entries,indent=2))
    from email.utils import format_datetime
    rss_items=[];atom_items=[]
    for entry in entries:
        title=f"Research update {entry.get('public_id',checkpoint_label(entry['cp']))}"
        url=REPO+'/blob/'+entry['sha']+'/'+entry['report']
        desc=f"Historical input inventory {checkpoint_label(entry['metrics_cp'])}: {entry['n']:,} regenerated and {entry['remaining']:,} retained of {entry['total']:,}. See report for scope."
        if entry.get('standalone'):desc+=' VM diagnostics: '+entry['standalone']+' Hosted: '+entry.get('hosted','See report.')
        elif entry['sha']==gh['sha']:desc+=' VM diagnostics: '+latest_functional()+' Hosted: '+latest_hosted()
        date=entry['date']; pub=format_datetime(dt.datetime.fromisoformat(date.replace('Z','+00:00')),usegmt=True)
        guid=f"xnulinux-{entry['sha']}" if entry.get('report_date') else f"xnulinux-cp{entry['cp']}"
        rss_items.append(f'<item><title>{xml(title)}</title><link>{xml(url)}</link><guid isPermaLink="false">{guid}</guid><pubDate>{pub}</pubDate><description>{xml(desc)}</description></item>')
        atom_items.append(f'<entry><title>{xml(title)}</title><id>{BASE}/devlog/#{guid}</id><link href="{xml(url)}"/><updated>{date}</updated><summary>{xml(desc)}</summary></entry>')
    (stage/'rss.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>XNULINUX x86_64 Research</title><link>'+BASE+'/devlog/</link><description>Published research checkpoints</description>'+''.join(rss_items)+'</channel></rss>')
    (stage/'atom.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>XNULINUX x86_64 Research</title><id>'+BASE+'/atom.xml</id><link rel="self" href="'+BASE+'/atom.xml"/><link href="'+BASE+'/devlog/"/><updated>'+entries[0]['date']+'</updated><author><name>XNULINUX project</name></author>'+''.join(atom_items)+'</feed>')
    for p in stage.rglob('*'):
        if p.is_file():p.chmod(0o644)
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for k,v in attrs:
                if k in ('href','src') and v and v.startswith('/') and not v.startswith('//'):
                    path=stage/urllib.parse.urlsplit(v).path.lstrip('/')
                    if path.is_dir():path=path/'index.html'
                    if not path.is_file():raise ValueError('broken internal asset: '+v)
    for p in stage.rglob('index.html'):Links().feed(p.read_text())
    for name in ('rss.xml','atom.xml','sitemap.xml'):ET.parse(stage/name)
    with zipfile.ZipFile(stage/'media'/'xnulinux-press-kit.zip') as z:
        if z.testzip() is not None:raise ValueError('corrupt media kit')
    tmp=OUT/'.current-next'
    if tmp.is_symlink():tmp.unlink()
    tmp.symlink_to(stage.name)
    os.replace(tmp,OUT/'current')
    # Keep three complete builds for rollback; never delete current.
    builds=sorted((p for p in OUT.glob('build-*') if p.is_dir()),key=lambda p:p.stat().st_mtime,reverse=True)
    for p in builds[3:]:
        if p!=stage:shutil.rmtree(p)
    print(f'Published {current_public_id}, metrics {checkpoint_label(mcp)}: {n}/{total}; {len(custom)} pages; {stage}')
except Exception:
    if not (OUT/'current').is_symlink() or (OUT/'current').resolve()!=stage:shutil.rmtree(stage,ignore_errors=True)
    raise
