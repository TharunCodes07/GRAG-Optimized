"""Export the completed study as a charted, paginated PDF and inline chart."""
from __future__ import annotations
import html,json,re,textwrap
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'reports/framework_v8'
G=['metaqa_1hop','metaqa_2hop','metaqa_3hop','multihop_rag','2wiki']
N=['MetaQA 1-hop','MetaQA 2-hop','MetaQA 3-hop','MultiHop-RAG','2Wiki (bounded)']

def figures(a):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 import numpy as np
 folder=R/'figures';folder.mkdir(parents=True,exist_ok=True)
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
 fig,axes=plt.subplots(1,2,figsize=(11.4,5.2),gridspec_kw={'wspace':.44})
 y=np.arange(len(G));f1b=[];f1o=[];lb=[];lo=[]
 for g in G:
  x=a['final'][g];m=x['metrics'];f1b.append(m[x['f1_metric']]['baseline']*100);f1o.append(m[x['f1_metric']]['framework']*100);lb.append(m['latency_seconds']['baseline']);lo.append(m['latency_seconds']['framework'])
 for ax,b,o,label in [(axes[0],f1b,f1o,'Answer F1 (%)'),(axes[1],lb,lo,'Mean total query latency (seconds)')]:
  ax.barh(y-.17,b,height=.29,color='#66768a',label='Repository baseline')
  ax.barh(y+.17,o,height=.29,color='#2264a5',label='Planner-free framework')
  ax.set_yticks(y,N if ax is axes[0] else ['']*len(N));ax.invert_yaxis();ax.set_xlabel(label);ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
  for i,v in enumerate(o):ax.text(v+max(max(b),max(o))*.018,y[i]+.17,f'{v:.1f}' if ax is axes[0] else f'{v:.2f}',va='center',fontsize=9)
  ax.set_xlim(0,max(max(b),max(o))*1.18)
 axes[0].set_xlim(0,100)
 for i,b in enumerate(f1b):axes[0].plot([.8*b,.8*b],[i-.36,i+.36],color='#a84829',ls='--',lw=1.5)
 axes[0].plot([],[],color='#a84829',ls='--',label='80% of baseline F1')
 axes[0].legend(loc='upper center',bbox_to_anchor=(1.08,-.17),ncol=3,frameon=False,fontsize=9)
 fig.subplots_adjust(left=.15,right=.97,top=.96,bottom=.22)
 p=folder/'accuracy_latency.png';fig.savefig(p,dpi=240,bbox_inches='tight',facecolor='white');plt.close(fig)
 return p

