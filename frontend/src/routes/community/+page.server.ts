import {error} from '@sveltejs/kit';
import {backendUrl,publicUrl} from '$lib/server/public-site';
import {recipientFrom} from '$lib/integrations/recipient';
import type {PageServerLoad} from './$types';
export const load:PageServerLoad=async({url,fetch,setHeaders})=>{
 setHeaders({'cache-control':'no-store'});
 const wallets=url.searchParams.getAll('wallet'); const {recipient:owner,invalid}=recipientFrom(wallets[0]??null);
 if(invalid||wallets.length>1)error(400,'Invalid wallet address');
 const after=url.searchParams.get('after')??''; if(after.length>64)error(400,'Invalid cursor');
 const query=new URLSearchParams({limit:'24',after}); if(owner)query.set('owner',owner);
 const r=await fetch(backendUrl('/public/catalog?'+query.toString()));if(!r.ok)error(503,'Gallery temporarily unavailable');
 const page=await r.json();
 return {items:page.items,next:page.next,owner,after,canonical:publicUrl('/community'+(owner?'?wallet='+encodeURIComponent(owner):''))};
};
