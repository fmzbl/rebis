#!/usr/bin/env python3
"""The markdown subset both papers are written in.

Deliberately small: headings, paragraphs, lists, fenced code, links, inline
emphasis and code, a `[[FIGURE:file|caption]]` directive, and table rows left as
preformatted source. It is not a general converter and does not need to be — the
inputs are files in this repository, checked by the same build that renders
them.

Shared so the two papers cannot drift into different dialects of the same
notation, which is the failure this file exists to prevent.
"""
import html
import re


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
