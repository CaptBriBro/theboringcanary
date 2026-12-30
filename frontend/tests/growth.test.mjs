import {test} from 'node:test';import assert from 'node:assert/strict';
import {ArtworkShare} from '../src/lib/growth/share.ts';
import {xmlEscape,sitemapXml} from '../src/lib/growth/seo.ts';
test('social links encode text, emoji and canonical URL independently',()=>{const share=new ArtworkShare('https://example.com/art/123','Title','Hello & 🐤');const links=share.links();const x=new URL(links.x);assert.equal(x.searchParams.get('text'),'Hello & 🐤');assert.equal(x.searchParams.get('url'),share.url);assert.equal(new URL(links.telegram).searchParams.get('url'),share.url);assert.equal(new URL(links.whatsapp).searchParams.get('text'),share.text())});
test('custom caption is supported',()=>{const share=new ArtworkShare('https://example.com/art/123','Title','Original');assert.equal(new URL(share.links('New #text').x).searchParams.get('text'),'New #text');assert.equal(share.text('New'),'New\nhttps://example.com/art/123')});
test('XML escaping prevents malformed sitemap',()=>{assert.equal(xmlEscape('<&>\"\''),'&lt;&amp;&gt;&quot;&apos;');assert.ok(sitemapXml(['https://example.com/art/a?x=1&y=2']).includes('x=1&amp;y=2'))});
