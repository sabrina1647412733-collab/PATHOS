// Visual interpolation only. Original report values/provenance are never interpolated.
export type Feature={type:'Feature';id:string|number;geometry:any;properties:Record<string,any>};
export const collection=(features:Feature[])=>({type:'FeatureCollection' as const,features});
export function nextReportDate(day:string,first:number,last:number,step:number,offset=1){
 const next=first+Math.max(0,Math.floor((Date.parse(day+'T00:00:00Z')-first)/step)+offset)*step;
 return Number.isFinite(next)&&next<=last?new Date(next).toISOString().slice(0,10):null;
}
export function phase(tick:number,start:number,span=900){return Math.max(0,Math.min(1,(tick-start)/span))}
export function sample(features:Feature[],tick:number):Feature[]{return features.map(f=>{const p=f.properties,t=phase(tick,p.motionStart,p.motionSpan);return {...f,properties:{...p,strength:p.strengthFrom+(p.strengthTo-p.strengthFrom)*t,alpha:p.alphaFrom+(p.alphaTo-p.alphaFrom)*t,level:p.levelFrom+(p.levelTo-p.levelFrom)*t}}})}
export function transition(from:Feature[],to:Feature[],tick:number,span=900):Feature[]{
 const previous=new Map(from.filter(f=>f.properties.alpha>0).map(f=>[f.id,f])),next=new Map(to.map(f=>[f.id,f]));
 return [...new Set([...previous.keys(),...next.keys()])].map(id=>{const a=previous.get(id),b=next.get(id),base=b||a!,p=a?.properties,q=b?.properties;return {...base,properties:{...base.properties,
  motionStart:tick,motionSpan:Math.max(1,span),strengthFrom:p?.strength??q?.strength??0,strengthTo:q?.strength??p?.strength??0,
  levelFrom:p?.level??q?.level??1,levelTo:q?.level??p?.level??1,alphaFrom:p?.alpha??0,alphaTo:b?1:0}}});
}
export function motionValue(name:string):any{const state=(key:string,fallback=0)=>['coalesce',['feature-state',key],fallback];return ['+',state(name+'From'),['*',['-',state(name+'To'),state(name+'From')],['min',1,['max',0,['/',['-',['coalesce',['global-state','atlas-motion'],0],state('motionStart')],state('motionSpan',1)]]]]]}
export class PromiseCache<T>{
 private entries=new Map<string,Promise<T>>();
 private limit:number;
 constructor(limit=12){this.limit=limit}
 get(key:string,load:()=>Promise<T>){let p=this.entries.get(key);if(p){this.entries.delete(key);this.entries.set(key,p);return p}p=Promise.resolve().then(load);this.entries.set(key,p);p.catch(()=>{if(this.entries.get(key)===p)this.entries.delete(key)});while(this.entries.size>this.limit)this.entries.delete(this.entries.keys().next().value!);return p}
}
