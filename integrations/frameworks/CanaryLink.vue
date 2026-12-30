<script setup>
import {computed} from 'vue';
import {canaryHref} from './canary-link.mjs';
import './canary-link.css';
const props=defineProps({recipient:String,integration:String});
const href=computed(()=>canaryHref({recipient:props.recipient,integration:props.integration}));
</script>
<template><a class="canary-link" :href="href" target="_blank" rel="noopener noreferrer"><slot>Message on Canary ↗</slot></a></template>
