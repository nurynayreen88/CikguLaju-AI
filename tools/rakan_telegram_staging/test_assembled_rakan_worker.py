"""Run the composed auth adapter tests; optionally check both exact deployed input files."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

from prepare_worker_candidates import auth, auth_module, checkout

CASES = r"""
import assert from 'node:assert/strict';
const t=__rakanTelegramBridge20261222;
const key='1'.repeat(64);
assert.equal(t.rakanTelegramReady({RAKAN_TELEGRAM_ENABLED:'1',RAKAN_TELEGRAM_ATTEST_KEY:key}),false);
const env={RAKAN_TELEGRAM_ENABLED:'1',RAKAN_TELEGRAM_ATTEST_KEY:key,RAKAN_PILOT_OWNER_ONLY:'1',
           RAKAN_PILOT_OWNER_SUBJECT:'123',RAKAN_PILOT_OWNER_EMAIL:'test@example.test'};
assert.equal(t.rakanTelegramReady(env),true);
assert.equal(t.pilotPolicy(env).email,'test@example.test');
assert.equal(t.pilotPolicy({...env,RAKAN_PILOT_OWNER_EMAIL:'fake name@example.test'}).email,'');
const request=new Request('https://example.test/rakan-telegram-claim',{
 method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},
 body:JSON.stringify({auth_date:0,proof:'x',state:'y',subject:'234'})});
assert.equal((await t.rakanTelegramHttp(request,env,(a,b)=>a===b)).status,403);
assert.equal(await t.rakanTelegramHttp(new Request('https://example.test/transisi'),env,()=>false),null);
console.log('6 assembled broker checks passed');
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auth-source", type=Path)
    parser.add_argument("--checkout-source", type=Path)
    options = parser.parse_args()
    if bool(options.auth_source) != bool(options.checkout_source):
        parser.error("Provide both source paths or neither.")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        path = root / "broker-assembled.mjs"
        path.write_text(auth_module() + CASES, encoding="utf-8")
        subprocess.run(["node", str(path)], check=True)
        if not options.auth_source:
            print("Full Worker sources not supplied; no deployed-source syntax check performed.")
            return
        for original_path, build, name in (
            (options.auth_source, auth, "auth"),
            (options.checkout_source, checkout, "checkout"),
        ):
            source = original_path.read_bytes()
            fn = root / (name + ".mjs")
            candidate = build(source.decode("utf-8")).encode("utf-8")
            fn.write_bytes(candidate)
            subprocess.run(["node", "--check", str(fn)], check=True)
            print(name, "input", hashlib.sha256(source).hexdigest(),
                  "candidate", hashlib.sha256(candidate).hexdigest())

if __name__ == "__main__":
    main()
