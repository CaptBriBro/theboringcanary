import {publicUrl} from '$lib/server/public-site';
export function GET(){return new Response('User-agent: *\nDisallow: /admin\nDisallow: /inbox\nDisallow: /studio\nDisallow: /activity\nDisallow: /business\nDisallow: /messenger\nDisallow: /developers/connect\nSitemap: '+publicUrl('/sitemap.xml')+'\n',{headers:{'Content-Type':'text/plain; charset=utf-8'}})}
