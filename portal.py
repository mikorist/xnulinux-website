"""Read public GitHub data and render a conservative Markdown subset."""
import hashlib, html, json, posixpath, re, urllib.parse, urllib.request
from html.parser import HTMLParser
REPO="https://github.com/mikorist/xnulinux-x86_64"
API="https://api.github.com/repos/mikorist/xnulinux-x86_64/"
RAW="https://raw.githubusercontent.com/mikorist/xnulinux-x86_64/"
def checkpoint_label(n):
    if type(n) is not int or not 1 <= n <= 1998:
        raise ValueError("unsupported research ordinal")
    return f"CP{n:03d}" if n <= 999 else f"DP{n-999:03d}"

def esc(x):return html.escape(str(x),quote=True)
def request(url,limit=2000000):
    req=urllib.request.Request(url,headers={"User-Agent":"XNULINUX-website/3.0","Accept":"application/vnd.github+json" if url.startswith(API.rstrip("/")) else "text/plain"})
    with urllib.request.urlopen(req,timeout=18) as response:
        content=response.read(limit+1); headers=response.headers
    if len(content)>limit:raise ValueError("public resource exceeds size limit")
    return content,headers
def api(path):
    raw,headers=request(API+path if path else API.rstrip("/"))
    return json.loads(raw),headers
def page_count(data,headers):
    if not isinstance(data,list):raise ValueError("unexpected pagination response")
    last=re.search(r'[?&]page=(\d+)>;\s*rel="last"',headers.get("Link",""))
    if last:return int(last[1])
    if 'rel="next"' in headers.get("Link",""):return None
    return len(data)
def github():
    repo,_=api("")
    if repo.get("full_name")!="mikorist/xnulinux-x86_64" or repo.get("private") is not False:raise ValueError("unexpected public repo")
    commits,h=api("commits?sha=main&per_page=1")
    sha=commits[0]["sha"]; date=commits[0]["commit"]["committer"]["date"]
    if not re.fullmatch(r"[0-9a-f]{40}",sha) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",date):raise ValueError("unexpected commit identity")
    contributors,ch=api("contributors?per_page=1")
    vals={"stars":repo["stargazers_count"],"forks":repo["forks_count"],"commits":page_count(commits,h),"contributors":page_count(contributors,ch),"sha":sha,"commit_date":date}
    if any(v is not None and (type(v)!=int or v<0) for k,v in vals.items() if k not in ("sha","commit_date")):raise ValueError("invalid repository metrics")
    return vals
def fingerprint(src,raw,gh):
    h=hashlib.sha256(raw);h.update(json.dumps(gh,sort_keys=True).encode())
    for p in sorted([src/"build.py",src/"portal.py",*[x for d in ["assets","templates"] for x in (src/d).rglob("*") if x.is_file()]]):
        h.update(str(p.relative_to(src)).encode()+b"\0"+p.read_bytes()+b"\0")
    return h.hexdigest()
def doc_catalog(report,refs):
    catalog=[
      ("getting-started","Getting started","docs/getting-started.md"),
      ("architecture","Architecture","docs/architecture.md"),
      ("hardware","Hardware compatibility","docs/hardware-compatibility.md"),
      ("qualification","Qualification matrix","docs/qualification-matrix.md"),
      ("roadmap","Roadmap","docs/roadmap.md"),
      ("versions","Version targets","docs/version-targets.md"),
      ("faq","Frequently asked questions","docs/faq.md"),
      ("tests","Public tests","tests/README.md"),
      ("evidence","Evidence index","docs/evidence/README.md"),
      ("research","Research chronology","research/README.md"),
      ("monograph","Research monograph",refs.get("monograph","research/monograph/README.md")),
      ("latest","Latest research report",report),
      ("distribution","Distribution plan","docs/maintainers/distribution-plan.md"),
      ("publication","Publication workflow","docs/maintainers/publication-workflow.md")]
    for slug,title,path in catalog:
        if not isinstance(path,str) or not re.fullmatch(r"(?:docs|research|tests)/[A-Za-z0-9_./-]+\.md",path) or ".." in path.split("/"):raise ValueError("invalid document path")
    return catalog

