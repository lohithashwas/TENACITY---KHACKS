'use client';
import {useEffect} from 'react';
import {usePathname,useRouter} from 'next/navigation';
import {pendingVoiceJourney,finishVoiceJourney,queueVoiceJourney} from './voice-journey.mjs';
export default function VoiceJourney(){
  const pathname=usePathname();const router=useRouter();
  useEffect(()=>{
    let timer,opening=false;
    if(pathname==='/portal'&&sessionStorage.getItem('medikit-after-signin')==='booking'){
      sessionStorage.removeItem('medikit-after-signin');queueVoiceJourney('booking','/appointments');router.push('/appointments');
    } else if(['/portal','/doctor'].includes(pathname)&&sessionStorage.getItem('medikit-after-signin-path')){
      const target=sessionStorage.getItem('medikit-after-signin-path');sessionStorage.removeItem('medikit-after-signin-path');
      if(target.startsWith('/')&&!target.startsWith('//'))router.push(target);
    }
    const advance=()=>{
      clearTimeout(timer);timer=setTimeout(()=>{
        const pending=pendingVoiceJourney();if(!pending||pending.path!==pathname)return;
        if(pending.kind==='booking'&&!document.querySelector('.booking-modal')){
          if(!opening){const button=document.querySelector('[data-voice-action="book-appointment"]');if(button){opening=true;button.click();}}
          return;
        }
        const root=document.querySelector('[role="dialog"]')||document;
        const start=root.querySelector('[data-voice-start]');
        if(start){finishVoiceJourney();if(!start.closest('.active'))start.click();}
      },180);
    };
    advance();const observer=new MutationObserver(advance);observer.observe(document.body,{childList:true,subtree:true});window.addEventListener('medikit-voice-journey',advance);
    return()=>{clearTimeout(timer);observer.disconnect();window.removeEventListener('medikit-voice-journey',advance);};
  },[pathname,router]);
  return null;
}
