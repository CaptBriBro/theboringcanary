<script lang="ts">
 import type {PageData} from './$types';
 export let data:PageData;
 const nextUrl=(owner:string,after:string)=>'/community?'+new URLSearchParams({...(owner?{wallet:owner}:{}),after});
</script>
<svelte:head><title>{data.owner?'Wallet gallery':'Community gallery'} | theboringcanary</title><link rel="canonical" href={data.canonical}/>{#if data.after}<meta name="robots" content="noindex,follow"/>{/if}</svelte:head>
<section class="launch-hero"><p class="eyebrow">COMMUNITY / PUBLIC ARTWORK</p><h1>{data.owner?'Wallet gallery.':'The internet is our gallery.'}</h1><p>Explore approved artworks and connect with their creators. No private profile data is displayed.</p></section>
{#if data.owner}<section class="panel"><p class="eyebrow">PUBLIC CREATOR WALLET</p><p class="wallet-address">{data.owner}</p><div class="row"><a class="cta" href={'/messenger?to='+encodeURIComponent(data.owner)}>Message this wallet ↗</a><a href="/community">All artworks</a></div></section>{/if}
<form action="/community" method="GET" class="panel"><label>Find a creator by public wallet address<input name="wallet" placeholder="0x…" required pattern="0x[0-9a-fA-F]{40}" value={data.owner}/></label><button>Find gallery</button></form>
<div class="community-gallery">{#each data.items as art (art.id)}<article class="panel"><a href={'/art/'+encodeURIComponent(art.id)}><img loading="lazy" src={'/art/'+encodeURIComponent(art.id)+'/media/thumb'} alt={art.title}/></a><h2><a href={'/art/'+encodeURIComponent(art.id)}>{art.title}</a></h2><p>{art.caption}</p><p class="muted">{art.w} × {art.h} px</p><a href={'/community?wallet='+encodeURIComponent(art.owner)}>Creator: {art.owner.slice(0,8)}…{art.owner.slice(-6)}</a></article>{:else}<p>No public artworks found.</p>{/each}</div>
<div class="row">{#if data.after}<a href={data.canonical}>First page</a>{/if}{#if data.next}<a class="cta" href={nextUrl(data.owner,data.next)}>More artworks ↗</a>{/if}</div>
