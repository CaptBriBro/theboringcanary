import {panelHTML,panelHeaders} from '$lib/integrations/embedded';
import {siteOrigin} from '$lib/server/public-site';
import type {RequestHandler} from './$types';
export const GET:RequestHandler=({url})=>new Response(panelHTML(url.searchParams,siteOrigin()),{headers:panelHeaders});
