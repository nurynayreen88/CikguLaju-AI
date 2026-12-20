# Same-origin HTTP → private D1 broker (local integration only)

This test never connects to Supabase, to existing D1 data or to the live site. The browser-facing Flask routes and the internal broker run independently; Miniflare provides a disposable D1 binding over a real local HTTP connection. The internal broker accepts server calls only. No external setup, mail, or public account tools are exposed, and rights are explicit; knowing an email does not grant rights.

Run with Node 24, Python dependencies Flask and requests, and a compatible Miniflare package:
```
MINIFLARE_PACKAGE=/absolute/path/to/package.json node d1/run_web_fixture.mjs
```

Do not deploy the sample to the main service as-is. The next private test needs an isolated database/deployment, a high-entropy server-only broker secret, a trusted ingress or service binding, and fixed outbound broker origin. Confirm trusted proxy rules without trusting arbitrary forwarded IP headers, add edge throttling before expensive setup hashing, implement trusted one-time identity enrollment, verify owner account interactively, and reconcile existing paid rights. Do not export legacy passwords, set rights from self-declared roles, or bind this directly to an existing account table. Download, payments, and live deployment are not tested here.
