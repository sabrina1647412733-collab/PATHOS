import {useEffect,useMemo,useState} from 'react';
import type {ReactNode} from 'react';

type Organ = {key: string; name: string; system: string};
const organs: Organ[] = [
  {key: 'brain', name: '脑', system: '神经系统'},
  {key: 'lungs', name: '肺', system: '呼吸系统'},
  {key: 'heart', name: '心脏', system: '循环系统'},
  {key: 'liver', name: '肝脏', system: '消化与代谢'},
  {key: 'spleen', name: '脾脏', system: '免疫与血液'},
  {key: 'kidneys', name: '肾脏', system: '泌尿系统'},
  {key: 'intestine', name: '肠道', system: '消化系统'},
  {key: 'skin', name: '皮肤', system: '屏障与皮肤'},
  {key: 'lymph', name: '淋巴结', system: '免疫系统'},
];

const organImages: Record<string, string> = {
  brain: '/organs/brain.png',
  lungs: '/organs/lungs.jpg',
  heart: '/organs/heart.png',
  liver: '/organs/liver.png',
  kidneys: '/organs/kidney.png',
  intestine: '/organs/intestine.png',
  lymph: '/organs/lymph.png',
};

const organCredits: Record<string, string> = {
  brain: 'BrainLobes / Pressbooks Human Biology',
  lungs: 'Gross Anatomy of the Lungs / Pressbooks Human Biology',
  heart: 'Blausen Heart Wall / CC BY',
  liver: 'Blausen Liver / CC BY',
  kidneys: 'Blausen Kidney Anatomy / CC BY',
  intestine: 'Intestinal villus / Pressbooks Human Biology',
  lymph: 'Lymph node regions / Pressbooks Human Biology',
};

const diseaseOrgans: Record<string, Record<string, string>> = {
  'COVID-19': {
    lungs: '主要呼吸系统受累；病毒性肺炎和低氧血症是临床关注重点。',
    heart: '部分患者可出现心肌损伤或心律失常；属于研究关联，不是每例都会发生。',
    brain: '可伴随头痛、嗅觉或味觉异常等神经系统表现。',
    kidneys: '重症患者可出现急性肾损伤。',
    liver: '可见肝酶异常，常与全身炎症反应相关。',
    intestine: '部分患者有腹泻等消化道症状。',
  },
  '流感': {
    lungs: '病毒性肺炎是流感重症的主要关注点。',
    heart: '部分病例报告心肌炎或心血管并发症。',
    brain: '儿童和部分成人可出现神经系统并发症。',
  },
  '登革热': {
    liver: '可出现肝损伤和肝酶升高。',
    spleen: '脾脏可肿大，参与免疫反应。',
    lymph: '淋巴结肿大可见于部分病例。',
    skin: '皮疹是登革热常见表现之一。',
    kidneys: '血浆渗漏和休克可导致肾功能异常。',
  },
  '埃博拉病毒病': {
    liver: '肝脏是病毒复制和损伤的重要靶器官之一。',
    spleen: '脾脏和淋巴组织受累，免疫反应明显。',
    kidneys: '可出现肾功能异常和电解质紊乱。',
    intestine: '腹泻、呕吐等消化道症状常见。',
    skin: '出血倾向和皮疹可见于部分病例。',
  },
  '麻疹': {
    skin: '典型皮疹是麻疹的重要临床表现。',
    lungs: '肺炎是麻疹常见并发症。',
    brain: '少数病例可发生脑炎。',
    lymph: '淋巴结肿大常见于早期。',
  },
  '猴痘': {
    skin: '水疱与脓疱样皮疹是猴痘最具特征性的临床表现之一。',
    lymph: '淋巴结肿大是猴痘早期常见伴随体征。',
    lungs: '部分重症或免疫受损病例可继发肺炎。',
    brain: '极少数重症病例报道过脑炎等神经系统并发症。',
  },
};

