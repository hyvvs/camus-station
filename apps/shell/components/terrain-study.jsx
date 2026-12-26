"use client";
import {useEffect,useRef,useState} from "react";
import {ArrowLeft,ArrowRight} from "lucide-react";

// Three deterministic height fields. Render the sampled surface front to
// back, with an occlusion horizon for each column. No textures or WebGL.
const figures=["Ridged terrain","Impact basin","Wave interference"];
const fract=x=>x-Math.floor(x);
const lattice=Float32Array.from({length:65536},(_,i)=>fract(Math.sin(i*12.971+1)*43758.55));
function noise(x,z){
  const ix=Math.floor(x),iz=Math.floor(z);
  let u=x-ix,v=z-iz;
  u*=u*(3-2*u);v*=v*(3-2*v);
  const a=(ix+iz*257)&65535;
  return (1-v)*((1-u)*lattice[a]+u*lattice[(a+1)&65535])+
    v*((1-u)*lattice[(a+257)&65535]+u*lattice[(a+258)&65535]);
}
const bell=(x,z)=>Math.exp(-x*x-z*z);
function height(x,z,index){
  if(index===2){
    const l=Math.hypot((x-.48)*2,z-.48),r=Math.hypot((x-.8)*2,z-.45);
    return .1+.26*Math.cos(l*22)*Math.exp(-l*2)+.32*Math.cos(r*23)*Math.exp(-r*2);
  }
  let u=x*9+1.6*noise(x*5,z*2.7),v=z*4+.96*noise(x*6+19,z*4);
  let rock=0,gain=.52,weight=1;
  for(let i=0;i<7;i++){
    const ridge=1-Math.abs(2*noise(u,v)-1);
    const signal=ridge*ridge*weight;
    rock+=gain*signal;
    weight=Math.min(1,signal*2.3+.16);
    gain*=.52;
    [u,v]=[1.68*u+1.21*v+17,1.68*v-1.21*u+9];
  }
  if(index===1){
    const r=Math.hypot((x-.655)*2.3,z-.55)+(rock-.5)*.045;
    return .08+rock*.14+.18*Math.exp(-((r-.32)**2)/.006)-.21*Math.exp(-((r/.25)**4));
  }
  const ridge=.59*bell((x-.65)*6,(z-.36)*3.3)+.29*bell((x-.42)*7,(z-.50)*4.5)+
    .30*bell((x-.91)*7,(z-.29)*4.2)+.16*bell((x-.82)*6,(z-.82)*7);
  return ridge*(.59+rock*.64)+.11*rock;
}

export function scan(canvas,index){
  const width=canvas.clientWidth, h=canvas.clientHeight;
  if(!width || !h)return;
  const scale=Math.min(2,window.devicePixelRatio || 1,3100/width);
  const w=canvas.width=Math.round(width*scale),rows=canvas.height=Math.round(h*scale);
  const ctx=canvas.getContext("2d");
  if(!ctx)return;
  const image=ctx.createImageData(w,rows),p=image.data;
  const n=Math.max(2,Math.min(1100,Math.round(w*.60))),m=Math.max(2,Math.min(430,Math.round(rows*.58)));
  const map=new Float32Array((n+1)*(m+1));
  for(let j=0;j<=m;j++)for(let i=0;i<=n;i++)map[j*(n+1)+i]=height(i/n,j/m,index);
  const horizon=new Float32Array(n+1).fill(2);
  const step=Math.min(1.7,w/n*.58);
  for(let j=m-1;j>=0;j--){
    const z=j/m;
    for(let i=1;i<n;i++){
      const k=j*(n+1)+i,altitude=map[k],x=i/n;
      const y=.49+.51*z-altitude*.80;
      if(y>=horizon[i])continue;
      horizon[i]=y;
      const dx=(map[k+1]-map[k-1])*n*.25,dz=(map[k+n+1]-altitude)*m;
      const light=Math.max(0,(dx*.84+dz*.46+.42)/Math.sqrt(1+dx*dx+dz*dz));
      const scatter=lattice[(k*13)&65535];
      const intensity=(.11+.18*altitude+Math.pow(light,2)*.94)*(.32+scatter*1.14)*
        Math.min(1,z*6+.14)*Math.min(1,(1-z)*5)*Math.min(1,x*3);
      // Subpixel reconstruction keeps oblique point rows sharp at any zoom.
      const px=x*w+step*(lattice[(k*43)&65535]-.5)*.64;
      const py=y*rows+step*(lattice[(k*29)&65535]-.5)*.66;
      const cx=Math.floor(px),cy=Math.floor(py);
      if(cy<1 || cy>=rows-2 || cx<1 || cx>=w-2)continue;
      for(let b=-1;b<3;b++)for(let a=-1;a<3;a++){
        const d=((cx+a-px)**2+(cy+b-py)**2)/(step*step);
        if(d>2.6)continue;
        const offset=((cy+b)*w+cx+a)*4;
        p[offset]=p[offset+1]=p[offset+2]=255;
        p[offset+3]+=intensity*350*Math.exp(-d*1.95);
      }
    }
  }
  ctx.putImageData(image,0,0);
}

export function TerrainStudy(){
  const target=useRef(null);
  const [index,show]=useState(0);
  useEffect(()=>{
    const canvas=target.current;
    let timer;
    function schedule(){
      clearTimeout(timer);
      timer=setTimeout(()=>scan(canvas,index),canvas.width===300?0:100);
    }
    const observer=new ResizeObserver(schedule);
    observer.observe(canvas);
    return ()=>{clearTimeout(timer);observer.disconnect();};
  },[index]);
  return <figure className="terrain-study">
    <canvas key={index} ref={target} aria-hidden="true"/>
    <figcaption>
      <span aria-live="polite">Fig. 0{index+1} <span> / </span> {figures[index]}</span>
      <button type="button" aria-label="Previous figure" onClick={()=>show(n=>(n+figures.length-1)%figures.length)}><ArrowLeft size={15}/></button>
      <button type="button" aria-label="Next figure" onClick={()=>show(n=>(n+1)%figures.length)}><ArrowRight size={15}/></button>
    </figcaption>
  </figure>;
}