def research_archive_links(journal, dated_index, index_path, current_report):
    """Collect only indexed, repository-relative historical report paths.

    The current report is excluded. Labels and paths are returned as data;
    the site builder escapes them and links to the same pinned public commit.
    """
    chronological={}
    for m in re.finditer(r'\]\((20\d{2}-\d{2}/updates-(\d+)-(\d+)/README\.md)\)',journal):
        lo,hi=int(m[2]),int(m[3])
        if 1<=lo<=hi<=1998:
            chronological[m[1]]=(lo,hi)
    result=[]
    if isinstance(index_path,str) and re.fullmatch(r'research/20\d{2}-\d{2}/dp\d{3}-interim/README\.md',index_path):
        base=posixpath.dirname(index_path)
        seen=set()
        for m in re.finditer(r'^- \[([^\]\r\n]+)\]\((reports/20\d{2}-\d{2}-\d{2}-[a-z0-9-]+\.md)\)\.?$',dated_index,re.M):
            path=base+'/'+m[2]
            if path!=current_report and path not in seen:
                seen.add(path);result.append((path,m[1]))
        result.reverse()
    for path,(lo,hi) in sorted(chronological.items(),key=lambda item:item[1],reverse=True):
        result.append(('research/'+path,checkpoint_label(lo)+' to '+checkpoint_label(hi)))
    return result

def source_url(sha,path):return REPO+"/blob/"+sha+"/"+urllib.parse.quote(path,safe="/")
def doc_link(path,sha,lookup,current):
    url=urllib.parse.urlsplit(path)
    if url.scheme in ("https","http") and url.netloc:return path
    if url.scheme or url.netloc or path.startswith("//"):return None
    if not url.path:return source_url(sha,current)+("#"+urllib.parse.quote(url.fragment,safe="-_") if url.fragment else "")
    target=posixpath.normpath(posixpath.join(posixpath.dirname(current),urllib.parse.unquote(url.path))) if not url.path.startswith("/") else url.path.lstrip("/")
    if target==".." or target.startswith("../"):return None
    if not url.fragment and not url.query and target in lookup:return lookup[target]
    return source_url(sha,target)+("#"+urllib.parse.quote(url.fragment,safe="-_") if url.fragment else "")
INLINE=re.compile(r'(!?)\[([^\]\n]+)\]\(([^)\n]+)\)|\x60([^\x60\n]+)\x60|\*\*([^*\n]+)\*\*|\*([^*\n]+)\*')
def inline(text,sha,lookup,current):
    def token(m):
        if m[2] is not None:
            label=esc(m[2]);url=doc_link(m[3].split(' "',1)[0].strip("<>"),sha,lookup,current)
            return f'<a href="{esc(url)}">{("Image: " if m[1] else "")+label}</a>' if url else label
        if m[4] is not None:return "<code>"+esc(m[4])+"</code>"
        if m[5] is not None:return "<strong>"+esc(m[5])+"</strong>"
        return "<em>"+esc(m[6])+"</em>"
    out=[];start=0
    for m in INLINE.finditer(text):
        out.extend([esc(text[start:m.start()]),token(m)]);start=m.end()
    out.append(esc(text[start:]));return "".join(out)
