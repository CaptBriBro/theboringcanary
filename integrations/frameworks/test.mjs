import {test} from 'node:test';
import assert from 'node:assert/strict';
import {canaryHref} from './canary-link.mjs';
const w='0x'+'AB'.repeat(20), id='ab'.repeat(16);
test('inbox',()=>assert.equal(canaryHref(),'https://theboringcanary.com/messenger'));
test('recipient',()=>assert.equal(canaryHref({recipient:w}),'https://theboringcanary.com/messenger?to='+w.toLowerCase()));
test('registered integration',()=>assert.equal(canaryHref({integration:id}),'https://theboringcanary.com/messenger?integration='+id));
test('reject invalid, ambiguous and injection',()=>{for(const opts of [{recipient:w,integration:id},{recipient:'0x'+'0'.repeat(40)},{recipient:'https://evil.example'},{integration:''},{integration:null},{integration:'javascript:alert(1)'},{recipient:null}])assert.throws(()=>canaryHref(opts),TypeError)});