def inline_chart(a):
 data=[]
 for g,label in zip(G,N):
  x=a['final'][g];m=x['metrics'];data.append({'label':label,'accuracy':[m[x['f1_metric']]['baseline']*100,m[x['f1_metric']]['framework']*100],'latency':[m['latency_seconds']['baseline'],m['latency_seconds']['framework']],'retrieval':[m['retrieval_seconds']['baseline']*1000,m['retrieval_seconds']['framework']*1000],'cpu':[m['cpu_core_seconds']['baseline'],m['cpu_core_seconds']['framework']]})
 markup='''<!doctype html><html><head><meta charset="utf-8"><style>
:root{font-family:var(--font-sans)}body{margin:0;color:var(--foreground)}*{box-sizing:border-box}.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 16px}button{font:inherit;font-size:12px;color:var(--foreground);background:var(--secondary);border:1px solid var(--border);border-radius:var(--radius);padding:7px 10px;cursor:pointer}button[aria-pressed=true]{background:var(--primary);color:var(--primary-foreground)}.legend{display:flex;gap:18px;font-size:12px;color:var(--muted-foreground);flex-wrap:wrap}.dot{width:10px;height:10px;display:inline-block;margin-right:5px}.row{margin:16px 0 18px}.rowtop{display:flex;justify-content:space-between;gap:12px;font-size:13px;margin-bottom:7px}.stat{font-size:12px;color:var(--muted-foreground);text-align:right}.track{height:25px;position:relative}.bar{height:9px;position:absolute;left:0;min-width:1px;border-radius:2px}.b{top:1px;background:var(--chart-2)}.o{top:14px;background:var(--chart-1)}.target{position:absolute;top:-2px;height:28px;border-left:2px dashed var(--warning)}.note{font-size:12px;line-height:1.55;color:var(--muted-foreground);margin:14px 0 0}.verdict{background:var(--card);border-radius:var(--radius);padding:16px;margin-top:18px;font-size:13px;line-height:1.6}#unit{font-size:12px;color:var(--muted-foreground);margin:8px 0}strong{font-weight:650}
</style></head><body>
<div class="tabs" role="group" aria-label="Metric"><button data-key="accuracy" aria-pressed="true">Answer F1</button><button data-key="latency" aria-pressed="false">Total latency</button><button data-key="retrieval" aria-pressed="false">Retrieval latency</button><button data-key="cpu" aria-pressed="false">Host CPU work</button></div>
<div class="legend"><span><i class="dot" style="background:var(--chart-2)"></i>Repository baseline</span><span><i class="dot" style="background:var(--chart-1)"></i>Planner-free framework</span><span id="targetLegend">Dashed marker: 80% of baseline F1</span></div><div id="unit"></div><div id="rows"></div><div class="verdict"><strong>The cross-dataset objective is not achieved.</strong> The method must retain accuracy as well as reduce query cost. See the report for EM, F1, uncertainty and component controls.</div><p class="note">100 fresh questions per group. One shared profile: semantics on; planner and R-GCN off. MetaQA uses answer-set F1; document groups use token F1. 2Wiki uses a bounded article pool. CPU work is measured host core-seconds, not GPU FLOPs or energy. Latency was measured under RAM pressure and needs an isolated-machine repeat.</p>
<script>const data=__DATA__;const units={accuracy:'Answer F1 (%) - higher is better',latency:'Mean end-to-end seconds - lower is better',retrieval:'Mean retrieval milliseconds - lower is better',cpu:'Mean CPU core-seconds - lower is better'};function draw(key){document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.key===key));document.getElementById('unit').textContent=units[key];document.getElementById('targetLegend').style.display=key==='accuracy'?'':'none';let max=key==='accuracy'?100:Math.max(...data.flatMap(d=>d[key]))*1.04;document.getElementById('rows').innerHTML=data.map(d=>{let [b,o]=d[key],r=b?o/b:null;let stat=key==='accuracy'?`${b.toFixed(1)}% → ${o.toFixed(1)}% · ${r===null?'undefined':(r*100).toFixed(0)+'% retained'}`:`${b.toFixed(2)} → ${o.toFixed(2)} · ${(b/o).toFixed(2)}×`;return `<div class="row"><div class="rowtop"><span>${d.label}</span><span class="stat">${stat}</span></div><div class="track"><div class="bar b" style="width:${100*b/max}%" title="Baseline: ${b}"></div><div class="bar o" style="width:${100*o/max}%" title="Framework: ${o}"></div>${key==='accuracy'?`<div class="target" style="left:${.8*b}%" title="80% of baseline"></div>`:''}</div></div>`}).join('')}document.querySelectorAll('button').forEach(b=>b.onclick=()=>draw(b.dataset.key));draw('accuracy');</script></body></html>'''
 if a['objective_achieved_on_all_groups']:
  markup=markup.replace('The cross-dataset objective is not achieved.','The sampled groups meet the objective at the point-estimate level.')
 p=R/'results_explorer.html';p.write_text(markup.replace('__DATA__',json.dumps(data)),encoding='utf8');return p

