import { test, expect, type Browser, type Page } from '@playwright/test';
import { Wallet, getBytes } from 'ethers';
// Public test keys; never fund them. Signatures are genuine but transactions are not.
const alice=new Wallet('0x'+'01'.padStart(64,'0'));
const bob=new Wallet('0x'+'02'.padStart(64,'0'));
const admin=new Wallet('0x'+'03'.padStart(64,'0'));
const API='http://127.0.0.1:8001';
const TX='0x'+'aa'.repeat(32);
async function openWallet(browser:Browser, signer:Wallet, path:string){
  const context=await browser.newContext();
  const page=await context.newPage();
  await page.exposeFunction('testSign', (hex:string)=>signer.signMessage(getBytes(hex)));
  await page.addInitScript(({address})=>{
    const listeners=new Map<string,Set<(...args:any[])=>void>>();
    Object.defineProperty(window,'fixtureDisconnect',{value:()=>{for(const fn of listeners.get('disconnect')||[])fn()}});
    Object.defineProperty(window,'ethereum',{value:{isMetaMask:true,
      on:(e:string,fn:(...args:any[])=>void)=>{if(!listeners.has(e))listeners.set(e,new Set());listeners.get(e)!.add(fn)},
      removeListener:(e:string,fn:(...args:any[])=>void)=>listeners.get(e)?.delete(fn),
      request:async ({method,params=[]}:{method:string,params?:string[]})=>{
        if(method==='eth_chainId')return '0x14a34';
        if(method==='eth_accounts'||method==='eth_requestAccounts')return [address];
        if(method==='personal_sign'){
          if(params[1]?.toLowerCase()!==address.toLowerCase())throw Error('Wrong fixture wallet');
          return (window as any).testSign(params[0]);
        }
        throw Error('Fixture refuses RPC method '+method);
      }
    }});
  },{address:signer.address});
  await page.goto(path);
  await page.getByRole('button',{name:'Connect MetaMask'}).click();
  await expect(page.getByRole('button',{name:/Disconnect/})).toBeVisible();
  return {context,page};
}
async function loginRequest(page:Page,signer:Wallet){
  const c=await page.request.post(API+'/auth/challenge',{data:{wallet:signer.address}});
  expect(c.ok()).toBeTruthy(); const challenge=await c.json();
  const body={nonce:challenge.nonce,signature:await signer.signMessage(challenge.message)};
  const r=await page.request.post(API+'/auth/verify',{data:body});expect(r.ok()).toBeTruthy();
  const replay=await page.request.post(API+'/auth/verify',{data:body});expect(replay.status()).toBe(401);
  return {Authorization:'Bearer '+(await r.json()).token};
}
test('public pages, locale and protected endpoints',async({page,request})=>{
  await page.goto('/en'); await expect(page.locator('html')).toHaveAttribute('lang','en');
  await page.goto('/it'); await expect(page.locator('html')).toHaveAttribute('lang','it');
  await page.goto('/wall');await expect(page.getByRole('heading',{name:'The Million Canary Wall'})).toBeVisible();
  const sitemap=await request.get('/sitemap.xml');expect(sitemap.ok()).toBeTruthy();expect(await sitemap.text()).not.toContain('/admin');
  await page.goto('/admin');await expect(page.getByText('Administrator access required.')).toBeVisible();
  expect((await request.get(API+'/admin/settings')).status()).toBe(401);
  const headers=await loginRequest(page,bob);
  expect((await request.get(API+'/admin/settings',{headers})).status()).toBe(403);
  expect((await request.post(API+'/auth/logout',{headers})).status()).toBe(204);
  expect((await request.get(API+'/me',{headers})).status()).toBe(401);
});
test('quote, reservation, synthetic settlement, private draft, moderation and sharing',async({browser,request})=>{
  const a=await openWallet(browser,alice,'/wall');const operator=await openWallet(browser,admin,'/admin');
  try{
    const p=a.page;
    await p.getByRole('button',{name:'Get quote'}).click();await expect(p.locator('strong').filter({hasText:'USDC'})).toBeVisible();
    await p.getByRole('button',{name:'10 × 10',exact:true}).click();
    await expect(p.getByRole('button',{name:'Reserve',exact:true})).toBeDisabled();
    await expect(p.locator('strong').filter({hasText:'USDC'})).toHaveCount(0);
    await p.getByRole('button',{name:'20 × 20',exact:true}).click();
    await p.getByRole('button',{name:'Get quote'}).click();
    await expect(p.locator('strong').filter({hasText:'USDC'})).toBeVisible();
    await p.getByRole('button',{name:'Reserve',exact:true}).click();await expect(p.getByRole('heading',{name:'Crypto checkout'})).toBeVisible();
    // Never call a wallet's transfer method: inject a synthetic hash into the actual UI.
    await p.getByLabel('Transaction hash').fill(TX);
    await p.getByRole('button',{name:'Verify existing payment'}).click();
    await expect(p.getByText('Payment verified. Space and AI credits unlocked.')).toBeVisible();
    await p.getByRole('link',{name:'Open AI Artwork Studio'}).first().click();
    await expect(p.getByLabel('Purchased space').locator('option')).toHaveCount(2);
    await expect(p.getByLabel('Purchased space').locator('option')).toHaveCount(2);
    await p.getByLabel('Purchased space').selectOption({index:1});
    await p.getByLabel('Prompt').fill('Test canary');await p.getByLabel('Title',{exact:true}).fill('Fixture Canary');
    await p.getByLabel('Social caption').fill('An example for staging');
    const generation=p.waitForResponse(r=>r.url().includes('/generate')&&r.request().method()==='POST');
    await p.getByRole('button',{name:/Generate variant/}).click();const g=await generation;expect(g.ok()).toBeTruthy();const job=await g.json();expect(job.id).toBeTruthy();
    await expect(p.getByRole('button',{name:'Submit for review'})).toBeVisible({timeout:30000});
    const headers=await loginRequest(p,alice);
    const jr=await p.request.get(API+'/studio/jobs/'+job.id,{headers});expect(jr.ok()).toBeTruthy();const {artwork_id:id}=await jr.json();
    expect((await request.get(API+'/art/'+id+'/image')).status()).toBe(404);
    await p.getByRole('button',{name:'Submit for review'}).click();await expect(p.getByText('review ·', {exact:false})).toBeVisible();
    await operator.page.getByRole('button',{name:/Moderation/}).click();
    await operator.page.getByRole('button',{name:'Refresh dashboard'}).click();
    const review=operator.page.locator('article').filter({has:operator.page.getByRole('heading',{name:'Fixture Canary'})});
    await review.getByRole('button',{name:'Approve'}).click();
    await expect(review).toHaveCount(0);
    await p.goto('/art/'+id);await expect(p.getByRole('heading',{name:'Fixture Canary'})).toBeVisible();
    await expect(p.locator('meta[property="og:image"]')).toHaveAttribute('content',/\/media\/card$/);
    await expect(p.getByRole('link',{name:'X',exact:true})).toHaveAttribute('href',/intent\/tweet/);
    expect((await request.get('/art/'+id+'/media/card')).ok()).toBeTruthy();
    expect(await (await request.get('/sitemap.xml')).text()).toContain('/art/'+id);
  }finally{await a.context.close();await operator.context.close()}
});
test('deferred message, real browser encryption, contacts, and recipient deletion',async({browser})=>{
  const a=await openWallet(browser,alice,'/inbox');let b:Awaited<ReturnType<typeof openWallet>>|undefined;
  try{
    const p=a.page;
    await p.getByRole('button',{name:/Activate encryption/}).click();await expect(p.getByText(/Encryption active/)).toBeVisible();
    await p.getByRole('button',{name:/Address book/}).click();
    await p.getByLabel('Wallet address').fill(bob.address);
    await p.getByLabel('Alias').fill('Bob');await p.getByRole('button',{name:'Save recipient'}).click();
    await expect(p.getByRole('button',{name:'Bob',exact:true})).toBeVisible();await p.getByRole('button',{name:'Bob',exact:true}).click();
    await p.getByLabel('Plain text').fill('A private staging canary 🐤');await p.getByRole('checkbox',{name:/Allow deferred/}).check();
    await p.getByRole('button',{name:'Encrypt & send'}).click();await expect(p.getByText(/Message queued/)).toBeVisible();
    b=await openWallet(browser,bob,'/inbox');
    await b.page.getByRole('button',{name:/Pending delivery/}).click();
    await expect(b.page.getByText('Encrypted message awaiting sender delivery. No content is available yet.')).toBeVisible();
    await b.page.getByRole('button',{name:/Activate encryption/}).click();await expect(b.page.getByText(/Encryption active/)).toBeVisible();
    await p.getByRole('button',{name:/Activate encryption/}).click();await expect(p.getByText(/1 queued messages delivered/)).toBeVisible();
    await b.page.getByRole('button',{name:/Conversations/}).click();
    const conversation=b.page.locator('.conversation-center');
    await expect(conversation.getByRole('status')).toHaveText('1 unread message');
    await conversation.getByRole('button',{name:/1 unread/}).click();
    await conversation.getByRole('button',{name:'Decrypt',exact:true}).click();
    await expect(conversation.getByText('A private staging canary 🐤')).toBeVisible();
    await expect(conversation.getByRole('status')).toHaveText('0 unread messages');
    await b.page.getByRole('button',{name:/Messages/}).click();await b.page.getByRole('button',{name:'Refresh inbox'}).click();await b.page.getByRole('button',{name:'Decrypt',exact:true}).click();
    await expect(b.page.getByText('A private staging canary 🐤')).toBeVisible();
    await b.page.getByRole('checkbox',{name:'Select message'}).check();b.page.once('dialog',d=>d.accept());
    await b.page.getByRole('button',{name:'Delete selected'}).click();await expect(b.page.getByText('No messages.',{exact:true})).toBeVisible();
    await p.getByRole('button',{name:/Messages/}).click();await p.getByRole('button',{name:'Sent',exact:true}).click();await p.getByRole('button',{name:'Decrypt',exact:true}).click();
    await expect(p.getByText('A private staging canary 🐤')).toBeVisible();
  }finally{await a.context.close();await b?.context.close()}
});

