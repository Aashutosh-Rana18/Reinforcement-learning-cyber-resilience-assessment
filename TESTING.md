# Verification plan

Baseline af85a58. Write the case first and count each collected pytest case separately from these grouped checks. All application traffic stays local. A blocked case is outside the executable suite. See README for prerequisites.

ID | Feature | Type | Preconditions | Steps | Input | Expected result | Actual result | Pass/Fail
---|---|---|---|---|---|---|---|---
01 | GET / and /health | Integration | Empty SQLite directory | Start API twice and inspect status | No config | Records mode, health and version agree, schema initialized once | Pending | Pending
02 | POST /api/auth/register | Integration | Clean DB | Register, repeat with different case and spaces | Valid email, Unicode password | One account and enrollment key, duplicate 409, password hashed | Pending | Pending
03 | Registration boundaries | Unit/API | Client | Submit empty, short, long, object, null, list, oversized and malformed input | 11/12/256/257 character passwords and 16 KiB body limit | Valid limits accepted, invalid 4xx JSON | Pending | Pending
04 | POST /api/auth/login | Integration | Registered account | Wrong password, missing user, then correct login | Email and password | 401 or challenge only, no exposed OTP | Pending | Pending
05 | POST /api/auth/verify-otp | Integration | Active challenge | Wrong, expired, correct, replay, repeated guesses | Authenticator codes | Bounded attempts, expiring challenge, single use | Pending | Pending
06 | JWT and POST /api/auth/logout | Integration | Signed in | Omit, corrupt, expire, revoke and retry token | Authorization header | Only active signed sessions accepted | Pending | Pending
07 | POST and GET /api/attacks | Integration | Two users | Save, list, paginate and reopen database | Unicode label, duplicates, limits 0/1/100/101, wrong type | Persist distinct private records and reject invalid limits | Pending | Pending
08 | GET and DELETE /api/attacks/{id} | Integration | Two users | Read, archive, repeat, request other or missing ID | Owned and unknown IDs | Stable archive, 404 across accounts | Pending | Pending
09 | GET /api/attacks/{id}/metrics and /vulnerabilities | Integration | Two users | Check each before and after save | Owned, foreign, absent IDs | Distinguish unavailable data from a measured zero | Pending | Pending
10 | GET /api/analytics/payload-effectiveness and POST /api/real/assess | Integration | Active session | Inspect empty analytics and unavailable action | Empty body | No fictitious metrics, no job launched | Pending | Pending
11 | Socket.IO | Integration | Test client | Connect, ping, create record, disconnect | Local client | Status/pong only, no record broadcast | Pending | Pending
12 | Input safety | Integration | Private records | Round trip special text and URL-like labels | Markup, quotes, shell metacharacters, relative paths | Literal data only, no processes, file writes or requests from label | Pending | Pending
13 | Concurrency and performance | Integration | Empty DB | Race duplicate signup, parallel reads | Same identity, health burst | One winner, all reads healthy within budget | Pending | Pending
14 | DB failure | Integration | Inaccessible path | Request health | Directory as DB | JSON 503, no path disclosure | Pending | Pending
15 | React /login | Browser | Built UI | Validate, register, sign in, back, verify | Disposable account and TOTP | Enrollment shown once, dashboard loads | Pending | Pending
16 | React / and /attacks | Browser | Session | Navigate, save, refresh, archive, logout | Mobile and desktop widths, markup label | Data persists, escaped text, no overflow or unexpected console errors | Pending | Pending
17 | Network and expiry | Browser | Signed in | Simulate failed fetch and 401 | Local intercepted response | Visible error or return to login | Pending | Pending
18 | Streamlit dashboard | Component | AppTest | Load and refresh with success, timeout, error | Controlled health responses | Correct service status without fabricated progress | Pending | Pending
19 | Existing five tests | Unit | CPU, no targets | Run unchanged suite | Synthetic tensors and constants | Registry, settings, construction, action range and output shape pass | Pending | Pending
20 | Offline ML checks | Unit | CPU | Repeat seeded generic tensor computation, optimize and reload temporary weights | Synthetic numeric inputs only | Reproducible values, finite loss and matching saved parameters | Pending | Pending
21 | Local data helpers | Unit | Temp directory | Save and read, missing and invalid files, logger, plot | JSON and numeric series | Round trip, explicit errors and image file | Pending | Pending
22 | Dependency and source review | Audit | Installed isolated dependencies | pip check, pip-audit, npm audit, inspect history | Resolved dependencies and tracked blobs | No known critical advisories or fixed runtime keys | Pending | Pending
23 | Clean installation | End to end | New clone | Follow README and run suite | Empty data and fresh dependencies | Local services start and suite passes | Pending | Pending
24 | Live environment and RL | Safety boundary | External tool execution | Inventory only | Reset/step, action and observation bounds, reward, training, policy evaluation | Independent runtime verification | Environment coupled to live offensive tooling. No training or live assessment performed | BLOCKED
25 | Legacy CLI and tool adapters | Safety boundary | External tool execution | Inventory only | --target, --explicit-auth, --train, --episodes, --max-steps, --model, --api, --dashboard | Verify legacy runtime | Live tooling and dispatch paths excluded from execution | BLOCKED
26 | Historical deployment | Deployment | External access | Review manifests | Render and old training image | Verify hosted services | No external deployment or offensive image build performed | BLOCKED

No administrative role, email delivery service or quantitative benchmark exists in this snapshot. Role checks, mail delivery and metric reproduction therefore have no applicable reference. Record deletion means archive under the original stop contract. No background worker or external database is required for the records app. The legacy environment, tool wrappers, state builder, bridge, training loop, target and wordlist utilities are covered only by the inventory in 24–25.
