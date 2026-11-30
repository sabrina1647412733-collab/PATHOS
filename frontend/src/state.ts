import {create} from 'zustand';

export const useResearch=create<{disease:string;date:string;iso:string;country:string;mode:'globe'|'mercator';set:(v:Partial<{disease:string;date:string;iso:string;country:string;mode:'globe'|'mercator'}>)=>void}>(set=>({disease:'COVID-19',date:'2023-01-01',iso:'',country:'',mode:innerWidth<700?'mercator':'globe',set}));

type Session={token:string;username:string};
const readSession=():Session|null=>{
  if(typeof window==='undefined')return null;
  try{const value=JSON.parse(sessionStorage.getItem('pathos-session')||'null');return value&&typeof value.token==='string'?value:null}catch{return null}
};
const saved=readSession();

export const useConnection=create<{
  token:string;
  username:string;
  setToken:(token:string)=>void;
  login:(token:string,username:string,remember?:boolean)=>void;
  logout:()=>void;
}>(set=>({
  token:saved?.token||'',
  username:saved?.username||'',
  setToken:token=>set({token}),
  login:(token,username,remember=false)=>{
    if(typeof window!=='undefined'){
      if(remember)sessionStorage.setItem('pathos-session',JSON.stringify({token,username}));
      else sessionStorage.removeItem('pathos-session');
    }
    set({token,username});
  },
  logout:()=>{
    if(typeof window!=='undefined')sessionStorage.removeItem('pathos-session');
    set({token:'',username:''});
  },
}));
