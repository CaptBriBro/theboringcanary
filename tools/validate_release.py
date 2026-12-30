#!/usr/bin/env python3
"""Local-only release checks. Run in a clean checkout, not a configured deployment."""
import argparse
import importlib.util
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

def test_counts(output):
    # Only count runner summaries, not incidental mentions of tests in tracebacks.
    pytest_summary=re.findall(r'^.*?((?:\d+ (?:passed|failed|skipped|errors?|deselected|xfailed|xpassed)(?:, )?)+) in [0-9.]+s.*$',output,re.M)
    if pytest_summary:
        return {word:int(n) for n,word in re.findall(r'(\d+) (passed|failed|skipped|errors?|deselected|xfailed|xpassed)',pytest_summary[-1])}
    if re.search(r'^# tests \d+$',output,re.M):
        names={'pass':'passed','fail':'failed','skipped':'skipped','cancelled':'cancelled','todo':'todo'}
        return {names[k]:int(n) for k,n in re.findall(r'^# (pass|fail|skipped|cancelled|todo) (\d+)$',output,re.M)}
    return {}

def check(name, command, cwd, env, timeout=180):
    print('Running: '+name,flush=True)
    try:
        result = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                                text=True, timeout=timeout, errors='replace')
        raw=result.stdout+'\n'+result.stderr
        output='\n'.join(raw.strip().splitlines()[-12:])
        counts=test_counts(raw)
        status='fail' if result.returncode else ('partial' if any(counts.get(k,0) for k in ('skipped','deselected','xfailed','xpassed','cancelled','todo')) else 'pass')
        return {'check':name,'status':status,'returncode':result.returncode,'counts':counts,'detail':output}
    except subprocess.TimeoutExpired:
        return blocked(name,f'Timed out after {timeout} seconds; no completed result counted')
    except OSError as exc:
        return blocked(name,type(exc).__name__)

def blocked(name, detail):
    return {'check': name, 'status': 'blocked', 'detail': detail}

def isolated_env(temp):
    # Never inherit provider credentials, URLs, wallet settings or live payment flags.
    env = {k: os.environ[k] for k in ('PATH','HOME','USERPROFILE','SYSTEMROOT','WINDIR','LANG','LC_ALL',
            'PLAYWRIGHT_BROWSERS_PATH','CHROMIUM_PATH','LD_LIBRARY_PATH') if k in os.environ}
    env.update(ENVIRONMENT='development', DATABASE_URL='sqlite:///'+str(Path(temp)/'validation.db'),
               PAYMENTS_ENABLED='false', PAYMENT_LIVE_APPROVED='false', EVM_CHAIN_ID='84532',
               CREDIT_SHOP_ENABLED='false', SAAS_CHECKOUT_ENABLED='false', SAAS_LIMITS_ENABLED='false',
               OFFLINE_MAIL_EXPERIMENTAL='false', BUSINESS_MAIL_EXPERIMENTAL='false',
               RPC_URL='', OPENAI_API_KEY='', IMAGE_MODEL='', ADMIN_WALLET='', REDIS_URL='',
               GROWTH_ANALYTICS_ENABLED='false', STORAGE_BACKEND='local',
               STORAGE_LOCAL_DIR=str(Path(temp)/'media'), VITE_API_URL='/api',
               PUBLIC_SITE_URL='http://127.0.0.1:4173', INTERNAL_API_URL='http://127.0.0.1:8001',
               VITE_GROWTH_ANALYTICS_ENABLED='false', PYTHONDONTWRITEBYTECODE='1')
    return env

def validate():
    for directory in (ROOT,ROOT/'backend',ROOT/'frontend'):
        if any(f.is_file() and not f.name.endswith('.example') for f in directory.glob('.env*')):
            raise SystemExit('Use a clean checkout without local .env files for this validation.')
    results=[]
    with tempfile.TemporaryDirectory(prefix='canary-validation-') as tmp:
        env=isolated_env(tmp)
        backend=ROOT/'backend'; frontend=ROOT/'frontend'
        results.append(check('Staging operator CLI unit tests',[sys.executable,'-m','pytest','-q','tools/test_staging.py','tools/test_validate_release.py','tools/test_recovery.py'],ROOT,env))
        results.append(check('Backend local regression',[sys.executable,'-m','pytest','-q','--ignore=tests/test_api.py'],backend,env))
        missing=[str(p.relative_to(ROOT)) for p in (frontend/'package-lock.json',backend/'requirements.lock.txt') if not p.is_file()]
        if missing: results.append(blocked('Production dependency lockfiles','Missing: '+', '.join(missing)))
        else: results.append(blocked('Production dependency lockfiles','Present; strict Docker build and audit still required'))
        absent=[m for m in ('eth_account','web3') if importlib.util.find_spec(m) is None]
        if absent:
            results.append(blocked('Backend HTTP integration','Missing: '+', '.join(absent)))
        else:
            results.append(check('Backend HTTP integration',[sys.executable,'-m','pytest','-q','tests/test_api.py'],backend,env))
        if shutil.which('npm'):
            results.append(check('Frontend unit tests (all suites)',['npm','run','test:unit'],frontend,env))
        else:
            results.append(blocked('Frontend unit tests','npm is unavailable'))
        if shutil.which('node'):
            results.append(check('Framework launcher URL tests',['node','--test','integrations/frameworks/test.mjs'],ROOT,env))
        binaries=frontend/'node_modules'/'.bin'
        for task,tool in [('check','svelte-check'),('build','vite')]:
            if not (binaries/tool).exists():
                results.append(blocked('SvelteKit '+task,'Local npm dependencies unavailable'))
            else:
                results.append(check('SvelteKit '+task,['npm','run',task],frontend,env))
        results.append(check('Widget DOM browser tests',[sys.executable,'-m','pytest','-q','demo/test_widget.py','demo/test_connect_widget.py','demo/test_embedded_widget.py'],ROOT,env))
        if shutil.which('php'):
            results.append(check('WordPress PHP lint',['php','-l','integrations/wordpress/canary-connect/canary-connect.php'],ROOT,env))
            results.append(check('WordPress isolated helpers',['php','integrations/wordpress/test_helpers.php'],ROOT,env))
        else: results.append(blocked('WordPress PHP checks','PHP unavailable'))
        results.append(check('Offline design lab browser flows',[sys.executable,'-m','pytest','-q','demo/test_demo.py'],ROOT,env,timeout=300))
    for name in ('Docker staging build and HTTPS smoke','Playwright application end-to-end','PostgreSQL and Redis integration','MetaMask browser flow',
                 'Base Sepolia payment and refund','OpenAI usage and cost reconciliation','S3/MinIO and backup restore',
                 'Independent security and crypto audit','Legal and tax approval'):
        results.append(blocked(name,'Separate staging or human review required; not run by this local validator'))
    return {'version':(ROOT/'VERSION').read_text().strip(),'generated_utc':datetime.now(timezone.utc).isoformat(),
            'production_approved':False,'scope':'Local checks only; skipped service tests do not imply readiness',
            'checks':results}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Write JSON report to this path')
    args=parser.parse_args();report=validate()
    if args.output: args.output.write_text(json.dumps(report,indent=2)+'\n')
    for item in report['checks']: print(f"{item['status'].upper():8} {item['check']}")
    print('Not a production approval.')
    return 1 if any(x['status']=='fail' for x in report['checks']) else 2 if any(x['status'] in ('blocked','partial') for x in report['checks']) else 0

if __name__=='__main__': raise SystemExit(main())