def export_pdf(a,figure):
 from reportlab.lib import colors
 from reportlab.lib.enums import TA_LEFT
 from reportlab.lib.pagesizes import A4
 from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle,Image,Preformatted,KeepTogether
 for name,path in [('Body','C:/Windows/Fonts/segoeui.ttf'),('BodyBold','C:/Windows/Fonts/segoeuib.ttf'),('Mono','C:/Windows/Fonts/consola.ttf')]:pdfmetrics.registerFont(TTFont(name,path))
 pdfmetrics.registerFontFamily('Body',normal='Body',bold='BodyBold',italic='Body',boldItalic='BodyBold')
 navy=colors.HexColor('#20364d');blue=colors.HexColor('#2264a5');muted=colors.HexColor('#526476');light=colors.HexColor('#edf2f7')
 styles={
  'title':ParagraphStyle('Title',fontName='BodyBold',fontSize=27,leading=32,textColor=navy,spaceAfter=16),
  'h1':ParagraphStyle('H1',fontName='BodyBold',fontSize=20,leading=25,textColor=navy,spaceBefore=10,spaceAfter=14,keepWithNext=True),
  'h2':ParagraphStyle('H2',fontName='BodyBold',fontSize=14,leading=18,textColor=navy,spaceBefore=17,spaceAfter=8,keepWithNext=True),
  'h3':ParagraphStyle('H3',fontName='BodyBold',fontSize=11,leading=15,textColor=blue,spaceBefore=12,spaceAfter=6,keepWithNext=True),
  'body':ParagraphStyle('BodyText',fontName='Body',fontSize=9.3,leading=13.6,spaceAfter=8,textColor=navy,splitLongWords=True),
  'cell':ParagraphStyle('Cell',fontName='Body',fontSize=7.5,leading=10,textColor=navy,wordWrap='CJK'),
  'th':ParagraphStyle('TableHeader',fontName='BodyBold',fontSize=7.3,leading=9.8,textColor=colors.white,wordWrap='CJK'),
  'code':ParagraphStyle('Code',fontName='Mono',fontSize=7.2,leading=10,textColor=navy,leftIndent=9,backColor=light,borderPadding=7,spaceAfter=10),
  'small':ParagraphStyle('Small',fontName='Body',fontSize=8.4,leading=12,textColor=muted,spaceAfter=9)}
 def inline(t):
  t=t.replace('\u2013','-').replace('\u2014','-').replace('\u2011','-')
  t=html.escape(t)
  t=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',t)
  t=re.sub(r'`(.+?)`',r'<font name="Mono">\1</font>',t)
  t=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'\1',t)
  return t
 def markdown(text):
  flow=[];lines=text.splitlines();i=0
  while i<len(lines):
   line=lines[i].strip()
   if not line:i+=1;continue
   if line.startswith('```'):
    code=[];i+=1
    while i<len(lines) and not lines[i].startswith('```'):
     code.extend(textwrap.wrap(lines[i],width=108,replace_whitespace=False,drop_whitespace=False) or ['']);i+=1
    flow.append(Preformatted('\n'.join(code),styles['code']));i+=1;continue
   if line.startswith('|'):
    rows=[]
    while i<len(lines) and lines[i].strip().startswith('|'):
     cells=[v.strip() for v in lines[i].strip().strip('|').split('|')]
     if not all(re.fullmatch(r':?-+:?',v) for v in cells):rows.append(cells)
     i+=1
    n=len(rows[0]);weights=([1.9]+[1]*(n-1)) if n>4 else [1]*n
    if rows[0][0]=='Case':weights=[2]+[1]*(n-1)
    widths=[511*w/sum(weights) for w in weights]
    content=[[Paragraph(inline(c),styles['th'] if ri==0 else styles['cell']) for c in row] for ri,row in enumerate(rows)]
    t=Table(content,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,light]),('LINEBELOW',(0,0),(-1,0),.6,navy),('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#d9e1e9'))]))
    flow.extend([t,Spacer(1,10)]);continue
   if line.startswith('#'):
    n=len(line)-len(line.lstrip('#'));flow.append(Paragraph(inline(line[n:].strip()),styles['h1' if n==1 else 'h2' if n==2 else 'h3']));i+=1;continue
   paragraph=[line];i+=1
   while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#','|','```','- ')) and not re.match(r'\d+\. ',lines[i]):paragraph.append(lines[i].strip());i+=1
   flow.append(Paragraph(inline(' '.join(paragraph)),styles['body']))
  return flow
 out=ROOT/'output/pdf';out.mkdir(parents=True,exist_ok=True);p=out/'GraphRAG_Framework_Final_Report.pdf'
 doc=SimpleDocTemplate(str(p),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=49,bottomMargin=44,title='Capsule GraphRAG - method and final evaluation',author='Project evaluation')
 flow=[Spacer(1,25),Paragraph('Capsule GraphRAG<br/>Method and final evaluation',styles['title']),Paragraph('One shared planner-free profile | Three corpora | 500 fresh questions',styles['small'])]
 verdict='The cross-dataset target is not achieved.' if not a['objective_achieved_on_all_groups'] else 'The sampled groups pass at the point-estimate level.'
 flow.append(Paragraph('<b>'+verdict+'</b> Read accuracy retention alongside latency and measured query-work proxies. Faster answers only count when quality is preserved.',styles['body']))
 flow.append(Image(str(figure),width=511,height=511*5.2/11.4))
 flow.append(Paragraph('Gray: corrected repository baseline. Blue: frozen capsule framework. Dashed markers: 80% of each baseline F1. Every group has 100 fresh paired questions. The 2Wiki corpus is bounded; the comparator is not a canonical GRAG reproduction. Observed latency is limited by RAM pressure.',styles['small']))
 flow.append(Paragraph('Contents: decision and checks; primary accuracy and uncertainty; retrieval and total latency; query compute; component ablations; evidence failures; offline cost and resource health; reproduction; architecture and settings guide.',styles['body']))
 flow.append(PageBreak());flow.extend(markdown((ROOT/'docs/framework_final_report.md').read_text(encoding='utf8')))
 flow.append(PageBreak());flow.extend(markdown((ROOT/'docs/framework_method.md').read_text(encoding='utf8')))
 def decorate(canvas,doc):
  canvas.saveState();canvas.setFont('Body',7.5);canvas.setFillColor(muted)
  canvas.drawString(42,A4[1]-28,'CAPSULE GRAPHRAG / FRAMEWORK_V8')
  canvas.setStrokeColor(colors.HexColor('#d9e1e9'));canvas.line(42,35,A4[0]-42,35)
  canvas.drawString(42,23,'Frozen profile: capsule_balanced | Local GPU study | Uncommitted worktree')
  canvas.drawRightString(A4[0]-42,23,str(doc.page));canvas.restoreState()
 doc.build(flow,onFirstPage=decorate,onLaterPages=decorate)
 print('PDF:',p)
 return p

def main():
 a=json.loads((R/'analysis.json').read_text(encoding='utf8'));figure=figures(a);inline_chart(a);export_pdf(a,figure)
if __name__=='__main__':main()