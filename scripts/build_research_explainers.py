"""Opt-in, reviewed research explainers and metadata-only LaTeX drafts.
No DOI registration, external AI service, or modification of the report archive/CV.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
from html import escape, unescape
from pathlib import Path
from build_academic_resources import records_from

OUT = Path('_site')
ROOT = Path(__file__).resolve().parent
SITE = 'https://anuranjan-jha.github.io/'
EUCNC = '10.1109/eucnc/6gsummit63408.2025.11036936'
# Explicit approvals only: each reviewed template is associated with one existing DOI.
REVIEWED = {EUCNC: ('eucnc-2025', 'eucnc-2025-explainer.html')}


def latex_escape(s):
    table = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}
    return ''.join(table.get(c, c) for c in str(s))


def identifier(doi):
    return 'p-' + hashlib.sha256(doi.casefold().encode()).hexdigest()[:20]


def write_drafts(records):
    # Artifact only, never under _site. Contains public bibliographic metadata and empty review prompts.
    temp = os.environ.get('RUNNER_TEMP')
    if not temp:
        return
    dest = Path(temp) / 'research-explainer-drafts'
    dest.mkdir(parents=True, exist_ok=True)
    (dest / 'README.txt').write_text('Metadata-only LaTeX templates for publications without approved explainers. Complete and verify the technical analysis, simulation assumptions, figures, and video script against the source paper before enabling a public link. No unpublished manuscript or confidential data is retrieved. Existing DOI identifiers are citations, not new registrations.\n', encoding='utf-8')
    for r in records:
        doi = r['doi'].casefold()
        if doi in REVIEWED:
            continue
        source = '\n'.join([
            r'\documentclass[10pt,conference]{IEEEtran}',
            r'\usepackage{amsmath,amssymb,graphicx}',
            r'\usepackage[hidelinks]{hyperref}',
            r'\title{' + latex_escape(r['title']) + r' -- Research Explainer (Draft)}',
            r'\author{' + latex_escape(', '.join(r['authors'])) + '}',
            r'\begin{document}', r'\maketitle',
            r'\noindent\textbf{Status:} Bibliographic template; technical review required.\\',
            r'\noindent\textbf{Venue:} ' + latex_escape(r['venue']) + ', ' + latex_escape(r['published_date']) + r'.\\',
            r'\noindent\textbf{Published paper:} \url{https://doi.org/' + doi + '}',
            r'\section{System Model and Assumptions}', '% Insert verified equations, dimensions, channels, and hypotheses.',
            r'\section{Detector or Algorithm}', '% Derive from source model; distinguish exact results and approximations.',
            r'\section{Interactive Numerical Evaluation}', '% Specify reproducible parameters, baselines, random seed, axes, units, legends and limitations.',
            r'\section{Video Explanation}', '% Original captioned storyboard using verified statements; no copyrighted paper figures.',
            r'\section{Scope and Limitations}', '% Verify all claims against the paper and approve before publishing.',
            r'\end{document}', ''])
        (dest / (identifier(doi) + '.tex')).write_text(source, encoding='utf-8')


def make_video(dest):
    """Original silent captioned animation; no paper figures or music. Optional on build failure."""
    from PIL import Image, ImageDraw, ImageFont
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('ffmpeg not installed on runner')
    W, H, fps, seconds = 960, 540, 16, 32
    navy, teal, ink, muted, pale = '#132a45', '#00877f', '#182e43', '#52667b', '#d9e9ee'
    def font(size, bold=False):
        return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans' + ('-Bold' if bold else '') + '.ttf', size)
    F = {'h':font(31,True),'label':font(19,True),'sub':font(18),'small':font(16),'eq':font(21),'eqbold':font(21,True),'cap':font(21,True)}
    def center(d, xy, txt, f, fill):
        d.text(xy, txt, font=f, fill=fill, anchor='mm')
    def path(d, a, b, col, t, on=True):
        d.line([a,b], fill=col, width=3 if on else 2)
        if on:
            for q in range(4):
                u=(t*.65+q/4)%1
                x=a[0]+u*(b[0]-a[0]);y=a[1]+u*(b[1]-a[1])
                d.ellipse([x-5,y-5,x+5,y+5], fill=col)
    def node(d,xy,label,detail):
        x,y=xy
        d.rounded_rectangle([x-89,y-38,x+89,y+38],12,fill='white',outline=pale,width=2)
        center(d,(x,y-8),label,F['label'],navy)
        center(d,(x,y+19),detail,F['small'],muted)
    video=dest/'explainer.mp4';poster=dest/'poster.jpg'
    with subprocess.Popen([ffmpeg,'-y','-loglevel','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(fps),'-i','-','-c:v','libx264','-preset','fast','-crf','24','-pix_fmt','yuv420p','-movflags','+faststart',str(video)], stdin=subprocess.PIPE) as p:
        for i in range(seconds*fps):
            t=i/fps; stage=min(int(t//8),3); u=t%8
            im=Image.new('RGB',(W,H),'#f6f9fc');d=ImageDraw.Draw(im)
            d.rectangle([0,0,W,8],fill=teal);d.text((35,24),'RESEARCH EXPLAINER  /  EuCNC 2025',font=F['small'],fill=teal)
            titles=['1. Ambient backscatter','2. Correlated RF source samples','3. Likelihood-ratio detector','4. Detector comparison']
            d.text((35,54),titles[stage],font=F['h'],fill=navy)
            if stage==0:
                A=(160,214);B=(480,135);C=(800,214);D=(480,338); active=int(u//4)==1
                path(d,(249,214),(711,214),'#95a6b7',t);path(d,(234,184),(400,155),teal,t)
                path(d,(560,155),(725,185),teal if active else '#c8d2da',t,active);path(d,(220,247),(402,316),'#aab8c5',t)
                node(d,A,'RF source','ambient signal');node(d,B,'Tag','reflects' if active else 'nonreflecting');node(d,C,'Reader','N observations');node(d,D,'Legacy receiver','primary link')
                center(d,(480,270),'Direct link + reflected link' if active else 'Direct link only',F['label'],teal)
                cap='ℋ₁: the tag reflects the incident RF signal.' if active else 'ℋ₀: ideal nonreflection.'
            elif stage==1:
                rho=min(.9,.08+u*.13);N=6;x0,y0,sz=55,136,43
                for m in range(N):
                    for n in range(N):
                        v=rho**abs(m-n);col=tuple(int(a+(b-a)*v) for a,b in zip((234,245,247),(0,112,119)))
                        d.rectangle([x0+n*sz,y0+m*sz,x0+(n+1)*sz-2,y0+(m+1)*sz-2],fill=col)
                d.text((350,140),'Illustrative source covariance',font=F['label'],fill=navy)
                # In the illustrative unit-power AR(1) covariance, C is bold
                # and the exponent is drawn as a superscript rather than raw TeX.
                cx, cy = 350, 184
                d.text((cx,cy),'Cₛ',font=F['eqbold'],fill=ink)
                cx += d.textlength('Cₛ',font=F['eqbold'])
                suffix='[m,n] = ρ'
                d.text((cx,cy),suffix,font=F['eq'],fill=ink)
                cx += d.textlength(suffix,font=F['eq'])
                d.text((cx,cy-6),'|m−n|',font=F['small'],fill=ink)
                d.text((350,228),f'Correlation coefficient ρ = {rho:.2f}',font=F['eq'],fill=teal)
                d.text((350,280),'The covariance eigenvalues specify the',font=F['sub'],fill=muted)
                d.text((350,310),'source variance in each eigenmode.',font=F['sub'],fill=muted)
                cap='Correlation changes the conditional covariance of the received samples.'
            elif stage==2:
                for j,(a,b) in enumerate([('Observation','y'),('Covariance modes','Uᴴ y'),('Weighted energy','Tₒ'),('Threshold','Decide ℋ₀ or ℋ₁')]):
                    x=35+j*231;col=teal if u/2>=j else '#b5c8d2'
                    d.rounded_rectangle([x,157,x+198,265],13,fill='white',outline=col,width=3)
                    center(d,(x+99,188),a,F['small'],navy);center(d,(x+99,231),b,F['eqbold'] if j<2 else F['eq'],teal)
                    if j<3:d.line([x+198,211,x+231,211],fill='#8fa5b6',width=3)
                center(d,(480,320),'Tₒ = Σₖ (1/v₀,ₖ − 1/v₁,ₖ) |ỹₖ|²',F['eq'],ink)
                cap='The log-likelihood ratio uses inverse-variance differences.'
            else:
                d.rounded_rectangle([36,131,374,366],12,fill='white',outline=pale,width=2);d.rounded_rectangle([392,131,924,366],12,fill='white',outline=pale,width=2)
                d.text((58,151),'Energy detector',font=F['label'],fill=navy);d.text((413,151),'Likelihood-ratio detector',font=F['label'],fill=navy)
                for j in range(5):
                    x=67+j*53;d.rectangle([x,254,x+30,310],fill='#345da5');x2=425+j*94;h2=[28,52,105,82,45][j];d.rectangle([x2,310-h2,x2+48,310],fill=teal)
                d.text((58,332),'Equal weights',font=F['small'],fill=muted);d.text((413,332),'Mode-dependent weights (schematic)',font=F['small'],fill=muted)
                cap='Compare the conditional detectors using the interactive empirical ROC.'
            d.rectangle([0,420,W,540],fill=navy);center(d,(480,459),cap,F['cap'],'white');center(d,(480,502),'Illustrative teaching animation · No published curves are reproduced',F['small'],'#c9d9e5')
            d.rectangle([0,532,int(W*(i+1)/(seconds*fps)),540],fill='#27b7ab')
            if i==fps: im.save(poster, quality=85)
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait()!=0: raise RuntimeError('ffmpeg did not produce a video')
    if not video.is_file() or video.stat().st_size < 1000 or not poster.is_file():
        raise RuntimeError('Missing video or poster')


def append_before(path, marker, addition):
    text=path.read_text(encoding='utf-8')
    if text.count(marker)!=1:
        print(f'::warning::Optional explainer link not inserted into {path}: unexpected structure')
        return
    path.write_text(text.replace(marker,addition+marker,1),encoding='utf-8')


def main():
    records=records_from(json.loads(Path('publications.json').read_text(encoding='utf-8')))
    write_drafts(records)
    ready={};items=[]
    for r in records:
        doi=r['doi'].casefold()
        if doi not in REVIEWED:
            continue
        slug,filename=REVIEWED[doi]; path='/research-explainers/'+slug+'/'
        template=ROOT/filename
        if not template.is_file():
            print('::warning::Reviewed explainer template missing; no new link published')
            continue
        dest=OUT/path.strip('/');dest.mkdir(parents=True,exist_ok=True)
        html=template.read_text(encoding='utf-8')
        if doi==EUCNC:
            try:
                make_video(dest)
                # Preserve the filenames while refreshing cached media when notation changes.
                media_rev=hashlib.sha256((dest/'explainer.mp4').read_bytes()).hexdigest()[:12]
                video='<video class="video" controls preload="none" playsinline poster="poster.jpg?v='+media_rev+'" aria-label="Captioned technical explanation"><source src="explainer.mp4?v='+media_rev+'" type="video/mp4">See the transcript below.</video>' 
            except (OSError,RuntimeError,ImportError,ValueError) as exc:
                print(f'::warning::Optional explainer video unavailable: {type(exc).__name__}. Transcript remains available.')
                for name in ('explainer.mp4','poster.jpg'):
                    (dest/name).unlink(missing_ok=True)
                video='<p>Video temporarily unavailable. The complete explanation transcript is below.</p>'
            html=html.replace('<!-- VIDEO_BLOCK -->',video,1)
        (dest/'index.html').write_text(html,encoding='utf-8')
        ready[doi]=path
        heading=re.search(r'<h1>([^<]+)</h1>', html)
        explainer_title=unescape(heading.group(1).strip()) if heading else r['title']
        items.append('<li><a href="'+escape(path,quote=True)+'">'+escape(explainer_title)+'</a><br><small>'+escape(r['venue'])+'</small></li>')
        detail=OUT/'publications'/identifier(doi)/'index.html'
        if detail.is_file():
            append_before(detail,'</main>','<p><a href="'+escape(path,quote=True)+'">Research explainer: video, mathematical analysis and interactive simulation ↗</a></p>')
    if not ready:
        print('No approved research explainers matched verified publication records.')
        return
    folder=OUT/'research-explainers';folder.mkdir(exist_ok=True)
    (folder/'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Research Explainers | Anuranjan Jha</title><style>body{font:16px/1.65 system-ui;color:#172d42;background:#f5f7fa;max-width:850px;margin:40px auto;padding:22px}a{color:#006d69}li{margin:15px 0}</style><h1>Research explainers</h1><p>Optional technical companions to published research. Simulations state their assumptions and scope; only reviewed explanations are linked.</p><ul>'+''.join(items)+'</ul><p><a href="/#publications">Return to publications</a></p></html>',encoding='utf-8')
    # Match the existing publication's DOI. Append a new link without changing any existing anchors.
    data=json.dumps(ready,ensure_ascii=True).replace('<',r'\u003c')
    script='''<script id="optional-research-explainers">(()=>{const links=__MAP__;const list=document.getElementById('publication-list');if(!list)return;const add=()=>{for(const card of list.querySelectorAll('.publication')){const group=card.querySelector('.item-links');if(!group||group.querySelector('[data-explainer-link]'))continue;const paper=card.querySelector('h3 a[href^="https://doi.org/"]');if(!paper)continue;const doi=paper.href.slice('https://doi.org/'.length).toLowerCase();if(!links[doi])continue;const a=document.createElement('a');a.href=links[doi];a.textContent='Research explainer ↗';a.dataset.explainerLink='true';a.title='Optional video explanation and interactive simulation';group.appendChild(a);}};add();new MutationObserver(add).observe(list,{childList:true,subtree:true});})();</script>'''.replace('__MAP__',data)
    append_before(OUT/'index.html','</body>',script)
    catalog=OUT/'publications'/'index.html'
    if catalog.is_file(): append_before(catalog,'</main>','<p><a href="/research-explainers/">Optional research explainers ↗</a></p>')
    print(f'Research explainers: {len(ready)} reviewed publication(s); CV and report links not changed. Metadata-only LaTeX drafts created outside the site.')


if __name__=='__main__':
    main()
    # Separate optional, human-editable tutorial. Existing reviewed-paper logic is unchanged.
    try:
        from build_ambc_guide import publish_ambc_guide
        publish_ambc_guide(OUT)
    except (OSError, ValueError, ImportError) as exc:
        print(f'::warning::Optional AmBC guide not built: {type(exc).__name__}: {exc}')
