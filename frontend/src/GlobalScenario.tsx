import {useEffect,useMemo,useRef,useState} from 'react';
import {Icon} from './Icon';

type CountryFeature = {
  type: 'Feature';
  properties: Record<string, any>;
  geometry: {type: string; coordinates: any};
};
type SettlementFeature = {
  type: 'Feature';
  properties: {name: string; iso2: string; province: string | null; population_weight: number};
  geometry: {type: 'Point'; coordinates: number[]};
};

const W = 1000;
const H = 520;
const project = ([lon, lat]: number[]): [number, number] => [(lon + 180) / 360 * W, (90 - lat) / 180 * H];

function ringPath(ring: number[][]) {
  let d = '';
  let previous: number[] | null = null;
  for (const coordinate of ring) {
    const [x, y] = project(coordinate);
    if (!previous || Math.abs(x - previous[0]) > W / 2) d += `M${x.toFixed(1)},${y.toFixed(1)}`;
    else d += `L${x.toFixed(1)},${y.toFixed(1)}`;
    previous = [x, y];
  }
  return d ? d + 'Z' : '';
}

function geometryPath(geometry: CountryFeature['geometry']) {
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  return (polygons as number[][][][]).map(polygon => polygon.map(ringPath).join('')).join('');
}

function labelPoint(feature: CountryFeature): [number, number] {
  const p = feature.properties;
  if (typeof p.LABEL_X === 'number' && typeof p.LABEL_Y === 'number') return project([p.LABEL_X, p.LABEL_Y]);
  let sum = [0, 0];
  let count = 0;
  const walk = (value: any) => {
    if (Array.isArray(value) && typeof value[0] === 'number') {
      sum[0] += value[0]; sum[1] += value[1]; count++;
    } else if (Array.isArray(value)) value.forEach(walk);
  };
  walk(feature.geometry.coordinates);
  return project(count ? [sum[0] / count, sum[1] / count] : [0, 0]);
}

function haversine(a: [number, number], b: [number, number]) {
  const toRad = (value: number) => value * Math.PI / 180;
  const [lon1, lat1] = a, [lon2, lat2] = b;
  const dLat = toRad(lat2 - lat1), dLon = toRad(lon2 - lon1);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
}

type Mode = 'modern' | 'black_death';
type Params = {origin: string; r0: number; infectiousDays: number; days: number; initialCases: number; mobility: number};

type HistoricalNode = {name: string; lon: number; lat: number; arrivalMonth: number; note: string};
const BLACK_DEATH_NODES: HistoricalNode[] = [
  {name: '卡法 Caffa', lon: 35.38, lat: 45.03, arrivalMonth: 0, note: '1346–1347 黑海贸易港起源'},
  {name: '君士坦丁堡', lon: 28.98, lat: 41.01, arrivalMonth: 5, note: '1347 夏经黑海航线传入'},
  {name: '墨西拿 Messina', lon: 15.55, lat: 38.19, arrivalMonth: 8, note: '1347.10 热那亚商船靠岸西西里'},
  {name: '热那亚 / 威尼斯', lon: 8.93, lat: 44.41, arrivalMonth: 11, note: '1348.01 意大利主要海港爆发'},
  {name: '马赛 Marseille', lon: 5.37, lat: 43.30, arrivalMonth: 11, note: '1348.01 经地中海传入法兰西南部'},
  {name: '巴黎 Paris', lon: 2.35, lat: 48.86, arrivalMonth: 17, note: '1348.06 沿罗讷河与陆路北上'},
  {name: '伦敦 London', lon: -0.12, lat: 51.51, arrivalMonth: 21, note: '1348.11 经英吉利海峡传入英格兰'},
  {name: '维也纳 / 布拉格', lon: 16.37, lat: 48.21, arrivalMonth: 26, note: '1349 沿阿尔卑斯与多瑙河商道扩散'},
  {name: '卑尔根 / 吕贝克', lon: 10.68, lat: 53.87, arrivalMonth: 30, note: '1349–1350 汉萨同盟海运波及北欧'},
  {name: '诺夫哥罗德 / 莫斯科', lon: 37.62, lat: 55.75, arrivalMonth: 48, note: '1351–1353 传入罗斯与东欧内陆'},
];
const BLACK_DEATH_ROUTES: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [2, 4], [4, 5], [5, 6], [3, 7], [7, 8], [8, 9],
];
const BLACK_DEATH_COUNTRIES = new Set([
  'IT','FR','ES','PT','GB','IE','BE','NL','LU','DE','CH','AT','CZ','PL','DK','NO','SE','FI',
  'GR','BG','RO','HU','SK','SI','HR','BA','RS','ME','AL','MK','UA','BY','LT','LV','EE','MD',
  'RU','TR','GE','CY','MA','DZ','TN','LY','EG','SY','LB','IL','JO','IQ',
]);
const EUROPE_BOX = [462, 46, 200, 125] as const;
const EUROPE_VIEWBOX = EUROPE_BOX.join(' ');

