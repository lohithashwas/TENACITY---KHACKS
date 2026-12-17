'use client';
import { useEffect, useRef, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { findDestinations } from './site-destinations.mjs';
export default function SiteFinder() {
  const [open,setOpen]=useState(false), [query,setQuery]=useState(''), [index,setIndex]=useState(0);
  const router=useRouter(), path=usePathname(), input=useRef(null), trigger=useRef(null);
  const results=findDestinations(query,path.startsWith('/doctor')?'doctor':'patient');
  function close(){setOpen(false);trigger.current?.focus();}
  useEffect(()=>{setOpen(false);},[path]);
  useEffect(()=>{if(open)input.current?.focus();},[open]);
  useEffect(()=>{const key=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='k'){e.preventDefault();setOpen(v=>!v);}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key);},[]);
  return <><button ref={trigger} className="site-finder-launch" onClick={()=>{setQuery('');setIndex(0);setOpen(true);}} aria-label="Find a page" title="Find a page (Ctrl+K)">⌕ <span>Find a page</span><kbd>Ctrl K</kbd></button>{open&&<div className="modal-backdrop finder-backdrop" onClick={e=>{if(e.target===e.currentTarget)close();}}><section className="site-finder" role="dialog" aria-modal="true" aria-labelledby="finder-title" onKeyDown={e=>{if(e.key==='Escape')close();if(e.key==='ArrowDown'){e.preventDefault();setIndex(i=>Math.min(i+1,results.length-1));}if(e.key==='ArrowUp'){e.preventDefault();setIndex(i=>Math.max(0,i-1));}if(e.key==='Enter'&&e.target===input.current&&results[index]){router.push(results[index].href);close();}if(e.key==='Tab'){const items=[...e.currentTarget.querySelectorAll('button,input')];const first=items[0],last=items.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}}}><header><div><span className="eyebrow">YOUR NEXT STEP</span><h2 id="finder-title">Where would you like to go?</h2></div><button className="close-modal" onClick={close} aria-label="Close page finder">×</button></header><input ref={input} aria-label="Search pages and keywords" placeholder="Try reports, chat, checkup, or doctor…" value={query} onChange={e=>{setQuery(e.target.value);setIndex(0);}}/><div className="finder-results">{results.length?results.map((item,i)=><button key={item.label} className={i===index?'selected':''} onMouseEnter={()=>setIndex(i)} onClick={()=>{router.push(item.href);close();}}><span>{item.label}</span><span aria-hidden="true">↗</span></button>):<p>No matching pages. Try “appointments”, “messages”, or “health”.</p>}</div><small>Use ↑ ↓ and Enter to choose · Esc to close</small></section></div>}</>;
}
