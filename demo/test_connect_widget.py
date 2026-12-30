from pathlib import Path
import pytest
from test_widget import page
ROOT=Path(__file__).resolve().parents[1]
SDK=(ROOT/'frontend/static/sdk/v2/canary-connect.js').read_text()
DEST='https://canary.example'
ID='a'*32
W='0x'+'11'*20

def mount(page,attrs,source=DEST+'/sdk/v2/canary-connect.js',html=None):
    page.set_content(html or '<div data-canary-connect '+attrs+'></div>')
    page.evaluate('''source=>{window.walletCalls=0;window.fetchCalls=0;window.ethereum={request:()=>{window.walletCalls++;throw Error('Forbidden')}};window.fetch=()=>{window.fetchCalls++;throw Error('Forbidden')};const old=Element.prototype.attachShadow;window.canaryShadows=[];Element.prototype.attachShadow=function(o){const s=old.call(this,o);window.canaryShadows.push(s);return s};Object.defineProperty(document,'currentScript',{configurable:true,get:()=>({src:source})});}''',source)
    page.evaluate(SDK);page.evaluate('delete document.currentScript')
def info(page):return page.evaluate('''()=>{const a=canaryShadows[0].querySelector('a'),b=a.getBoundingClientRect();return {href:a.href,target:a.target,rel:a.rel,x:b.x,y:b.y,right:b.right,bottom:b.bottom,color:getComputedStyle(a).backgroundColor}}''')
def test_registered_floating_no_wallet_or_fetch(page):
    mount(page,f'data-integration="{ID}" data-placement="floating"');r=info(page)
    assert r['href']==DEST+'/messenger?integration='+ID and r['target']=='_blank' and r['rel']=='noopener noreferrer'
    assert r['right']>=1260 and r['bottom']>=780
    assert page.evaluate('walletCalls+fetchCalls')==0
@pytest.mark.parametrize('attrs',[f'data-integration="{ID}" data-recipient="{W}"','data-integration="https://evil.example"','data-integration=""'])
def test_reject_ambiguous_or_invalid(page,attrs):
    mount(page,attrs);assert page.locator('[data-canary-connect]').get_attribute('data-canary-error')=='invalid-integration'
    assert page.evaluate('canaryShadows.length')==0

def test_mobile_left_dark_and_spa(page):
    page.set_viewport_size({'width':375,'height':812});mount(page,f'data-recipient="{W}" data-placement="floating" data-side="left" data-theme="dark"')
    r=info(page);assert r['x']==16 and r['right']<=375 and r['color']=='rgb(17, 17, 17)' and r['href']==DEST+'/messenger?to='+W
    page.evaluate("document.dispatchEvent(new Event('canary:connect:mount'));document.dispatchEvent(new Event('canary:connect:mount'))")
    assert page.evaluate('canaryShadows.length')==1

def test_insecure_source_rejected(page):
    mount(page,'',source='http://canary.example/sdk/v2/canary-connect.js');assert page.evaluate('canaryShadows.length')==0
