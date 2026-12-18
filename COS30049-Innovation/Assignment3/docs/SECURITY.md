# FraudLens security

How FraudLens protects its accounts, sessions and data, why each control was chosen, and which standard it follows. The code is in `backend/app/services/auth.py` (accounts, sessions, limits, security log), `backend/app/main.py` (security headers, cross-site check, which routes need a sign-in) and `backend/app/db.py` (all SQL). Every control below has a test in `backend/tests/test_api_auth.py` or, for the checks that run before sign-in (request size, API documentation, cookie name), `backend/tests/test_api_request_limits.py`.

Standards used: OWASP Application Security Verification Standard (ASVS) 4.0.3, OWASP Cheat Sheets (Password Storage, Session Management, Authentication, CSRF Prevention), OWASP Top 10 (2021), and NIST SP 800-63B (Digital Identity Guidelines, authentication).

---

## 1. What we protect and from whom

| Asset | Why it matters |
|---|---|
| Accounts and passwords | A stolen account can read and change every review, and an administrator account can create accounts |
| Sessions | A stolen session is as good as the password, without the guessing |
| Saved results and analyst notes | Decisions about payments; their integrity matters more than their secrecy (the datasets are public and anonymised) |
| The security log | Shows who did what; must not be erased or forged by a normal user |
| Model files | Loading a tampered model file runs code (pickle); they ship with the app and are never uploaded |

Attackers considered: someone on the internet guessing passwords, a malicious web page visited by a signed-in analyst (cross-site attacks), someone who steals a copy of the database, and an analyst trying to do an administrator's job.

### Threat model (STRIDE)

| Threat | Example | Controls |
|---|---|---|
| **S**poofing | Guessing or reusing a password; stealing a session | Strong password rules, slow hashing, guessing limits, HttpOnly cookies, session expiry (sections 2 to 4) |
| **T**ampering | Changing results through SQL injection or a forged request | Bound SQL parameters, server-side validation, SameSite cookie and Origin check (sections 6, 7) |
| **R**epudiation | "I never deleted that result" | Security log with who, what, when and address; results record who checked and reviewed them (section 8) |
| **I**nformation disclosure | Reading password hashes from a database copy; error pages leaking internals | Only hashes stored (passwords and session tokens); generic error messages; no secrets in the repository (sections 2, 9, 10) |
| **D**enial of service | Locking a real user out with wrong passwords; huge uploads | Limits counted per username and address, so an attacker elsewhere cannot lock a user out; upload size limits (sections 4, 7) |
| **E**levation of privilege | An analyst calling an admin endpoint | Role checked on the server for every request; protection is the default for new endpoints (section 5) |

---

## 2. Passwords

| Control | Choice | Standard |
|---|---|---|
| Hash function | **scrypt** (memory-hard: guessing needs memory as well as computing power, which slows graphics cards and custom chips) from Python's standard library | OWASP Password Storage: Argon2id, scrypt, bcrypt or PBKDF2 |
| Cost settings | N = 2^14, r = 8, p = 5: 16 MiB per check, about 0.2 s | OWASP's minimum settings for scrypt (one of its equivalent sets) |
| Salt | 16 random bytes per password (`secrets.token_bytes`) | Two equal passwords never share a hash; rainbow tables are useless |
| Storage format | `scrypt$N$r$p$salt$hash`, so the settings travel with each hash | A hash made with older, weaker settings is replaced at the next successful sign-in (`needs_rehash`) |
| Comparison | `hmac.compare_digest` (constant time) | Timing does not reveal how much of a hash matched |
| Length | **15 to 128 characters**, any characters including spaces and emoji | NIST SP 800-63B-4: at least 15 when the password is the only factor; at least 64 allowed |
| Composition | No "must contain a digit and a symbol" rules; no forced change every N days | NIST SP 800-63B: composition rules and forced expiry make passwords weaker in practice (predictable patterns) |
| Blocklist | Refuses common long passwords, repeated or sequential characters (`aaaa...`, `abcd...`, keyboard rows), the username or name, and the app's name | NIST SP 800-63B: check new passwords against common, expected or compromised values |
| Unicode | NFKC normalisation before hashing | NIST SP 800-63B; the same password typed on another keyboard still matches |
| Where it is checked | On the server, for every way a password is set (sign-up by an admin, own change, admin reset, the command-line script) | The front end only gives hints; it is never trusted |

Why scrypt and not bcrypt or Argon2id: bcrypt only uses the first 72 bytes of a password and is not memory-hard; Argon2id is OWASP's first choice but needs an extra compiled package, while scrypt is built into Python and is equally recommended when configured at these settings.

