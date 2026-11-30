export function fitScale(width:number,height:number,viewWidth:number,viewHeight:number,padding=24){
 if(width<=0||height<=0||viewWidth<=0||viewHeight<=0)return 1;
 return Math.max(.01,Math.min(1,Math.max(1,viewWidth-padding*2)/width,Math.max(1,viewHeight-padding*2)/height));
}
export function sourcePoint(clientX:number,clientY:number,bounds:{left:number;top:number;width:number;height:number},width:number,height:number,boundary=false){
 return [Math.max(0,Math.min(width-(boundary?0:1),(clientX-bounds.left)/bounds.width*width)),Math.max(0,Math.min(height-(boundary?0:1),(clientY-bounds.top)/bounds.height*height))];
}
export function overlayRect(roi:number[]|null,width:number,height:number,scale:number){
 const [x,y,w,h]=roi||[0,0,width,height];return {left:x*scale,top:y*scale,width:w*scale,height:h*scale};
}
