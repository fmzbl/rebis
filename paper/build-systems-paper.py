#!/usr/bin/env python3
from pathlib import Path
import html, re, sys

root = Path(__file__).resolve().parents[1]
paper = root / "paper"
parts = [
    paper / "systems-paper.md",
    root / "docs" / "SPEC.md",
    root / "docs" / "HOSTS.md",
    root / "docs" / "STD.md",
    root / "docs" / "STD_API.md",
    root / "docs" / "AGENT_GUIDE.md",
]

def inline(s):
    s = html.escape(s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', s)
    s = re.sub(r'\[([^]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
    return s

def markdown(text):
    out=[]; para=[]; code=[]; in_code=False; list_kind=None
    def flush_para():
        nonlocal para
        if para: out.append('<p>'+inline(' '.join(x.strip() for x in para))+'</p>'); para=[]
    def close_list():
        nonlocal list_kind
        if list_kind: out.append(f'</{list_kind}>'); list_kind=None
    for line in text.splitlines():
        figure = re.match(r'^\[\[FIGURE:([^|\]]+)\|(.+)\]\]$', line)
        if figure and not in_code:
            flush_para(); close_list()
            filename, caption = figure.groups()
            out.append('<figure class="full"><img src="assets/'+html.escape(filename, quote=True)+'" alt=""><figcaption>'+inline(caption)+'</figcaption></figure>')
            continue
        if line.startswith('```'):
            flush_para(); close_list()
            if in_code:
                out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>'); code=[]; in_code=False
            else: in_code=True
            continue
        if in_code: code.append(line); continue
        m=re.match(r'^(#{1,4})\s+(.*)',line)
        if m:
            flush_para(); close_list(); n=len(m.group(1)); out.append(f'<h{n}>{inline(m.group(2))}</h{n}>'); continue
        if re.match(r'^[-*]\s+',line):
            flush_para()
            if list_kind!='ul': close_list(); out.append('<ul>'); list_kind='ul'
            out.append('<li>'+inline(re.sub(r'^[-*]\s+','',line))+'</li>'); continue
        if re.match(r'^\d+\.\s+',line):
            flush_para()
            if list_kind!='ol': close_list(); out.append('<ol>'); list_kind='ol'
            out.append('<li>'+inline(re.sub(r'^\d+\.\s+','',line))+'</li>'); continue
        if line.startswith('|'):
            flush_para(); close_list(); out.append('<pre class="table-source">'+html.escape(line)+'</pre>'); continue
        if not line.strip(): flush_para(); close_list(); continue
        para.append(line)
    flush_para(); close_list()
    return '\n'.join(out)

sections=[]
for i,p in enumerate(parts):
    text=p.read_text()
    if i:
        label={1:'Appendix A · Normative language specification',2:'Appendix B · Host contract',3:'Appendix C · Standard-library architecture',4:'Appendix D · Standard-library API',5:'Appendix E · Authoring large programs'}[i]
        sections.append(f'<div class="appendix-label">{label}</div>')
    sections.append(markdown(text))

body='\n'.join(sections)
document=f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Rebis: Semantics, Expansion, and Large Agent Systems</title>
<link rel="stylesheet" href="systems-paper.css"></head><body><article>{body}</article></body></html>'''
output=Path(sys.argv[1]) if len(sys.argv)>1 else paper/'systems-paper.html'
output.write_text(document)
print(output)
