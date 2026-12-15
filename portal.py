"""Read public GitHub data and render a conservative Markdown subset."""
import datetime as dt
import hashlib, html, json, os, posixpath, re, stat, subprocess, urllib.parse, urllib.request
from pathlib import Path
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
# Approved static inputs for this website source revision. See LICENSE and ASSETS.md.
# Review provenance and permitted editorial use before changing any entry.
PUBLIC_CONTENT_COMMIT = "fdc477ba67cb55a17a7563361390257c762f7746"
PUBLIC_SITE_INPUTS = {
    "assets/dp361-darwin-desktop-file-read.png": (6348, "7a5085346496baba407f1c264b25c145bfdf2a8330a9ae349585696d1d0336c3"),
    "assets/dp361-darwin-desktop-owner.png": (4191, "f89115ed198686f13ce7420d0edb4a7dbe7f21f0c04add8e8ed84cdc9ac080bb"),
    "assets/architecture.svg": (2094, "53b7b38a6205929b32f9b5e7f6e45f8f90717d78c2c18eeefcb5c008432a022c"),
    "assets/parallel-boot.svg": (1943, "9aa61fa3ab4c36fe92f618ce4243a572b843bc91a5b24a97f5d2027e963d13ac"),
    "assets/shared-component-provenance.svg": (4262, "d985a63072e47944cf046f1b614884bbfbd040875ef1381f8eabc8816f9ff793"),
    "assets/shared-deployment-paths.svg": (5500, "b0f59e4680e0d516076ac00bd53ebcf5c1442aff1122bdbea13a8d11093617fe"),
    "assets/site.js": (6747, "bb85c6fcc2dba62689eea87097a85dc80208d0de9e2f68cff3574fcfdf98dc07"),
    "assets/social.png": (36519, "184683171573be79a152a6c8abcf5ca77575604677b7213aad5e412b538cda2b"),
    "assets/style.css": (19851, "efd056b4b2ba68544073672f8c7f5eed63c8d8d0b193f2129ac31bdb778e7692"),
    "templates/404.html": (392, "b1a3aa3f80f4c4bba6d7f572e25e60f65cc194cebcef98c535ca79a811439754"),
    "templates/about/index.html": (4423, "21ed2112ca091d3f8a2819a8ba9fd9466590608311145ee49d1b37d95ce2c6f5"),
    "templates/architecture/index.html": (757, "cbe45c7f1b1e6709c1c7727056f20a2732ed13eebc28c224148a017456e69183"),
    "templates/build/index.html": (2700, "ae6857f2cf4441fafbf51d047d264efaae146ea9b406dd6ad56f5dcac1cda9e9"),
    "templates/community/index.html": (770, "8534e8579eaaeb11f29b5405ed48627d6f7d774c92c2b750430bf1f4bb62a925"),
    "templates/credits/index.html": (1241, "394d2dbe4cf43bddd6df0a1e43a235903521b7f78035a5c95211e2268117dfcf"),
    "templates/docs/index.html": (3612, "e4526a5c5b0fcc8f8902bfc041d424ee06f72a630478b0b414f78c2f151fb6c4"),
    "templates/downloads/index.html": (1701, "db51887c45407af8bfc4ea644820ee8dbede5118b721a4e066891c6b712f94bb"),
    "templates/faq/index.html": (1762, "c093ce341ce8d362947a12f74508853241cbd4a6327b8edfeaa647c33011b1a5"),
    "templates/handbook/index.html": (40083, "758108e0cc0262bc4f2b3b73f280ed406f069fad8cbadb48af81e7b286b83664"),
    "templates/hardware/index.html": (384, "355135c44e2aa330872a9875012d2ecf78bf4cd7974828dd60ba3b4a9e7dbe83"),
    "templates/licensing/index.html": (465, "d2016520956ac0037761c2a0b937026d564c4ec26bcb1395b456fd1f38c76a55"),
    "templates/logo.svg": (3369, "3e0b67c9768df9744a64d1e6b5e02dfb38d9d8f40a5963abd512adf427ffe7fb"),
    "templates/roadmap/index.html": (631, "a1f0b854aa40d1171c491dcdfda7bb02058054ff09b49e0f61aacf5da8817803"),
    "templates/robots.txt": (74, "54dceafe477291d948ed2b1dffba9159a9ac15a07fd84386797d6566da9571db"),
}

def reviewed_inputs(src):
    """Capture the exact reviewed local input bytes once, before composition."""
    result = {}
    tree = {}
    for name, record in PUBLIC_SITE_INPUTS.items():
        parts = name.split("/")
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = record
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    def scan(parent, name, children, prefix):
        directory = os.open(name, directory_flags, dir_fd=parent)
        try:
            if set(os.listdir(directory)) != set(children):
                raise ValueError(f"Unreviewed or missing website input in {prefix}")
            for part, value in children.items():
                relative = prefix + "/" + part
                if isinstance(value, dict):
                    scan(directory, part, value, relative)
                    continue
                size, digest = value
                fd = os.open(part, os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
                try:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                        raise ValueError(f"Unexpected website input: {relative}")
                    with open(f"/proc/self/fd/{fd}", "rb") as stream:
                        data = stream.read(size + 1)
                finally:
                    os.close(fd)
                if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"Unreviewed website bytes: {relative}")
                result[relative] = data
        finally:
            os.close(directory)

    root = os.open(src, directory_flags)
    try:
        for name, children in tree.items():
            scan(root, name, children, name)
    finally:
        os.close(root)
    return result

