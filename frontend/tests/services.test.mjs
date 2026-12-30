import {test} from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {primaryLinks,serviceGroups} from '../src/lib/experience/services.ts';
test('all directory entries have actual static routes and are unique',()=>{
 const paths=serviceGroups.flatMap(g=>g.items.map(i=>i.href));
 assert.equal(new Set(paths).size,paths.length);
 for(const path of [...paths,...primaryLinks.map(([p])=>p)]) assert.ok(existsSync(new URL('../src/routes'+path+'/+page.svelte',import.meta.url)),path);
});
test('directory does not publish private admin or workspace identifiers',()=>{
 const paths=serviceGroups.flatMap(g=>g.items.map(i=>i.href));
 assert.ok(!paths.some(p=>p.startsWith('/admin')||p.startsWith('/business/mail/')||p.includes('?')));
 assert.equal(primaryLinks.length,4);
 assert.ok(paths.includes('/developers/embedded'));
});