test('account disconnect clears private view state',async({browser})=>{
  const a=await openWallet(browser,admin,'/admin');
  try{
    await a.page.getByRole('button',{name:/Wallets & quotas/}).click();
    await expect(a.page.getByRole('heading',{name:'Global quotas & pricing'})).toBeVisible();
    await a.page.evaluate(()=> (window as any).fixtureDisconnect());
    await expect(a.page.getByText('Administrator access required.')).toBeVisible();
    await a.page.getByRole('button',{name:'Connect MetaMask'}).click();
    await expect(a.page.getByRole('button',{name:/Disconnect/})).toBeVisible();
    await expect(a.page.getByRole('heading',{name:'Global quotas & pricing'})).toHaveCount(0);
  }finally{await a.context.close()}
});

test('external messenger requires wallet login and preserves explicit recipient',async({browser,page,request})=>{
  const path='/messenger?to='+bob.address;
  await page.goto(path);await expect(page.getByText('Connect your wallet.',{exact:true})).toBeVisible();
  const res=await request.get(path);expect(res.headers()['x-frame-options']).toBe('DENY');expect(res.headers()['cache-control']).toBe('no-store');
  const a=await openWallet(browser,alice,path);
  try{await expect(a.page.getByLabel('Recipient wallet')).toHaveValue(bob.address.toLowerCase());await expect(a.page.getByRole('button',{name:'Encrypt & send'})).toBeDisabled();}finally{await a.context.close()}
  await page.goto('/messenger?to=invalid');await expect(page.getByRole('heading',{name:'Invalid recipient.'})).toBeVisible();
  await page.goto('/developers');await expect(page.getByRole('button',{name:'Copy HTML'})).toBeDisabled();await page.getByLabel('Public recipient wallet').fill(bob.address);await expect(page.getByRole('button',{name:'Copy HTML'})).toBeEnabled();
});