# Only these reviewed presentation blocks are translated; never trust raw HTML.
DONATION_SUPPORT = '<p align="center"> <sub>Donations made to support XNULINUX go back into the project. Use the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</sub> </p>'
DONATION_PAYPAL = '<p align="center"> <a href="https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&amp;hosted_button_id=AEXH39XRNHZQ2&amp;currency_code=EUR"><img src="https://img.shields.io/badge/PayPal-donate-0070BA?logo=paypal&amp;logoColor=white" alt="Donate via PayPal"></a> </p>'
DONATION_RENDERED = {
    DONATION_SUPPORT: '<p class="fine">Donations made to support XNULINUX go back into the project. Use the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</p>',
    '<p align="center"> <sub>Support the maintainer via the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</sub> </p>': '<p class="fine">Donations made to support XNULINUX go back into the project. Use the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</p>',
    DONATION_PAYPAL: '<p><a href="https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&amp;hosted_button_id=AEXH39XRNHZQ2&amp;currency_code=EUR">Donate via PayPal</a></p>',
}
class VisibleMarkupCheck(HTMLParser):
    """Catch unhandled markup in prose without rejecting displayed code."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.code_depth=0
        self.matches=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("code","pre"):self.code_depth+=1
    def handle_endtag(self,tag):
        if tag in ("code","pre"):self.code_depth=max(0,self.code_depth-1)
    def handle_data(self,data):
        if not self.code_depth and re.search(r'<(?:/?[A-Za-z][\w:-]*(?:\s[^<>]*?)?\s*/?>|!--)',data):
            self.matches.append(data[:160])
def check_visible_markup(body,current):
    audit=VisibleMarkupCheck()
    audit.feed(body)
    if audit.matches:
        raise ValueError("Unhandled presentation markup in "+current+": "+repr(audit.matches[0]))

def markdown(text,sha,lookup,current):
    """Render common Markdown and reviewed presentation blocks; other HTML stays escaped."""
    lines=text.splitlines();out=[];toc=[];used={};ids=set();i=0;paragraph=[]
    def fmt(s):return inline(s,sha,lookup,current)
    def flush():
        if paragraph:out.append("<p>"+fmt(" ".join(paragraph))+"</p>");paragraph.clear()
    while i<len(lines):
        line=lines[i];s=line.strip()
        if not s:flush();i+=1;continue
        if s.startswith((chr(96)*3,"~~~")):
            flush();fence=s[:3];code=[];i+=1
            while i<len(lines) and not lines[i].strip().startswith(fence):code.append(lines[i]);i+=1
            out.append("<pre><code>"+esc("\n".join(code))+"</code></pre>");i+=1;continue
        # Historical aliases are inert anchors, never arbitrary HTML.
        alias=re.fullmatch(r'<a id="([a-z0-9][a-z0-9-]{0,127})"></a>',s)
        if alias:
            flush();anchor=alias[1]
            if anchor in ids:raise ValueError("duplicate document anchor: "+anchor)
            ids.add(anchor);out.append('<a id="'+esc(anchor)+'"></a>');i+=1;continue
        # Exact three-line donation blocks become controlled links, not external badge requests.
        if s=='<p align="center">' and i+2<len(lines):
            block=" ".join(x.strip() for x in lines[i:i+3])
            if block in DONATION_RENDERED:
                flush();out.append(DONATION_RENDERED[block]);i+=3;continue
        # The two reviewed diagram disclosures contain a single fenced Mermaid source block.
        if s=="<details>" and i+1<len(lines) and lines[i+1].strip()=="<summary>Expand diagram</summary>":
            j=i+2
            while j<len(lines) and not lines[j].strip():j+=1
            if j<len(lines) and lines[j].strip()==chr(96)*3+"mermaid":
                k=j+1
                while k<len(lines) and lines[k].strip()!=chr(96)*3:k+=1
                end=k+1
                while end<len(lines) and not lines[end].strip():end+=1
                if k<len(lines) and end<len(lines) and lines[end].strip()=="</details>":
                    flush()
                    out.append('<details><summary>Expand diagram source</summary><p class="fine">Mermaid source; see the original on GitHub for the rendered diagram.</p><pre><code>'+esc("\n".join(lines[j+1:k]))+'</code></pre></details>')
                    i=end+1;continue
        m=re.match(r"^(#{1,6})\s+(.+)$",s)
        if m:
            flush();name=m[2].rstrip("# ").strip();slug=re.sub(r"[^\w -]","",name.lower()).replace(" ","-") or "section"
            n=used.get(slug,0);anchor=slug+("-"+str(n) if n else "")
            while anchor in ids:
                n+=1;anchor=slug+"-"+str(n)
            used[slug]=n+1;ids.add(anchor)
            level=min(6,max(2,len(m[1])))
            out.append(f'<h{level} id="{esc(anchor)}">{fmt(name)}</h{level}>')
            if level==2 or (level==3 and len(toc)<12):toc.append((anchor,name))
            i+=1;continue
        if re.fullmatch(r"[-*_]{3,}",s):
            flush();out.append("<hr>");i+=1;continue
        if "|" in s and i+1<len(lines) and re.fullmatch(r"[\s|:\-]+",lines[i+1]) and "-" in lines[i+1]:
            flush()
            cells=lambda x:[fmt(y.strip()) for y in x.strip().strip("|").split("|")]
            head=cells(s);i+=2;rows=[]
            while i<len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i]));i+=1
            out.append('<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable data table"><table><thead><tr>'+''.join("<th>"+x+"</th>" for x in head)+'</tr></thead><tbody>'+''.join("<tr>"+''.join("<td>"+x+"</td>" for x in row)+"</tr>" for row in rows)+'</tbody></table></div>');continue
        m=re.match(r"^(?:[-+*]|\d+[.)])\s+(.+)$",s)
        if m:
            flush();tag="ol" if s[0].isdigit() else "ul";items=[]
            while i<len(lines):
                mm=re.match(r"^(?:[-+*]|\d+[.)])\s+(.+)$",lines[i].strip())
                if not mm or ("ol" if lines[i].strip()[0].isdigit() else "ul")!=tag:break
                items.append("<li>"+fmt(mm[1])+"</li>");i+=1
            out.append("<"+tag+">"+"".join(items)+"</"+tag+">");continue
        if s.startswith(">"):
            flush();out.append("<blockquote>"+fmt(s.lstrip("> ").strip())+"</blockquote>");i+=1;continue
        paragraph.append(s);i+=1
    flush();return "".join(out),toc
def documents(catalog,sha):
    lookup={p:"/docs/read/"+slug+"/" for slug,t,p in catalog};docs={}
    for slug,title,path in catalog:
        raw,_=request(RAW+sha+"/"+urllib.parse.quote(path,safe="/"))
        body,toc=markdown(raw.decode("utf-8"),sha,lookup,path)
        check_visible_markup(body,path)
        nav='<details class="doc-toc"><summary>On this page</summary><ul>'+''.join(f'<li><a href="#{esc(a)}">{esc(t)}</a></li>' for a,t in toc[:30])+'</ul></details>' if toc else ""
        docs["docs/read/"+slug]=(title,"Public source document: "+path,f'<p class="doc-back"><a href="/docs/">← Documentation</a> · <a href="{esc(source_url(sha,path))}">Original on GitHub ↗</a></p><p class="kicker">PUBLIC DOCUMENT / {esc(sha[:8])}</p><h1>{esc(title)}</h1><p class="fine">Mirrored from the pinned public commit. GitHub-specific Markdown and complex layouts may render differently; the original is authoritative.</p>{nav}<div class="doc-body">{body}</div>')
    return docs,lookup
def statistics(gh):
    vals=[("stars","Stars","stargazers"),("forks","Forks","forks"),("commits","Commits","commits/main/"),("contributors","Contributors","graphs/contributors")]
    cells="".join(f'<a href="{REPO}/{url}"><strong>{gh[key]:,}</strong><span>{label}</span></a>' for key,label,url in vals if gh.get(key) is not None)
    return f'<div class="github-strip" aria-label="GitHub repository statistics">{cells}<a class="star-project" href="{REPO}">☆ Star on GitHub ↗</a></div>'
def milestones(history,total):
    return '<div class="latest-list">'+''.join(f'<a href="/changelog/#cp{cp}"><span class="kicker">{checkpoint_label(cp)}</span><span>{n:,} / {total:,} regenerated inputs</span><span aria-hidden="true">→</span></a>' for cp,n,r in history[-3:][::-1])+'</div>'
