import {test} from 'node:test';import assert from 'node:assert/strict';
import {embedTarget,panelHTML,panelHeaders} from '../src/lib/integrations/embedded.ts';
const wallet='0x'+'ab'.repeat(20),id='a'.repeat(32),origin='https://canary.example';
const p=(x={})=>new URLSearchParams(x);
test('valid routes bind the requested wallet, integration or business',()=>{
 assert.equal(embedTarget(p()).path,'/messenger');assert.equal(embedTarget(p({to:wallet.toUpperCase().replace('0X','0x')})).path,'/messenger?to='+wallet);
 assert.equal(embedTarget(p({integration:id})).path,'/messenger?integration='+id);assert.equal(embedTarget(p({workspace:id,owner:wallet})).path,`/business/mail/${id}?owner=${wallet}`);
});
test('invalid and ambiguous targets fail closed',()=>{
 for(const q of [p({to:'https://evil.example'}),p({to:'0x'+'0'.repeat(40)}),p({workspace:id}),p({owner:wallet}),p({integration:id,to:wallet}),p({workspace:id,owner:wallet,integration:id}),new URLSearchParams(`to=${wallet}&to=${wallet}`),p({integration:'../admin'})]){assert.equal(embedTarget(q),null);assert.doesNotMatch(panelHTML(q,origin),/<a href=/);}
});
test('public panel escapes untrusted labels and refuses CSS injection',()=>{
 const html=panelHTML(p({to:wallet,label:'<script>alert(1)</script>',accent:'#fff}body{display:none'}),origin);
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/<script|display:none|<form|<input/);assert.match(html,/target="_blank" rel="noopener noreferrer"/);assert.match(html,/https:\/\/canary.example\/messenger\?to=/);
});
test('strict panel headers and public origin',()=>{assert.match(panelHeaders['Content-Security-Policy'],/default-src 'none'/);assert.match(panelHeaders['Content-Security-Policy'],/sandbox allow-popups allow-popups-to-escape-sandbox/);assert.doesNotMatch(panelHeaders['Content-Security-Policy'],/allow-scripts|allow-same-origin/);assert.equal(panelHeaders['Cache-Control'],'no-store');assert.throws(()=>panelHTML(p(),'http://evil.example'));assert.throws(()=>panelHTML(p(),'https://evil.example/path'));});
