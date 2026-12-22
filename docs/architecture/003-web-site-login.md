# ADR 003: A login for the web site

- Status: Proposed
- Date: 2026-12-22

## Context

The web site has no login. Anyone on the network who can reach its port can
read every conversation, every prompt sent to the model, threat reports and
podcast summaries, and can start scheduled jobs.

The site is about to gain pages that change how ORIS works: its settings, its
scheduled jobs, and later its system prompts. Some settings are dangerous in
the wrong hands. Whoever can change the model server address or the API key
can send every ORIS prompt to a server of their choosing. So a login comes
first, before any editing page is built.

The site is plain HTTP today. A password sent over plain HTTP crosses the
network unencrypted, and so does the login cookie after it. Anyone who captures
either can log in. So the login also needs HTTPS.

## Decision

### Who logs in

One account with one password. Once logged in, a person can do everything.
Several accounts were rejected for now: ORIS shows the data of the account the
site runs as, so every account would see the same conversations, and separate
accounts would add nothing.

### What the login protects

The whole site. Nothing is shown until you log in, except the login page and
the first-visit setup page. Protecting only the editing pages was rejected. The
read-only pages already show private material, and every new page would need
its own decision about being open or closed, which is easy to get wrong.

One check runs in front of every request. A request without a valid login is
sent to the login page. A request for data, rather than for a page, is refused
with "401 Unauthorized" instead, so the page's own scripts can tell the
difference. Starlette's `AuthenticationMiddleware` with a per-route `requires`
marker was considered and rejected for the same reason as protecting only some
pages: it marks routes one at a time, and a route that is never marked stays
open.

### Setting and resetting the password

The password is set on a page the first time anyone visits. That page appears
only while no password exists. Once a password is set the page is gone, and it
cannot be used to replace the password.

The site runs all the time once installed. Until a password is set, anyone on
the network could set one, so the README tells you to set it straight after
installing.

A forgotten password is reset by running a command as the account the site runs
as. The command deletes the stored login, and the setup page returns. Changing
the password from inside the site, while logged in, can come later.

### How long a login lasts

30 days from logging in, on each device. A Log out button on every page ends
it sooner. The site is on a home network and encrypted, so logging in more
often would mostly guard against someone using an unlocked laptop, which the
laptop's own lock already covers.

### How it is built

- **Sessions** use Starlette's `SessionMiddleware`. It stores the login in a
  signed cookie that expires after 30 days, marked HTTPS-only. The cookie is
  only re-sent when the session changes, so the 30 days run from logging in,
  not from the last visit. This adds one direct dependency, `itsdangerous`,
  which the middleware requires for signing. Nothing ORIS installs today
  includes it.
- **The password** is stored as a scrypt hash, which is built into Python's
  standard library, so no hashing package is added.
- **The stored login** is the password hash plus the key that signs cookies. It
  lives in its own file under `~/.oris`, readable only by the account the site
  runs as. It is kept out of the coming settings file, because the settings
  page must never show or change it.
- **Logging out everywhere** happens on reset. Deleting the stored login also
  deletes the signing key, so every existing cookie stops working. The site
  keeps no list of logged-in devices, so one device cannot be logged out on
  its own. With one user that is enough.

A session table in ORIS's own database was rejected. It would allow logging out
one device, but it rebuilds what Starlette already provides. The browser's
built-in password prompt (HTTP Basic) was rejected because it has no proper
logout, no setup page and no lasting login.

### HTTPS

The site serves HTTPS itself. The web server ORIS already uses (uvicorn)
accepts a certificate and key directly, so nothing is placed in front of it.

The certificate comes from `mkcert`, which creates a private certificate
authority on the mini. Each device that opens the site installs that
authority's root certificate once, and after that the browser shows no
warning. The certificate must name every address the site is opened by, such
as the mini's `.local` name and its IP address. It is renewed every couple of
years. The certificate and key live under `~/.oris`, readable only by the
account the site runs as.

The site refuses to start without the certificate, and says which mkcert
commands make one. Starting on plain HTTP instead would send the first-visit
password unencrypted.

Let's Encrypt was rejected. On a network not reachable from the internet it
needs a domain you own, a DNS provider with an API, and an API token on the
mini that can change that domain's DNS. It also publishes the site's name in
public certificate logs. A self-signed certificate without mkcert was rejected
because every browser warns about it until it is accepted, which trains people
to click through security warnings.

### Not included

- No lockout after failed logins. Each guess is slowed by the password hash,
  there is one user, and the site is only on the home network. Add one only if
  it turns out to be needed.
- No changing the password from inside the site yet.

## Consequences

- Opening the site needs a one-time certificate setup on each device.
- A reinstall of the site, or a move to another machine, needs a new
  certificate that names the new machine.
- Every later editing page can assume the person is logged in, and builds on
  that rather than adding its own protection.
- The README's warning that the site has no login is replaced by the setup
  steps: make the certificate, install the site, set the password.