function formatHistoricalMonth(monthIndex: number) {
  const totalMonths = 1347 * 12 + 2 + Math.round(monthIndex); // Starts 1347-03
  const year = Math.floor(totalMonths / 12);
  const month = (totalMonths % 12) + 1;
  return `${year} 年 ${String(month).padStart(2, '0')} 月`;
}

function simulate(features: CountryFeature[], params: Params, mode: Mode) {
  const origin = features.find(f => f.properties.ISO_A2_EH === params.origin || f.properties.ISO_A2 === params.origin);
  const originCoord: [number, number] = mode === 'black_death'
    ? [35.38, 45.03]
    : [origin?.properties.LABEL_X ?? 0, origin?.properties.LABEL_Y ?? 0];
  const initialFraction = Math.max(1e-7, Math.min(.02, params.initialCases / (mode === 'black_death' ? 2e6 : 1e7)));
  const beta = params.r0 / params.infectiousDays;
  const gamma = 1 / params.infectiousDays;
  let susceptible = 1 - initialFraction;
  let infected = initialFraction;
  let recovered = 0;
  const series: {day: number; active: number; newInfections: number; recovered: number}[] = [];
  for (let day = 0; day <= params.days; day++) {
    const newInfections = beta * susceptible * infected;
    susceptible = Math.max(0, susceptible - newInfections);
    infected = Math.max(0, infected + newInfections - gamma * infected);
    recovered = Math.min(1, recovered + gamma * infected);
    series.push({day, active: infected, newInfections, recovered});
  }
  const populations = features.map(f => Math.max(1, Number(f.properties.POP_EST) || 1));
  const maxPopulation = Math.max(...populations, 1);
  const profiles = features.map((feature, index) => {
    const iso2 = feature.properties.ISO_A2_EH || feature.properties.ISO_A2;
    const point = labelPoint(feature);
    const distance = haversine(originCoord, [feature.properties.LABEL_X ?? 0, feature.properties.LABEL_Y ?? 0]);
    const speedKmPerStep = mode === 'black_death'
      ? (48 + params.mobility * 140)
      : (420 + params.mobility * 480);
    const eligible = mode !== 'black_death' || BLACK_DEATH_COUNTRIES.has(iso2);
    const delay = eligible ? Math.min(params.days * .72, distance / speedKmPerStep) : params.days + 999;
    const weight = Math.pow(populations[index] / maxPopulation, .3);
    return {iso2, point, delay, weight};
  });
  return {series, profiles, maxPopulation};
}

function intensityAt(series: {active: number}[], profile: {delay: number; weight: number}, day: number) {
  if (day < profile.delay) return 0;
  const index = Math.max(0, Math.min(series.length - 1, Math.round(day - profile.delay)));
  const active = series[index]?.active ?? 0;
  return Math.max(0, Math.min(1, Math.pow(active, .5) * profile.weight * 1.8));
}

