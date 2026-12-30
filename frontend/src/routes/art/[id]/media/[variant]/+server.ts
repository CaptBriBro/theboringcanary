import {error} from '@sveltejs/kit';
import {backendUrl} from '$lib/server/public-site';
import type {RequestHandler} from './$types';
export const GET:RequestHandler=async({params,fetch})=>{
  const {id,variant}=params;if(!['full','thumb','card'].includes(variant))error(404,'Unknown media');
  const path='/art/'+encodeURIComponent(id);
  // Catalog check ensures paid and approved for every public variant.
  const check=await fetch(backendUrl('/public'+path));if(check.status===404)error(404,'Artwork not found');if(!check.ok)error(503,'Media unavailable');
  const upstream=await fetch(backendUrl(variant==='card'?'/public'+path+'/card':path+'/image?variant='+variant));
  if(upstream.status===404)error(404,'Artwork not found');if(!upstream.ok)error(503,'Media unavailable');
  return new Response(upstream.body,{headers:{'Content-Type':variant==='card'?'image/jpeg':'image/webp','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
};
