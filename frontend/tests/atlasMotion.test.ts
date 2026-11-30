import {test} from 'node:test';
import assert from 'node:assert/strict';
import {phase,sample,transition,PromiseCache,nextReportDate} from '../src/atlasMotion.ts';
const feature=(id:string,strength:number,value=100):any=>({type:'Feature',id,geometry:{type:'Point',coordinates:[114,30]},properties:{strength,alpha:1,level:3,regional_report_value:value,period_end:'2023-01-01'}});
test('playback follows actual report cadence from arbitrary dates and stops at the final report',()=>{
 const start=Date.parse('2020-01-05T00:00:00Z'),end=Date.parse('2026-10-18T00:00:00Z'),week=604800000;
 assert.equal(nextReportDate('2023-03-09',start,end,week),'2023-03-12');
 assert.equal(nextReportDate('2023-03-09',start,end,week,2),'2023-03-19');
 assert.equal(nextReportDate('2026-10-15',start,end,week),'2026-10-18');
 assert.equal(nextReportDate('2026-10-18',start,end,week),null);
 const dailyEnd=Date.parse('2023-03-09T00:00:00Z');
 assert.equal(nextReportDate('2023-03-08',start,dailyEnd,86400000),'2023-03-09');
 assert.equal(nextReportDate('2023-03-09',start,dailyEnd,86400000),null);
});
test('fixed locations interpolate display strength while original statistics stay exact',()=>{
 const a=feature('city',.2,100),b=feature('city',.8,900),frames=transition([a],[b],50,1000),mid=sample(frames,550)[0];
 assert.equal(mid.properties.strength,.5);assert.equal(mid.properties.regional_report_value,900);
 assert.deepEqual(mid.geometry,a.geometry);assert.equal(a.properties.strength,.2);
 assert.equal(phase(-1,0),0);assert.equal(phase(2000,0),1);
});
test('arrivals fade in and missing or removed reports fade out rather than jumping or turning into zero reports',()=>{
 const frames=transition([feature('old',.9)],[feature('new',.4)],0,1000);
 const start=sample(frames,0),mid=sample(frames,500),end=sample(frames,1000);
 assert.deepEqual(start.map(f=>f.properties.alpha),[1,0]);assert.deepEqual(mid.map(f=>f.properties.alpha),[.5,.5]);assert.deepEqual(end.map(f=>f.properties.alpha),[0,1]);
 assert.equal(end[0].properties.regional_report_value,100);
 assert.deepEqual(transition(end,[],1000).map(f=>f.id),['new']);
});
test('an interrupted seek starts from the visible frame without a snap',()=>{
 const before=sample(transition([feature('a',.2)],[feature('a',.8)],0,1000),400);
 const replacement=transition(before,[feature('a',.1)],400,1000);
 assert.deepEqual(sample(replacement,400).map(f=>[f.properties.strength,f.properties.alpha]),before.map(f=>[f.properties.strength,f.properties.alpha]));
 assert.ok(Math.abs(sample(replacement,1400)[0].properties.strength-.1)<1e-12);
});
test('report cache coalesces prefetch and foreground requests, bounds memory and retries failures',async()=>{
 const cache=new PromiseCache<number>(2);let calls=0;
 const a=cache.get('a',async()=>++calls),b=cache.get('a',async()=>++calls);assert.equal(a,b);assert.equal(await a,1);
 await cache.get('b',async()=>2);await cache.get('c',async()=>3);assert.equal(await cache.get('a',async()=>++calls),2);
 await assert.rejects(cache.get('bad',async()=>{throw Error('offline')}));assert.equal(await cache.get('bad',async()=>7),7);
});
