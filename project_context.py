"""Static evidence only. Never import uploaded modules or evaluate project settings."""
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import PurePosixPath
import ast
import re
from urllib.parse import urlsplit

METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH"}


def bundled(path, text):
    name = path.name.lower()
    return name in {"face-api.js", "jquery.js", "react.production.js", "bootstrap.bundle.js",
                    "tensorflow.js", "tf.js"} or (len(text) > 50000 and
                    any(len(line) > 20000 for line in text.splitlines()))


def string(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def methods(node):
    if isinstance(node, (ast.List, ast.Tuple)):
        return [string(n).upper() for n in node.elts if string(n) and string(n).upper() in METHODS]
    return []


def python_index(root, files, normalize):
    mounts=[]
    routes, symbols, warnings, frameworks = [], [], [], set()
    for path in files:
        if path.suffix != ".py" or "migrations" in path.parts:
            continue
        file = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(text)
        except (SyntaxError, ValueError, UnicodeError, RecursionError, OverflowError):
            warnings.append(file)
            continue
        lines = text.splitlines()
        apps = {}
        for n in tree.body:
            if isinstance(n, ast.ImportFrom) and n.module:
                for package, name in (("django","Django"),("flask","Flask"),("fastapi","FastAPI")):
                    if n.module.split(".")[0] == package:
                        frameworks.add(name)
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                kind = getattr(n.value.func,"id",None) or getattr(n.value.func,"attr",None)
                if kind in ("Flask","FastAPI"):
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            apps[t.id] = kind
                            frameworks.add(kind)

        def ref(n):
            return dict(file=file, line=n.lineno, snippet=lines[n.lineno-1].strip()[:240])

        def route(n, url, method, name, framework):
            value = "/" + url.lstrip("/")
            template = re.sub(r"<(?:\w+:)?\w+>|\{\w+(?::\w+)?\}", ":param", value)
            routes.append(dict(type="backend_route", method=method, path=value,
                               normalizedPath=normalize(template), handler=name,
                               framework=framework, **ref(n)))

        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                # Share signatures by name only, never defaults or function bodies.
                symbols.append(dict(type="PYTHON_SYMBOL",name=n.name,file=file,line=n.lineno,
                                    methods=django_methods(n),snippet=("class " if isinstance(n, ast.ClassDef) else "def ")+n.name))
                for d in n.decorator_list:
                    if not isinstance(d, ast.Call) or not isinstance(d.func, ast.Attribute):
                        continue
                    app = apps.get(getattr(d.func.value, "id", None))
                    if not app or not d.args or string(d.args[0]) is None:
                        continue
                    verb = d.func.attr.upper()
                    if verb in METHODS:
                        verbs = [verb]
                    elif verb in {"ROUTE", "API_ROUTE"}:
                        arg = next((k.value for k in d.keywords if k.arg=="methods"), None)
                        verbs = methods(arg) if arg else ["GET"]
                    else:
                        continue
                    for verb in verbs:
                        route(d, string(d.args[0]), verb, n.name, app)
            if path.name == "urls.py" and isinstance(n, ast.Assign) and any(
                    isinstance(t,ast.Name) and t.id=="urlpatterns" for t in n.targets):
                frameworks.add("Django")
                for d in getattr(n.value,"elts",[]):
                    if not isinstance(d,ast.Call) or len(d.args)<2 or (getattr(d.func,"id",None) or getattr(d.func,"attr",None))!="path":
                        continue
                    url=string(d.args[0])
                    if url is None:
                        continue
                    view=d.args[1]
                    if isinstance(view,ast.Call) and getattr(view.func,"id",None)=="include":
                        if view.args and string(view.args[0]):
                            mounts.append((file,url,string(view.args[0])))
                        continue
                    if not isinstance(view,(ast.Name,ast.Attribute)) and not (
                            isinstance(view,ast.Call) and getattr(view.func,"attr",None)=="as_view"):
                        continue
                    try:
                        name=ast.unparse(view)[:100]
                    except RecursionError:
                        continue
                    route(d,url,"UNKNOWN",name,"Django")
                    routes[-1]["urlName"]=next((string(k.value) for k in d.keywords if k.arg=="name"),None)
    routes=django_links(routes,symbols,mounts,normalize)
    symbols.sort(key=lambda s: (s["file"].split("/")[-1] not in ("views.py","models.py","main.py","app.py"),s["file"]))
    return routes, symbols[:500], warnings, sorted(frameworks)


ENV = r"(?:process\.env\.|import\.meta\.env\.)[A-Za-z_$][\w$]*"


def extra_calls(text, file, calls, normalize, imported=None):
    # Local variables and direct environment expressions. Never read .env values.
    bases = dict(re.findall(r"\bconst\s+(\w+)\s*=\s*("+ENV+r")\s*(?=[;\n]|$)",text))
    for name, value in re.findall(r"""\bconst\s+(\w+)\s*=\s*["'](https?://[^"'\s]+|/[^"'\s]*)["'][ \t]*(?=[;\n]|$)""",text):
        bases[name]=value
    clients = dict(imported or {})
    for name, value in re.findall(r"\b(?:const|let)\s+(\w+)\s*=\s*axios\.create\s*\(\s*\{\s*baseURL\s*:\s*([\w$.]+)\s*(?=[,}])",text):
        clients[name]=bases.get(value,value)
    for call in calls:
        path = call["path"]
        key = re.match(r"^\$\{(\w+)\}(/.*)$",path)
        if key and key[1] in bases and not re.fullmatch(ENV,bases[key[1]]):
            call["originalPath"]=path
            call["path"]=bases[key[1]].rstrip("/")+key[2]
            call["scope"]="LOCAL" if call["path"].startswith("/") else "EXTERNAL"
            call["normalizedPath"]=normalize(call["path"])
    for m in re.finditer(r"""\b(?:(\w+)\.(get|post|put|patch|delete)|(fetch))\s*\(\s*(?:([\w$.]+)\s*\+\s*)?["'`](/[^"'`\n]*)["'`]""",text,re.I):
        client,verb,fetch,prefix,tail=m.groups()
        if client in clients and not prefix:
            base=clients[client]
        elif prefix and (fetch or client=="axios"):
            base=bases.get(prefix,prefix)
        else:
            continue
        if fetch:
            options=text[m.end():m.end()+512].split(")",1)[0]
            method=re.search(r"""method\s*:\s*['"](\w+)['"]""",options)
            verb=method[1] if method else "GET"
        remote=base.startswith(("http://","https://"))
        url=(base.rstrip("/") if remote or base.startswith("/") else "$"+"{"+base+"}")+tail
        calls.append(dict(type="frontend_request",library=client or "fetch",method=verb.upper(),
                          path=url,normalizedPath=normalize(url),file=file,line=text.count("\n",0,m.start())+1,
                          snippet=text[m.start():m.end()][:240],scope="EXTERNAL" if remote else
                          "LOCAL" if base.startswith("/") else "UNRESOLVED"))
    return calls


def resolve(calls, routes, normalize):
    paths={r["normalizedPath"] for r in routes if r["method"]!="UNKNOWN"}
    for c in calls:
        path=c["path"]
        try:
            url=urlsplit(path)
            host=url.hostname
        except ValueError:
            host=None
        if host in ("localhost","127.0.0.1","::1") and url.scheme in ("http","https"):
            c["reason"]="Loopback address. The server port cannot be verified from source."
            if normalize(url.path) in paths:
                c["scope"]="LOCAL"
                c["normalizedPath"]=normalize(url.path)
                c["resolution"]="Loopback path only"
                c["pathBeforeResolution"]=path
                c["path"]=url.path
            else:
                c["scope"]="UNRESOLVED"
        elif c["scope"]=="EXTERNAL" or path.startswith("//"):
            c.update(scope="EXTERNAL",reason="Absolute address. Server ownership is unknown.")
        elif c["scope"]=="UNRESOLVED":
            c["reason"]="The page URL or template determines the form action." if c.get("library")=="HTML form" else "A runtime value determines the server or path prefix."
            suffix=re.match(r"^\$\{[^}]+\}(/.*)",path)
            if suffix and normalize(suffix[1]) in paths:
                c["possiblePath"]=suffix[1]
        else:
            c["reason"]="Relative request address."

def django_links(routes, symbols, mounts, normalize):
    """Resolve literal include chains and unambiguous local views."""
    index=defaultdict(list)
    for symbol in symbols:
        index[symbol["name"]].append(symbol)
    parents=defaultdict(list)
    files={r["file"] for r in routes} | {source for source,_,_ in mounts}
    for source,prefix,module in mounts:
        targets=[f for f in files if ("/"+f).endswith("/"+module.replace(".","/")+".py")]
        if len(targets)==1:
            parents[targets[0]].append((source,prefix))

    expanded=[]
    for r in routes:
        if r["framework"]!="Django":
            r["handlerFile"]=r["file"]
            expanded.append(r)
            continue
        name=r["handler"].removesuffix(".as_view()").split(".")[-1]
        local=PurePosixPath(r["file"]).with_name("views.py").as_posix()
        candidates=[s for s in index[name] if s["file"]==local and r["handler"] in
                    ("views."+name,"views."+name+".as_view()", name, name+".as_view()")]
        if len(candidates)==1:
            r.update(handlerFile=local,handler=name)
            verbs=candidates[0].get("methods",[])
        else:
            verbs=[]
        current=r["file"]
        seen=set()
        prefix=""
        while len(parents[current])==1 and current not in seen and len(seen)<16:
            seen.add(current)
            current,part=parents[current][0]
            prefix=part+prefix
        if parents[current]:
            verbs=[]
        if prefix:
            path="/"+prefix.lstrip("/")+r["path"].lstrip("/")
            r.update(originalPath=r["path"],path=path,normalizedPath=normalize(re.sub(r"<(?:\w+:)?\w+>",":param",path)))
        expanded.extend(dict(r,method=v) for v in verbs or ["UNKNOWN"])
    return expanded


def django_methods(n):
    for d in n.decorator_list:
        if isinstance(d,ast.Name) and d.id in {"require_POST","require_GET"}:
            return [d.id.split("_")[1]]
        if isinstance(d,ast.Call) and getattr(d.func,"id","") in {"api_view","require_http_methods"} and d.args:
            return methods(d.args[0])
    return []


def page_calls(root,files,routes,normalize,extract):
    calls=[]
    by_name=defaultdict(set)
    for route in routes:
        if route.get("urlName"):
            by_name[route["urlName"]].add(route["path"])

    class Page(HTMLParser):
        script=False
        def handle_starttag(self,tag,attrs):
            if tag=="script":
                self.script=True
            if tag!="form":
                return
            fields=dict(attrs)
            verb=(fields.get("method") or "GET").upper()
            if verb not in ("GET","POST"):
                return
            action=(fields.get("action") or "").strip()
            value=action
            match=re.fullmatch(r"""\{%\s*url\s+['"]([^'"]+)['"]\s*%\}""",action)
            if match and len(by_name[match[1]])==1:
                value=next(iter(by_name[match[1]]))
            scope="UNRESOLVED"
            if value.startswith(("http://","https://","//")):
                scope="EXTERNAL"
            elif value.startswith("/") and "{" not in value and "<" not in value:
                scope="LOCAL"
            calls.append(dict(type="frontend_request", library="HTML form",method=verb,
                path=value or "(current page)",originalPath=action,normalizedPath=normalize(value),
                scope=scope,file=file,line=self.getpos()[0],snippet=self.get_starttag_text()[:240]))
        def handle_endtag(self,tag):
            if tag=="script":
                self.script=False
        def handle_data(self,data):
            if self.script:
                for call in extra_calls(data,file,extract(data,file),normalize):
                    call["line"]+=self.getpos()[0]-1
                    calls.append(call)
    for p in files:
        if p.suffix.lower() in {".html",".htm"}:
            file=p.relative_to(root).as_posix()
            parser=Page()
            try:
                parser.feed(p.read_text(encoding="utf8",errors="replace"))
                parser.close()
            except (AssertionError,ValueError):
                continue
    return calls
