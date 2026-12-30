<script>
import {canaryHref} from './canary-link.mjs';
import './canary-link.css';
export let recipient=undefined;
export let integration=undefined;
$: href=canaryHref({recipient,integration});
</script>
<a class="canary-link" {href} target="_blank" rel="noopener noreferrer"><slot>Message on Canary ↗</slot></a>
