import {useEffect,useRef,useState} from 'react';
import type {Map as AtlasMap,GeoJSONSource} from 'maplibre-gl';
import {settlementProxy} from './settlementProxy';
import {collection,PromiseCache,sample,transition,nextReportDate} from './atlasMotion';
import type {Feature} from './atlasMotion';
const TRANSITION_MS=400;
const DWELL_MS=280;
const CLOCK_STEP_MS=42;
const sharedStaticCache=new PromiseCache<any>(4);
export function useAtlasMotion({map,ready,date,disease,metric,scale,estimated,showCases,playing,speed,first,last,step,setDate,stop}:any){
 const [metadata,meta]=useState<any>(null),[error,fail]=useState(''),[buffering,buffer]=useState(false),[moving,move]=useState(false),[settled,settle]=useState('');
 const topology=useRef<{key:string;pending:Promise<void>}|null>(null);
 const cache=useRef(new PromiseCache<any>(12));
 const synced=useRef(new Map<string|number,string>());
 const frame=useRef({points:[] as Feature[],regions:[] as Feature[],tick:0,raf:0,paused:false,running:false,animate:null as ((now:number)=>void)|null});
 const rate=useRef(speed),active=useRef(playing),epoch=useRef(0),context=useRef('');rate.current=speed;active.current=playing;
 const load=(url:string)=>cache.current.get(url,async()=>{const r=await fetch(url);if(!r.ok)throw Error();return r.json()});
 const asset=(url:string)=>sharedStaticCache.get(url,async()=>{const r=await fetch(url);if(!r.ok)throw Error();return r.json()});
 const endpoint=(day:string)=>scale==='province'?'/api/atlas/china-provinces?day='+day+'&disease='+encodeURIComponent(disease):'/api/atlas/case-points?day='+day+'&metric='+metric+'&disease='+encodeURIComponent(disease);
 useEffect(()=>{const f=frame.current;f.paused=!playing;cancelAnimationFrame(f.raf);if(playing&&f.running&&f.animate)f.raf=requestAnimationFrame(f.animate)},[playing]);
 useEffect(()=>{if(!ready||!map.current)return;const m:AtlasMap=map.current,f=frame.current,request=++epoch.current;let disposed=false;fail('');buffer(showCases);settle('');
  const key=[disease,metric,scale,estimated,showCases].join('|');const changed=context.current!==key;if(changed){context.current=key;stop()}
  const begin=async()=>{try{
   let points:Feature[]=[],regions:Feature[]=[],counts:any=null,boundaryData:any=null,cityData:any=null;
   if(showCases){const provincial=scale==='province';const [report,boundaries,settlements]=await Promise.all([load(endpoint(date)),asset(provincial?'/api/atlas/china-provinces.geojson':'/api/atlas/countries.geojson'),asset('/settlements.geojson')]);
    if(disposed||request!==epoch.current)return;counts=report;boundaryData=boundaries;cityData=settlements;
    const table=new Map<string,any>(provincial?report.rows.map((r:any)=>[r.province,r]):report.features.map((r:any)=>[r.properties.iso2,r.properties]));
    regions=boundaries.features.flatMap((b:any)=>{const id=provincial?b.properties.jhu_name:b.properties.ISO_A2_EH||b.properties.ISO_A2,row=table.get(id);if(!row||row.value==null||row.value<=0)return[];const value=row.value,level=value<100?1:value<1000?2:value<10000?3:value<100000?4:value<1000000?5:6;return [{type:'Feature',id:scale+':'+id,geometry:b.geometry,properties:{...row,scope:provincial?'province':'country',iso2:provincial?'CN':id,level,alpha:1,strength:0}}]});
    points=estimated?settlementProxy(settlements.features,table,provincial).map(p=>({...p,id:scale+':'+p.id,properties:{strength:p.properties.strength,alpha:1,level:1}})):[];
   }
   if(disposed||request!==epoch.current)return;
   cancelAnimationFrame(f.raf);const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
   f.points=transition(sample(f.points,f.tick),points,f.tick,reduced?1:TRANSITION_MS);f.regions=transition(sample(f.regions,f.tick),regions,f.tick,reduced?1:TRANSITION_MS);f.paused=!changed&&playing&&!active.current;f.running=false;move(true);
   // Monotonic clock: installing a new source never resets the old source's paint.
   if(showCases&&topology.current?.key!==scale){
    m.removeFeatureState({source:'settlement-proxy'});m.removeFeatureState({source:'case-points'});synced.current.clear();
    const allRegions=boundaryData.features.map((b:any)=>{const id=scale==='province'?b.properties.jhu_name:b.properties.ISO_A2_EH||b.properties.ISO_A2;return {type:'Feature',id:scale+':'+id,geometry:b.geometry,properties:{motionId:scale+':'+id,scope:scale==='province'?'province':'country',iso2:scale==='province'?'CN':id}}});
    const allCities=cityData.features.map((c:any)=>({type:'Feature',id:scale+':'+c.id,geometry:c.geometry,properties:{motionId:scale+':'+c.id}}));
    topology.current={key:scale,pending:Promise.all([(m.getSource('settlement-proxy') as GeoJSONSource).setData(collection(allCities) as any),(m.getSource('case-points') as GeoJSONSource).setData(collection(allRegions) as any)]).then(()=>{})};
   }
   if(topology.current)await topology.current.pending;
   if(disposed||request!==epoch.current)return;
   const span=reduced?1:TRANSITION_MS;
   for(const item of f.regions)m.setFeatureState({source:'case-points',id:item.id},{...item.properties,reportActive:item.properties.alphaTo>0});
   for(const item of f.points){
    const p=item.properties;
    const unchanged=Math.abs(p.strengthTo-p.strengthFrom)<.008&&p.alphaFrom===p.alphaTo;
    const sig=p.alphaTo+':'+p.strengthTo.toFixed(3);
    if(unchanged&&synced.current.get(item.id)===sig)continue;
    synced.current.set(item.id,sig);
    m.setFeatureState({source:'settlement-proxy',id:item.id},p);
   }
   if(disposed||request!==epoch.current)return;f.running=true;buffer(false);meta(counts?{...counts.metadata,count:regions.length,settlements:points.length,selected_day:date}:null);
   const start=f.tick,totalSpan=reduced?1:span+DWELL_MS;let previous=performance.now(),lastPaint=0,paintDone=false;
   m.setGlobalStateProperty('atlas-motion',f.tick);
   const animate=(now:number)=>{if(disposed||request!==epoch.current)return;const dt=Math.min(60,now-previous);previous=now;
    if(!f.paused){
     f.tick=Math.min(start+totalSpan,f.tick+dt*rate.current);
     const clamped=Math.min(start+span,f.tick);
     if(!paintDone&&(now-lastPaint>=CLOCK_STEP_MS||clamped>=start+span)){
      lastPaint=now;
      m.setGlobalStateProperty('atlas-motion',clamped);
      m.getCanvas().dataset.motionClock=clamped.toFixed(1);
      if(clamped>=start+span)paintDone=true;
     }
    }
    if(f.tick>=start+totalSpan){f.running=false;move(false);settle(date);return}
    f.raf=requestAnimationFrame(animate)};
   f.animate=animate;if(!f.paused)f.raf=requestAnimationFrame(animate);
   // Fetch reports ahead only; geometry and city coordinates are shared across all periods.
   if(showCases)for(let n=1;n<=2;n++){const next=nextReportDate(date,first,last,step,n);if(next)void load(endpoint(next)).catch(()=>{})}
  }catch{if(!disposed&&request===epoch.current){buffer(false);fail('所选报告读取失败，保留上一期画面；请调整日期重试。');stop()}}};const kickoff=setTimeout(()=>void begin(),playing?0:80);
  return()=>{disposed=true;clearTimeout(kickoff);f.running=false;cancelAnimationFrame(f.raf)};
 },[ready,date,disease,metric,scale,estimated,showCases]);
 useEffect(()=>{if(!playing||!first||settled!==date||buffering||!ready)return;
  const next=nextReportDate(date,first,last,step);if(!next){stop();return}
  let cancelled=false;
  const guarded=setTimeout(()=>{void load(endpoint(next)).then(()=>{if(!cancelled)setDate(next)}).catch(()=>{if(!cancelled){fail('下一期报告暂不可用，回放已暂停。');stop()}})},Math.max(12,60/speed));
  return()=>{cancelled=true;clearTimeout(guarded)};
 },[playing,speed,settled,date,buffering,ready,first,last,step,disease,metric,scale]);
 return {metadata,error,buffering,moving};
}
