"""Assemble documents from archived results; never runs experiments or uses network.
Requires python-docx, Pillow. Usage: python scripts/build_manuscript.py --output DIR
"""
from pathlib import Path
import argparse,csv,json,re,subprocess,hashlib,base64,html,zipfile
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.part import Part
from docx.opc.packuri import PackURI
from lxml import etree
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'docs/manuscript'
REFS=json.loads((SRC/'references.json').read_text())
def readcsv(p):
 with (ROOT/p).open(newline='') as f:return list(csv.DictReader(f))
def f2(v):return f'{0 if abs(float(v))<1e-9 else float(v):.2f}'
def tables():
 t={}
 t['related']=('Table 1. Research positioning relative to prior work.',['Work','Established scope','Boundary for GridWater'],[
 ['EcoSchedAI (2026)','Carbon opportunity windows','Extend accounting; no direct cross-paper comparison'],['WaterWise (2025)','Carbon/water placement, scarcity and slack','Approximate comparator; no superiority claim'],['Li et al. (2024)','Sequential carbon uncertainty','Uncertainty-aware shifting is prior art'],['Zeus (2023)','GPU power/runtime optimization','Published profile; workload transfer assumed'],['Gibbs and Candès (2021)','Adaptive conformal inference','Modified implementation needs separate validation'],['Patel et al. (2024)','Conformal robust optimization','Conservatism reduction is established research']])
 t['parameters']=('Table 2. Physical inputs. Full source URLs and sensitivity endpoints: evidence/parameters.json.',['Quantity','Value / unit','Evidence and boundary'],[
 ['PUE','1.10 facility kWh/IT kWh','Published Google fleet value; site transfer assumed'],['Consumptive WUE','1.15 L/IT kWh','Published Google supporting-facility average; hourly site transfer assumed'],['Indirect water','0.776009 L/facility kWh','Derived: 205 US gal/MWh × 3.785411784/1000; NGCC scenario'],['NGCC sensitivity','0.492104–1.135624 L/kWh','Published 130–300 US gal/MWh; not GB mix'],['Standby','0 / 20 / 100 W','Assumed dedicated-device scenarios'],['GPU curve','Seven V100 power modes','Published Zeus measurements; transfer assumed'],['Outcomes','kWh, L, carbon kg','Simulated/derived; no local facility measurements']])
 t['studies']=('Table 3. Evidence map. Stages overlap; counts are not independent replication totals.',['Archive','Scope','Status'],[
 ['checkpoint-development-v1','108 development runs','Historical diagnosis, sensitivity, scarcity'],['constraint + extended development','119 runs; 17,585 eligible tasks','Development; unequal service and scenario capacity'],['lifecycle-development-v1','108 episodes × 5 policies = 540','Public GB carbon, 2024; modeled device'],['reliable-study-v1','300 fleet runs plus extensions','Historical; some diagnostics superseded'],['reliable-study-v2-corrected','300 fleet rows; 756 lifecycle rows','Recovered tables; final raw archive unavailable'],['comparator-guard-v1','252 episodes × 5 = 1,260','Complete archived decisions; audited replay'],['pilot-validated / public-trace','Earlier pilot results','Historical context, not final confirmation']])
 rows=readcsv('results/reliable-study-v2-corrected/tables/fleet_summary.csv');data=[]
 for stress in ['base','heatwave','demand-spike','forecast-bias','tight-water','regional-outage']:
  a=next(r for r in rows if r['stress']==stress and r['method']=='adaptive-ar1-aci');c=next(r for r in rows if r['stress']==stress and r['method']=='constraint-joint')
  data.append([stress,f2(100*float(c['mean_completion_rate'])),f2(100*float(a['mean_completion_rate'])),f2(100*float(a['mean_joint_violation_rate'])),f2(a['mean_energy_kwh']),f2(a['mean_water_l'])])
 t['fleet']=('Table 4. Corrected synthetic means. C: constraint-joint; A: adaptive AR1–ACI. Ten paired seeds, table-only provenance.',['Stress','C done %','A done %','A viol. %','A kWh','A water L'],data)
 data=[]
 for r in readcsv('results/lifecycle-development-v1/tables/method_summary.csv'):
  data.append([r['method'],f2(100*float(r['completion_rate'])),f2(r['mean_energy_kwh_saving_pct']),f2(r['mean_water_l_saving_pct']),f2(r['mean_carbon_kg_saving_pct']),r['carbon_harm_episodes']+'/108'])
 t['lifecycle']=('Table 5. Mean paired reductions against immediate nominal execution. Negative values mean increases.',['Method','Done %','Energy %','Water %','Carbon %','Harm'],data)
 data=[]
 for r in readcsv('results/comparator-guard-v1/tables/summary.csv'):
  data.append([r['method'],f2(100*float(r['completion_rate'])),f2(r['energy_kwh_reduction_vs_cap_pct']),f2(r['water_l_reduction_vs_cap_pct']),f2(r['carbon_kg_reduction_vs_cap_pct']),r['carbon_kg_harm_vs_cap']+'/252'])
 t['guard']=('Table 6. Public comparator study: mean paired reductions against immediate capping. No independent-episode confidence interval claimed.',['Method','Done %','Energy %','Water %','Carbon %','Harm'],data)
 return t

