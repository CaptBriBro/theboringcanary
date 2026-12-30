from pathlib import Path
import json,subprocess
import pytest
from test_widget import page
ROOT=Path(__file__).resolve().parents[1]
SDK=(ROOT/'frontend/static/sdk/v3/canary-embedded.js').read_text()
DEST='https://canary.example'; W='0x'+'11'*20; ID='a'*32

def mount(page,attrs=''):
    page.set_content('<div data-canary-embedded '+attrs+'></div>')
    page.evaluate('''source=>{window.walletCalls=0;window.fetchCalls=0;window.ethereum={request:()=>{window.walletCalls++;throw Error('Forbidden')}};window.fetch=()=>{window.fetchCalls++;throw Error('Forbidden')};window.shadows=[];const old=Element.prototype.attachShadow;Element.prototype.attachShadow=function(o){const s=old.call(this,o);shadows.push(s);return s};Object.defineProperty(document,'currentScript',{configurable:true,get:()=>({src:source})})}''',DEST+'/sdk/v3/canary-embedded.js')
    page.evaluate(SDK);page.evaluate('delete document.currentScript')

def panel_response(q):
    code="import {panelHTML,panelHeaders} from './src/lib/integrations/embedded.ts';console.log(JSON.stringify({body:panelHTML(new URLSearchParams(process.argv[1]),'https://canary.example'),headers:panelHeaders}));"
    return json.loads(subprocess.check_output(['node','--experimental-strip-types','--input-type=module','-e',code,q],cwd=ROOT/'frontend',text=True))

def test_lazy_sandbox_and_close(page):
    response=panel_response('to='+W)
    page.route(DEST+'/embed/panel?*',lambda route:route.fulfill(status=200,**response))
    mount(page,'data-recipient="'+W+'"')
    assert page.evaluate('shadows[0].querySelector("iframe")===null')
    page.evaluate('shadows[0].querySelector("button[aria-expanded]").click()')
    info=page.evaluate('''()=>{const f=shadows[0].querySelector('iframe');return {src:f.src,sandbox:f.getAttribute('sandbox'),referrer:f.referrerPolicy}}''')
    assert 'to='+W in info['src'] and info['sandbox']=='allow-popups allow-popups-to-escape-sandbox' and info['referrer']=='no-referrer'
    assert page.evaluate('walletCalls+fetchCalls')==0
    page.evaluate('shadows[0].querySelector("button[aria-label]").click()');assert page.evaluate('shadows[0].querySelector("iframe")===null')

def test_business_fallback_and_mobile(page):
    page.set_viewport_size({'width':375,'height':650});page.route(DEST+'/embed/panel?*',lambda route:route.fulfill(status=200,**panel_response('workspace='+ID+'&owner='+W)))
    mount(page,f'data-workspace="{ID}" data-owner="{W}" data-side="left" data-label="Studio North"')
    page.evaluate('shadows[0].querySelector("button[aria-expanded]").click()')
    info=page.evaluate('''()=>{const a=shadows[0].querySelector('a'),b=shadows[0].querySelector('.panel').getBoundingClientRect();return {href:a.href,rel:a.rel,target:a.target,x:b.x,right:b.right}}''')
    assert info['href']==DEST+'/business/mail/'+ID+'?owner='+W and info['rel']=='noopener noreferrer' and info['target']=='_blank' and info['x']>=0 and info['right']<=375
    page.evaluate("document.dispatchEvent(new Event('canary:embedded:mount'))");assert page.evaluate('shadows.length')==1

@pytest.mark.parametrize('attrs',[f'data-recipient="{W}" data-integration="{ID}"','data-workspace="bad"','data-recipient="https://evil.example"'])
def test_bad_target(page,attrs):
    mount(page,attrs);assert page.locator('[data-canary-embedded]').get_attribute('data-canary-error')=='invalid-target';assert page.evaluate('shadows.length')==0

def test_cross_origin_panel_isolated(page):
    # Synthetic HTTP responses, actual Chromium cross-origin frame enforcement.
    html=panel_response('to='+W)
    page.route('https://partner.example/',lambda r:r.fulfill(status=200,content_type='text/html',body='<iframe id="panel" sandbox="allow-popups allow-popups-to-escape-sandbox" src="'+DEST+'/embed/panel?to='+W+'"></iframe>'))
    page.route(DEST+'/embed/panel?*',lambda r:r.fulfill(status=200,**html))
    page.route(DEST+'/messenger?*',lambda r:r.fulfill(status=200,content_type='text/html',body='<p>Mock secure messenger</p>',headers={'Cross-Origin-Opener-Policy':'same-origin','X-Frame-Options':'DENY'}))
    from playwright.sync_api import Error
    try:page.goto('https://partner.example/',wait_until='domcontentloaded')
    except Error as e:
        if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e):pytest.skip('Browser policy blocks cross-origin navigation')
        raise
    f=page.frame_locator('#panel');f.get_by_text('Open secure messenger').wait_for()
    assert page.evaluate('document.querySelector("iframe").contentDocument===null')
    with page.expect_popup() as pop:f.get_by_text('Open secure messenger').click()
    popup=pop.value;popup.wait_for_load_state('domcontentloaded');assert popup.url==DEST+'/messenger?to='+W;assert popup.evaluate('window.opener===null')
