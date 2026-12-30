import {origin} from '$lib/api';
export function growthEvent(event:'wall_view'|'art_view'|'share_click'){
  // Optional backend aggregate counter. No identifier or credentials sent.
  if(import.meta.env.VITE_GROWTH_ANALYTICS_ENABLED!=='true')return;
  void fetch(origin+'/growth/event',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event}),credentials:'omit',keepalive:true}).catch(()=>{});
}
