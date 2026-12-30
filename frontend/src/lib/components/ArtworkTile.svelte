<script lang="ts">export let tile:any;</script>
<div class="tile" data-status={tile.status} style={`left:${tile.x/10}%;top:${tile.y/10}%;width:${tile.w/10}%;height:${tile.h/10}%`}>
{#each tile.artworks as a}<a href={'/art/'+a.id} style={`position:absolute;left:${(a.x-tile.x)/tile.w*100}%;top:${(a.y-tile.y)/tile.h*100}%;width:${a.w/tile.w*100}%;height:${a.h/tile.h*100}%`}><img loading="lazy" decoding="async" alt={a.title} src={`/art/${encodeURIComponent(a.id)}/media/thumb`} style="width:100%;height:100%;object-fit:cover"/></a>{/each}</div>
