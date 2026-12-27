# Local handoff for Memos

Read CLOUD.md and docs/design/link-excerpts.md. The native feature is implemented in internal/linkmeta, the Go gateway and the web client. The separate Chromium fixture change is also in usememos/memos#6931. Keep that change and context-lab out of the feature PR.

From the checkout with repository dependencies installed, use a disposable instance.

~~~sh
DRIVER=sqlite go test -race ./...
(cd web && pnpm lint && pnpm test --maxWorkers=3 --testTimeout=60000 && pnpm build && pnpm exec playwright install chromium --only-shell && GOFLAGS=-race pnpm exec playwright test --config tests/offline/playwright.config.ts)
python3 context-lab/memos-e2e.py
python3 context-lab/memos-preflight.py
~~~

The first script passed with Chromium, Go and SQLite on ports 3095 and 3096. DNS and external HTTP are simulated. The second checks native access to the public CERN History page without using credits. Cloud could not connect directly. No paid run was completed.

For a live run use a fresh, loopback-only server without the overlay. Follow the design document with MEMOS_CONTEXT_API_KEY injected only into the server and MEMOS_CONTEXT_PUBLIC_URLS restricted to the approved page. Verify eligibility, cancellation, exactly one confirmed lookup, editable text, unchanged memo and absence of private data from the outbound request. Obtain permission for the destination and budget before spending credits.
