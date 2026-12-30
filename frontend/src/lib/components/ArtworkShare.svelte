<script lang="ts">
 import {ArtworkShare} from '$lib/growth/share';import {growthEvent} from '$lib/growth/events';
 export let url:string;export let title:string;export let caption:string;export let image:string;
 let text=caption, status='';let file:File|null=null;
 $: share=new ArtworkShare(url,title,caption);
 $: links=share.links(text);
 async function prepare(){status='';try{const r=await fetch(image);if(!r.ok)throw Error('Image unavailable');file=new File([await r.blob()],'canary.webp',{type:'image/webp'});status='Image ready to share.'}catch(e){status=String(e)}}
 async function native(){status='';try{if(navigator.share){const payload={title,text,url};if(file&&navigator.canShare?.({files:[file]}))await navigator.share({...payload,files:[file]});else await navigator.share(payload);growthEvent('share_click')}else await copy()}catch(e){if(!(e instanceof DOMException&&e.name==='AbortError'))status=String(e)}}
 async function copy(){try{await navigator.clipboard.writeText(share.text(text));status='Copied caption and link.';growthEvent('share_click')}catch(e){status=String(e)}}
</script>
<section class="panel"><h2>Share your artwork</h2><label>Social caption<textarea maxlength="280" bind:value={text}/></label>
<div class="row"><a href={links.x} target="_blank" rel="noopener noreferrer" onclick={()=>growthEvent('share_click')}>X</a><a href={links.telegram} target="_blank" rel="noopener noreferrer" onclick={()=>growthEvent('share_click')}>Telegram</a><a href={links.whatsapp} target="_blank" rel="noopener noreferrer" onclick={()=>growthEvent('share_click')}>WhatsApp</a><button class="secondary" onclick={copy}>Copy link & text</button><button onclick={native}>Share</button><button class="secondary" onclick={prepare}>Prepare image file</button><a href={image} download="canary.webp">Save image</a></div>
<p class="muted">Social links share your caption and page preview. Native file sharing depends on your device; prepare the image first.</p>{#if status}<p role="status">{status}</p>{/if}</section>
