# W1 delivery — account and portfolio flow

Date: 2026-12-07 (Asia/Shanghai). Status: accepted by product owner after
local manual review and default-portfolio deletion. No commit, push, release,
or np deployment was made in this stage.

## Objective and implementation

Reviewed the existing auth-flow worktree for private owner and visitor
portfolios. The branch already contained Cognito access-token validation,
account-keyed portfolio directories, visitor Demo initialization, portfolio
CRUD, visitor limits, and cleanup. W1 closed three correctness gaps:

1. Owner-created portfolios now maintain `holding_count` with holding writes,
   allowing deletion while they contain holdings. The legacy default portfolio
   can also be deleted after explicit confirmation; its count is reconciled
   during deletion. An account can have zero portfolios without automatic
   recreation.
2. First owner sign-in links existing default-portfolio metadata instead of
   failing a transaction that tries to recreate it.
3. Visitor cleanup retains `status=deleted` after removing data and the
   Cognito user. An unexpired access token therefore cannot initialize a new
   account with the same subject. A retry after partial cleanup is covered.

The portfolio delete API now gives a specific 409 message if the portfolio
has too many records for one DynamoDB transaction.
Home displays a Delete portfolio action beside New portfolio; its dialog
requires selecting a portfolio. Every portfolio page also offers direct
deletion. The Home button is absent when the account has no portfolios.

## Acceptance criteria and evidence

| Criterion | Evidence and status |
| --- | --- |
| Signed-in user accesses only their portfolios | Token and account-key tests pass; `owns()` uses `ACCOUNT#<sub>` for directory reads. Local code verified; live Cognito check deferred to W2. |
| Owner data remains accessible | Existing default metadata migration test passes; local owner API returned the two pre-existing portfolios. |
| Visitor gets a private Demo with two sample tickers | Transaction-shape and ownership tests pass; live visitor check deferred to W2. |
| Visitor limit: two portfolios, 20 tickers each | Atomic conditional transaction tests pass; live concurrent quota test deferred to W2. |
| Seven-day expiry and retryable cleanup | Expiry, race, deleted-state, and Cognito retry tests pass; scheduled np job check deferred to W2. |
| Local development still works | Local API CRUD smoke test passed against the dev table. |
| Secrets remain outside Git | No secret or credential file was edited or staged by W1. |

## Actual validation

| Command or check | Result |
| --- | --- |
| `cd backend && .venv/bin/pytest -q` | 43 passed |
| `python3 -m unittest discover -s infrastructure/aws/np/eks -p 'test_*.py'` | 7 passed |
| `cd frontend && npm run build` | Passed: TypeScript and Vite build |
| `git diff --check` | Passed |
| Local dev API temporary portfolio test | Create 201, rename 204, list 200, add holding 201, delete with holding 204 |
| Follow-up local portfolio list | Only the two pre-existing user portfolios remained |

After the user deleted the local default portfolio, a read-only DynamoDB check
found zero records in `PORTFOLIO#default`. The local owner account had one
remaining portfolio directory entry and `STATE.portfolio_count=1`. Its
metadata, holding count, owner, and holding markers were consistent.

The local holding creation used the configured Twelve Data lookup and one
temporary stock ticker. It did not alter the user's existing holdings. The
The user manually reviewed the local flow; a dedicated narrow-width screenshot
of the final delete controls was not captured. The approved visual references
remain in `docs/design-references/`.

## Files changed by W1

- `backend/app/repositories/holdings.py`, `backend/app/repositories/portfolios.py`,
  `backend/app/jobs/cleanup_visitors.py`
- `backend/app/api/holdings.py`, `backend/app/api/portfolios.py`
- `backend/tests/test_auth.py`, `backend/tests/test_visitor_cleanup.py`,
  `backend/tests/test_visitor_holding_limit.py`
- `frontend/src/App.tsx`, `frontend/src/styles.css`
- `documents/ARCHITECTURE.md`, `documents/CHANGELOG.md`, `PROGRESS.md`, and
  this report.

## Known limitations and manual acceptance

- DynamoDB allows at most 100 actions per transaction. A large owner-created
  portfolio with more than 48 holdings plus uniqueness markers must have some
  holdings removed before deletion. The API reports this explicitly.
- The frontend has no dedicated automated component or browser test runner.
  Build and API tests pass, but visual and keyboard checks need manual review.
- Cognito email signup, actual user isolation, scheduled visitor cleanup, and
  browser-to-EKS networking cannot be verified until W2 infrastructure exists.

For manual acceptance, run `./backend/run-local.sh` and `cd frontend && npm run
dev`, then open `http://127.0.0.1:5173/home/`. Create and rename a temporary
portfolio, add a ticker, delete that portfolio, and inspect loading, empty,
and API-error states at desktop and split-window widths. Confirm existing
portfolios and holdings remain unchanged. Report any issue before accepting
W1. W2 begins only after explicit approval.
