import {sitemapXml} from '$lib/growth/seo';
import {catalog,publicUrl} from '$lib/server/public-site';
import type {RequestHandler} from './$types';
export const GET:RequestHandler=async({fetch})=>{
  try{const items=await catalog(fetch);const paths=['/en','/it','/wall','/history','/community','/services','/developers','/plans',...items.map(a=>'/art/'+encodeURIComponent(a.id))];
  return new Response(sitemapXml(paths.map(publicUrl)),{headers:{'Content-Type':'application/xml; charset=utf-8','Cache-Control':'no-store'}});
  }catch{return new Response('Sitemap temporarily unavailable',{status:503,headers:{'Retry-After':'60'}})}
};
