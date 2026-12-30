<script lang="ts">
 import {api,session} from '$lib/api';
 export let artworkId:string;
 let category='spam',details='',busy=false,feedback='';
 async function submit(){busy=true;feedback='';try{await api.request(`/art/${encodeURIComponent(artworkId)}/report`,'POST',{category,details});feedback='Report received. Thank you.';}catch(e){feedback=String(e)}finally{busy=false}}
</script>
<details class="panel"><summary>Report this artwork</summary><p class="muted">Reports are private and reviewed by the platform administrator.</p>{#if $session}<label>Reason<select bind:value={category}>{#each ['spam','fraud','harassment','sexual','violence','copyright','other'] as c}<option value={c}>{c}</option>{/each}</select></label><label>Additional details<textarea bind:value={details} maxlength="1000" placeholder="Describe the issue. Do not include private keys or confidential information."/></label><button disabled={busy} onclick={submit}>Submit report</button>{:else}<p>Connect your wallet to submit a report.</p>{/if}{#if feedback}<p role="status">{feedback}</p>{/if}</details>