---

## 3. Sessions

| Control | Choice | Standard |
|---|---|---|
| Token | 256 random bits (`secrets.token_urlsafe(32)`), new at every sign-in | ASVS 3.2.2 (at least 64 bits of entropy); a new token per sign-in stops session fixation (ASVS 3.2.1) |
| Storage on the server | Only `SHA-256(token)`; a fast hash is enough because the token is random, not guessable like a password | A copy of the database holds no usable session |
| Where the browser keeps it | A cookie, never `localStorage` | Page scripts cannot read an `HttpOnly` cookie, so a cross-site scripting bug cannot steal the session |
| Cookie attributes | `HttpOnly`, `SameSite=Lax`, `Path=/`; over HTTPS also `Secure` and the `__Host-` prefix (`__Host-fraudlens_session`) | ASVS 3.4.1 to 3.4.5; `__Host-` makes the browser refuse the cookie unless it is Secure, host-only and path `/`, so a sibling subdomain cannot overwrite it. Over HTTPS the server reads only the `__Host-` cookie: a plain `fraudlens_session` cookie could have been planted by a sibling subdomain or over plain HTTP (for example to sign the victim into the attacker's account), so it is ignored |
| Idle limit | 8 hours without a request (`FRAUDLENS_SESSION_HOURS`) | ASVS 3.3.2 |
| Absolute limit | 24 hours after sign-in, even when used all the time (`FRAUDLENS_SESSION_MAX_HOURS`) | OWASP Session Management: both an idle and an absolute timeout |
| Ending sessions | Sign-out deletes the session on the server; a password change ends the user's other sessions; an admin deactivating an account or setting its password ends all of its sessions | ASVS 3.3.1, 3.3.3 |
| Transport | HTTPS in production with HSTS (`Strict-Transport-Security`, one year) when `FRAUDLENS_COOKIE_SECURE=on` | ASVS 9.1.1 |

---

## 4. Slowing down guessing

Failed sign-ins are recorded in PostgreSQL (`login_attempts`), so the limits hold across server processes and restarts. Within 15 minutes:

| Counted by | Limit | Stops |
|---|---|---|
| Username **and** address | 5 failures | Guessing one account from one place |
| Address | 20 failures | Password spraying: one common password tried against many usernames |
| Username | 50 failures | A distributed attack on one account from many addresses |

Above a limit the answer is HTTP 429 until the oldest counted failure is 15 minutes old. Counting the username together with the address first means an attacker elsewhere cannot lock a real user out with five wrong passwords (a lock-out denial of service); only the much higher per-username limit applies across addresses.

**No account enumeration:** a wrong username, a wrong password and a deactivated account all get the same 401 and the same message, and an unknown username still runs one scrypt check against a dummy hash, so response times do not reveal which usernames exist (ASVS 2.2.1, 3.2.x; OWASP Authentication Cheat Sheet).

Behind a reverse proxy, uvicorn must run with `--proxy-headers --forwarded-allow-ips=<proxy address>` so the address is the real client's, not the proxy's, and cannot be faked by a client header.

---

## 5. Who may do what (authorisation)

* **Secure by default.** `main.include_all_routers` adds the sign-in check to every router except health and sign-in (`PUBLIC_ROUTERS`). A new endpoint file is protected without anyone remembering to protect it.
* **Two roles.** Analysts check, review and export; administrators also manage accounts, read the security log and delete results. The role is read from the database on every request, so a change takes effect at once.
* **Checked on the server.** The front end hides the delete button and the admin panels from analysts for convenience only; the API refuses them with 403 either way, and each refusal is logged.
* **No self lock-out.** An administrator cannot remove their own admin role or deactivate themselves (409), so the app is never left without an administrator.
* **Shared queue by design.** Every signed-in analyst sees the team's results (one fraud team); there is no per-user data to protect from other users, so per-object ownership checks are not needed. Separate teams would need them.

---

## 6. Cross-site attacks

* **Cross-site request forgery (CSRF).** Two layers:
  1. The session cookie is `SameSite=Lax`, so the browser does not send it with a form, image or script request started by another site.
  2. `SecurityMiddleware` refuses (403 `cross_site_request`) any POST, PUT, PATCH or DELETE whose `Origin` header names a site other than the allowed front end or the API itself, including the `null` origin a sandboxed frame produces. Browsers always send `Origin` on such requests. (OWASP CSRF Prevention Cheat Sheet: SameSite cookies plus verifying the origin with standard headers.)
* **CORS.** Only the origins in `FRAUDLENS_CORS_ORIGINS` may read responses or send the cookie; the list is never `*` (a wildcard with credentials is rejected by browsers and would be unsafe).
* **Cross-site scripting (XSS).** React escapes every value it puts on the page; the code never uses `dangerouslySetInnerHTML`, `innerHTML` or `eval`. The API answers with `Content-Security-Policy: default-src 'none'` and `X-Content-Type-Options: nosniff`, so a JSON response can never be run as a page or a script. Production also serves the React files with a Content Security Policy (section 11).
* **Clickjacking.** `X-Frame-Options: DENY` and `frame-ancestors 'none'`.

---

## 7. Input handling and injection

* **SQL injection.** Every value reaches PostgreSQL as a bound parameter (psycopg `%s`); nothing typed by a user is put into SQL text. The only text built into a statement is a column name or sort direction from a fixed whitelist in `db.py`, a schema name that must match `^[a-z_][a-z0-9_]{0,62}$`, and a JSON key that is itself a bound parameter. A test sends `x' OR '1'='1` as a search and as a username.
* **Validation.** Every request body and query parameter is checked by a Pydantic model (types, lengths, allowed values, unknown fields refused); payment fields are checked against each dataset's schema; usernames are limited to letters, digits, `.`, `_` and `-`.
* **Request size.** FastAPI reads a request's body, and Starlette writes an uploaded file to a temporary file with no size limit, *before* the sign-in check runs. `BodySizeLimitMiddleware` (`main.py`) therefore refuses any body over 3 MB with 413 `request_too_large`: at once when `Content-Length` says so, otherwise as soon as the bytes received pass the limit. Without it, anyone could fill the server's memory or disk with one request without signing in.
* **Limits.** A CSV upload is at most 2 MB and 2,000 rows; notes at most 500 characters; passwords at most 128 characters (and requests at most 200), so a huge password cannot be used to make hashing slow.
* **Files.** Uploaded CSV files are parsed as text only, never saved or executed. Model files are never uploaded (A1 plan: loading untrusted pickles is code execution).

---

## 8. Security log and accountability

`audit_events` records: successful, failed and blocked sign-ins (with the reason for a failure: unknown username, wrong password, deactivated account), sign-outs, password changes and failed attempts, account creation and changes (which fields, never the password), refused admin actions and deleted results, each with the actor, the target, the time (UTC) and the network address. Administrators read it on the People page or at `GET /api/audit`.

The application only ever inserts into this table. Every saved result also records who checked it (`created_by`) and who saved the decision (`reviewed_by`).

Passwords and session tokens are never written to any log; a test signs in with a known password and checks both the application log and the security log for it.

---

## 9. Secrets and configuration

* The database password is only in `backend/.env` (ignored by git; `backend/.env.example` is the template) or the server's environment. It is never in the code, the repository or the README.
* `Settings` hides the database address from its printed form (`repr=False`), so it cannot leak into a log by accident.
* The app connects as its own PostgreSQL role (`fraudlens`), which owns only its database and is not a superuser (least privilege). In production the connection uses TLS (`sslmode=require` in the address).
* There is no default or built-in account: the first administrator is created with `scripts/create_user.py`, which reads the password without echo and never from the command line (where other programs and the shell history could see it).

---

## 10. Errors and data protection

* An unexpected error returns a generic 500 message; the details stay in the server log (ASVS 7.4.1).
* Responses carry `Cache-Control: no-store`, so results and account data are not kept in browser or proxy caches.
* The datasets are public research data, anonymised by their publishers; the app stores no customer names or card numbers. The only personal data is the team's usernames and display names.

---

## 11. Deployment requirements

The application controls above assume a production deployment like this:

* HTTPS only (Caddy obtains and renews the certificate), with `FRAUDLENS_COOKIE_SECURE=on`. This also turns off the interactive API documentation (`/docs`, `/redoc`, `/openapi.json`), so outsiders do not get a map of the API; `FRAUDLENS_API_DOCS=on` brings it back.
* Caddy also caps request bodies (`request_body { max_size 3MB }`), the same limit the API enforces itself.
* The React files served with `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'` (Plotly needs inline styles).
* PostgreSQL reachable only from the API, never from the internet; nightly encrypted backups.
* Dependencies pinned (`requirements.txt`, `package-lock.json`) and checked with `pip-audit` and `npm audit` in the release pipeline. Current state: `npm audit` reports four moderate findings in development-only tools (ESLint), none in the production build.

---

## 12. OWASP Top 10 (2021) at a glance

| Risk | How FraudLens addresses it |
|---|---|
| A01 Broken access control | Sign-in required by default; roles checked on the server; admin actions logged |
| A02 Cryptographic failures | scrypt with OWASP settings; only token hashes stored; HTTPS, HSTS, Secure cookies in production |
| A03 Injection | Bound SQL parameters and whitelists; React escaping; strict content types |
| A04 Insecure design | Threat model above; no self lock-out; lock-out resistant limits; template fallback when the chatbot fails |
| A05 Security misconfiguration | Security headers; no default accounts; explicit CORS list; secrets outside the repository |
| A06 Vulnerable components | Exact version pins; audit commands in the pipeline |
| A07 Identification and authentication failures | NIST password rules, guessing limits, no enumeration, session expiry and revocation |
| A08 Software and data integrity failures | Model files ship with the release and are never uploaded; images tagged by commit |
| A09 Logging and monitoring failures | Security log of every authentication and admin event; request log without payment values |
| A10 Server-side request forgery | The server never fetches an address supplied by a user (the chatbot's model downloads from a fixed, pinned source) |

---

## 13. Known limits (what we would add next)

| Not done | Why not yet | How |
|---|---|---|
| Second factor (TOTP or passkeys) | Scope; passwords alone are allowed by NIST at 15+ characters | `pyotp` TOTP with recovery codes, or WebAuthn passkeys |
| Checking passwords against breach lists | Needs internet access at sign-up | Have I Been Pwned range API (k-anonymity: only the first 5 hex characters of the SHA-1 leave the server) |
| Password reset by email | No mail server | Single-use, short-lived, hashed reset tokens |
| Tamper-evident security log | The database owner can still edit rows | Ship the log to write-once storage, or chain each entry's hash to the previous one |
| Alerts | Monitoring is not deployed | Alert on bursts of `sign_in_failed` or `forbidden` events |
| Per-request rate limits on the whole API | Only sign-in is limited | Limits in the reverse proxy (Caddy) per address |

---

## 14. Questions we expect, with short answers

* **How are passwords stored?** As scrypt hashes (N = 2^14, r = 8, p = 5, OWASP's minimum for scrypt), each with its own random 16-byte salt, compared in constant time. The plain password is never stored or logged.
* **Why not SHA-256 for passwords?** It is fast: a graphics card tries billions per second. scrypt is deliberately slow and needs 16 MiB of memory per guess, which makes large-scale guessing expensive.
* **Then why is SHA-256 fine for session tokens?** A token is 256 random bits, so there is nothing to guess; the hash only makes a stolen database copy useless.
* **What is a salt for, and is it secret?** It makes every hash unique, so precomputed tables and "same password, same hash" comparisons fail. It is not secret; it is stored next to the hash.
* **Why 15 characters and no special-character rule?** NIST SP 800-63B-4: length is what makes passwords strong; composition rules lead to `Password1!`-style patterns. We block common and guessable passwords instead.
* **What if you need stronger hashing later?** The settings are stored with each hash; raising them makes `needs_rehash` true and the hash is upgraded at the user's next sign-in, with no reset needed.
* **How do you stop brute force without letting attackers lock users out?** Three counters (username and address, address, username) in the database; the strict one is per username *and* address, so someone else cannot lock you out cheaply.
* **Can an attacker find out which usernames exist?** No: same status, same message and the same hashing time for a wrong username, a wrong password and a deactivated account.
* **Why a cookie and not a JWT in localStorage?** Scripts cannot read an HttpOnly cookie, so cross-site scripting cannot steal it; the server can revoke it instantly; and the live monitor's EventSource cannot send an Authorization header anyway.
* **Then how do you stop CSRF?** `SameSite=Lax` stops the browser sending the cookie with cross-site requests, and the server also refuses state-changing requests whose `Origin` is not ours.
* **What stops session fixation and hijacking?** A new random token at every sign-in, HttpOnly and Secure cookies, idle and absolute timeouts, and server-side revocation on sign-out, password change and deactivation.
* **How is SQL injection prevented?** Every value is a bound parameter; user text never becomes SQL text. Column names and sort orders come from whitelists.
* **What happens when an analyst calls an admin endpoint directly?** 403, logged as `forbidden` with their username and address. Hiding buttons in the page is only convenience.
* **Where are the secrets?** In `backend/.env` or the server environment, never in git. There are no default accounts.
* **What would you add for a real bank?** A second factor, breach-list checks, tamper-evident logs shipped off the server, alerting, and per-request rate limits at the proxy (section 13).
