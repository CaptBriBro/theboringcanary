"""Standalone prototype browser tests (requires Python Playwright and Chromium)."""
import os, shutil
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect

@pytest.fixture
def page():
    with sync_playwright() as p:
        executable=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium')
        browser=p.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1280,'height':900})
        page=ctx.new_page(); errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
        html=Path(__file__).with_name('index.html').read_text()
        page.set_content(html)
        yield page
        assert not errors,errors
        browser.close()

def tab(p,name):p.get_by_role('tab',name=name,exact=True).click()
def section(p,scope,name):p.locator(f'.demo-subnav [data-section="{scope}:{name}"]').click()

def test_price_and_overlap(page):
    tab(page,'Wall');page.locator('#x').fill('400');page.locator('#y').fill('600');low=page.locator('#price').inner_text();page.locator('#y').fill('220');high=page.locator('#price').inner_text();assert float(high.split()[0])>float(low.split()[0]);page.locator('#x').fill('0');page.locator('#y').fill('0');expect(page.locator('#reserve')).to_be_disabled()

def test_checkout_locks_quote_and_studio_moderation(page):
    tab(page,'Wall');page.locator('#reserve').click();locked=page.locator('#locked-price').inner_text();tab(page,'Admin');section(page,'admin','users');page.locator('#base').fill('0.02');page.locator('#apply').click();tab(page,'Wall');expect(page.locator('#locked-price')).to_have_text(locked);page.locator('#pay').click();expect(page.locator('#purchase')).to_be_visible();tab(page,'Studio');before=int(page.locator('#credits').inner_text());page.locator('#generate').click();assert int(page.locator('#credits').inner_text())==before-1;page.locator('#submit').click();expect(page.locator('#art-state')).to_have_text('In review');tab(page,'Admin');section(page,'admin','overview');expect(page.locator('#reviews')).to_have_text('1');section(page,'admin','moderation');page.locator('#approve').click();tab(page,'Studio');expect(page.locator('#art-state')).to_have_text('Published');expect(page.locator('#share')).to_be_visible()

def test_cancel_and_reset(page):
    tab(page,'Wall');page.locator('#reserve').click();page.locator('#cancel').click();expect(page.locator('#reserve')).to_be_enabled();page.locator('#reserve').click();page.locator('#pay').click();page.locator('#reset').click();tab(page,'Studio');expect(page.locator('#studio-empty')).to_be_visible()

def test_mail_quota_and_pending(page):
    tab(page,'Admin');section(page,'admin','users');page.locator('#daily').fill('1');page.locator('#apply').click();tab(page,'Inbox');section(page,'mail','compose');page.locator('#message').fill('Hello');page.locator('#defer').check();page.locator('#send').click();section(page,'mail','messages');expect(page.get_by_text('Pending simulated delivery')).to_be_visible();page.get_by_role('button',name='Simulate release').click();expect(page.get_by_text('Hello',exact=True)).to_be_visible();page.get_by_role('button',name='Delete message').click();expect(page.locator('#daily-use')).to_have_text('1 / 1');section(page,'mail','compose');page.locator('#message').fill('Again');page.locator('#send').click();expect(page.locator('#mail-status')).to_have_text('Demo quota exceeded.')

def test_contacts_and_text_injection(page):
    tab(page,'Inbox');section(page,'mail','contacts');page.locator('#alias').fill('<img src=x onerror=alert(1)>');page.locator('#save-contact').click();expect(page.get_by_role('button',name='<img src=x onerror=alert(1)>')).to_be_visible();assert page.locator('#contacts img').count()==0

def test_mobile_no_horizontal_overflow(page):
    page.set_viewport_size({'width':390,'height':844});
    for name in ['Home','Wall','Studio','Inbox','Admin','History','Artwork','Safety']:
        tab(page,name);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

@pytest.mark.parametrize('theme',['editorial','dark','retro','swiss'])
def test_theme_mobile_and_navigation(page,theme):
    page.locator('.archive summary').click();page.locator(f'button[data-design="{theme}"]').click()
    expect(page.locator('html')).to_have_attribute('data-design',theme)
    page.set_viewport_size({'width':390,'height':844})
    for name in ['Home','Wall','Studio','Inbox','Admin','History','Artwork','Safety']:
        tab(page,name)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    tab(page,'Wall');expect(page.locator('#reserve')).to_be_enabled()


