import {resolveMessenger} from '$lib/integrations/connect';
import {backendUrl} from '$lib/server/public-site';
import type {PageServerLoad} from './$types';
export const load:PageServerLoad=({url,fetch})=>resolveMessenger(url.searchParams,async id=>{
 const r=await fetch(backendUrl('/public/integrations/'+id),{cache:'no-store'});
 if(!r.ok)throw Error('Integration unavailable');return r.json();
});
