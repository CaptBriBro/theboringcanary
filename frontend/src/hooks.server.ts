import type {Handle} from '@sveltejs/kit';
export const handle:Handle=async({event,resolve})=>{
 const lang=event.url.pathname==='/it'||event.url.pathname.startsWith('/it/')||(['/start','/help'].includes(event.url.pathname)&&event.url.searchParams.get('lang')==='it')?'it':'en';
 const response=await resolve(event,{transformPageChunk:({html})=>html.replace('<html lang="en">',`<html lang="${lang}">`)});
 if(/^\/(admin|inbox|studio|activity|messenger|security)(\/|$)/.test(event.url.pathname)||event.url.pathname==='/developers/connect'){response.headers.set('X-Robots-Tag','noindex, nofollow');response.headers.set('Cache-Control','no-store')}
 if(event.url.pathname!=='/embed/panel'){response.headers.set('X-Frame-Options','DENY')}
 if(/^\/(messenger|business)(\/|$)/.test(event.url.pathname)){response.headers.set('X-Robots-Tag','noindex, nofollow');response.headers.set('Cache-Control','no-store')}
 if(/^\/(messenger|business)(\/|$)/.test(event.url.pathname)){response.headers.set('X-Frame-Options','DENY');response.headers.set('Referrer-Policy','no-referrer');response.headers.set('Cross-Origin-Opener-Policy','same-origin') }
 return response;
};