def fingerprint(src, raw, gh, inputs=None):
    h = hashlib.sha256(raw)
    h.update(json.dumps(gh, sort_keys=True).encode())
    data = (reviewed_inputs(src) if inputs is None else inputs).copy()
    for name in ("build.py", "portal.py"):
        data[name] = (src / name).read_bytes()
    for name in sorted(data):
        h.update(name.encode() + b"\0" + data[name] + b"\0")
    return h.hexdigest()

def current_status(state):
    """Validate the parts of the engineering snapshot consumed by public pages."""
    data = state['current_status']
    def text(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Missing status text: " + label)

    def rows(records, names):
        if not isinstance(records, list) or not records:
            raise ValueError("Expected current status records")
        for row in records:
            if not isinstance(row, dict):
                raise ValueError("Invalid status record")
            for key in names:
                text(row[key], key)

    for key in ('title', 'summary', 'linux_target'):
        text(data[key], key)
    dt.date.fromisoformat(data['date'])
    if data['report'] != state['references']['current_report']:
        raise ValueError("Current status and report identify different snapshots")
    rows(data['evidence'], ('area', 'environment', 'result'))
    rows(data['hardware'], ('cpu', 'boot', 'protection'))
    for host in data['hardware']:
        if type(host['logical_cpus']) != int or host['logical_cpus'] <= 0 or not isinstance(host['drivers'], list):
            raise ValueError("Invalid hardware snapshot")
        for driver in host['drivers']:
            text(driver, 'driver')
    if not isinstance(data['remaining'], list):
        raise ValueError("Expected a list of remaining dependencies")
    for item in data['remaining']:
        text(item, 'dependency')
    kernel = data['kernel']
    for key in ('objects', 'retained_objects', 'bytes', 'external_names', 'undefined_symbols'):
        if type(kernel[key]) != int or kernel[key] < 0:
            raise ValueError("Invalid kernel measurement: " + key)
    if not (0 < kernel['bytes'] and 0 < kernel['objects'] and kernel['retained_objects'] <= kernel['objects']):
        raise ValueError("Inconsistent kernel build measurements")
    for value in (kernel['sha256'], data['loader_sha256'], data['fki_sha256'], data['public_firmware_sha256'],
                  data['component_evidence_sha256']):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("Invalid artifact digest")
    if not re.fullmatch(r"[0-9a-f]{40}", kernel['source_commit']):
        raise ValueError("Invalid kernel source revision")
    for key in ('fki_abi', 'linux64_wire_abi'):
        if type(data[key]) != int or data[key] < 1:
            raise ValueError("Invalid ABI revision")
    for key in ('release_available', 'physical_fusion_executed', 'hosted_execution', 'original_launchd_executed'):
        if type(data[key]) != bool:
            raise ValueError("Invalid qualification value: " + key)
    return data


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        anchor = attrs.get('id')
        if anchor is not None:
            if anchor in self.ids:
                raise ValueError('Duplicate page fragment: ' + anchor)
            self.ids.add(anchor)
        self.links.extend(attrs[k] for k in ('href', 'src') if attrs.get(k))


def verify_page_links(stage):
    pages = {}
    for file in stage.rglob("*.html"):
        parser = PageLinks()
        parser.feed(file.read_text())
        pages[file] = parser
    for file, page in pages.items():
        base = '/' + file.relative_to(stage).as_posix()
        for link in page.links:
            resolved = urllib.parse.urlsplit(urllib.parse.urljoin(base, link))
            if resolved.scheme or resolved.netloc:
                continue
            path = stage / urllib.parse.unquote(resolved.path).lstrip('/')
            if path.is_dir():
                path = path / 'index.html'
            if not path.is_relative_to(stage) or not path.is_file():
                raise ValueError(f'Missing local target in {base}: {link}')
            if resolved.fragment and path in pages and urllib.parse.unquote(resolved.fragment) not in pages[path].ids:
                raise ValueError(f'Missing fragment in {base}: {link}')


def repository_file(sha, path, limit=2_000_000):
    return request(RAW + sha + "/" + urllib.parse.quote(path, safe="/"), limit)[0]


class GitPreview:
    """Read the reviewed commit's regular blobs, never a working-tree file."""
    def __init__(self, repo, commit):
        self.repo = Path(repo).resolve()
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("Preview requires a full engineering commit ID")
        if self.git("rev-parse", "--verify", commit + "^{commit}").decode().strip() != commit:
            raise ValueError("Preview commit must be an actual commit")
        self.commit = commit

    def git(self, *args):
        # Use the exact local object graph. A partial clone may not fetch unseen content.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1")
        return subprocess.check_output(["git", "-C", str(self.repo), *args], env=env)

    def metadata(self, captured=None):
        seconds = int(self.git("show", "-s", "--format=%ct", self.commit))
        date = dt.datetime.fromtimestamp(seconds, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        # A repository clone does not contain GitHub's social statistics.
        values = dict(sha=self.commit, commit_date=date, stars=None, forks=None,
                      contributors=None, commits=None)
        if captured:
            record = json.loads(captured.read_bytes())
            if (set(record) != set(values) or record['sha'] != self.commit
                    or record['commit_date'] != date):
                raise ValueError("GitHub metadata belongs to another revision")
            for field in ('stars', 'forks', 'commits', 'contributors'):
                if record[field] is not None and (type(record[field]) != int or record[field] < 0):
                    raise ValueError("Invalid GitHub metric: " + field)
            values.update(record)
        return values

    def read(self, sha, path, limit=2_000_000):
        if sha != self.commit or not re.fullmatch(r"[a-zA-Z0-9_./-]+", path) or any(
                part in ("", ".", "..") for part in path.split("/")):
            raise ValueError("Invalid preview input path or commit")
        tree = self.git("ls-tree", "-z", sha, "--", ":(literal)" + path)
        if not tree:
            raise ValueError("Missing preview input: " + path)
        record, name = tree.rstrip(b"\0").split(b"\t", 1)
        mode, kind, oid = record.split()
        if name != path.encode() or kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("Expected a regular committed input: " + path)
        oid = oid.decode("ascii")
        size = int(self.git("cat-file", "-s", oid))
        if not 0 <= size <= limit:
            raise ValueError("Preview input exceeds size limit: " + path)
        data = self.git("cat-file", "blob", oid)
        if len(data) != size:
            raise ValueError("Incomplete Git object: " + path)
        return data


def doc_catalog(report,refs):
    catalog=[
      ("getting-started","Getting started","docs/getting-started.md"),
      ("astra-reproduction","Astra: from a clone to the Recovery ISO","docs/astra-reproduction.md"),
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
      ("software-policy","Software distribution policy","LICENSES/README.md"),
      ("publication","Publication workflow","docs/maintainers/publication-workflow.md")]
    for slug,title,path in catalog:
        if not isinstance(path,str) or not (path == "LICENSES/README.md" or re.fullmatch(r"(?:docs|research|tests)/[A-Za-z0-9_./-]+\.md",path)) or ".." in path.split("/"):raise ValueError("invalid document path")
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
    if not url.path:return ("#" + urllib.parse.quote(url.fragment, safe="-_")) if url.fragment else lookup.get(current, source_url(sha,current))
    target=posixpath.normpath(posixpath.join(posixpath.dirname(current),urllib.parse.unquote(url.path))) if not url.path.startswith("/") else url.path.lstrip("/")
    if target==".." or target.startswith("../"):return None
    if not url.query and target in lookup:return lookup[target] + ("#" + urllib.parse.quote(url.fragment, safe="-_") if url.fragment else "")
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
    def fmt(s):
        # GitHub permits an inert ID immediately before a heading, cell or list label.
        # Recognize this fixed empty tag only at the beginning of the text being rendered.
        anchors=[]
        while (alias:=re.match(r'^<a id="([a-z0-9][a-z0-9-]{0,127})"></a>',s)):
            anchor=alias[1]
            if anchor in ids:raise ValueError("duplicate document anchor: "+anchor)
            ids.add(anchor)
            anchors.append('<a id="'+esc(anchor)+'"></a>')
            s=s[alias.end():]
        return ''.join(anchors)+inline(s,sha,lookup,current)
    def flush():
        if paragraph:out.append("<p>"+fmt(" ".join(paragraph))+"</p>");paragraph.clear()
    while i<len(lines):
        line=lines[i];s=line.strip()
        if not s:flush();i+=1;continue
        if re.fullmatch(r"<!-- SPDX-License-Identifier: [A-Za-z0-9.+ ()-]+ -->", s):
            flush();out.append(s);i+=1;continue
        if s.startswith((chr(96)*3,"~~~")):
            flush();fence=s[:3];code=[];i+=1
            while i<len(lines) and not lines[i].strip().startswith(fence):code.append(lines[i]);i+=1
            out.append("<pre><code>"+esc("\n".join(code))+"</code></pre>");i+=1;continue
        # Historical aliases are inert anchors, never arbitrary HTML.
        if s.startswith('<a id="'):
            flush();out.append(fmt(s));i+=1;continue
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
def documents(catalog,sha,read_file=repository_file):
    lookup={p:"/docs/read/"+slug+"/" for slug,t,p in catalog};docs={}
    for slug,title,path in catalog:
        raw=read_file(sha,path)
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