def test_canvas_selection_and_presets(page):
    tab(page,'Wall');page.locator('button[data-size="20"]').click()
    expect(page.locator('#w')).to_have_value('20');expect(page.locator('#h')).to_have_value('20')
    c=page.locator('#wall-canvas');c.scroll_into_view_if_needed();box=c.bounding_box()
    c.click(position={'x':box['width']*.45,'y':box['height']*.85})
    assert 430<=int(page.locator('#x').input_value())<=450
    assert 830<=int(page.locator('#y').input_value())<=850
    expect(page.locator('#reserve')).to_be_enabled()
    page.locator('#reserve').click();expect(page.locator('button[data-size="20"]')).to_be_disabled()
    locked=page.locator('#locked-price').inner_text()
    page.locator('.archive summary').click();page.locator('button[data-design="dark"]').click()
    expect(page.locator('#locked-price')).to_have_text(locked)


def test_swiss_default(page):
    expect(page.locator('html')).to_have_attribute('data-design','swiss')
    expect(page.get_by_role('heading',name='BUY A LITTLE PIECE OF WEB.')).to_be_visible()
    assert page.locator('.hero h1').evaluate("el => getComputedStyle(el).backgroundColor") == 'rgb(255, 224, 0)'


def test_admin_sections_and_pause(page):
    tab(page,'Admin');section(page,'admin','operations');page.locator('#demo-pause').check();tab(page,'Wall');expect(page.locator('#reserve')).to_be_disabled();page.locator('button[data-size="20"]').click();expect(page.locator('#reserve')).to_be_disabled();tab(page,'Admin');page.locator('#demo-pause').uncheck();tab(page,'Wall');expect(page.locator('#reserve')).to_be_enabled();page.locator('#reserve').click();page.locator('#pay').click();tab(page,'Admin');section(page,'admin','finance');assert page.locator('#finance-revenue').inner_text()!='0.00 USDC';expect(page.locator('#finance-orders')).to_have_text('1')

def test_history_and_public_art(page):
    tab(page,'History');page.locator('#history-range').fill('7');expect(page.locator('#history-label')).to_have_text('Sample day 7');tab(page,'Artwork');page.locator('#message-owner').click();expect(page.locator('#message')).to_be_visible();tab(page,'Safety');expect(page.get_by_role('heading',name='Create responsibly.')).to_be_visible()

