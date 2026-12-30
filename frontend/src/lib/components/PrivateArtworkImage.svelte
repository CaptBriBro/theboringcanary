<script lang="ts">
  import {onMount} from 'svelte';
  import {origin,session} from '$lib/api';
  export let path:string;
  export let alt:string;
  let url='',error='',loading=false;
  onMount(()=>{
    let controller:AbortController|undefined;
    function clear(){controller?.abort();if(url)URL.revokeObjectURL(url);url='';error='';loading=false}
    const unsubscribe=session.subscribe(auth=>{
      clear();if(!auth)return;
      const request=new AbortController();controller=request;loading=true;
      fetch(origin+path,{cache:'no-store',signal:request.signal,headers:{Authorization:`Bearer ${auth.token}`}})
        .then(r=>{if(!r.ok)throw Error('Preview unavailable');return r.blob()})
        .then(blob=>{if(!request.signal.aborted)url=URL.createObjectURL(blob)})
        .catch(e=>{if(!request.signal.aborted)error=String(e)})
        .finally(()=>{if(!request.signal.aborted)loading=false});
    });
    return ()=>{unsubscribe();clear()};
  });
</script>
{#if url}<img src={url} {alt} style="width:100%;max-height:300px;object-fit:contain"/>{:else if loading}<p class="muted">Loading preview…</p>{:else if error}<p role="alert">{error}</p>{/if}
