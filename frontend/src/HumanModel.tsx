import {useEffect,useRef,useState} from 'react';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';

type ModelControls={view:(focus:boolean)=>void;zoom:(ratio:number)=>void};
export function HumanModel({focused,active,onSelect}:{focused:boolean;active:boolean;onSelect:()=>void}){
 const host=useRef<HTMLDivElement>(null),commands=useRef<ModelControls|null>(null),select=useRef(onSelect),isActive=useRef(active);
 const [status,S]=useState('正在读取人体与呼吸系统模型…'),[loaded,L]=useState(false);select.current=onSelect;isActive.current=active;
 useEffect(()=>{if(loaded)commands.current?.view(focused)},[focused,loaded]);
 useEffect(()=>{
  const element=host.current!;let renderer:THREE.WebGLRenderer;
  try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true})}catch{S('此设备无法创建3D观察器，请启用WebGL后重试。');return}
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.setClearColor(0x081219,0);renderer.outputColorSpace=THREE.SRGBColorSpace;element.appendChild(renderer.domElement);
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(36,1,.01,50);camera.position.set(0,0,3.2);
  const controls=new OrbitControls(camera,renderer.domElement);controls.enablePan=true;controls.minDistance=.25;controls.maxDistance=6;controls.target.set(0,0,0);
  scene.add(new THREE.HemisphereLight(0xcfe4e0,0x101c24,1.45));const key=new THREE.DirectionalLight(0xffd9c2,2.2);key.position.set(-2,3,4);scene.add(key);const rim=new THREE.DirectionalLight(0x84b5c8,3.2);rim.position.set(3,1,-2);scene.add(rim);const fill=new THREE.DirectionalLight(0xb8d3dc,.9);fill.position.set(0,-1,2);scene.add(fill);
  let stopped=false,raf=0,dirty=true,skin:THREE.MeshPhysicalMaterial|null=null,bodyRoot:THREE.Object3D|null=null,lungRoot:THREE.Object3D|null=null,lungTarget:THREE.Object3D|null=null,stageRings:THREE.Group|null=null;
  let transition:{start:number;from:THREE.Vector3;to:THREE.Vector3;targetFrom:THREE.Vector3;targetTo:THREE.Vector3}|null=null;
  const lungBox=new THREE.Box3(),lungCenter=new THREE.Vector3();
  const resize=()=>{const {width,height}=element.getBoundingClientRect();if(!width||!height)return;renderer.setSize(width,height);camera.aspect=width/height;camera.updateProjectionMatrix();dirty=true};const observer=new ResizeObserver(resize);observer.observe(element);resize();
  const render=()=>{if(stopped)return;raf=requestAnimationFrame(render);if(transition){const t=Math.min(1,(performance.now()-transition.start)/700),ease=1-(1-t)**3;camera.position.lerpVectors(transition.from,transition.to,ease);controls.target.lerpVectors(transition.targetFrom,transition.targetTo,ease);controls.update();dirty=true;if(t===1)transition=null}if(dirty){renderer.render(scene,camera);dirty=false}};
  controls.addEventListener('change',()=>{dirty=true});controls.addEventListener('start',()=>{transition=null});render();
  const animate=(position:THREE.Vector3,target:THREE.Vector3)=>{if(matchMedia('(prefers-reduced-motion: reduce)').matches){camera.position.copy(position);controls.target.copy(target);controls.update();dirty=true;return}transition={start:performance.now(),from:camera.position.clone(),to:position,targetFrom:controls.target.clone(),targetTo:target}};
  const view=(focus:boolean)=>{if(!lungTarget)return;lungBox.setFromObject(lungTarget);lungBox.getCenter(lungCenter);if(skin)skin.opacity=focus?.035:.22;const size=lungBox.getSize(new THREE.Vector3()),distance=Math.max(size.x/camera.aspect,size.y)*1.8+.15;animate(focus?lungCenter.clone().add(new THREE.Vector3(0,.03,distance)):new THREE.Vector3(0,0,3.2),focus?lungCenter.clone():new THREE.Vector3(0,0,0))};
  commands.current={view,zoom:ratio=>{camera.position.sub(controls.target).multiplyScalar(ratio).add(controls.target);controls.update();dirty=true}};
  const loader=new GLTFLoader();const release=(object:THREE.Object3D)=>object.traverse(o=>{if(o instanceof THREE.Mesh){o.geometry.dispose();for(const material of Array.isArray(o.material)?o.material:[o.material])material.dispose()}});
  Promise.all([loader.loadAsync('/anatomy/body.glb'),loader.loadAsync('/anatomy/lungs.glb')]).then(([body,lungs])=>{
   if(stopped){release(body.scene);release(lungs.scene);return}bodyRoot=body.scene;lungRoot=lungs.scene;lungTarget=lungRoot.getObjectByName('VH_M_lungs')||lungRoot;
   skin=new THREE.MeshPhysicalMaterial({color:0x5d707b,roughness:.46,metalness:.16,transparent:true,opacity:.17,depthWrite:false,clearcoat:.35,clearcoatRoughness:.5});bodyRoot.traverse(o=>{if(o instanceof THREE.Mesh){for(const m of Array.isArray(o.material)?o.material:[o.material])m.dispose();o.material=skin!;o.renderOrder=2}});
   lungRoot.traverse(o=>{if(o instanceof THREE.Mesh){for(const m of Array.isArray(o.material)?o.material:[o.material])m.dispose();let isLung=false;for(let ancestor:THREE.Object3D|null=o;ancestor;ancestor=ancestor.parent)if(ancestor===lungTarget)isLung=true;const airway=!isLung;o.material=new THREE.MeshStandardMaterial({color:isActive.current?(airway?0xc0ab96:0xc44f3f):0x617a80,emissive:isLung&&isActive.current?0x6e1d16:0x000000,emissiveIntensity:.35,roughness:.65,metalness:0,transparent:true,opacity:isActive.current?.92:.2,depthWrite:true})}});
   const box=new THREE.Box3().setFromObject(bodyRoot);stageRings=new THREE.Group();const floorY=box.min.y+.015,ringMaterial=new THREE.MeshBasicMaterial({color:0x71a6b9,transparent:true,opacity:.18,side:THREE.DoubleSide});for(const radius of [.42,.7,1.0]){const ring=new THREE.Mesh(new THREE.RingGeometry(radius-.002,radius+.002,72),ringMaterial);ring.rotation.x=-Math.PI/2;ring.position.y=floorY;stageRings.add(ring)}const ringInner=new THREE.Mesh(new THREE.CircleGeometry(.38,64),new THREE.MeshBasicMaterial({color:0x1a333e,transparent:true,opacity:.16,side:THREE.DoubleSide}));ringInner.rotation.x=-Math.PI/2;ringInner.position.y=floorY-.002;stageRings.add(ringInner);scene.add(stageRings);
   scene.add(bodyRoot,lungRoot);dirty=true;S('');L(true);
  }).catch(()=>{if(!stopped)S('解剖模型未能载入，请刷新重试。')});
  const ray=new THREE.Raycaster(),pointer=new THREE.Vector2();let down=[0,0];const hit=(e:PointerEvent)=>{if(!lungTarget||!isActive.current)return false;const rect=renderer.domElement.getBoundingClientRect();pointer.set((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1);ray.setFromCamera(pointer,camera);return ray.intersectObject(lungTarget,true).length>0};
  const start=(e:PointerEvent)=>{down=[e.clientX,e.clientY]},end=(e:PointerEvent)=>{if(Math.hypot(e.clientX-down[0],e.clientY-down[1])<5&&hit(e))select.current()},move=(e:PointerEvent)=>{renderer.domElement.style.cursor=hit(e)?'pointer':'grab'};
  renderer.domElement.addEventListener('pointerdown',start);renderer.domElement.addEventListener('pointerup',end);renderer.domElement.addEventListener('pointermove',move);
  return()=>{stopped=true;cancelAnimationFrame(raf);observer.disconnect();controls.dispose();commands.current=null;renderer.domElement.removeEventListener('pointerdown',start);renderer.domElement.removeEventListener('pointerup',end);renderer.domElement.removeEventListener('pointermove',move);if(stageRings){stageRings.traverse(o=>{if(o instanceof THREE.Mesh){o.geometry.dispose();if(o.material instanceof THREE.Material)o.material.dispose()}});scene.remove(stageRings);stageRings=null}if(bodyRoot)release(bodyRoot);if(lungRoot)release(lungRoot);renderer.dispose();renderer.domElement.remove()};
 },[]);
 return <div className="human-model"><div ref={host} className="human-webgl" role="img" aria-label={focused?'肺与呼吸系统三维模型':'完整人体与呼吸系统三维模型'}/>{status&&<p className="human-loading" role="status">{status}</p>}<div className="human-model-tools"><button onClick={()=>commands.current?.zoom(.8)} disabled={!loaded} aria-label="放大人体">＋</button><button onClick={()=>commands.current?.zoom(1.25)} disabled={!loaded} aria-label="缩小人体">−</button><button onClick={()=>commands.current?.view(focused)} disabled={!loaded}>复位</button>{active&&<button onClick={onSelect} disabled={!loaded} aria-label="聚焦模型中的肺">器官视图</button>}</div><p className="human-gesture">拖动旋转 · 滚轮缩放{active?' · 点击肺部深入':''}</p></div>
}