def test_all_workspace_sections_mobile(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Admin')
    for key in ['overview','operations','finance','moderation','users','storage','growth','payments']:
        section(page,'admin',key);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    tab(page,'Inbox')
    for key in ['messages','compose','contacts','pending','security']:
        section(page,'mail',key);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_credit_shop_demo(page):
    tab(page,'Studio');expect(page.locator('#shop-balance')).to_have_text('0');page.locator('[data-credit-pack="1"]').click();expect(page.locator('#shop-price')).to_have_text('30 credits · 12.99 USDC');page.locator('#shop-pay').click();expect(page.locator('#shop-balance')).to_have_text('30');expect(page.locator('#shop-checkout')).to_be_hidden();expect(page.locator('#studio-empty')).to_be_visible();tab(page,'Wall');page.locator('#reserve').click();page.locator('#pay').click();tab(page,'Studio');assert int(page.locator('#credits').inner_text())>30;page.locator('#reset').click();tab(page,'Studio');expect(page.locator('#shop-balance')).to_have_text('0')


def test_experimental_offline_demo(page):
    tab(page,'Inbox');section(page,'mail','pending');expect(page.locator('#offline-read')).to_be_disabled();page.locator('#offline-claim').click();page.locator('#offline-sign-a').click();expect(page.locator('#offline-read')).to_be_disabled();page.locator('#offline-sign-b').click();page.locator('#offline-read').click();expect(page.locator('#offline-message')).to_be_visible();page.locator('#offline-reset').click();expect(page.locator('#offline-message')).to_be_hidden();expect(page.locator('#offline-read')).to_be_disabled()

def test_launch_guide(page):
    tab(page,'Start');expect(page.locator('#guide-count')).to_have_text('STEP 01 / 04');expect(page.locator('#guide-back')).to_be_disabled()
    for _ in range(3): page.locator('#guide-next').click()
    expect(page.locator('#guide-title')).to_have_text('Create & connect.');page.locator('#guide-explore').click();expect(page.locator('#wall')).to_be_visible()
    page.locator('#reset').click();tab(page,'Start');expect(page.locator('#guide-count')).to_have_text('STEP 01 / 04')

def test_launch_activity_updates(page):
    tab(page,'Activity');expect(page.locator('#act-paid')).to_have_text('0');tab(page,'Wall');page.locator('#reserve').click();tab(page,'Activity');expect(page.locator('#act-reservation')).to_have_text('1');tab(page,'Wall');page.locator('#pay').click();tab(page,'Activity');expect(page.locator('#act-paid')).to_have_text('1');assert int(page.locator('#act-credits').inner_text())>0

def test_launch_mobile_help(page):
    page.set_viewport_size({'width':390,'height':844})
    for name in ['Start','Help','Activity']:
        tab(page,name);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    tab(page,'Help');page.get_by_text('Is a login signature a payment?',exact=True).click();expect(page.get_by_text('No. A login challenge proves your address.',exact=False)).to_be_visible()

def test_wall_explorer_zoom_pan_and_reset(page):
    tab(page,'Wall');page.locator('[data-zoom="4"]').click()
    expect(page.locator('#wall-canvas')).to_have_attribute('viewBox','375 375 250 250')
    page.locator('[data-pan="right"]').click();expect(page.locator('#wall-canvas')).to_have_attribute('viewBox','425 375 250 250')
    page.locator('#free-highlight').check();expect(page.locator('#wall-canvas > rect').first).to_have_attribute('fill','#fff1a0')
    page.locator('[data-zoom="1"]').click();expect(page.locator('#wall-canvas')).to_have_attribute('viewBox','0 0 1000 1000')

def test_wall_discovery_search_and_budget(page):
    tab(page,'Wall');page.locator('#demo-art-search').fill('Golden');expect(page.locator('#demo-art-results')).to_contain_text('The Golden Canary');page.locator('#demo-art-results button').click();expect(page.locator('[data-zoom="2"]')).to_have_attribute('aria-pressed','true')
    page.locator('#demo-budget').fill('4');page.locator('#demo-suggest').click();expect(page.locator('#demo-offers')).to_contain_text('No available')
    page.locator('#demo-budget').fill('25');page.locator('#demo-suggest').click();page.locator('#demo-offers button').first.click();expect(page.locator('#reserve')).to_be_enabled();price=float(page.locator('#price').inner_text().split()[0]);assert price<=25
    page.locator('#reserve').click();locked=page.locator('#locked-price').inner_text();page.locator('#demo-offers button').first.click();expect(page.locator('#locked-price')).to_have_text(locked)

def test_wall_explorer_mobile(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Wall');page.locator('[data-zoom="4"]').click();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('#demo-art-search').fill('0x111');expect(page.locator('#demo-art-results')).to_contain_text('The Golden Canary')

def test_developer_widget_demo(page):
    tab(page,'Developers');expect(page.locator('#demo-widget-code')).to_have_value(__import__('re').compile('data-canary-messenger'))
    page.locator('#demo-widget-wallet').fill('bad');expect(page.locator('#demo-widget-open')).to_be_disabled()
    page.locator('#demo-widget-wallet').fill('0x'+'22'*20);page.locator('#demo-widget-open').click();expect(page.locator('#demo-widget-target')).to_contain_text('0x'+'22'*20)
    page.locator('#demo-widget-inbox').click();expect(page.locator('#recipient')).to_have_value('0x'+'22'*20);expect(page.locator('#recipient')).to_be_visible()

def test_community_demo_gallery(page):
    tab(page,'Community');expect(page.locator('#demo-community-gallery article')).to_have_count(8)
    page.locator('#demo-community-gallery button').first.click();expect(page.locator('#demo-community-gallery article')).to_have_count(3)
    page.locator('#demo-all-creators').click();expect(page.locator('#demo-community-gallery article')).to_have_count(8)

def test_connect_registration_demo(page):
    tab(page,'Developers');page.locator('#connect-register').click();expect(page.locator('#connect-state')).to_have_text('Pending manual review (demo).');expect(page.locator('#connect-dns')).to_contain_text('_canary-connect.studio.example');expect(page.locator('#connect-launch')).to_be_disabled();page.locator('#connect-approve').click();expect(page.locator('#connect-launch')).to_be_enabled();expect(page.locator('#connect-shortcode')).to_have_value('[canary_connect integration="'+'a'*32+'" placement="floating" theme="yellow" side="right"]');page.locator('#connect-theme').select_option('dark');page.locator('#connect-side').select_option('left');assert page.locator('#connect-launch').evaluate('(b)=>getComputedStyle(b).backgroundColor')=='rgb(17, 17, 17)';page.locator('#connect-disable').click();expect(page.locator('#connect-launch')).to_be_disabled();expect(page.locator('#connect-shortcode')).to_have_value('')

def test_connect_demo_mobile(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Developers');page.locator('#connect-register').click();page.locator('#connect-approve').click();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');expect(page.locator('#connect-launch')).to_be_enabled()

def test_conversations_read_and_reply(page):
    tab(page,'Inbox');section(page,'mail','threads');expect(page.locator('#thread-unread')).to_have_text('2 unread messages')
    page.get_by_role('button',name='Simulate decrypt',exact=True).click();expect(page.locator('#thread-unread')).to_have_text('1 unread message')
    page.locator('#thread-simulate').click();expect(page.locator('#thread-unread')).to_have_text('2 unread messages')
    page.locator('#thread-reply').click();expect(page.locator('#recipient')).to_have_value('0x'+'22'*20)
    page.locator('#message').fill('Reply from demo');page.locator('#send').click();section(page,'mail','threads');expect(page.locator('#thread-entries')).to_contain_text('Reply from demo')

def test_conversations_mobile_and_reset(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Inbox');section(page,'mail','threads');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('#thread-simulate').click();expect(page.locator('#thread-unread')).to_have_text('3 unread messages');page.locator('#reset').click();tab(page,'Inbox');section(page,'mail','threads');expect(page.locator('#thread-unread')).to_have_text('2 unread messages')

def test_business_invite_assign_revoke(page):
    tab(page,'Business');page.locator('#biz-invite').click();page.locator('#biz-role').select_option('operator');expect(page.locator('#biz-ticket')).to_be_hidden();page.locator('#biz-accept').click();expect(page.locator('#biz-ticket')).to_be_hidden();page.locator('#biz-role').select_option('manager');page.locator('#biz-assign').select_option('operator');page.locator('#biz-role').select_option('operator');expect(page.locator('#biz-ticket')).to_be_visible();page.locator('#biz-close').click();expect(page.locator('#biz-status')).to_have_text('CLOSED');page.locator('#biz-role').select_option('owner');page.locator('#biz-revoke').click();page.locator('#biz-role').select_option('operator');expect(page.locator('#biz-ticket')).to_be_hidden()

def test_business_sharing_and_mobile(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Business');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.locator('#biz-remove').click();expect(page.locator('#biz-share')).to_be_disabled();page.locator('#biz-consent').check();page.locator('#biz-share').click();expect(page.locator('#biz-ticket')).to_be_visible();page.locator('#biz-reply').click();expect(page.locator('#recipient')).to_have_value('0x'+'4'*40)

def test_saas_prepaid_renewal_and_expiry(page):
    tab(page,'Plans');page.locator('#plan-year').click();page.locator('[data-plan=business]').click();expect(page.locator('#plan-quote')).to_contain_text('299.90 USDC');page.locator('#plan-pay').click();expect(page.locator('#plan-current')).to_have_text('BUSINESS');expect(page.locator('#plan-remaining')).to_have_text('365');expect(page.locator('[data-plan=pro]')).to_be_disabled();page.locator('#plan-month').click();page.locator('[data-plan=business]').click();page.locator('#plan-pay').click();expect(page.locator('#plan-remaining')).to_have_text('395');page.locator('#plan-expire').click();expect(page.locator('#plan-current')).to_have_text('FREE');expect(page.locator('#plan-history')).to_contain_text('365 days')

def test_saas_mobile_cancel(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Plans');page.locator('[data-plan=creator]').click();page.locator('#plan-cancel').click();expect(page.locator('#plan-checkout')).to_be_hidden();expect(page.locator('#plan-current')).to_have_text('FREE');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_saas_reset(page):
    tab(page,'Plans');page.locator('[data-plan=creator]').click();page.locator('#plan-pay').click();page.locator('#reset').click();tab(page,'Plans');expect(page.locator('#plan-current')).to_have_text('FREE');expect(page.locator('#plan-history')).to_have_text('No purchases yet.')

def test_secure_business_rotation(page):
    tab(page,'Secure Business');page.locator('#sb-revoke').click();expect(page.locator('#sb-state')).to_contain_text('paused');page.locator('#sb-actor').select_option('operator');expect(page.locator('#sb-messages')).to_have_text('No accessible messages.');page.locator('#sb-actor').select_option('owner');page.locator('#sb-rotate').click();page.locator('#sb-draft').fill('After revocation');page.locator('#sb-send').click();page.locator('#sb-invite').click();page.locator('#sb-rotate').click();page.locator('#sb-actor').select_option('operator');expect(page.locator('#sb-messages')).to_have_text('No accessible messages.');page.locator('#sb-draft').fill('New operator reply');page.locator('#sb-send').click();page.locator('#sb-messages button').click();expect(page.locator('#sb-messages')).to_contain_text('New operator reply')

def test_secure_business_mobile(page):
    page.set_viewport_size({'width':390,'height':844});tab(page,'Secure Business');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.locator('#sb-actor').select_option('customer');expect(page.locator('#sb-revoke')).to_be_disabled();page.locator('#sb-messages button').first.click();expect(page.locator('#sb-messages')).to_contain_text('Hi Studio North')

def test_embedded_demo_config(page):
    tab(page,'Embedded');page.locator('#em-toggle').click();expect(page.locator('#em-panel')).to_be_visible();page.locator('#em-theme').select_option('dark');page.locator('#em-label').fill('Contact our studio');expect(page.locator('#em-heading')).to_have_text('Contact our studio.');page.locator('#em-side').select_option('left');page.locator('#em-mode').select_option('business');assert 'data-workspace=' in page.locator('#em-code').input_value();page.locator('#em-open').click();expect(page.locator('#em-status')).to_contain_text('separate tab');page.locator('#em-close').click();expect(page.locator('#em-panel')).to_be_hidden()

def test_embedded_demo_rejects_bad_wallet(page):
    tab(page,'Embedded');page.locator('#em-wallet').fill('https://bad.example');expect(page.locator('#em-toggle')).to_be_disabled();assert page.locator('#em-code').input_value()==''

def test_service_directory_routes(page):
    tab(page,'All services')
    expect(page.locator('#services .service-group')).to_have_count(4)
    for link,target in [('Canary Wall','wall'),('Personal inbox','inbox'),('Embedded panel','embedded'),('Canary Business','business'),('Plans','plans')]:
        page.locator('#services').get_by_role('button',name=__import__('re').compile('^'+link)).click()
        expect(page.locator('#'+target)).to_be_visible()
        tab(page,'All services')

def test_service_directory_mobile(page):
    page.set_viewport_size({'width':375,'height':812});tab(page,'All services')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('#services .service-directory').evaluate('(el)=>getComputedStyle(el).gridTemplateColumns.split(" ").length')==1
    page.locator('#services').get_by_role('button',name=__import__('re').compile('^Help')).click()
    expect(page.locator('#help')).to_be_visible()

def test_wallet_security_revocation(page):
    tab(page,'All services');page.locator('#services').get_by_role('button',name=__import__('re').compile('^Wallet security')).click()
    expect(page.locator('#security-count')).to_have_text('3');expect(page.locator('#security-revoke')).to_be_disabled()
    page.locator('#security-confirm').check();page.locator('#security-revoke').click();expect(page.locator('#security-count')).to_have_text('0');expect(page.locator('#security-status')).to_contain_text('3 demo sessions revoked')
    page.locator('#security-connect').click();expect(page.locator('#security-count')).to_have_text('1')
    page.locator('#reset').click();tab(page,'Wallet security');expect(page.locator('#security-count')).to_have_text('3')

def test_wallet_security_mobile(page):
    page.set_viewport_size({'width':375,'height':812});tab(page,'Wallet security');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
