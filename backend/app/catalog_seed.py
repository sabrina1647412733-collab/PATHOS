"""Curated educational summaries; rerunnable, no generated clinical observations."""
import json,os
from pathlib import Path
from sqlalchemy import select
from .db import SessionLocal
from .models import Disease,Pathogen,DataSource,Organ,Mechanism
FACTS=[
('COVID-19','Coronavirus disease 2019','SARS-CoV-2','冠状病毒',['含病毒的呼吸道颗粒'],'SARS-CoV-2 感染引起的疾病，可累及呼吸系统。疾病严重程度因人而异；本档案用于研究教学，不用于诊断。','coronavirus-disease-(covid-19)'),
('流感','Seasonal influenza','Influenza viruses','流感病毒',['呼吸道颗粒','密切接触'],'季节性流感是流感病毒引起的急性呼吸道感染。不能根据症状或本页面图示判断具体感染。','influenza-(seasonal)'),
('登革热','Dengue','Dengue virus','登革病毒',['受感染伊蚊叮咬'],'登革热是蚊媒病毒性疾病。重症登革热可能出现出血、血浆渗漏等并发症；地理风险需要结合真实监测。','dengue-and-severe-dengue'),
('埃博拉病毒病','Ebola disease','Ebolaviruses','丝状病毒',['接触感染者血液或其他体液','接触受污染物品'],'埃博拉病可引起严重疾病。传播与接触感染者体液等有关；不同病毒种及疫情背景需要分别核实。','ebola-disease'),
('麻疹','Measles','Measles virus','麻疹病毒',['空气传播'],'麻疹是高度传染性的病毒性疾病，可导致严重并发症。此档案不提供个体诊疗结论。','measles'),
('猴痘','Mpox','Monkeypox virus (MPXV)','正痘病毒',['密切皮肤或黏膜接触','呼吸道飞沫','受污染物品'],'猴痘是由猴痘病毒引起的人兽共患病毒性疾病，典型表现包含皮疹与淋巴结肿大。本档案仅用于研究与教学，不用于临床诊断。','mpox')]
def seed():
 directory=Path(os.getenv('GEOGRAPHY_LABELS_PATH',str(Path(__file__).resolve().parents[2]/'data/country-labels.json'))).parent
 image_file=directory/'PATHOGEN-IMAGES.json'
 images=json.loads(image_file.read_text(encoding='utf-8')) if image_file.exists() else {}
 model_file=directory/'HUMAN-ASSETS.json'
 human_assets=json.loads(model_file.read_text(encoding='utf-8')) if model_file.exists() else None
 with SessionLocal() as db:
  for name,en,pathogen,kind,transmission,description,slug in FACTS:
   url='https://www.who.int/news-room/fact-sheets/detail/'+slug
   source=db.scalar(select(DataSource).where(DataSource.url==url))
   if not source:
    source=DataSource(name='WHO fact sheet: '+en,url=url,license='Linked source; PATHOS original educational summary, no source image redistribution',metadata_json={'reviewed_on':'2026-11-04','content_kind':'educational_reference'});db.add(source);db.flush()
   disease=db.scalar(select(Disease).where(Disease.name==name))
   if not disease:disease=Disease(name=name);db.add(disease)
   disease.name_en=en;disease.disease_type='病毒性疾病';disease.transmission=transmission;disease.description=description;db.flush()
   agent=db.scalar(select(Pathogen).where(Pathogen.disease_id==disease.id,Pathogen.name==pathogen))
   if not agent:agent=Pathogen(name=pathogen,disease_id=disease.id,source_id=source.id);db.add(agent)
   agent.classification=kind;agent.structure={'reference_url':url,'representation':'educational_reference','image':images.get(name)}
  anatomy_url='https://openstax.org/books/anatomy-and-physiology-2e/pages/22-2-the-lungs'
  anatomy=db.scalar(select(DataSource).where(DataSource.url==anatomy_url))
  if not anatomy:anatomy=DataSource(name='OpenStax Anatomy and Physiology 2e: The lungs',url=anatomy_url,license='Linked reference only; original simplified schematic',metadata_json={'reviewed_on':'2026-11-04'});db.add(anatomy);db.flush()
  lung=db.scalar(select(Organ).where(Organ.name=='肺'))
  if not lung:lung=Organ(name='肺',anatomy='肺内支气管分支通向细支气管及肺泡，肺泡参与气体交换。示意图省略大量解剖结构，不代表真实扫描。',source_id=anatomy.id);db.add(lung);db.flush()
  disease=db.scalar(select(Disease).where(Disease.name=='COVID-19'))
  agent=db.scalar(select(Pathogen).where(Pathogen.disease_id==disease.id))
  mechanism=db.scalar(select(Mechanism).where(Mechanism.disease_id==disease.id,Mechanism.organ_id==lung.id))
  if not mechanism:
   mechanism=Mechanism(disease_id=disease.id,organ_id=lung.id,pathogen_id=agent.id,tissue='呼吸道与肺泡上皮',cell='可感染的呼吸道上皮细胞；肺泡 II 型上皮细胞是下呼吸道研究对象之一',evidence='细胞实验表明 SARS-CoV-2 可利用 ACE2 参与进入，TMPRSS2 可促进刺突蛋白活化。此证据来自实验模型，不能直接推断所有变异株、细胞或患者均遵循同一路径。',references=[{'title':'Hoffmann et al., Cell (2020): ACE2 and TMPRSS2','url':'https://pubmed.ncbi.nlm.nih.gov/32142651/','doi':'10.1016/j.cell.2020.02.052','evidence_type':'primary cell-entry experiments'}],image_sources=[]);db.add(mechanism)
  mechanism.references=[{**r,'title':'Nature (2020): Progenitor identification and SARS-CoV-2 infection in human distal lung organoids'} if r.get('doi')=='10.1038/s41586-020-3014-1' else r for r in mechanism.references]
  refs=list(mechanism.references)
  if not any(r.get('doi')=='10.1038/s41586-020-3014-1' for r in refs):
   mechanism.references=[*refs,{'title':'Nature (2020): Progenitor identification and SARS-CoV-2 infection in human distal lung organoids','url':'https://pubmed.ncbi.nlm.nih.gov/33238290/','doi':'10.1038/s41586-020-3014-1','evidence_type':'primary human distal lung organoid experiments'}]
  if human_assets:
   mechanism.image_sources=[{'kind':'reference_anatomy','model_source':human_assets['model_source'],'license':human_assets['license'],'credit':human_assets['credit'],'source_url':human_assets['source_page'],'body':'/anatomy/body.glb','lungs':'/anatomy/lungs.glb'},{'kind':'functional_tissue_illustration','src':'/anatomy/alveolus.svg','source_url':human_assets['tissue']['source_page'],'license':'CC BY 4.0','credit':'Rachel Bajema / HuBMAP CCF FTU Library','cell_viewbox':[610,240,65,112],'cell_source_element':'Type_II_Pneumocyte_1'}]
  db.commit()
if __name__=='__main__':seed();print('Curated catalog saved')