export function GlobalScenario() {
  const [mode, setMode] = useState<Mode>('modern');
  const [features, setFeatures] = useState<CountryFeature[]>([]);
  const [settlements, setSettlements] = useState<SettlementFeature[]>([]);
  const [params, setParams] = useState<Params>({origin: 'CN', r0: 2.8, infectiousDays: 7, days: 180, initialCases: 1200, mobility: .55});
  const [day, setDay] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const frame = useRef(0);
  const previous = useRef(0);
  const dots = useRef<HTMLCanvasElement>(null);
  const mapWrap = useRef<HTMLDivElement>(null);
  const [mapSize, setMapSize] = useState({w: W, h: H});
  useEffect(() => {
    const el = mapWrap.current;
    if (!el) return;
    const sync = () => {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) setMapSize({w: Math.round(r.width), h: Math.round(r.height)});
    };
    const ro = new ResizeObserver(sync);
    ro.observe(el);
    sync();
    return () => ro.disconnect();
  }, [features.length]);
  function switchMode(next: Mode) {
    setMode(next);
    setDay(0);
    setPlaying(true);
    if (next === 'black_death') {
      setParams({origin: 'UA', r0: 1.9, infectiousDays: 6, days: 72, initialCases: 800, mobility: .22});
    } else {
      setParams({origin: 'CN', r0: 2.8, infectiousDays: 7, days: 180, initialCases: 1200, mobility: .55});
    }
  }
  useEffect(() => {
    Promise.all([
      fetch('/countries.geojson').then(r => { if (!r.ok) throw Error(); return r.json(); }),
      fetch('/settlements.geojson').then(r => { if (!r.ok) throw Error(); return r.json(); }),
    ]).then(([countries, places]) => { setFeatures(countries.features); setSettlements(places.features); }).catch(() => { setFeatures([]); setSettlements([]); });
  }, []);
  const originOptions = useMemo(() => features.map(f => ({iso: f.properties.ISO_A2_EH || f.properties.ISO_A2, name: f.properties.NAME_ZH || f.properties.ADMIN || f.properties.NAME})).filter(x => x.iso && x.iso !== '-99').sort((a, b) => String(a.name).localeCompare(String(b.name), 'zh-CN')), [features]);
  const simulation = useMemo(() => features.length ? simulate(features, params, mode) : null, [features, params, mode]);
  const paths = useMemo(() => features.map(feature => ({feature, d: geometryPath(feature.geometry)})), [features]);
  const profileMap = useMemo(() => new Map((simulation?.profiles || []).map(profile => [profile.iso2, profile])), [simulation]);
  const chart = useMemo(() => simulation?.series || [], [simulation]);
  const chartMax = Math.max(1e-12, ...chart.map(point => point.newInfections));
  const recenter = () => { setDay(0); setPlaying(true); };
  useEffect(() => {
    if (!playing) return;
    let stopped = false;
    const step = (now: number) => {
      if (stopped) return;
      if (!previous.current) previous.current = now;
      const delta = Math.min(80, now - previous.current);
      previous.current = now;
      setDay(value => {
        const rate = mode === 'black_death' ? 1.8 : 3;
        const next = value + delta / 1000 * rate * speed;
        return next >= params.days ? params.days : next;
      });
      frame.current = requestAnimationFrame(step);
    };
    frame.current = requestAnimationFrame(step);
    return () => { stopped = true; cancelAnimationFrame(frame.current); previous.current = 0; };
  }, [playing, params.days, speed, mode]);
  useEffect(() => { setDay(0); }, [params.origin, params.r0, params.infectiousDays, params.days, params.initialCases, params.mobility, mode]);
  useEffect(() => {
    const canvas = dots.current;
    if (!canvas || !simulation) return;
    const context = canvas.getContext('2d');
    if (!context) return;
    const cw = mapSize.w, ch = mapSize.h;
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    context.clearRect(0, 0, cw, ch);
    const [vx, vy, vw, vh] = mode === 'black_death' ? EUROPE_BOX : [0, 0, W, H];
    const scale = Math.min(cw / vw, ch / vh);
    const ox = (cw - vw * scale) / 2;
    const oy = (ch - vh * scale) / 2;
    for (const settlement of settlements) {
      const iso = settlement.properties.iso2 === 'TW' && !profileMap.has('TW') ? 'CN' : settlement.properties.iso2;
      const profile = profileMap.get(iso);
      if (!profile) continue;
      const value = intensityAt(simulation.series, profile, day);
      if (value <= .001) continue;
      const [rx, ry] = project(settlement.geometry.coordinates);
      if (rx < vx || rx > vx + vw || ry < vy || ry > vy + vh) continue;
      const x = ox + (rx - vx) * scale;
      const y = oy + (ry - vy) * scale;
      const weight = Math.min(1, Math.log10(1 + (settlement.properties.population_weight || 1)) / 5);
      const strength = Math.min(1, value * (.55 + .45 * weight));
      const radius = (mode === 'black_death' ? 1.4 : 1.05) + strength * (mode === 'black_death' ? 3.8 : 3.2);
      context.beginPath();
      context.arc(x, y, radius, 0, Math.PI * 2);
      context.fillStyle = mode === 'black_death'
        ? `rgba(224, 146, 86, ${(.28 + strength * .7).toFixed(3)})`
        : `rgba(218, 124, 101, ${(.24 + strength * .74).toFixed(3)})`;
      context.fill();
    }
  }, [day, settlements, simulation, profileMap, mode, mapSize]);
  if (!simulation) return <div className="scenario-loading" role="status">正在载入全球底图…</div>;
  const current = simulation.series[Math.round(day)] || simulation.series[0];
  const peak = simulation.series.reduce((best, point) => point.newInfections > best.newInfections ? point : best, simulation.series[0]);
  const maxValueCountry = simulation.profiles.map(profile => ({profile, value: intensityAt(simulation.series, profile, day)})).sort((a, b) => b.value - a.value)[0];
  const activeMilestone = mode === 'black_death'
    ? [...BLACK_DEATH_NODES].reverse().find(n => day >= n.arrivalMonth) || BLACK_DEATH_NODES[0]
    : null;
  const pathFor = (rows: {day: number; newInfections: number}[], width = 580, height = 180) => {
    if (!rows.length) return '';
    return rows.map((row, index) => `${index ? 'L' : 'M'}${(index / Math.max(1, rows.length - 1) * width).toFixed(1)},${(height - row.newInfections / chartMax * (height - 22)).toFixed(1)}`).join(' ');
  };
  return (
    <section className="scenario" aria-label={mode === 'black_death' ? '1347 欧洲黑死病历史推演' : '全球情景推演'}>
      <div ref={mapWrap} className="scenario-map">
        <svg viewBox={mode === 'black_death' ? EUROPE_VIEWBOX : `0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label={mode === 'black_death' ? '1347-1353 欧洲黑死病商路传播地图' : '全球情景传播地图'}>
          <defs><radialGradient id="scenario-ocean" cx="50%" cy="38%" r="70%"><stop offset="0%" stopColor={mode === 'black_death' ? '#171512' : '#11242e'}/><stop offset="100%" stopColor="#05080c"/></radialGradient></defs>
          <rect width={W} height={H} fill="url(#scenario-ocean)"/>
          {[1, 2, 3, 4].map(i => <line key={`h${i}`} x1={0} x2={W} y1={i * 104} y2={i * 104} stroke="rgba(190,220,230,.05)" strokeWidth="1" vectorEffect="non-scaling-stroke"/>)}
          {[1, 2, 3, 4, 5, 6].map(i => <line key={`v${i}`} x1={i * 140} x2={i * 140} y1={0} y2={H} stroke="rgba(190,220,230,.05)" strokeWidth="1" vectorEffect="non-scaling-stroke"/>)}
          {paths.map(({feature, d}) => <path key={'land-' + (feature.properties.NE_ID || feature.properties.ADMIN)} d={d} fill={mode === 'black_death' ? '#18181b' : '#14232c'} stroke={mode === 'black_death' ? 'rgba(211,178,120,.22)' : 'rgba(101,141,158,.35)'} strokeWidth=".6" vectorEffect="non-scaling-stroke"/> )}
          {paths.map(({feature, d}) => {
            const iso = feature.properties.ISO_A2_EH || feature.properties.ISO_A2;
            const profile = profileMap.get(iso);
            const value = profile ? intensityAt(simulation.series, profile, day) : 0;
            const rgb = mode === 'black_death' ? '214,122,74' : '205,113,91';
            return <path key={feature.properties.NE_ID || feature.properties.ADMIN} d={d} fill={`rgba(${rgb},${(.02 + value * .68).toFixed(3)})`} stroke="rgba(164,196,204,.28)" strokeWidth=".55" vectorEffect="non-scaling-stroke"><title>{`${feature.properties.NAME_ZH || feature.properties.ADMIN} · 示意强度 ${(value * 100).toFixed(0)}%`}</title></path>;
          })}
          {mode === 'black_death' ? (
            <g>
              {BLACK_DEATH_ROUTES.map(([a, b], idx) => {
                const n1 = BLACK_DEATH_NODES[a], n2 = BLACK_DEATH_NODES[b];
                const [x1, y1] = project([n1.lon, n1.lat]), [x2, y2] = project([n2.lon, n2.lat]);
                const reached = day >= n2.arrivalMonth;
                return <line key={idx} x1={x1} y1={y1} x2={x2} y2={y2} stroke={reached ? 'rgba(234,158,92,.78)' : 'rgba(211,178,120,.22)'} strokeWidth={reached ? '1.3' : '.8'} strokeDasharray="3 3" vectorEffect="non-scaling-stroke"/>;
              })}
              {BLACK_DEATH_NODES.map(node => {
                const [nx, ny] = project([node.lon, node.lat]);
                const reached = day >= node.arrivalMonth;
                return (
                  <g key={node.name}>
                    <circle cx={nx} cy={ny} r={reached ? '1.5' : '0.9'} fill={reached ? '#f5c28b' : 'rgba(211,178,120,.45)'} stroke="#09090b" strokeWidth=".35"><title>{`${node.name}：${node.note}`}</title></circle>
                    <text x={nx + 1.8} y={ny - 1.2} fill={reached ? '#f5f5f7' : 'rgba(245,245,247,.42)'} fontSize="2.7" fontFamily="system-ui, sans-serif">{node.name.split(' ')[0]}</text>
                  </g>
                );
              })}
            </g>
          ) : (
            params.origin && (() => { const profile = profileMap.get(params.origin); return profile ? <circle cx={profile.point[0]} cy={profile.point[1]} r="11" fill="none" stroke="#d7b57d" strokeWidth="1.2" strokeDasharray="2 3"/> : null; })()
          )}
        </svg>
        <canvas ref={dots} className="scenario-dots" width={mapSize.w} height={mapSize.h} aria-hidden="true"/>
        <div className="scenario-map-legend"><span>低</span><i/><span>高</span><small>{mode === 'black_death' ? '1347–1353 历史商路与人口加权示意' : '示意强度 · 每点为真实居民点'}</small></div>
      </div>

      <div className="scenario-top">
        <div className="scenario-heading">
          <span className="eyebrow">{mode === 'black_death' ? 'HISTORICAL SCENARIO · 1347–1353' : 'GLOBAL SCENARIO'}</span>
          <h2>{mode === 'black_death' ? '1347 欧洲黑死病（鼠疫）推演' : '全球情景推演'}</h2>
          <p>{mode === 'black_death' ? '基于中世纪地中海—陆路商道拓扑与历史文献参数的教学推演，非逐城考古统计。' : '参数化示意传播，不是真实预测，不代表实际病例。'}</p>
        </div>
        <div className="scenario-actions">
          <div className="scenario-mode-switch" role="group" aria-label="推演情景预设">
            <button aria-pressed={mode === 'modern'} onClick={() => switchMode('modern')}>现代全球</button>
            <button aria-pressed={mode === 'black_death'} onClick={() => switchMode('black_death')}>1347 欧洲鼠疫</button>
          </div>
          <button onClick={recenter}>重新开始</button>
        </div>
      </div>

      <div className="scenario-controls">
        {mode === 'black_death' ? (
          <label><span className="ctrl-head"><span>历史起源节点</span></span><input value="克里米亚卡法 → 墨西拿" readOnly aria-label="历史起源节点"/></label>
        ) : (
          <label><span className="ctrl-head"><span>起点国家</span></span><select value={params.origin} onChange={e => setParams({...params, origin: e.target.value})}>{originOptions.map(option => <option key={option.iso} value={option.iso}>{option.name}</option>)}</select></label>
        )}
        <label><span className="ctrl-head"><span>基本再生数 R₀</span><b>{params.r0.toFixed(1)}</b></span><input type="range" min={1.2} max={6} step={.1} value={params.r0} onChange={e => setParams({...params, r0: Number(e.target.value)})}/></label>
        <label><span className="ctrl-head"><span>感染期</span><b>{params.infectiousDays} 天</b></span><input type="range" min={3} max={14} step={1} value={params.infectiousDays} onChange={e => setParams({...params, infectiousDays: Number(e.target.value)})}/></label>
        <label><span className="ctrl-head"><span>初始病例</span><b>{params.initialCases.toLocaleString()}</b></span><input type="range" min={100} max={5000} step={100} value={params.initialCases} onChange={e => setParams({...params, initialCases: Number(e.target.value)})}/></label>
        <label><span className="ctrl-head"><span>{mode === 'black_death' ? '商路传播速率' : '流动强度'}</span><b>{params.mobility.toFixed(2)}</b></span><input type="range" min={0} max={1} step={.05} value={params.mobility} onChange={e => setParams({...params, mobility: Number(e.target.value)})}/></label>
      </div>

      <aside className="scenario-side">
        <div className="scenario-clock">
          {mode === 'black_death'
            ? <><b>{formatHistoricalMonth(day)}</b></>
            : <><span>DAY</span><b>{String(Math.round(day)).padStart(2, '0')}</b><span>/ {params.days}</span></>}
        </div>
        {activeMilestone && (
          <div className="scenario-milestone">
            <span className="eyebrow">历史节点</span>
            <b>{activeMilestone.name}</b>
            <p>{activeMilestone.note}</p>
          </div>
        )}
        <dl className="scenario-stats">
          <div><dt>当前活跃占比</dt><dd>{(current.active * 100).toFixed(3)}%</dd></div>
          <div><dt>峰值时点</dt><dd>{mode === 'black_death' ? formatHistoricalMonth(peak.day) : `第 ${peak.day} 天`}</dd></div>
          <div><dt>峰值新增强度</dt><dd>{(peak.newInfections / chartMax * 100).toFixed(0)}%</dd></div>
          <div><dt>累计移出</dt><dd>{(current.recovered * 100).toFixed(2)}%</dd></div>
        </dl>
        <div className="scenario-chart">
          <div className="scenario-chart-head"><span>{mode === 'black_death' ? '阶段新增感染强度' : '每日新增感染强度'}</span><small>示意值 · 非病例数</small></div>
          <svg viewBox="0 0 580 202" role="img" aria-label="情景新增感染强度曲线">
            <defs>
              <linearGradient id="scenario-curve-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#d66853" stopOpacity="0.28"/>
                <stop offset="100%" stopColor="#d66853" stopOpacity="0"/>
              </linearGradient>
            </defs>
            {[0, .5, 1].map(t => <line key={t} x1="0" x2="580" y1={170 - t * 148} y2={170 - t * 148} stroke="rgba(236,233,224,.08)"/>)}
            {chart.length > 1 && <path d={`${pathFor(chart, 580, 170)} L580,170 L0,170 Z`} fill="url(#scenario-curve-fill)"/>}
            <path d={pathFor(chart, 580, 170)} fill="none" stroke="#d66853" strokeWidth="2"/>
            <line x1={day / Math.max(1, params.days) * 580} x2={day / Math.max(1, params.days) * 580} y1="12" y2="170" stroke="rgba(211,178,120,.55)" strokeDasharray="3 4"/>
            <circle cx={day / Math.max(1, params.days) * 580} cy={170 - current.newInfections / chartMax * (170 - 22)} r="4" fill="#ece9e0" stroke="#d66853" strokeWidth="2"/>
            <text x="2" y="194">{mode === 'black_death' ? '1347' : 'DAY 00'}</text><text x="578" y="194" textAnchor="end">{mode === 'black_death' ? '1353' : `DAY ${params.days}`}</text>
          </svg>
        </div>
        <div className="scenario-scale"><span>当前最强：{maxValueCountry?.profile.iso2 || '—'}</span><span>{mode === 'black_death' ? '卡法 / 地中海航线' : `${params.origin} 出发`}</span></div>
        <p className="caption">{mode === 'black_death' ? '结合历史鼠疫传播文献（耶尔森鼠疫杆菌 Yersinia pestis 经黑海—地中海海运与欧洲陆路商道扩散）构造的参数化教学情景，不代表精确历史死亡人数。' : '基于 R₀、感染期和旅行强度的示意情景，不是真实疫情预测，也不代表任何国家的实际感染人数。'}</p>
      </aside>

      <div className="scenario-playbar">
        <button className="icon-button scenario-play" aria-label={playing ? '暂停推演' : '播放推演'} onClick={() => setPlaying(value => !value)}><Icon name={playing ? 'pause' : 'play'} size={18}/></button>
        <div className="scenario-timeline">
          <div className="scenario-timeline-reading">{mode === 'black_death' ? <>历史推演 <b>{formatHistoricalMonth(day)}</b>（1347 — 1353）</> : <>第 <b>{Math.round(day)}</b> / {params.days} 天</>}</div>
          <input aria-label="情景推演时间" type="range" min={0} max={params.days} step={1} value={Math.round(day)} onChange={e => { setPlaying(false); setDay(Number(e.target.value)); }}/>
        </div>
        <div className="scenario-speed" role="group" aria-label="推演速度">{[1, 2, 4].map(value => <button key={value} aria-pressed={speed === value} onClick={() => setSpeed(value)}>{value}×</button>)}</div>
      </div>
    </section>
  );
}