function OrganIcon({name}:{name:string}) {
  const paths: Record<string, ReactNode> = {
    brain: <><ellipse cx="18" cy="16" rx="9" ry="8"/><path d="M12 16c2-5 10-5 12 0M12 20c4 3 8 3 12 0"/></>,
    lungs: <><path d="M13 8c-5 3-7 9-6 16 1 4 4 5 6 3 2-2 2-7 2-11M23 8c5 3 7 9 6 16-1 4-4 5-6 3-2-2-2-7-2-11M18 8v19"/></>,
    heart: <path d="M18 29c-3-5-11-9-11-16 0-5 6-7 8-3l3 4 3-4c2-4 8-2 8 3 0 7-8 11-11 16Z"/>,
    liver: <path d="M7 14c7-6 19-5 25 2 3 4 1 9-4 11-8 3-19 1-22-4-3-4-1-7 1-9Z"/>,
    spleen: <ellipse cx="18" cy="17" rx="7" ry="10"/>,
    kidneys: <><ellipse cx="12" cy="17" rx="4" ry="8"/><ellipse cx="24" cy="17" rx="4" ry="8"/></>,
    intestine: <path d="M10 9c10-5 19 1 18 8-1 6-9 5-11 1-2-5 6-8 11-5 5 4 3 11-2 14-6 4-14 1-16-4"/>,
    skin: <><path d="M12 7c0-3 12-3 12 0v12c0 3 0 5-2 8l-4 4-4-4c-2-3-2-5-2-8Z"/><path d="M18 10v9M14 15h8"/></>,
    lymph: <><circle cx="18" cy="9" r="3"/><circle cx="10" cy="18" r="2.5"/><circle cx="26" cy="18" r="2.5"/><circle cx="18" cy="27" r="2.5"/><path d="M18 12v12M12 19l4 5M24 19l-4 5"/></>,
  };
  return <svg viewBox="0 0 36 36" width="30" height="30" aria-hidden="true">{paths[name] || paths.lungs}</svg>;
}

export function OrganAtlas({disease}:{disease:string}) {
  const related = diseaseOrgans[disease] || diseaseOrgans['COVID-19'];
  const relatedKeys = useMemo(() => Object.keys(related), [related]);
  const [selected, setSelected] = useState(relatedKeys[0] || 'lungs');
  useEffect(() => setSelected(relatedKeys[0] || 'lungs'), [relatedKeys]);
  const current = organs.find(organ => organ.key === selected) || organs[1];
  const isRelated = (key: string) => Object.prototype.hasOwnProperty.call(related, key);
  return (
    <section className="organ-atlas" aria-label="疾病相关器官">
      <div className="organ-atlas-head">
        <div><span className="eyebrow">ORGAN MAP</span><h2>疾病相关器官</h2></div>
        <p>教学性器官关联提示，依据常见临床知识整理；不是患者影像，也不代表每个病例都会出现这些表现。</p>
      </div>
      <div className="organ-atlas-layout">
        <div className="organ-grid" role="group" aria-label="器官选择">
          {organs.map(organ => (
            <button
              key={organ.key}
              className={'organ-tile' + (isRelated(organ.key) ? ' related' : '')}
              aria-pressed={selected === organ.key}
              onClick={() => setSelected(organ.key)}
            >
              <span className="organ-icon"><OrganIcon name={organ.key}/></span>
              <span className="organ-copy"><b>{organ.name}</b><small>{organ.system}</small></span>
            </button>
          ))}
        </div>
        <div className="organ-detail" aria-live="polite">
          <div className="organ-detail-top">
            <div>
              <span className="eyebrow">{current.system}</span>
              <h3>{current.name}</h3>
            </div>
            <div className={'organ-figure-plate' + (organImages[current.key] ? '' : ' is-vector')}>
              {organImages[current.key] ? <img src={organImages[current.key]} alt=""/> : <OrganIcon name={current.key}/>}
            </div>
          </div>
          <p>{isRelated(current.key) ? related[current.key] : '该疾病当前未列入这个器官的关联说明；未列出不代表不会受累，请参阅疾病原始资料。'}</p>
          <small>当前疾病：{disease} · 已整理关联器官 {relatedKeys.length} 个</small>
          <small>{organImages[current.key] ? '图示：' + organCredits[current.key] + ' · 仅教学参考' : '图示：线性图标示意'}</small>
          <div className="organ-legend"><span><i className="related-dot"/>当前疾病相关器官</span><span><i/>其他器官（可查看说明）</span></div>
        </div>
      </div>
    </section>
  );
}
