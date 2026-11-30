import {test} from 'node:test';
import assert from 'node:assert/strict';
import {fitScale,sourcePoint,overlayRect} from '../src/imageViewport.ts';
test('fit never enlarges a small source image and uses the limiting dimension',()=>{
 assert.equal(fitScale(512,512,1000,900,0),1);
 assert.equal(fitScale(1024,512,512,512,0),.5);
 assert.equal(fitScale(512,1024,800,256,0),.25);
});
test('screen coordinates map to original pixels at different displayed scales',()=>{
 assert.deepEqual(sourcePoint(150,100,{left:50,top:50,width:256,height:256},512,512),[200,100]);
 assert.deepEqual(sourcePoint(0,999,{left:50,top:50,width:256,height:256},512,512),[0,511]);
 assert.deepEqual(sourcePoint(306,306,{left:50,top:50,width:256,height:256},512,512,true),[512,512]);
});
test('ROI-local output overlays retain original image origin and scale',()=>{
 assert.deepEqual(overlayRect([71,63,168,139],512,512,2),{left:142,top:126,width:336,height:278});
 assert.deepEqual(overlayRect(null,512,256,1),{left:0,top:0,width:512,height:256});
});
