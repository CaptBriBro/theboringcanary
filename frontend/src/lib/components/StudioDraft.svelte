<script lang="ts">
import {api} from '$lib/api';import PrivateArtworkImage from './PrivateArtworkImage.svelte';
export let draft:any;export let refresh:()=>Promise<void>;
let error='',busy=false;
async function act(method:string,path:string){busy=true;try{await api.request(path,method);await refresh()}catch(e){error=String(e)}finally{busy=false}}
</script>
<article class="panel"><PrivateArtworkImage path={`/studio/art/${draft.id}/image`} alt={draft.title}/><h3>{draft.title}</h3><p>{draft.status} · {draft.rectangle?.w} × {draft.rectangle?.h}</p>{#if draft.status==='removed'}<p class="muted">Removed from public display. Your purchased space remains allocated.</p>{/if}{#if draft.status==='draft'}<button disabled={busy} onclick={()=>act('POST',`/studio/art/${draft.id}/submit`)}>Submit for review</button>{/if}{#if ['draft','rejected'].includes(draft.status)&&draft.rectangle}<button class="secondary" disabled={busy} onclick={()=>act('DELETE',`/studio/art/${draft.id}`)}>Discard</button>{/if}{#if error}<p role="alert">{error}</p>{/if}</article>
