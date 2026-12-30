"""Execute the actual SDK in Chromium's DOM without external network access.
The script source URL is simulated; navigation, MetaMask and SvelteKit are not tested here.
"""
from pathlib import Path
import os,shutil,re
import pytest
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
SDK=(ROOT/'frontend/static/sdk/v1/canary-messenger.js').read_text()
HOST=(ROOT/'examples/partner-site.html').read_text()
W='0x'+'11'*20
DEST='https://canary.example'
@pytest.fixture
def page():
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1280,'height':800});page.set_default_timeout(5000)
        yield page
        browser.close()

def mount(page,mode='message',source=DEST+'/sdk/v1/canary-messenger.js'):
    html=re.sub(r'<script defer src="[^"]+"></script>','',HOST)
    if mode=='invalid':html=html.replace('data-recipient="'+W+'"','data-recipient="https://evil.example"')
    if mode=='inbox':html=html.replace(' data-recipient="'+W+'"','')
    page.set_content(html)
    page.evaluate('''source=>{window.walletCalls=0;window.fetchCalls=0;window.ethereum={request:()=>{window.walletCalls++;throw Error('Forbidden')}};window.fetch=()=>{window.fetchCalls++;throw Error('Forbidden')};
    const old=Element.prototype.attachShadow;window.canaryShadows=[];Element.prototype.attachShadow=function(o){const s=old.call(this,o);window.canaryShadows.push(s);return s};
    Object.defineProperty(document,'currentScript',{configurable:true,get:()=>({src:source})});}''',source)
    page.evaluate(SDK)
    page.evaluate("delete document.currentScript")

def link(page):return page.evaluate("()=>{const a=canaryShadows[0].querySelector('a');return {href:a.href,target:a.target,rel:a.rel}}")
def test_widget_link_and_no_wallet_access(page):
    mount(page);root=page.locator('[data-canary-messenger]');expect(root).to_have_attribute('data-canary-mounted','true')
    assert link(page)=={'href':DEST+'/messenger?to='+W,'target':'_blank','rel':'noopener noreferrer'}
    assert page.evaluate('walletCalls')==0 and page.evaluate('fetchCalls')==0
    assert page.evaluate('canaryShadows[0].querySelector("a").textContent').startswith('Message this wallet')

def test_invalid_recipient_fails_closed(page):
    mount(page,'invalid');root=page.locator('[data-canary-messenger]');expect(root).to_have_attribute('data-canary-error','invalid-recipient');expect(root.locator('a')).to_have_count(0)
    assert page.evaluate('walletCalls')==0

def test_inbox_and_spa_mount(page):
    mount(page,'inbox');assert link(page)['href']==DEST+'/messenger'
    page.evaluate("const x=document.createElement('div');x.id='new';x.dataset.canaryMessenger='';document.body.append(x);document.dispatchEvent(new Event('canary:mount'));document.dispatchEvent(new Event('canary:mount'));")
    expect(page.locator('#new')).to_have_attribute('data-canary-mounted','true');expect(page.locator('#new > span')).to_have_count(1)

def test_mobile_widget(page):
    page.set_viewport_size({'width':375,'height':812});mount(page);expect(page.locator('[data-canary-messenger]')).to_have_attribute('data-canary-mounted','true')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_non_https_source_rejected(page):
    mount(page,source='http://canary.example/sdk/v1/canary-messenger.js');assert page.locator('[data-canary-messenger]').get_attribute('data-canary-mounted') is None
