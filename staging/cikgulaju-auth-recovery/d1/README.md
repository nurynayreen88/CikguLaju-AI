# CikguLaju fallback storage proof
Isolated adapter, not a production service or migration. The Python HTTP proof uses local SQLite and is not yet connected to this adapter.

Initialize only in a new test binding. With Miniflare installed locally, run: REQUIRE_MINIFLARE=1 node --test store.test.mjs. Without it, Node SQLite verifies the same statements. All identities and rights in tests are fabricated.

Before cutover: seed immutable verified identities and confirm current entitlements; never import old passwords or hashes. Keep code issuance internal, prove one owner can receive a setup code and sign in. Integrate exact same-origin paths using server-only authentication for storage and rate limits. Verify the receipt and private archive backend separately. Do not announce customer recovery from fixture results.