def docx(out,tabs):
 d=Document();s=d.sections[0];s.page_width=Inches(8.5);s.page_height=Inches(11);s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
 for st in d.styles:
  if hasattr(st,'font'):
   st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
   for fonts in st.element.iter(qn('w:rFonts')):
    for attr in list(fonts.attrib):
     if 'Theme' in attr: del fonts.attrib[attr]
    for attr in ['ascii','hAnsi','eastAsia','cs']:fonts.set(qn('w:'+attr),'Times New Roman')
   for border in list(st.element.iter(qn('w:pBdr'))):border.getparent().remove(border)
 n=d.styles['Normal'];n.font.size=Pt(12);n.paragraph_format.line_spacing=1.1;n.paragraph_format.space_after=Pt(7)
 for name,size in [('Title',18),('Heading 1',15),('Heading 2',13),('Caption',10)]:d.styles[name].font.size=Pt(size)
 p=s.footer.paragraphs[0];p.alignment=2;p.add_run('GridWater • ');fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');p._p.append(fld)
 notes=[]
 def para(text,style=None):
  p=d.add_paragraph(style=style)
  for x in re.split(r'(\[@[a-z]+\])',text):
   if x.startswith('[@'):
    notes.append(REFS[x[2:-1]]['text']);r=p.add_run();pr=r._r.get_or_add_rPr();v=OxmlElement('w:vertAlign');v.set(qn('w:val'),'superscript');pr.append(v);v=OxmlElement('w:footnoteReference');v.set(qn('w:id'),str(len(notes)));r._r.append(v)
   else:p.add_run(x)
  return p
 for b in (SRC/'manuscript.md').read_text().split('\n\n'):
  b=b.strip()
  if not b:continue
  if b.startswith('@table:'):
   title,headers,data=tabs[b.split(':')[1]];para(title,'Caption').paragraph_format.keep_with_next=True
   tb=d.add_table(rows=1,cols=len(headers));tb.autofit=False;ww=[1.5,2,3] if len(headers)==3 else [2]+[4.5/(len(headers)-1)]*(len(headers)-1)
   for col,w in zip(tb.columns,ww):col.width=Inches(w)
   for c,h in zip(tb.rows[0].cells,headers):c.text=h
   v=OxmlElement('w:tblHeader');tb.rows[0]._tr.get_or_add_trPr().append(v)
   for row in data:
    for c,x in zip(tb.add_row().cells,row):c.text=str(x)
   for i,row in enumerate(tb.rows):
    row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    for c,w in zip(row.cells,ww):
     c.width=Inches(w)
     for p in c.paragraphs:
      p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(4)
      for r in p.runs:r.font.size=Pt(9);r.bold=i==0
     bord=OxmlElement('w:tcBorders')
     for edge in ['top','bottom']:
      v=OxmlElement('w:'+edge);v.set(qn('w:val'),'single');v.set(qn('w:sz'),'4');v.set(qn('w:color'),'CCCCCC');bord.append(v)
     c._tc.get_or_add_tcPr().append(bord)
   para('')
  elif b.startswith('@figure:'):
   path,cap=b[8:].split('|',1);w,h=Image.open(ROOT/path).size;p=d.add_paragraph();p.paragraph_format.keep_with_next=True;p.add_run().add_picture(str(ROOT/path),width=Inches(min(6.5,4.8*w/h)));para(cap,'Caption')
  elif b=='@references':
   for r in REFS.values():para(r['text'])
  elif b.startswith('### '):d.add_heading(b[4:],2)
  elif b.startswith('## '):d.add_heading(b[3:],1)
  elif b.startswith('# '):d.add_paragraph(b[2:],'Title')
  else:para(b)
 root=etree.Element(qn('w:footnotes'),nsmap={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'})
 for i,k in [(-1,'separator'),(0,'continuationSeparator')]:
  fn=etree.SubElement(root,qn('w:footnote'),{qn('w:id'):str(i),qn('w:type'):k});p=etree.SubElement(fn,qn('w:p'));r=etree.SubElement(p,qn('w:r'));etree.SubElement(r,qn('w:'+k))
 for i,txt in enumerate(notes,1):
  fn=etree.SubElement(root,qn('w:footnote'),{qn('w:id'):str(i)});p=etree.SubElement(fn,qn('w:p'));r=etree.SubElement(p,qn('w:r'));pr=etree.SubElement(r,qn('w:rPr'));etree.SubElement(pr,qn('w:vertAlign'),{qn('w:val'):'superscript'});etree.SubElement(r,qn('w:footnoteRef'));r=etree.SubElement(p,qn('w:r'));pr=etree.SubElement(r,qn('w:rPr'));etree.SubElement(pr,qn('w:sz'),{qn('w:val'):'18'});v=etree.SubElement(r,qn('w:t'));v.set('{http://www.w3.org/XML/1998/namespace}space','preserve');v.text=' '+txt
 part=Part(PackURI('/word/footnotes.xml'),'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml',etree.tostring(root,xml_declaration=True,encoding='UTF-8'),d.part.package);d.part.relate_to(part,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes')
 d.save(out/'GridWater_Research_Manuscript.docx')

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);out=Path(ap.parse_args().output).resolve();out.mkdir(parents=True,exist_ok=True);tabs=tables();docx(out,tabs)
 md=(SRC/'manuscript.md').read_text()
 for k,(cap,hh,rr) in tabs.items():md=md.replace('@table:'+k,cap+'\n\n| '+' | '.join(hh)+' |\n| '+' | '.join(['---']*len(hh))+' |\n'+'\n'.join('| '+' | '.join(map(str,r))+' |' for r in rr))
 md=re.sub(r'@figure:([^|]+)\|([^\n]+)',lambda m:'!['+m[2]+'](../../'+m[1]+')\n\n'+m[2],md)
 for k,r in REFS.items():md=md.replace('[@'+k+']',' ['+k+']('+r['url']+')')
 md=md.replace('@references','\n\n'.join(r['text'] for r in REFS.values()));(SRC/'MANUSCRIPT.md').write_text(md)
 tracked=subprocess.check_output(['git','ls-files','results','evidence','docs/research','configs'],cwd=ROOT,text=True).splitlines();inv=[]
 for path in tracked:
  p=ROOT/path
  if not p.is_file():continue
  count=''
  if p.suffix=='.csv':
   with p.open(newline='') as f:count=max(0,sum(1 for _ in csv.reader(f))-1)
  inv.append(dict(path=path,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size,csv_data_rows=count,provenance='recovered tables; raw unavailable' if 'reliable-study-v2' in path else 'historical; partly superseded' if 'reliable-study-v1' in path else 'complete audited comparator' if 'comparator-guard' in path else 'archived development evidence'))
 with (SRC/'artifact_inventory.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(inv[0]));w.writeheader();w.writerows(inv)
 esc=html.escape;parts=['<!doctype html><html lang="en"><meta charset="utf-8"><title>GridWater complete evidence supplement</title><style>body{font:16px Georgia;max-width:1200px;margin:2em auto;padding:1em;color:#172027}table{border-collapse:collapse;font:12px Arial;min-width:100%}td,th{border:1px solid #bbb;padding:5px;max-width:420px;overflow-wrap:anywhere}th{background:#edf0f2;position:sticky;top:0}.scroll{overflow:auto;max-height:700px}img{max-width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{font-weight:bold;cursor:pointer;padding:12px}section{margin:30px 0}</style><h1>GridWater complete evidence supplement</h1><p>Snapshot c9c0ff8a12d1137a6ec51269d1181fda0d6cf85f. All outcomes are simulated. Historical v1 diagnostics are partly superseded by corrected v2, whose final raw archive is unavailable. Repeated rows and plots are not independent experiments. Expand each table to see every row. Original vector variants, CSVs and available records remain in the ZIP.</p>']
 for cap,hh,rr in tabs.values():parts.append('<h2>'+esc(cap)+'</h2><div class="scroll"><table><tr>'+''.join('<th>'+esc(x)+'</th>' for x in hh)+'</tr>'+''.join('<tr>'+''.join('<td>'+esc(str(x))+'</td>' for x in row)+'</tr>' for row in rr)+'</table></div>')
 n_csv=n_rows=n_fig=0
 for item in inv:
  p=ROOT/item['path'];rel=item['path']
  if p.suffix=='.csv':
   n_csv+=1;n_rows+=item['csv_data_rows'];parts.append('<details><summary>'+esc(rel)+f' — {item["csv_data_rows"]} rows</summary><p>'+esc(item['provenance'])+'</p><div class="scroll"><table>')
   with p.open(newline='') as f:
    for i,row in enumerate(csv.reader(f)):
     tag='th' if i==0 else 'td';parts.append('<tr>'+''.join('<'+tag+'>'+esc(x)+'</'+tag+'>' for x in row)+'</tr>')
   parts.append('</table></div></details>')
  elif p.name=='REPORT.md' or (p.suffix=='.md' and rel.startswith('docs/research')):parts.append('<details><summary>'+esc(rel)+'</summary><pre>'+esc(p.read_text())+'</pre></details>')
  elif rel.startswith('results/') and (p.suffix=='.png' or (p.suffix=='.svg' and not p.with_suffix('.png').exists())):
   n_fig+=1;mime='image/png' if p.suffix=='.png' else 'image/svg+xml';parts.append('<section><h2>'+esc(rel)+'</h2><p>'+esc(item['provenance'])+'</p><img alt="'+esc(rel)+'" src="data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode()+'"><p>Source: '+esc(rel)+'. Original caption and interpretation are retained in the study report; vector variants are in the ZIP.</p></section>')
 parts.append('</html>');(out/'GridWater_Complete_Evidence_Supplement.html').write_text('\n'.join(parts));(out/'GridWater_Artifact_Inventory.csv').write_bytes((SRC/'artifact_inventory.csv').read_bytes())
 stats=dict(evidence_snapshot='c9c0ff8a12d1137a6ec51269d1181fda0d6cf85f',tracked_evidence_files=len(inv),csv_files=n_csv,csv_data_rows=n_rows,figure_panels=n_fig,main_tables=len(tabs),main_figures=5);(SRC/'build_summary.json').write_text(json.dumps(stats,indent=2)+'\n')
 with zipfile.ZipFile(out/'GridWater_Full_Evidence_Bundle.zip','w',zipfile.ZIP_DEFLATED) as z:
  for item in inv:z.write(ROOT/item['path'],item['path'])
  for p in SRC.iterdir():
   if p.is_file():z.write(p,'docs/manuscript/'+p.name)
  z.write(Path(__file__),'scripts/build_manuscript.py');z.write(out/'GridWater_Complete_Evidence_Supplement.html','GridWater_Complete_Evidence_Supplement.html')
 print(json.dumps(stats,indent=2))
if __name__=='__main__':main()
