# ORIS implementation history

This file preserves the detailed implementation record: a summary of the
July 29, 2026 project snapshot, then dated milestone entries running from
August 8 onward. Everything here is a record of work already done. Any
reference to "next" work is historical and is not the active to-do list.

See [implementation-plan.md](implementation-plan.md) for current work and open
questions.

## 2026-12-27 — Scheduled jobs get their own page

The JSON text box on the Settings page lasted a day. Ryan asked for a page with
each job as its own section, and a cron box that shows when the job will next
run. The new Schedules page does that, on two tabs: Research jobs, for Web
Research and Community Research, and Podcast jobs. One tab with fields per kind
was offered; Ryan chose two, because researching the web and transcribing
podcasts are different patterns. The text box is gone, so jobs are edited in
one place.

The page saves through the existing Settings save, so the checks and the file
write are the ones every other setting uses, and a problem is placed beside
the field it names. The one new endpoint works out the next three run times
for a cron in the schedule's time zone, or says why it cannot.

A job's ID is fixed once saved. Run history is filed under it, so a rename would
leave the old reports under a name no job has. Renaming is delete and add.

Community Research keeps a list of terms rather than a prompt. Web Research
plans its own searches from a prompt, but Community Research sends what it is
given to Net-Razor as the search itself. A prompt would need an extra model call
per term, as chat's router makes, and would give less control over what is
searched. Ryan kept terms.

## 2026-12-27 — A daily Community Research job over a list of terms

A third kind of scheduled job, `community_research`, takes a list of terms and
writes one report with a section per term. Each term is its own Community
Research run, because one busy subject crowds the others out of a shared call,
which is what the podcast work found.

Each item is reported once per term. The search still looks back 7 days,
because a 1-day window starved Hacker News on niche topics when it was tried in
August. So without a memory, a daily run would show each item for up to a
week. Repeats were rejected, and so was a 1-day window. ORIS now records each
reported item, as the term plus the item's link, in the same store that
remembers podcast episodes. Items already recorded are dropped before any
model call, so on later runs only new items cost anything. Every returned item
is recorded, relevant or not, so off-topic posts are not re-judged daily. The
record is written last, after the report and the archive row, so a crash
brings items back rather than hiding them.

A term with nothing new says so, naming how many items were already reported.
A term that fails gets a section saying why, and the other terms still run.
Its items are not recorded, so they return next time. The run fails only when
every term did. `/community` in chat is unchanged and remembers nothing.

Not yet measured: how long a later run takes once most items are remembered.
The first run costs about 6 minutes per term, as `/community` does.

## 2026-12-27 — Reading summaries aloud was dropped

The plan held an item for turning podcast catch-ups and reports into audio.
Ryan decided he does not want it, so it was removed before any design work.
Nothing was built.

## 2026-12-26 — System prompts are edited on the web site

This finishes "Configure ORIS from the web site". A new Prompts page shows all
13 system prompts and changes them. The shipped text files stay the defaults.
An edit is stored in the `prompts` section of `settings.json`, so a `git pull`
never overwrites it. Only prompts that differ from the shipped text are kept:
saving the shipped text removes the entry, which is all **Reset to default**
needs. See ADR 005.

Ryan chose all 13 over only the prompts that shape prose. Five of them make a
decision the code acts on: routing, search planning, source selection, and the
Local Knowledge and Threat Intel planners. The page warns beside those five,
because a wording change there misroutes work and the failure shows up
somewhere else. The design first counted seven. That was wrong: the podcast
merge and the conversation title write prose, not a decision.

Each prompt used to be read once into a module constant. It is now looked up
by name each time it is used: the edit if there is one, otherwise the shipped
file. The edits are installed at startup, where every service already loads
its settings. Tests never install them, so they always run against the shipped
prompts. Two alternatives were rejected. Passing prompts through every graph
factory meant changing ten modules for the same result. Having the loader read
`settings.json` itself would let a developer's own edits change test results.

An edited prompt no longer follows improvements to its shipped version. The
"edited" marker makes that visible. Detecting that the shipped version has
changed since the edit was left out until it is actually needed.

## 2026-12-26 — Scheduled jobs are edited on the Settings page

The jobs moved from `~/.oris/schedules.toml` into the `schedule` section of
`~/.oris/settings.json`. The Settings page edits that section as JSON in one
text box, and the same Save and **Restart now** apply to it. Nothing reads
`schedules.toml` any more. `oris-settings import-schedule` moves an existing
one in and deletes it, and the example jobs are now in `settings.example.json`.

The text box was Ryan's choice over a form for each kind of job, to see how it
works in practice first. A form is harder to get wrong, but it needs new code
for every new kind of job. A fallback that read `schedules.toml` when the
section was missing was rejected: it would be permanent code for a one-time
move, and it would leave a second file lying around that looked like it still
mattered.

A cron is now checked when the job is saved. Before, the schedule only required
a non-empty string, so a typo loaded fine and failed when the scheduler next
started, overnight and with nobody watching. A problem in the box names where
it is, such as `jobs → 1 → podcast_catch_up → cron`. A cron that reads
correctly but never fires, such as one for 30 February, still gets through,
and the Schedules page and `/schedule` name it on its own row.

The scheduler, the Schedules page and its Run now button all use the jobs the
process started with. The page used to re-read the file on every visit. Under
the new rule it would have shown saved jobs the scheduler was not yet running.
The scheduler's `--schedule-file` option and `orisctl`'s check that a schedule
file exists are gone. A new installation simply has no jobs, and the page says
so.

Writing the import's test found one real bug before it shipped. Every save
writes the whole settings file, including an empty schedule, so "the file
already has a schedule" was always true. The import now refuses only when the
file already holds jobs.

## 2026-12-26 — One settings file, edited from the web site

ORIS's settings lived in `~/.oris/.env`, and changing one meant a terminal on
the ORIS machine, an editor, and remembering which services to restart. They
now live in `~/.oris/settings.json`, which the new Settings page reads and
writes. The jobs stay in `~/.oris/schedules.toml` until the schedule editor
moves them.

The file is the only source. Environment variables no longer override it,
because then the page could show one value while ORIS used another. That left
`pydantic-settings` with nothing to do, so it was removed: plain Pydantic
validation reads the file, and a misspelt setting is now refused rather than
silently ignored. One environment check stayed. `LANGSMITH_TRACING=true` still
stops startup, because the LangSmith library reads that variable itself and
the file cannot override it.

`oris-settings import` builds the file once from an existing `.env`. It refuses
to overwrite a settings file, so running it again cannot undo changes made on
the page. Importing automatically at startup was rejected: it would hide a
one-time change inside every start for good.

The page shows every setting except the API key, which can only be replaced.
The model is picked from the models the server reports. A change is checked by
the same rules ORIS applies at startup before anything is written, and the file
is replaced in one step. Storage paths are shown read-only, because a wrong one
can stop the site that would be used to fix it. A saved change takes effect on
**Restart now**, which restarts the scheduler and then the site through the
service account's sudo rule. Restarting on every save was rejected because a
restart stops a running job, and overnight podcast jobs run for up to 40
minutes.

Each MCP server gained an on/off switch. A server that is off is never started,
and the feature that needs it says it is turned off in Settings. Removing the
route from the router instead was deferred: it changes what the model is told
and would need the routing evaluation set re-run. Adding new servers from the
page was left out, because every specialist is wired to particular tools and a
new server would never be called. That belongs with the flexible exploration
specialist. For the same reason the servers are three named settings rather
than a list.

Checked on the MacBook over HTTPS against a settings file imported from the
real `.env`: the page loads without the key, a save writes the file and asks
for a restart, and a wrong value is refused with the file untouched. Called
directly, the model list returned the eight models the mini's oMLX serves; from
the test server it could not connect, which looked like a limit of the test
environment rather than ORIS, but that is unverified. The design is ADR 004.

## 2026-12-22 — The web site has a login

The site had no login and ran on plain HTTP. Anyone on the network could read
every conversation, every prompt sent to the model, threat reports and podcast
summaries, and could start scheduled jobs. That was tolerable while the site
only showed things. It stopped being tolerable once pages that change ORIS's
settings were planned: whoever can change the model server address or the API
key can send every prompt to a server of their choosing.

The whole site is now behind one password. One gate in front of every request
sends a visitor without a login to the login page, or to the setup page while
no password exists, and refuses data requests with 401. The setup page works
only while no password exists, so it cannot be used to take the site over
later. A login lasts 30 days on each device. Starlette's own session support
keeps it in a signed cookie, which is why `itsdangerous` is now a dependency.
The password is a scrypt hash from Python's standard library. The hash and the
cookie-signing key share one file in `~/.oris`, readable only by the account
the site runs as. A reset deletes that file, which also logs out every device.

The site serves HTTPS itself and refuses to start without a certificate, since
a password over plain HTTP can be captured by anyone on the network. The
certificate comes from mkcert, and each device trusts its root certificate
once.

Rejected: protecting only the editing pages, because the read-only ones are
already private and every new page would need its own open-or-closed decision.
Per-route markers were rejected for the same reason. A session table in ORIS's
database was rejected because it rebuilds what Starlette provides, only to log
out one device at a time. Let's Encrypt was rejected because a site that is not
reachable from the internet needs a domain, a DNS provider with an API, and an
API token on the mini that can change that domain's DNS. A self-signed
certificate without mkcert was rejected because the browser warns about it
every time. The full reasoning is in ADR 003.

Checked on a MacBook over real HTTPS: plain HTTP is refused, a page before setup
goes to `/setup`, data needs a login, setting the password logs you in, a wrong
password is refused, log out locks the site again, and a reset brings setup
back. The stored login file is mode 600.

In use on the mini since 2026-12-26: certificate made with mkcert for the
mini's router-assigned name, password set from the setup page.

## 2026-12-22 — Reinstalling a running service no longer fails

Reinstalling the scheduler on the mini while it was running failed with
"Bootstrap failed: 5: Input/output error". `orisctl install` stops the old
service and then loads the new one, but `launchctl bootout` can return while
the old process is still exiting, and launchd refuses to load a service it
still holds. Running `orisctl scheduler start` a moment later worked, which
confirmed the cause.

Stopping now waits until launchd no longer knows the service, for up to 30
seconds, before returning. That covers the 20 seconds launchd gives a process
to exit before killing it. Earlier installs never hit this because nothing was
running under the new labels yet.

## 2026-12-22 — The job schedule moved out of the repository

`schedules.toml` had been tracked since the first commit, when its jobs were
the ones being built and tested. The jobs are really each user's choice, like
the settings in `.env`. While the file was tracked, editing a job on the mini
made the mini's checkout differ from the repository, and a `git pull` could
then clash with it. A web page that edits jobs, which is on the backlog, would
have caused the same clash every time.

The schedule now lives in `~/.oris/schedules.toml`, beside `.env`. The
repository carries `schedules.example.toml` to copy from, as it does
`.env.example`, and `.gitignore` refuses a `schedules.toml` in the checkout so a
copy made in the wrong place is never committed.

The scheduler service no longer passes the file's path. It reads the default,
which follows the account it runs as. `orisctl` still refuses to install the
scheduler without the file, and checks the home folder of the account the
service will run as, not that of whoever ran `orisctl`. Under `sudo` those
differ.

Keeping the file in the project folder but ignored by git was rejected. It
would have worked, but everything else that belongs to the user already lives
in `~/.oris`, where no checkout can commit it by accident.

## 2026-12-22 — `orisctl restart` works without sudo

Every `orisctl` action that changes a service demanded root, so restarting the
scheduler after a `git pull` meant `sudo` and an admin password. That was the
most common thing anyone did to the services, and the account the services run
as could not do it at all.

Now `orisctl restart`, run without root, asks `sudo` for one command:
`launchctl kickstart -k` on that one service. A sudoers rule on the mini allows
the service account exactly that command for each service, plus oMLX's, with no
password and nothing else. Anyone else gets sudo's usual password prompt. A
stopped service still needs root, because starting one loads a definition
file, and no narrow rule covers that.

Putting `orisctl` itself in the sudoers rule was rejected. `orisctl` lives in
the project's virtual environment, which the service account can change. A
rule allowing it would let that account run any code it liked as root. The
rule names `launchctl`, a system program nobody but root can change, with its
arguments fixed. That gives the account nothing new, since the services
already run as it.

The rule was set up and checked on the mini on 2026-12-13: `sudo -l` lists
only the four commands, and `sudo -n ls` as the service account is refused.

## 2026-12-22 — oMLX updates through its own updater

Updating oMLX used to mean downloading the new app in Safari and copying it
over the old one. That broke the service twice in one go. The download carried
macOS's quarantine flag, so the next start of the `bot` service froze behind a
first-launch prompt that nobody could see, until a reboot. And replacing the
app while the old server was still running left that server broken.

Updates now go through the menu bar updater built into the app. It downloads
the release itself, checks its signature, clears the quarantine flag, and only
swaps the app once the app has quit. The updater does not know that the server
runs as a separate `bot` service, so the service is stopped around it:

1. `sudo launchctl bootout system/com.omlx.server`
2. Open oMLX from the admin account, run Update, then quit it.
3. `sudo launchctl bootstrap system /Library/LaunchDaemons/com.omlx.server.plist`
4. Check that port 8000 is owned by `bot`.

Two settings make this work. The admin account has an oMLX settings file that
only turns off starting a server when the app opens. Without it the app shows
its first-run wizard, and finishing the wizard starts a second server under
the admin account. The service also sets `OMLX_SUPERVISED=launchd`, as oMLX's
own Homebrew recipe does, which makes the Restart button on oMLX's admin page
work: the server exits and launchd starts it again.

A script that cleared the quarantine flag was rejected, because it duplicates
what the updater already does. Installing oMLX with Homebrew was rejected
because Qwen3.5 needs oMLX's custom kernels. Only the app ships them ready-built.
A Homebrew build needs full Xcode, or the model quietly runs slower.

The procedure was first used on the mini on 2026-12-22 and worked as written.

## 2026-12-13 — Long requests no longer swamp the Troubleshooting page

A pasted script as a chat request filled the Activity table cell and the
detail heading with its whole text, pushing the table's other columns off the
side. The request now stops after two lines in the table and three in the
heading, ending in an ellipsis. The full text is still under Prompts, which is
where someone reading the request in detail goes anyway. Checked by rendering
the page in a headless browser with a 1,600-character request.

## 2026-12-13 — The web site can run as a service

The site only ran while someone had started `oris-web` in a terminal. It is now
a third `orisctl` service, `local.oris.web`, built by the same rules as the
scheduler and Phoenix: a system LaunchDaemon running as an ordinary account,
started at boot with nobody logged in, restarted by launchd if it dies, and
logging to `logs/web.*.log`. The change is one template and one line naming
its executable. The Troubleshooting page has no card for it: a page that loads
already shows the site is up. Its restart note names the site alongside the
other services.

No other wrapper was considered. The services already share one install path,
and a second one for the site would be a second set of rules to remember.

**Always on means always open.** The site has no login. Run by hand, that
exposure lasted as long as the terminal did. As a service it is permanent, so
anyone on the network can use it at any hour, including Threat Intel lookups
that spend paid credits. Ryan accepted this for the trusted home network.

**It shows the installing account's data.** Conversations, reports and traces
live under that account's `~/.oris`. A site previously run by hand from another
account will not show that account's conversations.

## 2026-12-13 — Services are labelled `local.oris.<service>`

The launchd labels were `com.rppalmer.oris.<service>`. Labels are reverse-DNS
by convention, so that claimed a domain nobody owns. `local.` is the usual
prefix for a label with no owned domain, and the mini already runs one,
`local.iogpu-wired-limit`. Nothing was broken: labels only have to be unique.

It was done now because the next step is a sudo rule that lets one account
restart these services by name. That rule names the labels exactly, so the
names had to be final first.

**The order on the mini matters.** `orisctl` finds a service by the label the
current code builds. Once the new code is pulled, it can no longer see a service
installed under the old label, so it can neither stop nor uninstall it. Uninstall
both services before pulling, then install them again after. Pulling first and
installing would leave two schedulers running, and both would fire every job.

oMLX's own service, `com.omlx.server`, was left alone. ORIS does not install it.

## 2026-12-13 — Three backlog items were already done, or done elsewhere

**Run a job in the background.** The plan still asked for this, but the web
site's Runs page has had a Run now button on every scheduled job since
November. The job runs inside the web server and carries on if the page is
closed, and its result lands in the run list like any scheduled run. Three
small gaps are known and accepted for now. A reloaded page no longer shows the
job as running. A job cannot be started from chat. And the guard against two
runs of one job only covers runs started from the site, not one the scheduler
fires at the same moment, which is unverified.

**A free company lookup.** ThreatSyft has done this since 2026-09-15:
`enrich` accepts `company:<name>` and asks GLEIF, SEC EDGAR and Companies House.
The web site's Tools page already passes it through. The plan said it belonged
in an MCP server, and it is in one. Size and ownership, which the original item
also wanted, are not covered, and Ryan chose to drop that rather than keep it.

**The dynamic exploration specialist** was reworded rather than removed. It
stays unapproved backlog, now with what it would be and what it would cost.

## 2026-12-13 — Scheduled runs are treated as working

The plan carried three checks on scheduled runs: that a job fires after a
reboot with nobody logged in, that scheduling works once the code is on the
mini, and that the scheduler resumes after a login. All three were written
before the mini took over, and they were removed today on Ryan's call that
scheduling works.

The evidence is the overnight podcast job. It ran at 03:00 on the mini with
nobody present for long enough to fail on alternate nights, and that failure
was traced and fixed on 2026-09-19. A job that fails unattended has also fired
unattended.

What was not separately checked is the reboot case: a job firing after a power
cut, before anyone logs in. oMLX was verified across such a reboot on
2026-09-05 and the scheduler is a system daemon with `RunAtLoad`, so it should
hold, but nobody watched it happen. If a run goes missing after a reboot, start
there.

## 2026-12-10 — ORIS stays on Qwen3.5 after testing Inkling 2 Mini and MTP

ORIS keeps `Qwen3.5-35B-A3B-OptiQ-4bit`. Inkling 2 Mini and gpt-oss-20b were
measured against it on oMLX 0.8.5. Neither was better for ORIS. Speculative
decoding (MTP) was also tested on Qwen3.5 and Inkling, and it made no
difference.

**How it was measured.** A scratch harness ran Community Research's own
per-item call, with the same prompt, schema, 512-token limit and 8 calls at a
time. Only the model changed. Every model read the same two saved Net-Razor
results: "AI agents" (50 items) and "local LLM" (43 items). Both came from
Hacker News and arXiv only, because X search was failing on the mini. Each model
ran with the `oris-research` settings (temperature 0, thinking off), three runs
per set. The August benchmark sets no longer existed, so these times are not
comparable with the August ones.

**Results, in seconds per set:**

- Qwen3.5: 157 to 168 with MTP off, and 162 to 170 with MTP on. No failures in
  558 calls.
- gpt-oss-20b: about 98 to 107 once warm. The August problem is gone: oMLX now
  stops it after one JSON object, and all 279 calls stopped cleanly. But it
  marked 98% of items as on topic, title-only posts included, against Qwen's 83
  to 93%. It also put full URLs into its findings about six times per 50 items,
  which the prompt forbids.
- Inkling 2 Mini (`oQ4e-mtp`): 313 to 413 with MTP off and 354 to 390 with MTP
  on, about 2.3 times slower than Qwen3.5. Its findings were longer, about 85
  words against Qwen's 53, though the prompt asks for two or three sentences.
  They carried about 60% more figures. It marked every "AI agents" item as on
  topic. Eleven of its calls were dropped by the connection. Each dropped call
  had run longer than any successful one, and oMLX recorded no error. Neither of
  the faster models had a single drop. The cause was not found.

**Why MTP did not help.** oMLX 0.8.5 does now run MTP on JSON-schema requests,
which it did not in August. When it runs, 75 to 85% of its drafted tokens are
accepted. But it only runs while a single request is in progress. When a second
request arrives, oMLX switches to ordinary batched decoding. Community Research
sends eight item calls at a time, so MTP almost never gets to run. The same
limit applies to any model. MTP might help a step that makes one call at a time,
such as routing, but that was not measured.

**What was rejected.** Inkling for its speed and its unexplained dropped calls.
gpt-oss because its speed came with worse judgement about which items matter.
Qwen4-35B-A3B was not tested. The available 4-bit build is about 37 GB, and the
mini's memory ceiling is 29 GB. Testing Qwen3.6 with MTP was skipped too: it
tied with Qwen3.5 in August's blind read, and MTP cannot help this workload.
Whether Inkling's denser findings read better was never put through a blind
read, because the speed gap made the question moot.

## 2026-12-09 — `/threat export` is removed

`/threat export [id]` copied a stored evidence report into
`~/.oris/artifacts/exports/`. It was added on 2026-09-08 so a report could be
handed to something else as a file. With the web site, a report can be read and
copied from the page, and the stored file itself can be copied straight out of
`~/.oris/artifacts/threat/`. So the command no longer did anything that could
not already be done, and it went with the store's copy function, the export
folder setting and their nine tests.

`/threat show` and `/schedule run` were kept. `/threat show` can open any
stored report by ID, which the web site cannot yet do. `/schedule run` is the
only way to start a job when the web server is not running, which is when the
command line is most likely to be used. Typing `/threat export` now reaches
Threat Intel as an ordinary lookup of the word "export". That needs no
indicator, so it sends nothing to the paid providers.

The export folder is no longer written. Anything already in it is left alone.

## 2026-12-09 — The terminal interface is removed

`oris-tui`, the tabbed terminal interface, is gone. ORIS now has two front ends:
the `oris` command line and the web site.

The terminal interface was the main way to use ORIS from 2026-09-05. It added
session switching and deletion, and an activity view built from Phoenix traces,
to what the command line could do. From 2026-11-08 the web site became the
interface ORIS was moving towards. Keeping both meant every feature had to be
built twice or the two drifted apart, and the terminal interface carried the
`textual` dependency and an install step (`uv sync --extra tui`) that was easy
to forget. Forgetting it silently uninstalled Textual on the next plain sync.

It was removed only after a feature-by-feature check found every function
either covered by the web site or deliberately dropped. That work is in the
three entries below. The command line still runs every slash command, including
`/threat show`, `/threat export` and `/schedule run`.

What went with it:

- the module, its 55 tests, the `oris-tui` script and the `tui` extra, which
  took Textual and four packages only it needed out of the lock file;
- `run_job_now_async`, `trace_count`, `set_active_session` and the MCP log-file
  setting, which nothing else used;
- the README section, the SSH note that used it, and the `--extra tui` step in
  the install instructions.

`~/.oris/data/current_session` stays, because `oris` still resumes the last
conversation at startup. `~/.oris/artifacts/exports/` stays for `/threat
export`. Anything previously exported there from the terminal interface's
activity view is left alone.

## 2026-12-09 — Conversations are named by the model

Conversations used to be listed by their most recent request, which often reads
badly: "yes", "do that", or a bare IP address. Now, after a conversation's first
successful answer, one short model call names it, such as "LaunchAgent vs
LaunchDaemon". This works the same from the web site, `oris` and `oris-tui`.

**The name lives in the graph's state.** It is a `title` value next to the
messages. LangGraph's documentation says state values persist with the
conversation by default, so the name needed no table of its own. It is deleted
along with the conversation, and it is read from the same checkpoint the
session list already reads. A separate store was rejected because it would be
a second place to keep in step with the conversation.

**A step at the end of every turn does the naming.** It returns immediately
once a name exists, so the model is asked once per conversation. A failed turn
never reaches it, because LangGraph ends the run after a step's error handler.
That was checked with a small graph before relying on it. The naming step has
its own error handler that changes nothing, so a failed naming call costs the
name and never the answer.

**The cost was measured, not guessed.** Against Qwen3.5-35B-A3B on oMLX, two
naming calls took 2.6 and 1.0 seconds, used about 150 prompt tokens, wrote three
to five words, and spent no tokens on reasoning. A token limit on the call was
considered and left out, because nothing it would prevent had happened. Only
the first 2,000 characters of the answer are sent, since a long report's opening
says what it is about.

**The name does not change as the topic drifts.** The old rule preferred the
latest request for exactly that reason. Renaming on every turn would cost a
model call each time, so the name stays fixed, and a conversation that changes
subject is better started afresh with New chat. Older conversations, and any the
model could not name, still fall back to their latest request.

Whether the names are good is a matter for the evaluation set, not the tests.
The tests check what is deterministic: one naming call per conversation, the
list showing the name, and a failure leaving the answer intact.

## 2026-12-09 — The last gaps before removing the terminal interface

A feature-by-feature check of `oris-tui` against the web site found gaps, which
were closed or deliberately dropped:

- **Run now.** Each job on the Runs page can be started by hand, as
  `/schedule run` does. It runs in the background in the web server, so leaving
  the page does not stop it, and a second press while it runs is refused.
- **Threat Intel and Podcasts options.** The `/threat` words `enrich`, `ref` and
  `report`, and the `/podcasts` words `list` and `summarize_prev`, became
  choices on the page. They add the same words to the request, so the graph's
  own parsing still decides.
- **Message history.** Up and down in the message box bring back earlier
  messages, as the terminal interface's prompt did.
- **Phoenix.** Each traced run links to Phoenix's own view of it, through
  Phoenix 19.6's `/redirects/traces/<id>` route. Phoenix only accepts
  connections from the ORIS machine, on purpose, because it has no login. So
  the link says it opens there and nowhere else, rather than exposing Phoenix to
  the network.
- **Dropped on purpose:** exporting activity and evidence to files, because
  anything on a web page can be copied, and a readable view of podcast
  transcripts, which is only needed for troubleshooting. Opening any stored
  evidence report by ID went to the plan as not urgent.

Two bugs surfaced while checking. The site's files were sent with no caching
rule, so browsers kept an old menu for days after an update and showed a link to
the removed Status page. They are now sent with `Cache-Control: no-cache`.
Separately, the Community tick boxes showed in every mode, because the row's own
display rule overrode the hidden attribute. A shared rule now makes hidden win.

## 2026-12-09 — The web chat uses the router and the specialists

Until now the web chat sent every message as plain chat. It skipped the router,
could not reach any specialist, and archived nothing for `/recall`. Now each
message goes through the same graph and router as `oris`.

**A row of buttons replaces slash commands.** Auto is the default and lets the
router choose. Chat, Research, Recall, Community, Podcasts and Threat Intel
force a route. Community shows a tick box for X, Hacker News and arXiv.
Podcasts shows a menu of "All new episodes" and each configured show, with
nothing to type. Threat Intel shows a warning that indicators may go to outside
providers and use paid credits.

Buttons were chosen over slash commands because people forget commands, and
the web site is meant for people who do not use ORIS every day. The router
still cannot choose Threat Intel, as ADR 001 requires; the button is the
explicit choice. The picker goes back to Auto after every message. Otherwise a
Threat Intel choice left in place would spend credits on the next ordinary
question.

**Community and Podcasts reuse the existing request formats.** Unticking a
source puts the remaining source words in front of the topic, exactly as
`/community hn arxiv <topic>` does. A Podcasts choice sends the show's name,
or nothing for every show, exactly as `/podcasts` does. So the server passes
the request through unchanged and the graph's own parsing decides. The one
server addition is a list of show names from Net-Razor's feed list, loaded the
first time someone picks Podcasts. The feed list holds URLs, and the show name
is what narrowing matches on.

**A turn streams its progress and can be stopped.** The reply is one JSON
object per line: each step as it begins, then the outcome. The page shows the
step and the time taken. Each turn runs as its own task, kept by conversation,
so a Stop request can cancel it. A second message to a busy conversation is
refused. Closing the tab does not stop a turn. It finishes, is saved and is
archived, because work already paid for should not be thrown away.

A stopped turn is not kept in the conversation, the same as a failed one. The
design first assumed the question would stay, but checking the real saved
history showed it does not. So the page puts the text back in the box.

**Two ideas were considered and kept as they were.** The router decides before
answering. Answering first and searching only when unsure was rejected,
because a local model rarely notices when it does not know. Recall also still
runs only when a question asks about earlier conversations. Searching the
archive on every message was rejected, because unrelated old chats then leak
into new answers.

Answers are labelled with their route, and with "chosen automatically" when
Auto picked it. They are archived for `/recall` by the same rule as the
command line. Streaming was checked against a real server, not only the test
client, because the test client waits for the whole reply. Steps arrived as
they began. The show menu was checked against the real Net-Razor.

This was the last of the three things the web site needed before the terminal
interface can be removed. The removal itself is a separate plan item.

## 2026-12-09 — A failed step no longer crashes the command line

When the model was unreachable, `oris` ended with a Python traceback and the
session closed. It now shows a short message, such as "Request routing failed:
Connection error.", and returns to the prompt. The terminal interface showed
the raw error in the same situation and now gets the short message too.

**The cause was a LangGraph bug, fixed by upgrading LangGraph.** Every ORIS
node has an `error_handler`, LangGraph's documented way to deal with a failed
step. It records the failure and removes the failed request from the
conversation. Calling the graph with `ainvoke` always worked. Streaming it
with `subgraphs=True`, which the command line and the terminal interface use to
show progress, raised the original error anyway. The earlier note blamed
`subgraphs=True`, but the real trigger was wider. The `messages` and `custom`
stream modes had the same fault, because all three switch on LangGraph's
stream-while-running path. On that path, the runner marked the error as
handled, but a cleanup step at the end of the stream ignored the mark and
raised it again. LangGraph 1.2.18 fixed this ("let error_handler recover on
every path", langgraph#9408). Each version from 1.2.10 to 1.2.25 was tried
against the same reproduction: 1.2.17 and older crash, 1.2.18 and newer do not.

**The alternative was rejected.** The plan had proposed catching the error in
ORIS's own turn runner and turning it into a failure result. That would have
been ORIS code doing what LangGraph's error handler already does, and the
project's rules prefer the official component. Upgrading removed the cause.

The minimum is now `langgraph>=1.2.18`, and the lock file moved from 1.2.9 to
1.2.25. That is the newest 1.2.x release, chosen over 1.3.0 to keep the change
small. Three related LangGraph packages moved with it. No new package was
added. The full test suite passes on the new version.

**Scheduled jobs were never affected.** The plan asked whether they were. They
call specialists with `ainvoke`, which never took the faulty path.

The turn runner had no test of its own, which is how this went unnoticed. Every
failure test called the graph directly. A new test sends a failing step
through the turn runner and expects the failure result. It fails on LangGraph
1.2.9 and passes on 1.2.25. Run for real against a dead model address, `oris`
showed the short message and exited normally on `/exit`.

After pulling, run `uv sync --extra tui` on the mini, so the new LangGraph is
installed, then restart the scheduler.

## 2026-12-09 — A Troubleshooting page replaces the Status page

The web site's Status page became Troubleshooting, the last link in the menu.
It is the second of three features the site needs before the terminal
interface can be removed. It brings over the terminal interface's Activity tab,
without its keyboard-driven controls.

**Services.** Four cards show the scheduler, Phoenix, ThreatSyft's providers and
its local catalogs. The scheduler card names the next job due. The Phoenix card
shows when the newest trace was recorded, because Phoenix running and tracing
having stopped are different problems that both leave the activity list empty.
The Status page's provider and catalog tables moved here unchanged, under a
details heading, so nothing it showed was lost.

**Status only, no restart buttons.** The scheduler and Phoenix are system
services, so starting or stopping them needs root, and the site has no login.
The page says which `orisctl` command to run instead. Reading a service's state
needs no root, which was checked on a Mac before relying on it. A service that
was never installed is reported as "not installed" rather than "stopped",
because the fix differs. That check moved into the service module as
`service_state`, since the web site now needs it too. The terminal interface
keeps its own copy, because its tests patch it where it is, and it is being
retired.

**Activity.** The last 50 traced runs, newest first, with a menu to narrow the
list to one conversation. The terminal interface toggles between "this session"
and "all sessions", but the site has no single current conversation, so it uses
a menu of conversations instead. Choosing a run shows three tabs: its steps
with time and tokens, the system prompt each model call received, and the
evidence it stored. The trace reader was already separate from the terminal
interface and is reused as it was. Exporting activity to JSON was not carried
over, because nothing showed it being used.

**Matching evidence to a run moved out of the terminal interface.** It lived
in the terminal interface's code. Copying it would have meant two versions of
a rule that is easy to get subtly wrong. It is now `match_evidence` in the
trace module, and both interfaces call it.

**Tool calls are no longer listed as runs.** Trying the page against a real
Phoenix database showed something the test data could not. Nine of the 29
newest traces were ThreatSyft lookups made by the web site's Tools and Status
pages. Each is traced on its own, with no request and no conversation, so it
appeared as a blank row with one step. The trace module already defined the
name of a graph run's top step and never used it. The list and the run count
now include only graph runs. This also cleans up the terminal interface's
Activity tab, which had shown the same blank rows since the web site launched.

On that real database, the list took 21 ms and one run's steps took 2 ms.

**Scheduled runs' evidence now reaches them.** The same real data showed that
no scheduled run was ever matched to its evidence. A scheduled run has no
conversation. Its trace records that as an empty value, and its report file
records it as `no_session`. The matching treated only a report with no
conversation recorded as matching any run, so the two never met. Reports filed
as `no_session` are now matched by time alone, like those older reports. On the
real data, a podcast run from 5 October now finds its transcripts. This fixes
the terminal interface too, which shared the same rule. This was committed
separately from the page.

Three new web tests cover the list and its conversation filter, a run's steps,
prompt and evidence, and the service cards. One trace test covers leaving out
tool calls. With the evidence matching disabled, the list test fails.

## 2026-12-09 — The web chat lists saved conversations and can delete them

The chat page now has a list of every saved conversation beside it, newest
first. Each is named by its most recent request, as in the terminal interface.
Clicking one opens it. A bin beside each one deletes it after a confirmation.
**New chat** moved from the header to the top of the list.

This is the first of three features the web site needs before the terminal
interface can be removed. The list helps in two ways. It gives a history to
return to. It also makes starting a fresh conversation for a new topic easy,
which keeps the history sent to the model short.

The list shows conversations from every interface, because they all share one
checkpoint database. Opening a command-line conversation in the browser
continues it there as plain chat. The browser does not change which conversation
`oris` resumes. That pointer belongs to the command line, and the site has no
single "current" conversation: each one has its own address.

**Deleting takes the same three things the terminal interface takes.** It
removes the conversation through the checkpointer's own `delete_thread`. It
removes its `/recall` answers, so the archive does not keep answers from a
conversation that no longer exists. It also removes its stored evidence, which
are the most sensitive files ORIS writes. Phoenix traces are left alone, as
before, because they are Phoenix's data with their own retention. Deleting the
open conversation starts a new one.

**The confirmation names the conversation and what goes with it, but gives no
counts.** The terminal interface shows how many archived answers and evidence
files will go. Counting evidence for one conversation would have needed a new
store function and a second request before every delete. The plan asked only
that the confirmation say what will go, so the counts were left out. They are
easy to add if they turn out to matter.

**The three delete steps are written out in the web site, not shared.** The
terminal interface does the same three calls in its own code. Moving them into a
shared function would have meant changing the terminal interface, which is
being retired. Its copy goes when it does.

The list loads when the page opens and again after every answer, because an
answer can create a conversation or rename one. Listing reads each
conversation's latest checkpoint. Measured on synthetic conversations of ten
long turns each, 50 took 6 ms, 200 took 21 ms and 500 took 50 ms, so this was
left as it is.

Two new tests cover the behaviour. One checks the list order and naming. The
other checks that a delete removes the conversation, its archived answers and
its evidence, and leaves another conversation's alone. With the archive and
evidence steps removed, the second test fails.

The page was not checked in a real browser before this was committed. The
script was syntax-checked, and the routes were exercised through the tests.

## 2026-11-08 — Search can choose its time window and result count

The Search page shipped with a fixed 7 days and Net-Razor's default of 10 results
per source. It now has a menu for each: 1 day to 1 year, and 10, 25 or 50 results.
It still starts at 7 days and 10 results, for the reasons in the entry below.

ORIS does not check the values the page sends. Net-Razor owns those limits and
refuses anything outside them, with its own reason. The Runs page is different:
it checks its page size because ORIS itself owns that list.

## 2026-11-08 — The web site can search Hacker News, X, arXiv and GitHub

The site gained a Search page. One box, and a choice of All, Hacker News, X, arXiv
or GitHub. Results show the title, author, date and a short excerpt, and link to
the original. No model is involved.

All five choices call the same Net-Razor tool, `net_razor_research`, and differ
only in the sources they name. Net-Razor also has one search tool per source,
which were the obvious way to build the single-source choices. They were rejected
because they would have meant two response shapes, two ways a failure is reported,
and ORIS running four searches side by side for All. The research tool already
runs them side by side, and reports each source's failure on its own, so a broken
source costs only its own section. ORIS names `github` explicitly because the
tool leaves it out by default.

All is not merged into one list. Net-Razor returns results by source and does not
rank them, and a combined order would have to be invented in ORIS. Each source
gets its own heading.

Every search looks back 7 days. The tool's default is 1, which was too short for a
search page. Net-Razor always gives arXiv at least a week, because arXiv only
announces on weekdays, and it warns that one day across GitHub usually finds
nothing. The page shows the start date each source actually used, because they
can differ.

This is the first page to make outside text clickable. The Tools page deliberately
links nothing. Search has to link, because the original is the point of a search
result. A link only appears for an ordinary web address, since a browser runs a
`javascript:` address when it is clicked. All other text is written as plain text.

Hacker News and GitHub begin an item's text with its title, so the page removes
the title from the excerpt. That only showed up on real results.

A search runs only when asked, as a lookup on the Tools page does, because an X
search uses the owner's own account. For the same reason, the check against live
Net-Razor covered Hacker News, arXiv and GitHub, and X was left out. An injected X
failure and a hostile X post were used to confirm that a failing source leaves the
others alone and that its text cannot run.

## 2026-11-08 — The Runs page can page through history and filter by job

The Runs page stopped at the newest twenty runs, so anything older could not be
reached. It now shows 20, 50 or 100 runs per page with Previous and Next, and a
menu narrows the list to one job. The menu lists every job that has ever recorded
a run, so a job since removed from the schedule can still be found.

**The filter and page live in the address.** Opening a report and coming back
returns to the same page of the same job, and the browser's Back button and reload
both work without extra code. Keeping this state only in the page would have sent
every return from a report back to the top.

**Paging happens on the server,** using a new offset on the existing run history
reader. The address can be edited by hand, so a size other than the three offered
or a nonsense page number falls back to the first page instead of failing.

Checked with five more tests over HTTP, and through the page's own JavaScript
against the 24 real run records: paging, each size, both job filters, an unknown
job, and returning from a report.

## 2026-11-08 — The web site shows scheduled jobs and past runs

A new **Runs** page lists each scheduled job with when it next runs, then the
most recent runs. Opening a run shows its report, formatted the same way as a
chat answer. It uses the same data as `/runs` and `/schedule`, which until now
could only be read one command at a time in a terminal.

**Failures are rows like any other, with the reason on the row.** A failed run
deletes its report, so its record is the only trace it leaves. The page's first
load against real history showed ten of the latest twenty runs had failed with
connection errors, which is the kind of thing this page exists to make obvious.

**It says when it has shortened the list.** A list that quietly stops at twenty
reads as the full history.

**It is read-only.** There is no button to start a job, because a run takes
minutes and calls live providers, and the site has no login.

**A broken schedule file does not hide the history.** Past runs are still true
when `schedules.toml` is missing or invalid, so the page reports the problem and
shows them anyway. A job with an unreadable cron is named on its own row.

**The rule for a disabled job moved into one place.** Both this page and
`/schedule` need to say that a disabled job has no next run, so that rule now
lives beside the schedule code rather than inside the terminal's rendering.

**A run opens only by its full ID.** `/runs` accepts a short prefix because people
type it. A link carries the whole ID, so a partial match here could only ever be
the wrong run.

Reports are built from web pages, so they get the same treatment as answers: raw
HTML is shown as text and images become links. The formatting styles moved from
the chat page into the shared stylesheet so both look alike.

Checked with seven more tests over HTTP, using records in the format the
scheduler writes, and through the page's own JavaScript against 24 real run
records, opening both a successful report and a failed run.

## 2026-11-08 — The web site shows whether ThreatSyft is ready

A new **Status** page lists each ThreatSyft provider with whether its API key is
set, and each local catalog with when it was downloaded and how to refresh it.
Before this, a missing key only showed up as a failed card in the middle of a
lookup.

**It runs on loading, unlike lookups.** ThreatSyft's two status tools read local
configuration only, so loading the page contacts no provider and costs nothing.
The status tools are kept off the lookup route, which offers only `enrich` and
`lookup`.

**Unlike the tools page, this page reads specific fields.** A status report is
only useful as a short summary of a few known facts, so a general layout would
have buried them. That makes it dependent on a handful of ThreatSyft's field
names, which is acceptable for a page this small.

**It shows a catalog's age and does not call it stale.** The status tools report
when a file was downloaded but not how old is too old, and that limit differs by
catalog. ThreatSyft already gives stale warnings at the top of a lookup, using its
own limits. Judging it here would be a second copy of that rule.

The site's navigation moved into one small shared script, since the same links
on every page would otherwise be written out by hand on each.

Checked with three more tests over HTTP, and against real ThreatSyft through the
page's own JavaScript, including the navigation on all three pages.

## 2026-11-08 — The tools page also looks up CVEs and threat actors

The Tools page now has a second mode, **CVE or threat actor**, which calls
ThreatSyft's `lookup` tool. Results use the same cards as indicator lookups.

**You choose the mode, rather than ORIS guessing.** A bare name has no shape to
recognise, and working out the type here would be a second copy of a rule
ThreatSyft owns. Only `enrich` and `lookup` can be reached from the page, because
the site has no login and has no reason to offer the rest.

**ATT&CK technique lookup is deliberately not offered**, since that is quicker to
find with a web search. No code blocks a technique ID, because adding validation
that ThreatSyft does not need would only be more to maintain. A threat actor's
results do include ATT&CK's record for that group, as one of its two catalogs.

**"Not found" is not treated as a failure.** An actor lookup asks seven catalogs
and most have nothing, so showing each as a red card buried the two that
answered. They are folded into one line instead of being dropped, because the
ransomware catalog's reply carries a caveat: absence only means the name is not
in the window it collected. When no catalog has a record, that fold opens by
itself, because the reasons are then the whole answer.

Single records now fold only past twenty fields. A CVE's known-exploited record
has thirteen, and folding it hid the reason for the lookup.

Checked with two more tests over HTTP, and against real ThreatSyft through the
page's own JavaScript with `APT29`, `CVE-2024-3400` and a CVE that does not
exist.

## 2026-11-08 — The web site gains a tools page for indicator lookups

The site now has a **Tools** page. You enter an IP address, domain, URL, file
hash or `company:<name>`, and it shows what each of ThreatSyft's sources
returned. Until now the only way to look one up was `/threat`, where a model
reads the evidence and writes about it. Here no model is involved, so the same
data is always drawn the same way.

**ThreatSyft decides what the indicator is.** The page sends whatever was typed
and shows the reply, including a rejection. Classifying it here would be a second
copy of a rule ThreatSyft owns. CVE and ATT&CK lookups are a separate tool with
different results and were left for later.

**One general layout draws every source.** Providers return fields under their
own names, so a designed card for each would mean keeping a copy of about twenty
formats in ORIS, which the project's rules on MCP servers forbid. The layout works
only from the shape of the data: fields become labelled rows, short uniform lists
become tables, and long nested lists fold away. Records with more than five
columns or with nested fields are stacked instead of tabled, because a wide table
in a card squeezed its text to one letter per line on a real company lookup. Nicer
treatment for particular sources can be added later, once real use shows which
ones deserve it.

**A lookup only runs on an explicit press.** Each one sends the indicator to
outside providers and spends API credits, and SecurityTrails allows only 50 free
requests a month. The address does not carry the indicator, so reloading cannot
repeat a lookup. Results are not saved yet.

**Provider text is never treated as HTML or made clickable.** WHOIS records and
similar fields can hold text written by whoever controls the address being
investigated.

**ThreatSyft connects on the first lookup**, so the site still starts and chats
without it. A failure says why and costs only that lookup. The function that
calls a ThreatSyft tool moved out of the Threat Intel graph so both can use it.

Checked with four more tests over HTTP using a real LangChain tool in place of
ThreatSyft. The page's own JavaScript was then run against two sources of data: a
stored 8.8.8.8 report with hostile HTML planted in it, which appeared only as
text, and a real `company:CrowdStrike` lookup through ThreatSyft, which took about
three seconds and showed one source failing with its reason. Live IP and domain
lookups were not run during development, to avoid spending provider credits.

## 2026-11-08 — A web site, starting with plain chat

ORIS can now serve a web site to the local network with `uv run oris-web`. It
has one feature so far: plain chat with the model. Each conversation has its own
address, and the answer appears formatted, with tables, code blocks and links.

The direction changed. The terminal interface had become the main way ORIS was
used, but a web site can be reached from any device and has advantages a
terminal does not. The site is deliberately not the terminal interface in a
browser. It starts small and gains one feature at a time. Nothing was removed,
and the terminal interface still works.

**The official LangGraph server was checked first and does not fit.** Agent
Server's development mode is documented as being for development only. Hosting
it properly needs Postgres, Redis, a license key and contact with LangChain's
license server, which is a poor match for a local-first project. Agent Chat UI
also sends no request mode, so ORIS would treat every message as plain chat and
no specialist could ever run. A React page using `useStream` was rejected too: it
needs a Node build and a server speaking LangGraph's protocol, and its main gain
is word-by-word streaming, which this first version does not do.

**So it is a small Starlette app and one HTML page, with no build step.**
Starlette, Uvicorn and markdown-it-py were already installed through other
packages. They are now named directly because ORIS imports them. Nothing new is
installed.

**The site calls the graph directly rather than through the shared turn
runner.** The turn runner asks LangGraph for progress from inside specialists
using `subgraphs=True`. With that option on, a failed node is re-raised to the
caller even though the graph's own error handler has dealt with it. Plain chat
shows no progress steps, so it has no need for that option, and a failed turn
comes back as an ordinary result that names the fault. The command line and the
terminal interface still use the turn runner and are still exposed to this.

**Answers are made safe on the server.** Raw HTML in an answer is shown as text.
Images become links, because answers can carry text from the open web and a
browser fetches an image as soon as it appears. A planted address could send
conversation text to someone else's server. A terminal only ever printed that
address, so this risk is new with the browser.

**The server chooses each conversation's ID.** Browsers only provide random
UUIDs on HTTPS or localhost, and other devices reach this site over plain HTTP.

**Some things were left out on purpose.** There is no login, because the network
is trusted and authentication can come later. A closed tab or two tabs on one
conversation are not guarded against, because they carry the same risks as SSH
sessions. Web chats are not added to the `/recall` archive, because how that
works may change.

Checked with six tests over HTTP against the real graph and a real database,
with only the model scripted. Then checked against the deployed model through
the site's network address: the page's own JavaScript loaded a new conversation,
sent a message and showed a real answer in about seven seconds, including a
table and a code block, with no image loaded. Reloading restored the
conversation, and a later turn remembered an earlier one.

## 2026-09-19 — Web Research chooses what to read instead of reading the top five

A run searched, took whatever the engine ranked first, and read all of it. The
titles and snippets that came back with those results were fetched and thrown
away without reaching any decision.

That is the unexplained half of the 2026-09-07 evaluation, where an answer about
a Python release cited a third-party tracker instead of python.org. Nobody chose
the tracker. It ranked, so it was read, so it became evidence.

**Searching and reading are now two steps.** Net-Syphon always exposed them as
two tools; ORIS called both inside one method, which left nowhere to decide.
`search` returns candidates with their titles, snippets and dates and reads
none of them. `fetch` reads the ones it is given. Between them sits a step that
picks, in the same shape as the existing search planner.

**The selection is positions, never URLs.** The calling code already holds the
candidate list, and Community Research measured what asking this model to
retype a long identifier costs: Qwen3.5 keeps the handle and drops digits out
of the middle of a 19-digit id, invalidating the answer about one run in three.

**Looking is cheap and reading is not.** Ten candidates as title, snippet and
date is a few hundred tokens. The five pages that used to follow were 16,286.
Measured on the same question before and after: five pages and 69,731
characters in 64 seconds became two pages and 24,703 characters in 35. The
first page chosen was Anthropic's own; three stories about a different company
that had ranked in the top five were left unread.

**Ten candidates, not thirty.** Net-Syphon's request contract accepts thirty
since T15, but its response contract still caps `results` at ten, so a search
finding more fails validation inside the server and returns a flat
`internal_error`. Asking for thirty broke every general web search until it was
caught; news searches hid it, because that backend happened to return ten. Ten
is still twice what a run can read.

**Nothing usable back from the model falls through to the engine's order**,
which is what every previous run did, so the worst case is unchanged. Fewer
candidates than the run can read skips the call: there is no decision to make.

A note about page budgets was corrected on the way past. It claimed roughly
40,000 input tokens as the usable limit, measured against a prefill ceiling
that moved five days later. Memory is not the constraint; a batch read
sequentially under one 180-second deadline is.

## 2026-09-19 — The overnight podcast job was killed by its own last run

The job failed on alternate nights with `APIConnectionError: Connection error`.
Nothing was wrong with the network or the model server. oMLX had been up for six
days with no restarts and no errors, and its log showed nothing at all at 03:00
on the nights that failed -- not a refused request, but no request.

That absence was the clue. The job died before it opened a connection.

**One model, many event loops.** The scheduler builds the chat model once and
shares it with every job for the life of the process. Every job firing runs in
its own event loop, created by `asyncio.run` and closed when the job ends. An
idle connection left in the model's pool belongs to the loop that opened it. The
next job's first model call tries to retire that connection, reaches into the
closed loop, and raises `Event loop is closed`. The OpenAI client reports that
as a connection error, which is what reached the log and sent the search in the
wrong direction for two days.

**Why it alternated.** Failing cleared the stale connection on the way down, so
the next run started clean, succeeded, and left a fresh connection for the run
after it to trip over. Reproduced outside ORIS with a shared client and four
sequential event loops: pass, fail, pass, fail. That is exactly what the mini
did on 16, 17, 18 and 19 September.

`max_retries=0` is what made it fatal. A single retry would have opened a new
connection and succeeded, which is why the failure never showed up in chat.

**The fix is that no connection outlives the request that opened it.** The model
gets a pool that keeps nothing idle. The server is on the same machine, so a
connection per request costs less than a token of the reply. The test drives a
real keep-alive socket through two event loops, because the pool sits below the
transport and a patched client never reaches it.

The failures on 8 to 13 September look the same in the log and are not related.
Those were a missing Net-Razor tool in the allowlist, fixed on 13 September.

**Then the shape itself, the same day.** A long-lived process should not create
an event loop per job while holding async state across them, so the scheduler
stopped doing it. `AsyncIOScheduler` runs the jobs as coroutines on the one loop
the process owns, which is what makes a shared client legitimate rather than
merely defused. Signals now go through that loop instead of the threading
handler the old blocking wait needed.

A job still running when a stop arrives is cancelled now, not waited for. That
is the asyncio executor's contract and it suits a restart: waiting meant
blocking for as long as the job took, and launchd killed the process anyway.

`run_scheduled_job` went with it. It existed so a caller with no event loop
could run a job to completion, and nothing needed that once the scheduler had a
loop of its own -- the command line reaches the async path directly.

## 2026-09-15 — Podcast reports stop repeating themselves

A real catch-up came back at 29 KB and read as though it said everything twice,
because it did. Two separate duplications, only one of them a design choice.

**The parts were never read together.** A long transcript is summarised a page
at a time, which is deliberate -- summarising a whole hour in one call rebuilds
the oversized prompt the paging exists to prevent. But the page summaries were
then joined with `"\n\n".join(...)` and shipped. Nothing ever saw them side by
side, so a subject the episode kept returning to was reported once per page. One
25-minute argument about a contract standoff explained "he feels disrespected"
in three of its four paragraphs, and said twice more that the offer beat the
alternative.

A merge call now reads the parts together. It is told to merge restatements and
keep every distinct fact, which is the opposite instruction from "summarise":
the Linux episode named ten different tools once each, and a pass told to
shorten would have replaced all ten with "various tools". Length is the result,
not the target. A single-part episode skips the call.

**The digest restated the episodes.** Above the episode list sat a per-show
digest written from the same summaries printed below it. For That UFO Podcast,
two episodes of one interview, it did real work. For LINUX Unplugged, one
episode, it was a summary of a single item placed directly above that item --
every element of it, the EF Core migration, the privilege loss, the $4,000
donation, appeared again a paragraph later.

So the digest is gone and every episode gets its own section: show, published,
transcript, summary. One renderer builds it and both front ends print it, which
also ended provenance being written in two places -- a structured line in the
report and a sentence the digest model wrote in prose.

**Citations stopped being a model's job.** The digest wrote its own URL list, so
it could cite an episode it had never been given; that was a real failure and a
validator existed to catch it. Each episode's canonical URL now comes straight
out of the evidence, so the failure cannot occur and the validator, the answer
schema and the catch-up prompt went with it. Community Research reached the same
place on 2026-09-05 by the same route.

What this gives up is stated rather than hidden: the digest was where "part 1
calls the guest Corinne, part 2 calls her Karin" came from. Reading across a
show's episodes is a different job from summarising one, and is being built
separately rather than folded back in.

Three tests were deleted rather than rewritten. Two guarded citations no model
writes any more, and one guarded a show being crowded out of a digest that no
longer exists. Provenance moved to a test of the renderer, which is the closest
boundary that can still fail.

## 2026-09-15 — The podcast job fires hourly instead of once

Selection goes round-robin across feeds so a daily show cannot take every slot,
which was measured and fixed on 2026-08-25. What went unnoticed is that
round-robin only reaches every feed when the budget is at least the number of
feeds publishing. With eight feeds configured and a budget of 2, it never got
past the first two.

The reports show it plainly. On both 14 and 15 September, both slots went to the
two daily Pistons feeds and two other feeds were not attempted at all. Their
episodes then expired at the three-day lookback rather than waiting, because an
episode nobody reaches is not a backlog.

Read state was not the gap, and this is worth recording because it was the first
suspicion. It correctly filters unread episodes before the budget is spent and
records only episodes actually read -- which is why two nights of failed
transcription cost nothing and a later manual run picked the same episodes up.
What read state cannot do is change which feed is reached first.

The budget is now 8 and the job fires 03:00 through 06:00. A run takes up to 8
and stops; the next hour drains what is left; a run with nothing unread costs
one discovery call. 8 stays under the hourly interval deliberately -- about 40
minutes when every episode needs Whisper -- because a job still running when its
next firing is due loses that firing in silence.

## 2026-09-10 — The Net-Syphon Web Research path passes its live acceptance run

Four cases against live oMLX and live Net-Syphon. All four completed, taking 47
to 92 seconds each. The runner reports only that a case ran; the judging below
came from reading the four answers against their goals.

Three answered their goal. LangGraph's purpose and the checkpointer-versus-store
comparison both drew on the official documentation and treated the two
persistence roles as distinct rather than interchangeable, which is what that
case exists to check. The SQLite question was answered from sqlite.org itself
and got the substance right: readers and writers do not block each other, writes
are still serialised behind one write lock, and the shared-memory index means
every process must be on the same host, which rules out network filesystems.

The fourth case failed, and it failed usefully. Asked for the newest Python 3.12
release, ORIS said 3.12.14, published 12 August 2026, security-only and
source-only. All of that is correct. But the version and the date are cited to a
third-party tracker, and the case's goal was rewritten specifically to reject
that: it asks for each fact attributed to an official Python source. The
python.org pages that were retrieved cover 3.12.0, 3.12.12 and 3.12.13.

Checking by hand settled where the fault lies. The 3.12.14 page on python.org
exists, returns 200, and carries the release number, the release date, the words
"This is a security release", and the source-only note, all in one place. Search
never returned it. Five pages were read and the one page that answers the
question outright was not among them.

That makes this a retrieval defect rather than a prompt or model defect, which
matters because the obvious response — tell the model to prefer official sources
— would have changed nothing. The model cannot cite a page it was not given. The
fix belongs in how the query is written or how results are selected, possibly in
Net-Syphon rather than in ORIS, and the search planner's query for this question
has not been read yet. It is recorded in the plan as a diagnosis to do, not a
change to make.

The run also showed a smaller version of the same thing: `www.sqlite.org/wal.html`
and `sqlite.org/wal.html` were retrieved as two separate sources, so one of five
page slots went to a page already held and the answer cites one document under
two numbers.

Worth recording that this is the third live run of this path, after 7 and 8
September, and the first one judged case by case against the goals rather than
checked for completing without raising. The first two runs would have looked
identical to this one from the outside. Reading the answers is what found the
defect.

## 2026-09-10 — "Answer quality" closed, with its case-set work unfinished

The eleven system prompts were reviewed together on 2026-08-16 and the review's
findings were worked through on 2026-09-05: Local Knowledge's dead-end sentence,
Threat Intel's two internal contradictions, Community Research's citation
requirement and the crash behind it, the injection guard on both planners, Local
Knowledge's length rule sized against its token budget, and the Threat Intel
planner's missing threat-actor category. Those are done and each was measured by
running the affected cases before and after and reading the two sets side by
side.

What is now closed without being finished is the evaluation case work: rewriting
the cases that cannot answer, replacing the time-sensitive case whose expected
fact has already rotted, and recording a verdict per case so two reports can be
compared without reading both in full.

This was a decision to stop, not a finding that there was nothing left. The
remaining items stay in the roadmap in full rather than being deleted, marked
closed and unfinished, so reopening them costs nothing. The reason to reopen
them is answers that start looking wrong; the reason not to do them now is that
none of them changes what ORIS tells anyone today.

Worth stating plainly, because the plan used to claim the opposite: with these
closed there is no prompt work outstanding that is known to be wrong. The cases
are a measuring instrument, and the instrument being imprecise is a different
problem from the answers being bad.

## 2026-09-10 — The Mac mini runs current code

Three checkouts were pulled and synced on the mini, and the scheduler daemon was
restarted. Before this the mini had been running an ORIS old enough that its
podcast tool allowlist named a Net-Razor tool that no longer exists, so both
podcast graphs failed to load and the terminal interface would not start there
at all.

The order was the substance of this change rather than an afterthought. Net-Syphon
went first because ORIS is its caller and now sends `max_characters` on every
retrieval batch. A Net-Syphon without that field forbids unknown arguments and
rejects the whole request, so ORIS arriving first would have taken Web Research
down completely. A provider ahead of its caller is compatible; a caller ahead of
its provider is not. That is the rule the deploy order encodes, and it is why
"deploy everything together" was rejected.

Each checkout carries a different extra and syncing without it fails quietly
rather than loudly. Net-Razor without `--extra whisper` loses transcription, and
the failure surfaces at the first episode with no publisher transcript, in the
middle of an unattended overnight run. ORIS without `--extra tui` loses
`textual`, and `oris-tui` simply does not start.

Only the scheduler was restarted, and the reason is worth keeping. No MCP server
is a daemon here: the official adapter spawns a fresh stdio subprocess per tool
call and tears it down afterwards, so new provider code is live on the next
call with no restart at all. The scheduler is the only process that holds ORIS
code in memory across a pull. Missing that distinction is what left podcast
catch-up failing on the mini for four days against an allowlist that had already
been fixed on disk.

Nothing needed migrating. The podcast read-state table creates itself on first
use under the service account's own ORIS home.

Still unproven, and deliberately left open: no scheduled job has yet fired
unattended on the mini. Installing a daemon and watching a daemon do its work at
03:00 with nobody logged in are different claims.

## 2026-09-07 — Web Research uses Net-Syphon search and page retrieval

Replaced direct Tavily access with the existing official `langchain-mcp-adapters`
connection pattern and runtime discovery of only `net_syphon_search_web` and
`net_syphon_get_pages`. No new transport, provider selection, retry policy or
mirrored MCP schemas were added. The newer LangChain MCP namespace is beta;
migrating every existing integration was unnecessary for this change.

One research run searches once, selects the first three results, and requests
one retrieval batch. Successful pages supply at most 8,000 characters each to
tool-free synthesis. Failed pages are omitted with partial coverage disclosed;
if none can be retrieved, the run fails rather than treating previews as page
content. Requested URLs, reported final URLs, retrieval times and truncation
remain distinguishable. Existing date-specific claim restrictions stay in place;
hosted date filters do not independently prove publication dates.

Net-Syphon loads its own protected provider configuration. ORIS now needs only
an optional absolute interpreter path, resolved when Web Research is first used.
The Tavily adapter, dependency and provider-only tests were removed; general
certificate-trust tests were retained separately. The obsolete Web Evidence
design was deleted because it prescribed public providers, local browsers and
stealth features that are not the approved architecture.

Normal graph tests exercise filter forwarding, the three-page budget, partial
retrieval, all-failed retrieval and tool-free synthesis with deterministic model
doubles. Live hosted retrieval and semantic evaluations remain pending operator
configuration. No credentials, schedules or running services were changed.

Unlike Net-Syphon's metadata-only audit, existing ORIS traces/checkpoints and
evaluation reports can retain retrieved text. Their existing local storage and
retention boundaries still apply; this change does not promise body-free ORIS logs.

## The July 29, 2026 snapshot


The project reached that point in four planned steps, all since completed. The
snapshot is summarized here rather than reproduced. It was written in the future
tense, and every claim in it about what was "not yet built or approved" has been
overtaken by the dated record below.

- **Step 1 — Web Research specialist.** A compiled graph with fixed edges:
  `validate_request`, `plan_search`, `search_web`, a structured
  `synthesize_answer`, and a deterministic `validate_answer`. ORIS-owned search
  request, result, and response models sit behind a provider-independent
  `WebSearch` interface with the official `TavilySearch` integration behind
  that, and a typed cited-answer contract keeps source URLs application-owned.
- **Step 2 — Local visibility and evaluation.** Optional local Phoenix tracing
  through the official OpenInference LangChain instrumentor, with analytics
  disabled, loopback-only access, and 14-day retention. A versioned set of four
  representative Web Research questions, and a runner writing one timestamped
  JSON report of answers, sources, latency, and errors.
- **Step 3 — Interactive assistant.** An `oris` chat graph over LangGraph's
  `MessagesState` with a fixed conditional route between direct chat and Web
  Research; a command-line front end invoking the compiled graph directly with
  no separate server; durable history through the official SQLite checkpointer;
  and a separate SQLite FTS5 archive queried explicitly through `/recall`.
- **Step 4 — Scheduled operation.** Deferred at the time of the snapshot. Its
  accepted design — a project-root `schedules.toml` as the source of truth, one
  APScheduler process recreating schedules at startup, a transitional per-user
  LaunchAgent, and timestamped Markdown artifacts as the deliverable — is
  recorded in [ADR 002](architecture/002-project-owned-scheduling.md) and was
  implemented across the August 8 milestones below.

Three things the snapshot ruled out have since been approved and built:
automatic routing among specialists, MCP integration through Net-Razor, and a
bounded defensive Threat Intel specialist behind an explicit command. The
reasoning for each is in the dated entries and the architecture records.
Remote-write tools, autonomous side effects, and n8n remain excluded.

## Milestones after the July 29 snapshot

### Manual scheduled-job runner — 2026-08-08

- Added `oris-run-scheduled <job-id>` to run one configured Web
  Research job without starting a scheduler.
- Added an isolated UUID run identity and a durable JSON history record that is
  first written as `running`, then completed as `succeeded` or `failed`.
- Added atomic timestamped Markdown reports for successful runs under
  `artifacts/scheduled/<job-id>/`.
- Added scheduled-report ingestion into the existing SQLite FTS5 knowledge
  repository. Failed graph runs create neither a report nor a knowledge entry.
- Kept APScheduler out of the project until the manual vertical slice is
  reviewed.
- Verified the behavior with injected fake graphs: 71 tests passed and 9 live
  tests were skipped. Ruff and package builds also passed.

### First scheduled-job validation — 2026-08-08

- Enabled `weekday-ai-news` in `schedules.toml` for 07:00 Monday through Friday
  in `America/Detroit`.
- The first manual run succeeded operationally and retained JSON run history,
  a Markdown report, and a searchable knowledge document under run ID
  `2c9ce82d-48f9-4609-aea6-34858be5c119`.
- Phoenix trace `c7a99df3f2043eb20efcee5288680d3d` showed the complete fixed graph path and
  no execution errors.
- `/recall` found the scheduled report and answered from it.
- Semantic review did not accept the research result. The planner translated
  "yesterday" to `time_range="year"` and removed the recency term from the
  query, so Tavily returned broad background pages. The synthesizer correctly
  stated that the evidence could not answer the requested timeframe.
- The initial policies retain all scheduled run records and reports until
  measured storage growth justifies limits. A normal future scheduler shutdown
  will stop new starts and wait for an active run to finish.

### Scheduled recency correction — 2026-08-08

- Updated the version-controlled search-planning prompt with general mappings
  for the four supported relative ranges and exact resolution of `today` and
  `yesterday` from the supplied current date.
- A focused live planner call changed the failed plan from a one-year search to
  `query="most important AI-agent developments 2026-08-07"` with
  `time_range="day"`.
- The repeated scheduled run succeeded operationally under run ID
  `6f0895fb-4e32-4b7c-ae26-8f76804b6e65`; Phoenix trace
  `bdb626a45c32fbd5bf2122dfae022bf7` confirmed the corrected request.
- Semantic review still rejected the report. Tavily returned pages published
  or updated inside the relative window, including a weekly aggregator whose
  snippet mixed several dates. The synthesized answer selected August 8,
  August 6, and August 5 items for an August 7 request.
- Official Tavily documentation confirms that the existing LangChain
  integration also accepts absolute `start_date` and `end_date` filters and
  that the `news` topic provides publication-date metadata. Extending the
  provider-independent request contract to use those controls remains a
  separate approval decision.
- A one-credit provider check passed the absolute bounds through the installed
  official integration without error, but Tavily's `general` topic returned
  five generic 2026 overview pages and no `published_date` values. Absolute
  bounds alone are therefore insufficient for this daily-news requirement.

### Exact previous-day news contract — 2026-08-08

- Added explicit `date_window="previous_day"` and
  `search_category="news"` fields to the scheduled job instead of asking
  Tavily to interpret relative language.
- The manual runner derives absolute dates from the configured schedule time
  zone and records the category, start date, and end date in both graph input
  and durable run history.
- Extended the provider-independent search request and graph state with an
  optional category and mutually exclusive relative or absolute date controls.
  Explicit caller controls take precedence over the model-generated plan.
- Configured separate official Tavily wrappers for general and news search.
  The adapter selects the requested category, passes absolute bounds, normalizes
  RFC publication timestamps, and discards missing or out-of-window results.
- Added the executed search request and normalized publication timestamps to
  synthesis evidence. The versioned prompt requires dated claims to use only
  in-window evidence.
- The final manual run succeeded under run ID
  `9998060b-1813-4124-b912-84d01316bce9`. Its four retained sources were all
  published August 7, 2026, and Phoenix trace
  `5fb16fb5765420a5923e6c8682ae06f7` confirmed the complete argument path.
- Verification completed with 75 passing deterministic tests, 9 skipped live
  tests, and a clean Ruff check. Assistant semantic review accepted the date
  accuracy; user acceptance remains the gate before APScheduler is added.

### Local APScheduler runtime — 2026-08-08

- Rechecked current upstream status before implementation. APScheduler 3.11.3
  is production/stable; APScheduler 4 remains an alpha whose maintainers warn
  against production use. LangGraph's official cron API still requires
  LangSmith Deployment infrastructure.
- Added `apscheduler>=3.11.3,<4.0` as a direct runtime dependency. `tzlocal` is
  its only newly locked transitive dependency.
- Added `oris-scheduler`, which validates `schedules.toml`, registers
  only enabled jobs with official `CronTrigger` objects in the configured time
  zone, and calls the proven scheduled-job runner.
- Kept APScheduler's in-memory job store as planned. Schedules are recreated
  from TOML at startup, each job is limited to one active instance, and no file
  watcher or persistent scheduler database was added.
- Added graceful `SIGINT` and `SIGTERM` handling. Shutdown stops the scheduler
  and waits for an active job to complete.
- A real foreground smoke test registered one weekday job in
  `America/Detroit`, made no early research call, and exited with status 0 after
  `Ctrl+C`.
- Verification completed with 78 passing deterministic tests, 9 skipped live
  tests, a clean Ruff check, and successful source and wheel builds.

### Transitional LaunchAgent tooling — 2026-08-08

- Added a repository-owned plist template for the single per-user scheduler
  service. Individual job schedules remain in `schedules.toml`.
- Added the `orisctl scheduler` wrapper with render, install, uninstall,
  start, stop, restart, and status actions. The wrapper uses the current user's
  exact `launchd` domain and the fixed
  `com.rppalmer.oris.scheduler` service label. Stopping retains the
  installed plist; uninstalling removes it.
- The generated plist runs the virtual environment's scheduler executable
  directly, uses the project as its working directory, keeps the process alive,
  classifies it as background work, and separates standard-output and error
  logs under `logs/`.
- Kept secrets out of the plist. The service reads the existing `.env` through
  the application's normal configuration path.
- Rendered the current machine-specific plist under `artifacts/launchd/` and
  validated it with macOS `plutil`. It was deliberately not copied to
  `~/Library/LaunchAgents/` or loaded before user review.
- Focused deterministic verification passed for stable rendering, exact plist
  contents, idempotent removal, and the precise `launchctl` targets used by
  install, start, stop, restart, and status operations. The public command was
  shortened to `orisctl scheduler <action>`. Full verification completed with
  86 passing deterministic tests, 9 skipped live tests, a clean Ruff check, and
  successful source and wheel builds.
- After user approval, installed the plist as the current user's LaunchAgent
  and confirmed that the installed file exactly matched the reviewed artifact.
- Live status showed the expected executable, schedule file, working directory,
  background process classification, log paths, and one running scheduler
  process. The scheduler registered the single enabled job in
  `America/Detroit` without executing it early.
- Verified stop, start, restart, status, uninstall, and reinstall against the
  real service. Each shutdown completed cleanly with exit code 0, each startup
  registered the job once, and the scheduler was left installed and running.

### Unattended scheduled execution — 2026-08-08

- Temporarily scheduled the existing `weekday-ai-news` job for a same-evening
  trigger, restarted through `orisctl`, and confirmed that APScheduler fired at
  the exact configured minute without running early.
- The first trigger retained failed run ID
  `4c3fb670-7ea8-4d54-bb5d-f8b528835217` when the MacBook briefly had no route
  to the configured oMLX host. It failed during search planning, before Tavily,
  retained its error summary, and correctly produced no Markdown report or
  knowledge document.
- A direct endpoint check showed oMLX reachable again. The controlled retry
  fired exactly at 20:24 EDT and succeeded under run ID
  `0d0b8cce-964e-45da-af49-1ab0d786d9b2` in about 15 seconds.
- The successful run retained its JSON history and cited Markdown report and
  added that report to the Local Knowledge index. The report used the explicit
  previous-day range of August 7 through August 8, 2026, end-exclusive.
- Restored `schedules.toml` to `0 7 * * mon-fri`, restarted the LaunchAgent, and
  confirmed that it remained installed and running. No automatic retry was
  added; the retained failure remains the intentional observable behavior.

### Net-Razor MCP stdio contract — 2026-08-08

- Reviewed the current local Net-Razor checkout and its actual MCP server before
  writing ORIS integration code. The server starts with its own virtual
  environment's Python executable and `-m net_razor.mcp` and currently exposes
  eleven tools.
- Added `langchain-mcp-adapters>=0.3.2,<0.4` as a direct dependency. It is the
  official LangChain integration for converting MCP tools into LangChain tools;
  the MCP Python SDK and its transport/schema packages remain transitive.
- Added optional `NET_RAZOR_PYTHON_EXECUTABLE` configuration so the checkout path
  can change between the MacBook and Mac mini without source changes. The local
  `.env` points to the existing Net-Razor virtual environment; the example stays
  machine-neutral.
- Added a small factory that configures the official stateless stdio client. It
  does not reimplement transport, sessions, tool conversion, or retries, and it
  raises MCP execution errors instead of returning them to a model.
- Added a fixed Community Research allowlist containing only
  `net_razor_research`. Audit, diagnostic, individual-source, and YouTube tools
  are discovered by the client but are not returned across this boundary.
- The opt-in live contract started the real Net-Razor server, loaded the one
  approved tool, and verified its `topic`, `days`, `sources`, and
  `max_results_per_source` inputs. It made no upstream provider call.
- Full verification completed with 90 passing deterministic tests, 10 skipped
  opt-in live tests, a separately passing real Net-Razor stdio contract, a clean
  Ruff check, and successful source and wheel builds.

### Fixed Community Research graph — 2026-08-08

- Added a standalone asynchronous LangGraph specialist with one fixed path:
  validate the source boundary, call `net_razor_research` once, then synthesize
  once with the local model.
- Used the official LangChain tool-call interface and the MCP adapter's
  `ToolMessage` artifact. The graph requires `structured_content` and returns
  that JSON unchanged alongside the answer; it does not reimplement MCP or add
  a Net-Razor response-normalization layer.
- Kept the specialist limited to X and Hacker News. Its explicit defaults are a
  one-day window and at most ten results from each selected source. YouTube and
  all other Net-Razor tools remain outside the graph.
- Added a version-controlled Community Research prompt that treats MCP evidence
  as untrusted data and asks the model to cite only supplied canonical URLs.
- Deterministic tests prove the exact graph path, single tool and model calls,
  unchanged JSON handoff, source allowlist, and failure on text-only MCP output.
- Added a deterministic final citation node. When evidence URLs exist, the
  answer must contain at least one Markdown link; every answer URL must exactly
  match a `canonical_url` supplied by Net-Razor. An honest no-evidence answer
  may omit citations. The JSON itself remains unchanged.
- Full verification completed with 97 passing deterministic tests and 10
  skipped opt-in live tests. The changed files are Ruff-formatted and the full
  project is lint-clean. The graph is not yet connected to chat and has not made
  a live upstream call.

### Live Community Research contract — 2026-08-09

- Added a separately gated live contract that loads the real allowlisted MCP
  tool, requests at most three results each from X and Hacker News over a
  30-day window, and makes one synthesis call to the configured local model.
  Ordinary pytest runs continue to skip all external access.
- The contract retains the complete request, answer, model configuration name,
  and unchanged Net-Razor JSON under `artifacts/evaluations/` for human review.
- The first live run passed its hard contracts and collected three results from
  each source, but semantic review rejected the answer because it reached the
  512-token generation ceiling mid-bullet. This was a prompt-length problem,
  not an MCP, provider, or citation failure.
- Limited the version-controlled prompt to 250 words and five concise bullets
  without increasing the token budget. The repeated run completed with five
  bullets and six valid evidence links; assistant semantic review accepted it
  as a community-signal summary.
- The accepted report is
  `artifacts/evaluations/community-research-20260809T023516Z.json`, backed by
  Net-Razor research call `fa9bd7855537426e929fe55e7ddd0eba`.
- Verification completed with 97 passing deterministic tests, 11 skipped
  opt-in live tests, a separately passing live Community Research contract, and
  a clean Ruff lint check.

### Structured Community Research, CLI integration, and routing — 2026-08-09

- Replaced Markdown parsing with the official model structured-output wrapper.
  Community Research now returns `answer`, `cited_urls`, and the unchanged
  `research_result`; its final node validates every cited URL against the MCP
  evidence's canonical URLs.
- Connected the asynchronous Community Research specialist to the parent graph
  with the documented wrapper-node pattern for graphs whose state schemas
  differ. Added official async graph factories for the LangGraph development
  server and exposed `community_research` as a direct graph ID.
- Converted the CLI to async invocation and the official `AsyncSqliteSaver`.
  This used the existing `langgraph-checkpoint-sqlite` dependency and its
  existing transitive `aiosqlite` dependency; no runtime dependency was added.
- Added `/community <topic>` as an explicit override. It performs one fixed
  Net-Razor request for X and Hacker News over one day with at most ten results
  per source, followed by one structured synthesis call.
- Added a constrained structured-output parent router for ordinary CLI input.
  It can choose only direct chat, Web Research, Community Research, or Local
  Knowledge. Explicit slash commands bypass it, and routing failures close the
  request rather than selecting a fallback.
- Added a versioned five-case routing evaluation. Its live report,
  `artifacts/evaluations/routing-20260809T030416Z.json`, matched all five intended
  destinations; exact semantic matches remain review results rather than
  blocking pytest contracts.
- The revised structured Community Research live contract passed and retained
  `artifacts/evaluations/community-research-20260809T030348Z.json`. The complete
  `/community` CLI path also passed against the real MCP server and local model,
  including async checkpoint restoration and Local Knowledge indexing.
- The first CLI live-test attempt exposed only a pytest stream-capture
  incompatibility with the MCP subprocess. Switching that test from `capsys` to
  file-descriptor capture fixed the harness without changing production code.
- Full deterministic verification completed with 105 passing tests and 13
  skipped opt-in live tests, plus a clean Ruff check.

### YouTube Catch-up contract — 2026-08-09

- Consulted the official LangGraph graph, subgraph, and structured-output
  documentation before defining the specialist boundary.
- Inspected the current Net-Razor implementation and verified the live MCP
  schemas for `net_razor_yt_new_videos` and `net_razor_yt_transcript` without
  contacting YouTube.
- Selected Net-Razor's recommended incremental workflow: one compact discovery
  call followed by one bounded transcript at a time. The bulk channel-digest
  tool is explicitly excluded because its combined transcript output can exceed
  the MCP host's limit.
- Defined a five-video default and ten-video hard ceiling for ORIS's
  total model-work budget, plus sequential processing, structured per-video
  summaries, a final digest, exact citation validation, and no full transcripts
  in public output.
- Removed proposed ORIS copies of Net-Razor's day, per-channel,
  language, and transcript-length rules. Net-Razor remains authoritative for
  provider behavior; ORIS will not compensate for missing MCP
  capabilities.
- Recorded the known gap between Net-Razor marking a transcript processed and
  ORIS completing its summary. Net-Razor must provide suitable
  processing or replay semantics before scheduled unattended use;
  ORIS will not compensate with a second queue or deduplication store.
- The complete contract is in
  [youtube-catch-up-contract.md](youtube-catch-up-contract.md).

### YouTube Catch-up MCP allowlist — 2026-08-09

- Added a separate ordered allowlist containing only
  `net_razor_yt_new_videos` and `net_razor_yt_transcript`; the future specialist
  cannot receive Net-Razor's bulk digest or unrelated tools.
- Reused the existing official `MultiServerMCPClient` and one small shared
  filtering function. No dependency, transport wrapper, schema copy, provider
  validation, or graph code was added.
- Added one unit test proving that unrelated tools are excluded and the two
  approved tools are returned in workflow order.
- Removed the proposed live YouTube schema test before running it. Runtime MCP
  discovery and the future specialist's normal integration test will cover real
  compatibility without mirroring Net-Razor's schema and defaults.
- Verification completed with 106 passing deterministic tests, 13 skipped
  opt-in live tests, and clean Ruff formatting and lint checks.

### Standalone YouTube Catch-up graph — 2026-08-09

- Added a standalone asynchronous `StateGraph` with four fixed nodes: discover
  videos, summarize them sequentially, create one digest, and validate final
  citations.
- The graph uses only the approved incremental Net-Razor tools. It requests one
  compact video queue and then one transcript at a time; it does not receive or
  call the bulk channel-digest tool.
- ORIS enforces only its total model-work budget of five videos by
  default and ten maximum. Net-Razor remains authoritative for provider limits,
  language selection, transcript length, and provider-side processing state.
- Full transcripts remain local to the sequential summary node and do not enter
  graph state, public output, or Local Knowledge. Final synthesis sees only the
  small per-video summaries.
- Added separate version-controlled prompts for one-video summaries and the
  final digest, both using the existing official structured-output model
  wrapper.
- No scheduler, parent router, CLI, retry, custom checkpoint, new dependency,
  or live provider call was added. The graph compiled successfully, the existing
  106 deterministic tests still passed, and Ruff checks were clean; focused
  behavioral acceptance remains the next milestone.

### YouTube Catch-up deterministic acceptance — 2026-08-09

- Added five focused tests covering a bounded multi-video run, sequential
  transcript calls, combined summary input, an empty queue, an unavailable
  transcript, an invalid total budget, and an unsupported citation.
- The combined-digest test proves that the final model receives all successful
  per-video summaries but no full transcript text. Updated the prompts to retain
  important claims in each summary and connect related or conflicting videos in
  the final digest.
- Full deterministic verification completed with 111 passing tests, 14 skipped
  opt-in live tests, and clean Ruff formatting and lint checks.
- The first live evaluation passed the wiring path but found no configured
  `YOUTUBE_CHANNEL_IDS` in Net-Razor. It returned no videos, made no transcript
  or model calls, and retained
  `artifacts/evaluations/youtube-catch-up-20260809T043545Z.json`.
- That empty run is not semantic acceptance. The opt-in evaluation now requires
  at least one summarized video and must be rerun after Net-Razor has a
  configured channel.

### YouTube Catch-up live acceptance — 2026-08-09

- After `YOUTUBE_CHANNEL_IDS` was configured, the live evaluation resolved five
  channels, discovered three new videos, and processed the configured maximum
  of two videos sequentially.
- Both transcript calls succeeded. One transcript was complete and one was
  truncated by Net-Razor's transcript limit; both produced an individual
  summary and appeared in the final digest.
- The two videos covered unrelated subjects. The model correctly kept them
  separate instead of inventing a connection, and both returned citation URLs
  exactly matched the summarized videos.
- The run exposed one deterministic presentation gap: transcript truncation was
  present in video metadata but absent from the top-level caveats. The graph now
  always adds a truncation caveat from Net-Razor's boolean flag, with a focused
  pytest assertion; it does not rely on the model to mention that limitation.
- The accepted live report is
  `artifacts/evaluations/youtube-catch-up-20260809T044149Z.json`. Full local
  verification completed with 111 passing tests, 14 skipped opt-in live tests,
  and a clean Ruff check.

### YouTube Catch-up parent integration — 2026-08-09

- Consulted the official LangGraph subgraph documentation and used its wrapper
  node pattern because the parent chat graph and YouTube specialist have
  different state schemas.
- Added `youtube_catch_up` as one fixed parent destination. The wrapper invokes
  the accepted specialist with its existing defaults and maps only its digest,
  canonical source URLs, and caveats into one assistant message; transcript text
  never enters parent conversation state.
- Extended the constrained router schema and version-controlled prompt with the
  new destination. Added one corresponding case to routing evaluation version
  2, but did not run that semantic evaluation in this milestone.
- The application factory now loads the two approved YouTube MCP tools and
  compiles the specialist when it builds the complete parent graph. No runtime
  dependency, scheduler behavior, dedicated CLI command, or new tool permission
  was added.
- Deterministic verification completed with 112 passing tests, 14 skipped
  opt-in live tests, and a clean Ruff check.

### YouTube Catch-up routing acceptance — 2026-08-09

- Ran routing evaluation version 2 against the configured local model. It made
  six model calls and stopped after each route decision, without invoking a
  specialist, MCP tool, Tavily, or YouTube.
- The report's automatic comparison marked all six expected destinations as
  exact matches: two direct-chat cases plus Local Knowledge, Web Research,
  Community Research, and YouTube Catch-up. Codex inspected the report; the
  user has not reviewed it.
- The retained report is
  `artifacts/evaluations/routing-20260809T050841Z.json`. Pytest acceptance proves
  every result is one allowed route; the reviewed 6/6 semantic match remains an
  evaluation result rather than a brittle blocking assertion.

### Explicit YouTube processing acknowledgement — 2026-08-09

- Reviewed the local Net-Razor implementation and confirmed that discovery had
  treated any successful transcript audit item as completed downstream work.
  This could hide a video when ORIS failed during later synthesis.
- Added explicit processed-video state to Net-Razor and an audited,
  all-or-nothing, idempotent `net_razor_yt_mark_processed` MCP tool. It accepts
  successful transcript call IDs as receipts. A one-time upgrade preserves
  legacy processed IDs, while later audit pruning cannot erase processing state.
- Net-Razor discovery now excludes only explicitly acknowledged videos. A
  transcript fetch alone remains discoverable. Captionless videos retain their
  existing behavior and recur until they leave the recent-feed window.
- Expanded ORIS's narrow YouTube allowlist to three tools. The graph
  retains successful transcript call IDs only in internal state and invokes the
  acknowledgement tool once after final citation validation. Empty results,
  transcript failures, digest failures, and citation failures do not
  acknowledge work.
- The real stdio adapter exposed exactly the three expected YouTube tools without
  contacting YouTube. Net-Razor verification completed with 89 passing tests and
  clean Ruff lint; ORIS completed with 113 passing tests, 14 skipped
  opt-in live tests, clean Ruff lint, and formatting checks on all changed Python
  files.
- Scheduled YouTube use remains a separate milestone because durable report
  persistence and acknowledgement ordering must be defined before extending the
  scheduler.

### Scheduled YouTube contract — 2026-08-09

- Consulted the official LangGraph Graph API, persistence, fault-tolerance, and
  subgraph guidance. The contract keeps processing receipts outside
  user-facing output and treats acknowledgement as an idempotent side effect
  whose order must remain explicit.
- Defined the task-specific scheduled input as explicit `days` and
  `max_videos`, without a natural-language prompt or duplicated Net-Razor
  settings.
- Defined a timestamped Markdown deliverable containing the final digest,
  individual video summaries, sources, caveats, and truncation status, while
  excluding transcripts, raw MCP results, and processing receipts.
- Chose the fixed completion order: create and validate the result, atomically
  write and index the report, acknowledge Net-Razor transcript call IDs, then
  mark the run successful.
- Defined acknowledgement failure as a failed run with its completed report
  retained. This accepts possible duplicate reporting rather than risk marking
  videos processed without a durable report.
- Recorded that filesystem, knowledge, history, and Net-Razor writes do not
  share an atomic transaction. Automated retries, crash reconciliation, and a
  second copy of the specialist workflow remain out of scope.

### Scheduled YouTube configuration — 2026-08-09

- Added separate validated schedule types for Web Research and YouTube Catch-up
  while retaining their shared job ID, enabled flag, and cron expression.
- A YouTube schedule requires explicit `days` and `max_videos` and rejects
  fields that belong to Web Research. Provider-owned channel, language, and
  transcript-limit settings were not duplicated in ORIS.
- Kept the committed `schedules.toml` unchanged. YouTube scheduled execution,
  report writing, and acknowledgement ordering were not implemented in this
  step.
- Full deterministic verification completed with 116 passing tests, 14 skipped
  opt-in live tests, and clean Ruff formatting and lint checks.

### Scheduled YouTube execution — 2026-08-09

- Split the accepted YouTube workflow at its completion boundary without
  duplicating research logic. One preparation graph performs discovery,
  transcript retrieval, summaries, digest creation, and citation validation;
  interactive and scheduled wrappers decide when to acknowledge Net-Razor.
- Added scheduled dispatch for `task = "youtube_catch_up"`. Each run records its
  explicit `days` and `max_videos`, writes an atomic Markdown report, adds that
  report to Local Knowledge, acknowledges successful transcript receipts, and
  then marks the run successful.
- Added deterministic coverage for schedule registration, exact job inputs,
  report contents and exclusions, persistence-before-acknowledgement ordering,
  empty results, preparation failure, and acknowledgement failure after a
  report is retained.
- The complete deterministic suite passed with 122 tests and 15 skipped opt-in
  live tests. Ruff lint and formatting checks passed for all 53 Python files.
- The first sandboxed live attempt could not write Net-Razor's external log and
  correctly retained a failed run record at
  `artifacts/scheduled/youtube-catch-up-live/20260809T154932Z-89da51df-1c8c-4f70-9116-0afb22a37ee5.json`.
  A normal-permission rerun succeeded and retained its report and history at
  `artifacts/scheduled/youtube-catch-up-live/20260809T160359Z-1ceaae72-06c5-446f-bb76-42affdd8e7a0.md`
  and the matching `.json` file.
- That live run found recent videos but the selected video had transcripts
  disabled, so the successful report contains the handled caveat and no sources
  or acknowledgement. This validates the real empty-transcript path; the
  deterministic suite protects the acknowledgement ordering. Codex inspected
  the artifacts; the user has not reviewed them.
- The committed `schedules.toml` remains unchanged. No recurring YouTube job was
  invented or enabled on the user's behalf.

### Conversational handoff and current-state research correction — 2026-08-09

- An end-to-end acceptance pass exposed two separate defects. The parent sent
  only the newest message to a specialist, so a supplied ZIP code lost its
  preceding weather question. A strict publication-date rule then rejected
  valid current-weather evidence because weather pages lacked article
  publication metadata.
- Consulted the official LangGraph graph, persistence, messages, and short-term
  memory documentation. Extended the existing structured routing result with a
  standalone resolved request and passed relevant conversation messages to that
  same model call. No additional routing call, tool loop, dependency, or custom
  memory system was added.
- Added a version-controlled direct-chat prompt for truthful capability limits
  and concise clarification questions. Explicit slash commands still bypass
  routing and use their supplied request unchanged.
- Changed handled node failures to remove the failed user turn with
  `RemoveMessage` and retain the failed component and reason in non-message
  state. The CLI displays that reason, while later model context and Local
  Knowledge do not receive a synthetic error response. Older copies of the
  former standard failure turn are filtered from model input.
- Updated search planning so provider date filters represent publication
  recency. Current or historical conditions such as weather keep the resolved
  date in the query without requiring `published_date`; strict scheduled-news
  filtering remains unchanged.
- Deterministic verification completed with 124 passing tests, 15 skipped
  opt-in live tests, and clean Ruff lint and formatting checks.
- The focused live planner check passed both an explicit publication-recency
  plan and a current-weather plan with no publication bounds. Routing evaluation
  version 3 matched all seven expected destinations and resolved the weather
  follow-up to `What is the weather today in ZIP code 48383?`; its report is
  `artifacts/evaluations/routing-20260809T164052Z.json`. Codex inspected the
  report; the user has not reviewed it.
- One exact end-to-end Web Research retry succeeded with five cited weather
  sources, including the National Weather Service. The initial sandboxed live
  planner attempt was blocked before reaching oMLX; the normal-permission rerun
  passed and is the accepted result.

### Ad-hoc news category selection — 2026-08-09

- An explicit `/research` request for yesterday's AI-agent news produced the
  correct absolute publication window but used Tavily's general category. Its
  five results had no `published_date`, so the existing strict date check
  correctly rejected them.
- Added `search_category` to the existing structured search plan using the
  already supported `general` and `news` values. An explicit caller category,
  including scheduled Web Research's fixed `news` category, still takes
  precedence over the plan.
- Added no graph node, retry, fallback, keyword rule, provider abstraction, or
  dependency. Focused deterministic verification proved planned-category
  propagation and explicit-category precedence.
- The exact local-model plan selected `news` with the August 8–9 bounds. The
  end-to-end retry then returned four sources, all published August 8, and a
  cited answer. The existing multi-case live planner check separately produced
  conflicting weekly and absolute controls on one older case; the schema
  rejected that invalid model output, and no recovery machinery was added for
  the isolated semantic inconsistency.
- Full deterministic verification completed with 126 passing tests, 16 skipped
  opt-in live tests, and clean Ruff lint and formatting checks.

### Community topic preparation — 2026-08-09

- The end-to-end acceptance run showed that Net-Razor returned no results when
  Community Research received the full instruction `What are people on X and
  Hacker News saying about LangGraph?`, while the concise topic `LangGraph`
  returned ten X results.
- Consulted the official router guidance, which allows the routing step to
  decompose a request and pass a destination-specific query to a specialist.
  Updated the existing structured router prompt so Community Research receives
  only its concise topic. No graph node, model call, parser, dependency, or
  Net-Razor behavior was added.
- Explicit `/community <topic>` remains a deterministic override and continues
  to pass the supplied topic unchanged.
- Routing evaluation version 4 matched all seven expected destinations and
  produced `LangGraph` for the Community topic. The report is
  `artifacts/evaluations/routing-20260809T230144Z.json`.
- An isolated ordinary-chat request then sent `LangGraph` to the real Net-Razor
  MCP server, received ten X results and no Hacker News results, and returned
  five cited X sources. The answer ended in the middle of a sentence and was
  recorded for separate review.
- Phoenix later confirmed that this response stopped normally after 287 output
  tokens, below the 512-token ceiling. The ceiling did not truncate the answer.
- Full deterministic verification completed with 126 passing tests, 16 skipped
  opt-in live tests, and clean Ruff lint and formatting checks.

### Complete Community synthesis with oMLX — 2026-08-09

- A live Community answer ended with an unfinished phrase. Phoenix showed a
  normal `stop` after 287 output tokens, below the existing 512-token ceiling,
  proving that the ceiling was not responsible.
- Tightening the prose prompt while retaining strict JSON-schema generation did
  not help; the next live answer stopped at the same kind of unfinished phrase.
  The same evidence produced complete prose when strict schema generation was
  removed, isolating the problem to that structured-output path with the
  configured Qwen/oMLX combination.
- Tested LangChain's official `json_mode`. Its first output contained complete
  prose but represented `answer` as an array, which Pydantic correctly rejected.
  An explicit instruction that `answer` must be one JSON string produced a
  complete four-bullet answer that passed the existing Pydantic schema.
- Community Research now uses official JSON mode with the clarified prompt. It
  retains the Pydantic output validation, 512-token ceiling, citation checks,
  and fixed graph path. No custom parser, retry, graph node, model call, or
  dependency was added.
- The implemented live workflow returned four complete bullet points and five
  validated citations. Its report is
  `artifacts/evaluations/community-research-20260809T232215Z.json`.

### Planned Local Knowledge retrieval — 2026-08-09

- Reproduced the noisy recall against the retained archive. SQLite FTS joined
  every natural-language word with `OR`, so generic words matched an unrelated
  Pistons chat. BM25 also ranked short older reports above longer newer reports,
  and a prior recall answer outranked its original evidence because every
  successful CLI response had been re-indexed.
- Added one constrained Local Knowledge planning call with exactly three
  outputs: concise search terms, `chat`/`scheduled_run`/either source selection,
  and `relevance`/`newest` ordering. SQLite remains the search engine; no
  embedding model, semantic database, reranker, dependency, or custom model
  client was added.
- Newest plans retrieve one document. Relevance plans retain the existing limit
  of five. Local Knowledge answers are no longer indexed as new chat knowledge,
  preventing recursive copies while the original evidence remains searchable.
- Clarified that bracketed citations inside an archived report belong to that
  report's external sources. Local Knowledge cites the archive document number
  instead.
- A live run against a temporary snapshot planned `weekday AI news report`,
  selected only scheduled reports, ordered newest, retrieved the August 9
  report, and answered all three developments using archive source `[1]`. The
  real knowledge database was not modified.
- Full deterministic verification completed with 129 passing tests and 16
  skipped opt-in live tests. Ruff lint and formatting checks passed for all 53
  Python files.

### Concise direct-chat default — 2026-08-09

- The acceptance run showed that a simple router-versus-specialist explanation
  expanded into multiple sections, code examples, a comparison table, and an
  analogy even though the user had not requested that depth.
- Updated only the version-controlled direct-chat system prompt. It now leads
  with the answer, uses short prose or a short list by default, avoids optional
  formatting and background, and expands when the user explicitly requests a
  detailed or step-by-step response.
- Added no graph change, output truncation, model parameter, retry, dependency,
  or deterministic assertion about model wording.
- Two ordinary live questions returned 205 and 134 words. An explicitly
  detailed request returned a 293-word step-by-step explanation, confirming
  that the concise default does not prevent requested depth.

### Final core acceptance pass — 2026-08-09

- Ran the real CLI with temporary checkpoint storage and a snapshot of the
  knowledge database. The normal ORIS conversation and knowledge
  databases were not modified.
- Direct chat returned the accepted concise router-versus-specialist
  explanation. Web Research answered the August 8 AI-agent news request with
  four dated sources.
- Ordinary natural-language Community Research reduced the request to the
  `LangGraph` topic, collected ten X results and no Hacker News results, and
  returned a complete four-bullet answer with four X citations.
- YouTube Catch-up found two new videos. It summarized and cited the available
  MeidasTouch transcript, reported the unavailable Pistons transcript as a
  caveat, and completed the normal Net-Razor acknowledgement step.
- Local Knowledge selected the scheduled-report source, newest ordering, and
  exactly one August 9 `weekday-ai-news` report. Its three claims consistently
  cited archive source `[1]`, and the derived recall answer was not added back
  to the temporary knowledge index.
- After the active conversation retained ZIP code `48383`, `/new` created a new
  session. A follow-up asking for weather at the same ZIP code requested the ZIP
  again, confirming that conversation context did not cross the session
  boundary automatically.
- All six core paths completed without an application error. The accepted
  deterministic baseline remains 129 passing tests, 16 skipped opt-in live
  tests, and clean Ruff lint and formatting checks.

### Hybrid MCP architecture direction — 2026-08-10

- Chose a hybrid architecture: fixed specialist graphs remain responsible for
  predictable research, citations, scheduling, persistence, and ordered side
  effects.
- Clarified that MCP standardizes transport and tool invocation, not the names,
  schemas, outputs, or guarantees needed to swap unrelated tools directly.
- Recorded replaceable ORIS capability adapters as the target boundary. No
  provider-selection configuration or speculative adapter will be added until
  a real second backend exists.
- Deferred an optional dynamic MCP exploration agent. If approved later, it
  will be interactive, read-only, explicitly allowlisted, bounded, and separate
  from scheduled or persistence-sensitive workflows.
- This was a documentation decision only. Source code, configuration,
  dependencies, tests, and runtime behavior did not change.

### Terminal interface wired to real data — 2026-08-12

- Replaced the placeholder terminal interface with a working one over the same
  compiled graph, the same command table, and the same knowledge archive as the
  command line. The graph call runs in a Textual worker, so the long part of a
  turn does not block the interface and a raised error costs the turn rather
  than the session. Everything around it — session listing, transcript replay,
  trace reads, evidence listing, the archive write — runs on the event loop,
  measured later at about 4 ms per turn and recorded as a known cost.
- Moved the command vocabulary to `src/oris/commands.py`. Both front ends now
  parse one table, so neither can support a command the other does not.
- Added `src/oris/observability.py`: read-only queries against Phoenix's own
  SQLite file. No Phoenix client, no running server. It recovers each run's
  request, mode, and thread from the OpenInference attributes on the root span,
  which is what turns a list of timings into a list of turns.
- Added session listing and transcript replay over `checkpoints.sqlite`. A
  session is named by its most recent request: naming it by the first one meant
  a long-running session carried a name from days earlier next to a timestamp
  from minutes earlier, which read as unrelated data.
  Thread IDs come from SQL because `SqliteSaver.list()` requires a thread_id;
  every per-thread read goes through the checkpointer. Choosing a session writes
  `data/current_session`, so both front ends resume the same conversation.
- Prompt viewing shows the system prompt each model call was actually given,
  read from the trace rather than from `src/oris/prompts/`. Prompt editing was
  considered and rejected: it would make the interface a second, unversioned
  source of prompts.
- Evidence is reachable from one tab only. `e` and the other run-scoped keys
  are disabled and hidden outside Activity through Textual's `check_action`,
  and `/threat show` from the chat switches tabs rather than opening a second
  entry point to the same viewer.
- Stored evidence is matched to the run that produced it by timestamp
  containment. Nothing records the link, and inventing an index was not worth
  it for a correlation the filenames already support.
- Session deletion removes the conversation through the checkpointer's own
  `delete_thread` and its archived answers through a new
  `KnowledgeRepository.delete_by_source_ref`, behind a confirmation that states
  the count of both. Phoenix traces are left alone. Deleting the active session
  starts a fresh one rather than leaving the interface pointing at a gap.
- Every external *read* degrades to an explanation rather than an error: no
  Phoenix database, an unreadable schema, no checkpoints, and no reports are
  all ordinary states. Rendering what a successful read returned did not
  degrade, which a later review found and a later entry records.
- Deterministic baseline after this work: 212 passing tests, 17 skipped opt-in
  live tests, clean Ruff lint and formatting.

### Foundation review fixes — 2026-08-13

A max-effort review of the foundation produced thirteen findings. Everything
below was fixed against the running system, one change at a time, with the
review treated as evidence rather than as instruction: three of its claims did
not survive contact with the code and are recorded here as corrections.

- **The terminal interface could be closed by a request that mentioned a
  path.** `DataTable` runs string cells through rich's markup parser, so a
  request containing `[/var/log/syslog]` raised `MarkupError` in the table's
  idle handler and took the application down. Because the activity table is
  rebuilt from the trace store on every start, the interface stayed shut until
  the trace aged out. Runtime text is now added as `Text`, which is the
  discipline the command line already documented.
- **`/threat report` discarded findings when a request named more than one
  indicator.** The pivot was keyed by field and then by source, so provider
  names repeated across subjects and one indicator's answer silently replaced
  another's — an abuseipdb confidence of 0 and of 100 collapsed to whichever
  came last. It is now keyed by subject, then field, then source, and failed
  providers keep a per-subject code. Measured against a real one-indicator,
  ten-provider report the pivot is 84% of the raw fan-out, so what justifies
  putting it in the conversation is the legibility of the reorganisation, not
  a size saving. ADR 001's claim of "about a fifth" was wrong and is corrected.
- **Nothing but the model had a timeout.** MCP sessions now carry a read
  timeout — without one the SDK skips its own guard entirely and a request
  waits forever, which is an endless spinner interactively and a held job slot
  in the scheduler. Node ceilings were added only where a node makes many calls
  it cannot individually bound: evidence collection and video summarisation.
- **The router's prompt did not say to treat earlier messages as untrusted.**
  One line, no schema change.
- **Web search was unbounded at every layer, and the review's recommended fix
  was illegal.** LangGraph refuses a node timeout on a synchronous node,
  because Python cannot cancel a blocking call in place; `search_web` was
  synchronous. Verified in the installed library: `langchain-tavily` posts
  through `requests` with no timeout argument, and through aiohttp with a
  300-second overall and 30-second connect ceiling. The tool exposes no timeout
  setting, so the search capability is now asynchronous end to end, which is
  how the call acquires a deadline at all. The scheduler reaches it through the
  async API for the same reason.
- **Storage moved to a fixed `~/.oris`.** Relative defaults resolved against
  whatever directory a process started in, so the interactive session, the
  scheduler under its LaunchAgent, and a shell one level down each built a
  private conversation history and knowledge index while reporting nothing;
  `/recall` simply stopped finding yesterday's answers. Configuration moved
  with it. A leading `~` in an override is now expanded, because otherwise the
  natural way to write one creates a directory named `~`.
- **Deleting a conversation left its threat evidence behind** for up to a
  month — the most sensitive files ORIS writes. Reports now name their
  conversation in the filename and the header, so deletion finds them without
  an index that could fall out of step, and the confirmation counts them. The
  filename splits on `-`, so the thread is last and is the only field allowed
  to contain one.
- **Evidence failed to attach to its own run on a sub-second boundary**, and
  could attach to a run in another conversation. Filenames keep whole seconds,
  so a report written a fraction of a second into a run dates from just before
  it started; the comparison now allows exactly that much, and the conversation
  narrows the candidates before the time picks the turn.
- **Local Knowledge had no citation check and no bound on its evidence.** It
  now rejects a citation pointing at a document that was never retrieved, but
  still allows an answer that cites nothing, because this specialist is told to
  say when the archive cannot answer and that response is honest precisely
  because it has no citation. Each document is truncated to 3,000 characters
  with the cut announced.
- **`/threat show *` opened a report** instead of reporting an unknown ID: the
  ID reached `Path.glob`, where `*`, `?`, and `[…]` are patterns. It is checked
  against the shape it is generated in first. Not a traversal; the review
  probed that and found none.
- **Importing the composition root created a database.** The knowledge
  repository built its schema in its constructor, so importing that module — to
  read a setting, to collect a test, to list graphs for the development server
  — wrote a directory and a file wherever the process resolved the path. The
  schema is now created on first use.
- **The live LangSmith credential was removed** from the environment file, and
  `langgraph.json` no longer declares an `env` file at all: ORIS reads its own
  configuration from a fixed path, so no separate process needs to be handed
  the whole file. Nothing had ever read the key — settings ignore unknown
  variables and add nothing to the environment — but the development server
  would have.
- **The two front ends stopped duplicating each other.** The command reference,
  the reading of a typed line, and the archive-on-success rule now live in one
  place each. The terminal interface accepted `/quit` and the command line did
  not, which is the drift a shared vocabulary exists to prevent.

Corrections to the review, which was written without running the code:

- Its central timeout recommendation was impossible as written, as above.
- `dist/` was described as empty; it held a stale wheel and sdist, now removed.
- `create_youtube_catch_up_graph` was listed as dead. It has no production
  caller but eight test callers, and deleting it would add code rather than
  remove it, so it stays. `Trace.span_count` and
  `WebSearchResponse.provider_response_time_seconds` were genuinely unread and
  are gone; `provider_request_id` stays because a live contract test reads it
  and it is the handle to quote to the provider; `relevance_score` stays
  because the planned web-evidence MCP boundary specifies it.
- The archive-on-success block was described as duplicated four times. Two of
  those build a scheduled-run document keyed by report path, which is a
  different fact, not the same one written twice.

Deterministic baseline after this work: 244 passing tests, 17 skipped opt-in
live tests, clean Ruff lint and formatting. Storage was measured while doing
it: everything ORIS owns is 2.4 MB, against Phoenix's own 36 MB, which settles
the plan's storage-retention deferral without building anything.

### Verifying the review fixes against reality — 2026-08-16

The fixes above were verified against fakes. Running them against real services
found five defects, all of one kind, and every one of them had a green test
sitting on top of it.

- **Moving the search to the asynchronous path broke every search.** `requests`
  bundles certifi and always has root certificates; aiohttp uses Python's
  default SSL context, which on a python.org macOS build reads a `cert.pem`
  that exists only once `Install Certificates.command` has been run. Measured:
  that context held **zero** certificates against certifi's 121.
- **The first repair was correct and useless.** aiohttp builds its verified
  context once, at *its own* import, and caches it in a module global — its
  source says so in a comment. Repairing the environment when the Tavily client
  was constructed happened long after `langchain_tavily` had already frozen an
  empty context. The repair now runs in the package's `__init__`, the one place
  guaranteed to execute before any `oris` module body. Verified by a real
  handshake to `api.tavily.com`.
- **The evaluation runner had been broken by the same change.** It still called
  the graph synchronously, which LangGraph refuses once a graph holds an
  asynchronous node, so every case would have been recorded as a failure the
  next time a prompt change needed measuring.
- **Two live contracts had been broken by it too** — the Tavily one called the
  search without awaiting it, the Web Research one called the graph
  synchronously. Neither had been run, so neither had said so.
- **A `/threat` run looked silent.** It was not: the interface showed a label
  and a timer, but the label never changed. The traces say why that matters — a
  real run took 29 seconds, **23 of them inside the final model call**. Turns
  are now streamed and each graph node is named as it *starts*, which is why
  this reads the debug stream rather than node updates: an update arrives on
  completion, exactly too late to say what is running. `subgraphs=True` is what
  makes it useful, because the specialists' own nodes are where the time goes.
- **That status was then invisible anyway.** It and the prompt were docked to
  the same edge; the prompt is three rows tall against the status line's one,
  their regions overlapped, and the prompt was composited over the top. The
  widget's content read correctly throughout while the painted screen contained
  none of it.

The common cause, worth stating once: **a check that asks the component under
test what it did will agree with it.** A mock graph agreed with the runner about
a calling convention that had become illegal. A certificate test built a fresh
SSL context rather than reading the one aiohttp had cached. A status test asked
the widget to render its own line, which a covered widget still does perfectly.
Two diagnostic probes failed the same way and were caught before being reported.
Tests now read the result — the painted screen, the real compiled graph, the
cached context — and each was proved by reverting its fix and watching it fail.

Test rationale, per the project rules, for the three tests added. *Invariants:*
the evaluation runner can drive the real graph and read the state keys it
depends on; aiohttp has a root store by the time it is imported; the status is
painted where the reader can see it. *All deterministic* — graph wiring, import
ordering, and layout geometry, with no model involved. *All generalise* — they
assert that trust exists rather than which bundle, that a case completes rather
than what it says, that the label appears rather than where. *All belong in
pytest* rather than the evaluation set, being startup and interface contracts
whose failure is silent and total. The certificate test's honest weakness: on a
correctly installed interpreter it passes regardless, so it detects the
regression only on a machine that has the underlying problem.

**Fifteen of the seventeen live contracts were then run against real services
and pass**, and the two YouTube contracts followed once their side effects were
approved: they acknowledge processed videos back to Net-Razor, which is a real
change to the user's data. **All seventeen now pass.** Community Research failed
once with a connection error during synthesis and passed on retry in 15 seconds,
recorded as a transient oMLX blip under concurrent load rather than a defect.

Documentation was brought back in line at the same time. The history file
carried 380 lines of the July 29 plan snapshot, written in the future tense,
including claims that had gone false. The active plan mixed open questions with
decisions already settled against a measurement; those became two sections. Its
claim that everything ORIS stores lives under `~/.oris` was overstated —
scheduled reports and run history still resolve relatively — and that is now
recorded accurately as an open question rather than quietly changed.

Deterministic baseline: 247 passing, 17 skipped, clean lint and formatting.

### Phoenix as a supervised service — 2026-08-16

- **Phoenix had been down for two days and nothing said so.** The only signal
  was an empty activity pane, and the only way to start it was remembering a
  shell script in another terminal. Nothing had been traced since 2026-08-14
  18:38.
- **ORIS had two ways of launching its own services.** The scheduler ran from an
  absolute path inside the project's virtual environment under launchd; Phoenix
  ran from a shell script that called `uvx` off PATH and restated the trace
  directory in its own words, with a comment conceding the two had to be kept in
  step by hand. Both now render the same way: one label built from the service
  name, one absolute executable in `.venv/bin`, one pair of logs named after it.
  A test asserts that rule across every service rather than leaving it to be
  remembered.
- **The collector is launched through its own console script, not `uvx`.** `uvx`
  runs the collector as a *child* rather than replacing itself, so launchd
  supervised a wrapper: measured, a stopped service left the previous collector
  alive holding port 6006, and its replacement then failed to bind the gRPC port
  and crash-looped under `KeepAlive`. Verified after the change that the launchd
  job ID and the process holding the port are the same, that a restart replaces
  it leaving no orphan, and that the scheduler is untouched throughout.
- The collector's environment is derived from ORIS's own settings, so the
  directory ORIS reads and the one Phoenix writes cannot drift.
- **The activity pane could not distinguish three different empty states.** It
  now separates a store that has never recorded anything from one holding other
  sessions' runs, naming the newest entry and its age; it says how many runs the
  session scope is hiding; and it counts conversation turns beside traced runs.
  That last one matters because the two are different sets — a failed request is
  removed from the conversation but keeps its trace, and a turn taken while the
  collector was down stays in the conversation with no trace. One real session
  had one of each and shared nothing between the two panes.
- A failed ThreatSyft call is attributed to the request rather than borrowing
  the subject's name, which had produced entries reading
  `{"not-an-ip": {"not-an-ip": "invalid_indicator"}}`.

Deterministic baseline: 257 passing, 17 skipped, clean lint and formatting.
All 17 live contracts passing against real services.

### Telling every synthesis prompt what day it is — 2026-08-17

- **Only the search planner knew the date.** Web Research, Threat Intel, Local
  Knowledge, Community Research, and direct chat all synthesized without it, so
  a specialist asked to judge whether evidence is current had nothing to judge
  it against, and direct chat answered as of its training cutoff with no way to
  know it was doing so. Observed before the change: a Web Research answer placed
  a page of unknown vintage beside genuine current reporting and ranked them
  the same.
- The date is appended per call rather than folded into the packaged prompt at
  import, because the scheduler and a terminal session are long-running
  processes that outlive the day they started on.
- The planner keeps supplying the date in its human turn, where its prompt is
  written to expect it, and now takes the wording from the same helper so the
  line has one definition. Its wire format is unchanged, which its existing test
  asserts byte for byte.
- YouTube Catch-up was deliberately left out: both its prompts already receive
  each video's `published_at`, which is the only date judgement they make.
- No new tests. The invariant — the composed system message carries today's date
  — was added to the message-inspection assertion each specialist's existing
  test already makes. It is deterministic because ORIS builds that message
  itself, and it names no example date, so it holds on any day the suite runs.
  Whether knowing the date *improves* an answer is semantic and belongs to the
  evaluation set instead.

Deterministic baseline: 257 passing, 17 skipped, clean lint and formatting.

### Reading a paged MCP result to its end — 2026-08-17

- **YouTube Catch-up read the first page of a transcript and called it the
  video.** Net-Razor serves a long transcript in parts of about 40 KB and
  reports `part`, `part_count`, `offset`, `next_offset`, and `truncated`;
  ORIS read one response, noted "transcript truncated" as a caveat, summarized
  that part, and then acknowledged the video back to Net-Razor. Acknowledgement
  removes it from the queue, so the rest of a long video was lost permanently.
  Nothing failed and nothing looked wrong — the digest was simply built from the
  opening minutes.
- **`truncated` never meant what it was being read to mean.** On that tool it
  says only that the transcript spans more than one part, and it is set on the
  final part too. `next_offset` is the field that says whether anything is still
  unread. The video is now reported truncated when parts remained and ORIS
  stopped, not when the provider split the response.
- **Each part is summarized on its own rather than concatenated.** Keeping one
  part in context is the reason Net-Razor pages at all; joining the parts and
  summarizing once would rebuild exactly the oversized input the paging avoids.
  Parts after the first are served from Net-Razor's local storage, so following
  the chain costs nothing upstream.
- **Three parts per video is an ORIS budget, not a provider limit.** Net-Razor
  cannot know how many model calls one catch-up run can afford, and the run has
  a fixed 900-second timeout. Three parts covers roughly two and a quarter hours
  of speech. A video past that is summarized from what was read and reported
  truncated. The worst case triples the summary calls a run can make, and its
  interaction with the run timeout is unmeasured against real long videos.
- Net-Razor's other two tools in ORIS's allowlist do not page: `net_razor_research`
  returns every source's results in one response bounded by
  `max_results_per_source`, and `net_razor_yt_new_videos` returns a compact
  queue. Community Research needed no change.
- The two new tests protect the offset chain being followed to its end and the
  part budget stopping honestly rather than silently. Both are deterministic
  tool-call contracts against a scripted double. The existing test had driven
  truncation with a single-part response carrying `truncated: true`, a shape
  Net-Razor never emits; its double now speaks the real contract.

Deterministic baseline: 259 passing, 17 skipped, clean lint and formatting.

### One evaluation runner for four specialists — 2026-08-17

- **The runner was Web Research's, not a runner.** It hardcoded one case file,
  one input key, and one result shape, so the four specialists without a
  versioned set could not get one without a second copy of it. It now holds one
  small table of how each specialist is asked and where its answer and citations
  live — `query` against `topic` against `request`, `sources` against
  `cited_urls` against `sources_used` — and a set names the specialist it
  belongs to.
- Versioned case files added for Local Knowledge, Community Research, and
  Threat Intel. The reports they produce record what was asked, what came back,
  what it cited and how long it took; there is no scoring and no model grading
  another model's prose. Judgement is a person reading two reports side by side.
- **`version` is no longer pinned to a single number.** Each file carries its
  own, and its job is to tell a reader whether two reports asked the same
  questions. Pinning it made sense with one file and is wrong with five.
- The report's `sources`/`source_count` became `citations`/`citation_count`,
  because what a specialist cites is a web result, an archive document, a URL,
  or a provider name depending on which one it is. Reports written before this
  use the older key names.
- One test drives every specialist in the table through its real compiled graph
  with scripted dependencies. It exists because a wrong key is invisible until a
  live run fails partway through and produces no report — and because a graph
  double would have agreed with whatever call the runner made, which is how the
  runner previously came to be calling a synchronous `invoke` on an
  asynchronous graph. Running it found the calling convention correct for all
  four.
- **This does not close the evaluation-coverage item and is recorded in the plan
  as unfinished.** Local Knowledge and Threat Intel cases run against live state,
  so two reports differ for reasons unrelated to the prompt; judgement is
  entirely manual with no recorded per-case verdict; YouTube Catch-up takes no
  question and does not fit this shape at all; and the cases are a first draft
  written against the prompts' stated rules rather than against observed
  failures.

Deterministic baseline: 260 passing, 17 skipped, clean lint and formatting.

### What the first evaluation run found — 2026-08-18

- **Running the new evaluation set for real found three defects, none of them
  in the specialist the run was aimed at.** The set was written the day before
  against the prompts' stated rules. Its first live run was the first time
  anything checked those rules against real archives and real feeds.
- **The knowledge archive matched exact word forms.** Six documents said
  "scheduled" and a question about "schedules" reached none of them. On its own
  that would have returned nothing, which is a visible failure. But search ORs
  its terms together, so the miss on the important word was filled by unrelated
  documents sharing a common one, and a question about how ORIS schedules jobs
  came back with dynamic-DNS threat enrichment. A confident wrong answer, not an
  empty one. Switching FTS5 to the porter tokenizer fixed it: on the real
  archive that question now returns the five scheduled reports.
- **Changing the tokenizer was not enough on its own.** The table is created
  with `IF NOT EXISTS`, so every archive already on disk would have kept the old
  tokenizer while the code claimed otherwise — the worst kind of fix, one that
  works on a fresh machine and nowhere else. Opening an archive now re-indexes
  it once if it was built the old way.
- **Recency-ordered retrieval asked for exactly one document.** That existed to
  keep a recurring-report question answered from the newest run rather than
  blended across several. The system prompt already says exactly that, and
  enforcing it at retrieval applied it to every question the planner read as
  recency-sensitive. Both orders now retrieve five; recency still decides which
  document is source 1. Verified against the real archive: the recurring-report
  case sees five reports and still answers from the newest alone, so the prompt
  was carrying that rule by itself.
- **The Community Research cases measured nothing.** Every one returned zero
  evidence, which looked like a specialist that could not find anything. The
  cases asked full English questions, and the whole sentence was going to
  Algolia and X as the search term. This specialist never sees a question in
  production — the router strips the request to a bare topic first — so the file
  was testing a path that does not exist. Rewritten as topics, the cases take 25
  seconds instead of 3 and return real posts.
- **I got the Local Knowledge diagnosis wrong twice before querying the
  archive.** First "inert cases", then "a real retrieval defect", then back to
  inert once I actually ran the queries. The two defects found on the way were
  real and are fixed, but neither changed the verdict on those cases. The
  evaluation set is worth running; my reading of it without evidence was not.
- **Whisper transcription for caption-less YouTube videos was planned and then
  killed.** The plan is kept and marked dead rather than parked. Net-Razor's
  entire audit history held four caption failures, so there was nothing to build
  on either side; shortly afterwards YouTube audio stopped being downloadable at
  all, which settled it.

No deterministic baseline is recorded for this entry. It was written on
2026-08-25 from the commits, and the count at the time cannot be reconstructed
reliably: a checkout without the `tui` extra silently collects 26 fewer tests
rather than failing, so any number measured after the fact would be wrong in an
invisible way.

### Podcast Catch-up — 2026-08-19 to 2026-08-25

Net-Razor gained a podcast source with local Whisper transcription. This is the
ORIS side of it: a fifth specialist that discovers new episodes from configured
feeds, gets a transcript for each, summarizes them one at a time, and produces a
cited digest.

**Why it is not built on YouTube Catch-up**

- **It is a candidate replacement for YouTube Catch-up, not a sibling.**
  Collecting from Google keeps getting harder; podcasts with Whisper are a bet
  on a better path to the same thing. That makes the duplication between the two
  correct and permanent rather than a merge deferred to later, because sharing
  code with something scheduled for deletion turns that deletion into an
  untangling. Net-Razor reached the same conclusion independently on its side.
- **The boundary is stated as a test anyone can run.** Deleting the YouTube
  specialist, its prompts, its tool allowlist, its builders, its job type and
  its table rows must leave every podcast test passing. One edit needed inside a
  podcast file means the separation failed. Podcasts have their own prompt files
  for this reason — pointing at YouTube's would have been the quietest possible
  entanglement.
- **One earlier decision was reversed to hold the line.** Both catch-ups were
  briefly given slash commands, `/podcasts` and `/videos`. `/videos` was dropped:
  it added a command for a specialist that may be deleted, and changed YouTube's
  reachability for reasons that were entirely about podcasts.

**The transcript-ordering rule**

- **A published transcript is never replaced by a machine one.** Net-Razor's
  store is first-writer-wins, so transcribing an episode whose publisher
  transcript was never fetched forecloses that better version permanently. The
  published one usually identifies who is speaking and machine transcription
  never does, so this is not an optimisation.
- **Transcription is reachable from exactly one branch**: the first transcript
  page came back with `no_transcript_found`. The decision is made on the first
  page only — a later page failing means a transcript already exists, and
  falling back there would trade it away to recover one page.
- **Every episode reports which backend produced its transcript.** A reader who
  cannot tell will weigh a mangled product name exactly as heavily as one the
  publisher wrote down.

**Timeouts**

- **Transcription gets its own MCP client.** The session timeout is fixed when
  the client is built and the official adapter never passes a per-call override,
  so a separate deadline means a separate client. Sharing one would have given a
  hanging feed fetch 23 minutes to fail in instead of two.
- **1380 seconds is derived, not chosen.** Net-Razor bounds a transcription in
  three stages that run in sequence — a 30-second feed fetch, a 300-second audio
  download, and a 900-second transcriber — so 1230 seconds is the longest a call
  can legitimately take. ORIS waits longer so its deadline never wins the race:
  Net-Razor classifies its own failures, and a transport timeout firing first
  would replace that description with a dead session.
- **That ceiling was not real until Net-Razor fixed it.** The download had no
  total bound, only a gap-between-chunks timeout, so a slow trickle could have
  streamed a large episode for hours. This was one of four concerns raised
  against Net-Razor before building; two of them turned out to be bugs.

**Four things only live feeds found**

- **The run budget was spent on the newest episodes globally.** A show
  publishing daily took six of eight slots and two weekly shows never appeared.
  Net-Razor already caps what each feed contributes, and flattening everything
  into one newest-first list threw that fairness away. Raising the budget does
  not help — it only admits more of the same show. Selection now takes one
  episode from each feed before a second from any.
- **The part budget was fitted to a sample twice and was wrong twice.** Six was
  set against an 83,368-character episode and cut it short. Eight was set just
  above that same sample, and the next week's episode of the same show arrived
  at 103,684 characters and was cut short again. The axis was wrong, not the
  number: a per-episode cap punishes exactly one thing, a long episode, while
  short ones leave the budget unused. An episode is now read until Net-Razor
  stops returning a `next_offset`, and the ceiling moved to the run — sixty
  parts across all its episodes, derived from ten episodes averaging six parts
  at a measured sixteen seconds to summarize one.
- **A good digest was discarded for citing nothing.** Four episodes summarized,
  a solid cross-cutting digest written, and the run died at the last step
  producing no report at all. The prompt never told the model that each supplied
  episode carries a `url` field, so it was asked for something it was never
  shown where to find. Citing a URL that was never supplied is fabrication and
  stays fatal; citing none is a formatting miss, and the report already lists
  every episode with its canonical URL, so it is now a caveat. **This is the
  same defect already recorded against Community Research, which I then copied
  into new code.** Unit tests could not catch it because they mock the digest
  model to always return a citation.
- **`/podcasts` was rejected outright and the command never worked.** The parser
  refuses any slash command with an empty request, because every command until
  then needed a subject. Podcast Catch-up already knows what to catch up on. An
  empty line is now the ordinary way to use it, listed per command so
  `/research` still refuses one.

**Two things copied from the YouTube shape that were wrong**

Discovery returns `items`, not `episodes`. And it has no `caveats` list — a feed
it could not read arrives in `errors`, so without reading those, a run covering
six of eight feeds looked identical to one covering all eight.

**Naming one show**

`/podcasts <show>` returns that show's newest episode alone, matched on the
display name Net-Razor already returns so ORIS never learns a feed URL.
Narrowing to a configured show is not the same as supplying an arbitrary one,
so the capability boundary holds.

Transcription was initially kept out of the interactive graph entirely, on the
rule that a chat turn must never start work that blocks for minutes. That line
was in the wrong place: three of the five feeds in real use publish no
transcript, so naming a show — the only reason to name one — answered "nothing
to summarise" almost every time. What actually matters is how many
transcriptions one run can stack up. A named show is one episode and so at most
one transcription, already bounded at 23 minutes. A catch-up can queue five,
which would hold the interface for most of an hour, so chat still refuses to
transcribe for one.

**Also in this period**

- Every slash command now answers `--help` or `-h`, and `/help` takes a command
  name. `/podcasts --help` had been read as the name of a show, so the command
  most likely to be asked about searched the feeds for a podcast called
  "--help".
- The README gained a section on standing the project up on a second machine,
  since the existing setup notes assumed the machine you were already on.
- One episode, `93bfba91`, was acknowledged by mistake during testing and is
  permanently out of the queue. Acknowledgement is one-way. The cause was
  reproducing a bug with the acknowledging graph when every other test had
  deliberately used the preparation graph.

**Still open**

Chat has no retry on a dropped model call, which has now been hit in normal use.
The scheduled path — `oris-run-scheduled` writing a report, indexing it to
`/recall`, and acknowledging episodes — has not been run end to end.

Deterministic baseline: 301 passing, 17 skipped, clean lint and formatting.

### Selectable chat text — 2026-08-25

- **The conversation looked like it supported copying and never did.** Dragging
  across the chat pane visibly selected, and copying returned an empty string
  every time. Reported three times before it was diagnosed, twice by me from
  memory and wrongly: I first reasoned about the command line, which is not the
  affected front end, and then concluded from `RichLog.ALLOW_SELECT` being
  `True` that the support was already there.
- **`ALLOW_SELECT` means the widget joins the selection protocol, not that it
  can produce text.** Textual works out which characters a drag covers from
  `offset` metadata attached to each rendered segment by its own content
  pipeline. `RichLog` holds pre-rendered Rich output, which carries none, so the
  screen falls back to selecting the whole widget — and `Widget.get_selection`
  then finds nothing to extract, because it only reads `Text` or `Content`.
- **Measured rather than argued.** A drag across a `RichLog` returns `''`; the
  same drag across a `Static` returns the exact characters. Textual's own
  `Markdown` widget behaves like `Static`. That comparison is what settled the
  design; reading the attribute had pointed the opposite way.
- **The chat pane is now a `VerticalScroll` holding one widget per message** —
  `Static` for requests, errors and the command reference, Textual's `Markdown`
  widget for answers. Selection and `ctrl+c`/`cmd+c` are already bound by
  Textual, so no key handling or clipboard code was written.
- **The other three panes were fixed straight after, for the same reason.** The
  Activity tab's span detail, the evidence viewer and the prompt viewer were all
  logs too. Evidence and prompts exist precisely to be taken somewhere else — a
  ticket, an editor — so being unable to lift the text out defeated the point of
  having them. Each is now a single selectable block of text rather than a
  widget per line, because one `Static` already selects across its own lines.
- **The evidence viewer keeps its colours.** Rich's `Syntax` renders to segments
  that hold no character positions, so a drag over highlighted JSON selected
  nothing. Asking `Syntax` to *highlight* instead returns the same colouring as
  a `Text`, which selection can read. No colour was traded away for this.
- The test asserts on extracted text, not on widget types, and deliberately does
  not pin which character a given column lands on — that depends on padding,
  which is styling. What must hold is that a drag yields real characters from
  the answer and that copying sends exactly those.
- **Two things were wrong in the work that preceded this.** Two podcast files
  were committed earlier the same day without `ruff format`, and the history
  entry written afterwards claimed a clean formatting baseline. Both are fixed.

- **Pasting was dropped from the item, not deferred.** The original entry asked
  for copy and paste both. Asked directly, the requirement is only to select and
  copy answers out of the conversation pane; typing a URL into the input line
  was never the problem.

Deterministic baseline: 305 passing, 17 skipped, clean lint and formatting.

### Phoenix control from the interface — 2026-08-25

- **The Activity tab now says whether Phoenix is running, and can start, stop
  or restart it.** `s` toggles, `r` restarts. Both call the service functions
  `orisctl` already uses, so no launchd handling was written here.
- **An empty activity view had two causes that looked identical.** Either
  nothing ran, or the collector was down. They call for opposite responses, and
  the table could not tell them apart. The state now sits beside it.
- **The state is read from launchd on every refresh, never remembered.** The
  service can be started or stopped outside this interface, or die on its own.
  A toggle that trusted its own last action would then send the opposite
  command, and be confidently wrong about what it had just done.
- **"Not installed" is kept distinct from "stopped".** A stopped service starts
  with one key; one that was never installed cannot, and calling it stopped
  sends the reader looking for a problem that is not there. Both keys refuse
  early in that state and name the `orisctl phoenix install` that fixes it.
- **`launchctl` runs on a worker thread.** It is a subprocess and takes long
  enough to be noticed, so calling it inline froze the interface mid-keystroke.
- **A failure notifies and does nothing else.** Tracing is optional and the
  scheduler must never depend on Phoenix, so a collector that will not start is
  not a reason for the conversation to stop working. The test drives that
  directly: it fails a start, then asks a question and expects an answer.
- The "no traces" message pointed at `./start-phoenix.sh`. It still exists, but
  the key is now the shorter path and the message says so.
- Footer labels are deliberately short. The Activity tab already carries eight
  keys, and longer ones pushed this pair off the end at ordinary widths. What
  each key does is spelled out on the status line beside the state.

Deterministic baseline: 311 passing, 17 skipped, clean lint and formatting.

### Keeping MCP server logging off the screen — 2026-08-25

- **Running `/podcasts` in the terminal interface broke the display.**
  Net-Razor's JSON log lines appeared underneath the interface, scrolling the
  frame out from under it and leaving the conversation interleaved with
  somebody else's logs and the prompt no longer where it appeared to be.
- **Every stdio MCP server inherits ORIS's stderr.** That is how the transport
  works — stdin and stdout carry the protocol, and stderr is left to the
  server's own logging. Net-Razor writes a line per request there. Nothing was
  misconfigured on either side; the client is simply expected to decide where
  that goes, and ORIS had never decided.
- **This was never specific to podcasts.** ThreatSyft and every other stdio
  server had the same path to the terminal. Podcast runs made it obvious
  because they are long and chatty.
- **Redirected at the file descriptor, not by reassigning `sys.stderr`.** The
  MCP client takes `sys.stderr` as a default argument value, and Python binds a
  default once, when the module is imported. Rebinding the name afterwards
  leaves that default pointing at the original stream, so the child would still
  inherit the terminal. Verified before relying on it, and pinned by a test so
  that an upstream change making the simpler fix viable shows up as a failure
  rather than going unnoticed.
- **The first attempt redirected file descriptor 2, and broke the interface
  completely.** Textual draws every frame on `sys.__stderr__`, so redirecting
  one level below that moved the interface as well: `oris-tui` painted itself
  into the log file and the terminal stayed blank. Over SSH it looked like the
  command did nothing. Shipped without ever running the interface, on tests
  that only checked where a child process's output went.
- **The working fix separates the two names for that stream.** Textual uses
  `sys.__stderr__` and nothing touches it. The MCP client takes `sys.stderr` as
  a default argument value, bound once when its module is imported, so
  rebinding that name before the import decides where every server's logging
  goes without moving the interface. The import ordering is therefore
  load-bearing: `_main` reads settings from `oris.config`, because importing
  `web_research_app` first would pull in the client and bind the terminal.
- **The redirection is undone on the way out**, so a crash still prints its
  traceback where it can be read. Configuration is loaded before it starts, so
  a bad `.env` also still reports itself to the terminal. Server logging lands
  in `~/.oris/logs/mcp-servers.log`.
- **A test now pins that Textual draws on the stream this leaves alone**, and
  another that importing `oris.tui` does not load the MCP client. Either
  changing upstream would silently hide the interface again.
- **The lesson is about what was verified, not about stderr.** Both attempts
  had passing tests. The first one's tests were all about where a child
  process's output went, and every one of them was true — the interface was
  simply never run. A pseudo-terminal reproduction took two minutes once it was
  actually tried, and would have caught it before it shipped.

Deterministic baseline: 316 passing, 17 skipped, clean lint and formatting.

### Evidence for podcast runs — 2026-08-26

- **`e` found nothing on a podcast run.** Only Threat Intel wrote evidence, so
  the key that answers "what was this built from" answered it for one
  specialist out of five. A summary always prompts the question a summary
  cannot answer — what did the episode actually say — and the transcript was
  the one thing ORIS read and then threw away.
- **Every page a run reads is now kept**, and written to the store Threat Intel
  already uses. That is the whole point: both are recorded the same way,
  correlated to their run the same way, aged out on the same retention
  schedule, and deleted with the conversation the same way. One key, one
  mechanism, whichever specialist produced the run.
- **I recommended the opposite a turn earlier and changed my mind.** The first
  recommendation was to fetch the transcript back from Net-Razor on demand,
  because Net-Razor already stores it and a second copy is duplication. That is
  still true. What it was weighed against was wrong: fetching means the
  interface holding MCP tools, a page at a time, one subprocess per page, and
  evidence that cannot be read when Net-Razor is unavailable. A run's
  transcripts are a few hundred kilobytes on a retention schedule that already
  exists. The simplicity gate settles it.
- **The contract's rule was never against this.** It says full transcripts are
  never returned in public output or added to Local Knowledge — an evidence
  file is neither, and the reason for that rule was context cost and search
  pollution, neither of which applies.
- **Paging was designed and then dropped, on a measurement.** A viewer that
  fetched one part at a time was the plan until 540 KB of text was rendered in
  a single widget in 0.47 seconds. The whole run's transcripts open at once.
- **The viewer renders on shape.** Provider responses are JSON and read best as
  JSON. A transcript is prose, and JSON would show it as one enormous line with
  every newline written out as an escape — the same evidence, unreadable.
- **The backend is repeated in the viewer**, not just in the digest, because
  this is where someone comes to check a name the summary got wrong, and
  whether a machine transcribed it is the first thing that explains one.
- A run that produced no usable transcript stores nothing. An empty evidence
  file would claim a run was recorded when it was not.

Deterministic baseline: 325 passing, 17 skipped, clean lint and formatting.

### YouTube Catch-up removed — 2026-08-26

- **Net-Razor dropped its YouTube source, so the three tools ORIS asked for
  stopped existing.** Podcast Catch-up had been built as the replacement and was
  working well enough to settle it. Everything YouTube is deleted: the
  specialist, its two prompts, its tool tuple and loader, its builders, its
  scheduled job type, its run record, its report formatter, its runner, its
  tests, its two live contracts, its contract document, its routing line and its
  routing evaluation case.
- **The separation stated its own test and it held.** Every podcast test passed
  before a line of a podcast file was touched. What did need editing was shared
  infrastructure — the router enum, the scheduler dispatch, the tool loaders,
  the graph signature — which is where a second specialist was always going to
  appear. The only podcast edits afterwards were docstrings describing a module
  that no longer exists.
- **The four scheduled-run tests were ported, not deleted.** They cover
  persisting a report before acknowledging it, the empty-queue report, and both
  failure paths, and those invariants belong to podcasts exactly as they did to
  videos. Deleting them would have left the scheduled podcast path with no
  coverage at all — and that path has still never been run end to end, so it was
  the worst possible thing to leave untested.
- **The routing prompt no longer has to disambiguate.** It carried a rule about
  preferring one catch-up for "videos, channels, watching" and the other for
  "podcasts, episodes, shows, listening". With one catch-up left, a bare "catch
  me up" is no longer ambiguous and the rule is gone.
- The routing evaluation set swapped its YouTube case for the podcast one and
  its version was bumped, so an older report is not mistaken for the same set of
  questions.
- **Kept at the time:** `docs/youtube-transcription-plan.md`, already marked
  dead, which recorded why the Whisper-for-YouTube work stopped. Deleted on
  2026-08-26 in the sweep below; its reasoning survives in the entry above.
- Net removal: 27 files, 1,810 lines deleted against 115 added.

Deterministic baseline: 318 passing, 15 skipped, clean lint and formatting.

### The no-transcript caveat named the wrong thing — 2026-08-26

A real catch-up run came back as a wall of near-identical lines: one per
episode, each naming the episode and then telling the reader to "ask for this
show by name to have it transcribed."

Two faults in one message.

The name was wrong. Narrowing a catch-up to one show matches on the show's
display name, which is what Net-Razor returns as the episode's author. The
caveat printed the episode title instead, so the instruction it gave could
never be carried out. Typing the episode title back would match no show.

The repetition was wrong. Publishing no transcript is a fact about a feed, not
about an episode. A daily show with five new episodes stated it five times and
pushed every other caveat — the feed errors, the truncations — off the end of
what anyone would read. The caveats are now collected per show while the
episodes are walked and written once at the end, in first-seen order.

Both branches were changed, the one where transcription is absent entirely and
the one where chat declines to start it, because both said the same thing about
the same feed.

What this does not fix is why there was nothing to summarise. Chat deliberately
never transcribes a whole catch-up; it uses transcripts that already exist. The
nightly job that would create them has never been added to `schedules.toml`, so
on feeds that publish no transcript of their own, none ever exist. That is a
configuration gap, not a code one, and it is the reason the run was mostly
caveats.

Deterministic baseline: 319 passing, 15 skipped, clean lint and formatting.

### A run was handed somebody else's evidence — 2026-08-26

Two Community Research searches came back with nothing useful. Opening the
evidence for either one showed a podcast catch-up about the Detroit Pistons.

Community Research stores no evidence at all. Only Threat Intel and Podcast
Catch-up do. So the run genuinely had none — and the evidence key, finding none,
fell through to a fallback that opens the newest report in the whole store.
The newest report was the last podcast run.

The fallback itself is correct where it belongs. Typing `/threat show` with no
ID means "the most recent one", and that is the behaviour it was written for.
The mistake was letting a second, different question reach it. "No ID was
typed" and "this run collected none" have the same empty answer and completely
different right responses.

Showing the wrong run's data under the right run's name is worse than showing
nothing. Someone reading it has no way to know it is unrelated, and the whole
point of stored evidence is that it can be trusted to be what produced the
answer above it.

The key now says which specialists store evidence and stops.

Deterministic baseline: 320 passing, 15 skipped, clean lint and formatting.

### Recaps, and saying where a transcript came from — 2026-08-26

Two of the podcast items from the plan, done together because the second is
what makes the first legible.

**A scheduled run's work was unreachable the morning after.** The run marks its
episodes processed, and Net-Razor leaves processed episodes out of the queue
from then on. So an ordinary catch-up the next morning reported no new episodes
— correctly, because the scheduled run had already taken them — and nothing in
ORIS could ask for them back.

Net-Razor's episode tool has always accepted `include_processed`. ORIS passed a
hardcoded `false`. It is now part of the request, reached from chat by putting
`recap` in front of a `/podcasts` command, with or without a show name after
it. That gives all four of the intended paths: transcribe one show, transcribe
what is new, re-read one show, re-read everything already transcribed.

A recap reads and never writes, which took two guards rather than one. It does
not transcribe, because turning "show me last night's work" into another hour of
Whisper is not what was asked. And it does not acknowledge — that one is the
subtle half. A recap that happened to pick up a new episode with a publisher
transcript would otherwise mark it processed and take it out of the next real
catch-up without ever transcribing it.

**A machine transcript no longer looks like a publisher's, and neither looks
like the other one's age.** There are three states worth telling apart and only
two were represented. `transcript_backend` distinguishes `publisher` from
`whisper`, but a Whisper transcript from last night's scheduled run is served
straight from Net-Razor's store and arrives identical to one produced a minute
ago. Episodes now also carry whether this run made the transcript, which is
recorded where it is actually known: at the point the transcription tool is
called.

Both front ends now say it in words — "publisher's transcript", "transcribed by
ORIS during this run", "transcribed by ORIS earlier" — rather than printing a
backend name that only means something to someone who already knows. The wording
lives in one place because two copies of a phrase like that drift until they
contradict each other.

The per-episode "was machine-transcribed" caveat is now one line per run. Which
episodes it applies to is on each episode's own line, and repeating the warning
per episode was the same problem as the no-transcript caveat earlier the same
day: one fact, stated so many times that everything else was pushed off the end.

**Two things this exposed.** The chat episode list was bare numbered links built
from the digest's citations — no titles, no shows, and nothing at all when the
digest cited nothing, which is precisely when the caveat telling the reader to
"see the episode list below" fires. It now lists every episode the run covered.

And moving the rendering out revealed a layering fault. Putting it in the
specialist module meant chat imported the specialist, which imports the
Net-Razor tool names, which pulls in the MCP client — breaking the test that
asserts the terminal interface starts without it. The public output shape and
how to render it now live in their own module that imports nothing but `typing`.
The graph is not the output.

Deterministic baseline: 329 passing, 15 skipped, clean lint and formatting.

### Clearing out what was left of YouTube — 2026-08-26

The specialist was deleted earlier the same day. This is the sweep for what the
deletion did not reach: stored data, and documents still written as though it
existed.

**Trace data.** Three complete runs sat in the Phoenix database, eleven spans
between them, still showing up in the activity tab as turns belonging to a
specialist ORIS no longer has. Deleted by trace rather than by span, because
the schema cascades from the trace and deleting spans alone would have left
orphaned rows behind. Phoenix was stopped first and the database was copied
before anything was removed.

Worth recording how nearly this went wrong. A first pass matching "youtube"
anywhere in a span's attributes found 428 spans across 48 traces. Almost all of
them were podcast runs: a transcript that mentions YouTube, a model call
carrying that transcript, a search result linking to a video. Deleting on that
match would have destroyed most of the podcast trace history to remove three
dead runs. The right filter was the span's own name, which is ORIS's own graph
node and cannot be produced by anything a provider returned.

**Evaluation reports.** Three `youtube-catch-up-*.json` reports removed. The
routing reports were kept: four of them contain a `youtube_catch_up` expected
route, but they are the audit trail of routing accuracy generally, and one stale
case label is not a reason to delete a run's whole record. The routing set's
version was bumped when the case was swapped, so nothing will mistake an old
report for a current one.

One Web Research report also matches "youtube" — a video URL in a search result.
That is provider content, not our data, and stays.

**The archive and the conversation checkpoints were already clean.** Nothing in
either mentions YouTube. Nothing was deleted from them.

**Documents.** `docs/youtube-transcription-plan.md` deleted. The 2026-08-26
removal entry had kept it as history, which was the wrong call: it is a design
for functionality that no longer exists and cannot, and the reasoning worth
keeping is in the entry above it. Both podcast documents and both podcast module
docstrings were still framed as "a candidate replacement for YouTube Catch-up",
which is a description of something that has not been true since that specialist
was deleted. They now describe what Podcast Catch-up is. The capability boundary
no longer forbids YouTube tools, because there are none to forbid.

The history keeps every mention. That is what it is for.

This was done on the MacBook only. The Mac mini has its own trace database and
its own artifact directory, and neither has been touched.

Deterministic baseline: 329 passing, 15 skipped, clean lint and formatting.

### ORIS can name the shows it is configured with — 2026-08-27

Net-Razor's `doctor` output, read for an unrelated reason, showed that the local
checkout was well ahead of the Mac mini — and that it had already grown
`net_razor_podcast_feeds`, the tool the plan was about to ask for. It returns
each configured show by name, plus whether that show publishes transcripts, read
from its newest episode.

ORIS had no route to it. That mattered more than "a missing convenience": a
catch-up is narrowed by naming a show, the configuration is a list of feed URLs,
and Net-Razor is the only place a show's name exists. So ORIS could not answer
"which podcasts do you cover?" about its own setup, and naming one was guesswork
against a name nobody had ever been shown.

`/podcasts list` answers it.

**The tool is loaded separately and kept off the catch-up allowlist.** A catch-up
must not be able to call it. It reads every configured feed, which costs about a
second, and a catch-up already learns each show's name from the episodes it
fetches — so the call would be pure cost. This is the same split transcription
already uses, and for the same reason: the allowlist is what a specialist can
reach, not a list of everything the server offers.

**Listing branches at the graph entry.** It shares none of a catch-up's work, so
a flag checked inside every node downstream would have been five checks for one
decision.

**It makes no model call.** The answer is a list Net-Razor already has, and
asking a model to restate it could only introduce a show that does not exist.

**The `publishes_transcripts` hint is shown, not acted on.** It would be
tempting to use it to skip straight to Whisper for a show that publishes
nothing. That would be wrong twice over: it reads the newest episode only, and
Net-Razor's transcript store is first-writer-wins, so transcribing an episode
whose publisher transcript was never fetched forecloses the better version
permanently. The hint tells a reader which show will be slow to ask about. The
decision stays per episode, on what the publisher actually returned.

Deterministic baseline: 334 passing, 15 skipped, clean lint and formatting.

### Community Research was capped at 150 words — 2026-08-27

Running Net-Razor's `research` tool directly from an editor produced noticeably
more useful summaries than asking ORIS the same thing. Same tool, same JSON, far
thinner answer. The cause was entirely in ORIS: the prompt said "write two to
four concise bullet points and no more than 150 words", over a token budget that
allowed roughly 380.

The 150 words are the wrong shape for what this specialist reads. Net-Razor
returns up to ten posts per source, each with its own claim, and the raw result
never survives the graph — `run_community_research` keeps the answer text and
the cited URLs and discards the evidence. Anything not written into those 150
words has to be paid for again with a second fan-out.

**The length rule is now under 400 words with the budget raised to 1024
tokens.** The ceiling still exists, because a bounded answer is the point of a
synthesis step, but it no longer discards most of the space it was given.

**Length alone would not have fixed it.** "Concise" is a shape instruction, not
a quantity, and a model given more room to be vague uses it. So the prompt now
borrows what Threat Intel already does: one bullet per post that carries a
point, name the source it came from, and report the actual claim, number, name
or version rather than characterising it — with a worked example of a useful
bullet against a useless one.

**"If the evidence is insufficient, say so" is gone.** Replaced with Threat
Intel's "say what is uncertain and what would resolve it". The first invites a
one-line dead end. Web Research and Local Knowledge still carry the old line;
this is the first of the three.

The evaluation case for a well-covered topic asked for "concise bullets", which
would have scored the old behaviour as correct. It now asks for the specific
claims each post carried.

### Web Research had three sentences to say everything — 2026-08-27

Same problem as Community Research, one step worse. The entire length rule was
"Write no more than three sentences", for the specialist that reads up to five
web sources over a budget that allowed roughly 380 words. The prompt threw away
about ninety per cent of the space it had.

The cost is not just brevity. `run_web_research` keeps the answer text and the
source links and discards the search results, so a detail left out of those
three sentences cannot be recovered without paying Tavily for the search again.

**Now under 400 words at 1024 tokens, matching Community Research.** Both
specialists do structurally the same job — read a fan-out, write one bounded
answer, keep nothing — so their ceilings should not have differed by a factor of
five for no recorded reason.

**The specificity rules come from Threat Intel**, which had them already: report
what the source actually says rather than characterising it, include the version
numbers and dates and exact classifications it carried, and say which source
carried which claim where they disagree. The worked example uses the Python
security-release case from the evaluation set, because "a recent Python security
update was released" is exactly the answer the old prompt rewarded.

**One rule was added that Threat Intel does not have:** say plainly when the
evidence does not cover part of the question. A three-sentence budget makes
answering the easy half and stopping the cheapest possible behaviour, and
nothing in the old prompt discouraged it.

"If the evidence is insufficient, say so" is replaced here too. Local Knowledge
is now the only specialist still carrying the line.

### arXiv was there the whole time — 2026-08-27

Net-Razor's `research` tool fans out to X, Hacker News and arXiv. ORIS asked for
two of them. `COMMUNITY_SOURCES` was `("x", "hn")` and the validator rejected
anything else, so no ORIS call could ever reach the arXiv leg.

The failure was quiet, which is why it lasted. Ask ORIS about recent papers and
the router sent it to Web Research instead, because the request mentioned
nothing about X or Hacker News. Tavily then returned pages *about* arXiv and a
three-sentence summary of them. It looked like an answer. It was a different
question.

**arXiv is now in the default fan-out**, not an opt-in. A source nobody asks for
is a source that does not exist, and the two-source default is exactly how this
went unnoticed for as long as it did.

**The seven-day window is Net-Razor's, and stays there.** arXiv announces on
weekdays only, so a one-day window finds nothing; Net-Razor already widens that
leg to seven days and echoes the effective window back per source. ORIS sends
`days: 1` as before and does not special-case anything. Restating the seven here
would be the same fact in two places, and the one in ORIS would be the one that
went stale.

**The router had to be told.** It chose Community Research only on an explicit
mention of X or Hacker News, so "any new arXiv papers on X this week" still went
to the open web. It now also matches papers and preprints, and strips those
words out of the topic the same way it already strips "on Hacker News" — the
search term goes straight to the sources, and "arXiv papers about attention" as
a query returns papers about arXiv.

The prompt asks for a paper's title and what it reports having found. "A paper
on the topic was published" is the arXiv-shaped version of the vague bullet the
length work was already trying to stop.

A routing evaluation case covers it. The one-day window that starves Hacker News
is untouched and still open in the plan.

### The token budget was cutting answers off mid-sentence — 2026-08-27

Raising Community Research to 400 words earlier the same day fixed the
instruction and left the budget too small to obey it. Adding arXiv made it
worse: three sources at ten results each is twenty-one items, and the JSON the
model returns carries the prose and the citation list together. URLs cost about
twenty-five tokens each, so a full list ate more than half the room the prose
needed.

Measured on one topic against fixed evidence, six budgets. 512, 1024 and 2048
all ran out. 3072 finished at 1,338 completion tokens and 417 words in 58
seconds; 4096 finished at 1,787 and 459 words in 74. The model settles between
1,300 and 1,800 and does not spend more when offered it. The budget is 3072,
roughly double the observed need.

**Running out does not produce a short answer, which is why this was invisible.**
It produces one of two things. Either the structured-output parser raises
`LengthFinishReasonError` and the specialist dies with a stack trace, or the
schema-constrained sampler closes the JSON early and returns prose stopped
mid-sentence — a valid object that passes the citation validator and every other
check ORIS makes. One observed answer ended "introduces residual distribution
shaping to prevent". The prompt line asking for grammatically complete sentences
cannot prevent either, because neither is a choice the model made.

**The model call timeout went from 120 to 240 seconds.** The same request on the
same evidence was measured between 58 and 108 seconds, so the old default sat
inside the run-to-run spread rather than above it. A timeout that fires
mid-generation loses the whole call, and the fan-out that produced the evidence
has already been paid for.

**The context window was never involved.** The full three-source prompt measures
12,018 tokens against the model's configured 262,144 — under five per cent. No
amount of additional context changes how long an answer is; that is the
completion budget, which is a separate number.

### An empty source was turned into a claim about the field — 2026-08-27

A `/community` run on "AI agent frameworks" reported: "arXiv was queried for this
topic and returned no results, indicating a lack of recent academic papers in
the index." The first half was true. The second was invented, and wrong — arXiv
had plenty of matching papers that week.

Two separate faults met here. Net-Razor's arXiv leg quoted the whole topic as a
single phrase and searched a one-day window, so any realistic multi-word topic
matched nothing; that is fixed in Net-Razor `2725a8b` and was a deployment gap
rather than an ORIS bug. What ORIS owns is what the model did with the silence.

The prompt already said to report a source that returned nothing, which is why
the run did not quietly pass seven X posts off as full coverage. It said nothing
about explaining the silence, so the model filled the gap with a plausible
cause. That is the worst kind of error this specialist can make: a confident
statement about the state of a research field, derived from a failed query,
carrying the same tone as the sourced bullets above it and no citation to check
it against.

The prompt now stops at the fact. Report the empty source, do not say why it was
empty or what it means, and say explicitly that a source returning nothing means
the query matched nothing rather than that the work does not exist.

This is narrower than a general anti-speculation rule, deliberately. The
specialist is asked elsewhere to report caveats and errors Net-Razor gives it,
and those are real signals worth passing on. The failure was not reasoning about
evidence; it was reasoning about the absence of evidence.

### `/community` takes its sources from the reader — 2026-08-27

"Research AI agent frameworks across Hacker News and arXiv" returned seven X
posts, one Hacker News item and no arXiv. The sources named in the request were
not ignored by accident: the routing prompt is told to delete words like "Hacker
News" from the topic, because the topic goes straight to the providers as the
search term and "AI agent frameworks on Hacker News" finds nothing anywhere.
Community Research then fanned out to all three regardless.

So the request was understood, stripped, and then answered as though it had
never been narrowed. That is worse than refusing, because nothing in the answer
says a source the reader asked for was joined by one they did not.

`/community hn arxiv agent frameworks` now searches those two. `x`, `hn`,
`arxiv` and `all` are read off the front of the request, in any combination, and
a bare topic still searches everything.

**The keywords are read by the command, not inferred from prose.** Teaching the
router to extract sources would mean reversing the rule that strips them, on the
one component whose mistakes are hardest to see — a bad route produces a
confident answer from the wrong specialist. The typed form has no such failure:
either the word is there or it is not. Plain-English requests keep fanning out
to all three.

**`all` and a bare topic take the same code path.** Both return `None` and let
the specialist apply its own default, so the word cannot come to mean something
different from the default it names.

**A source word only counts when a non-source word follows it.** `/community x`
looks up the topic "x" and `/community hn arxiv` looks up "hn arxiv", rather
than starting a fan-out with nothing to search for. No typed input is dropped
and the node needs no error path.

**Only the front of the request is read**, so "papers about hn" keeps its last
word. The accepted cost is the mirror image: a topic whose first word is one of
the four loses it, and `/community all things agentic` searches everything for
"things agentic". `/podcasts recap` has carried the same collision since it
shipped. Quoting would fix it and is not worth a parser.

Parsing is a pure function tested on twelve cases; one graph test proves it is
wired to the specialist rather than stopping at the parser.

### One model call per item — 2026-08-28

The answer is now a section per source, each listing every item that source
returned. Getting there meant removing two jobs from the model rather than
explaining them better.

**Filing.** A single call reading all three sources put every arXiv paper and
the Hacker News item inside X's section, then repeated them correctly under
their own headings. Nothing in the evidence was ambiguous: every item carries
its own `source` field, and none of the arXiv titles appeared anywhere in the X
results. The model simply wrote into the first container it opened.

**Coverage.** Splitting into one call per source fixed the filing and broke
something else. Handed ten arXiv papers, the model described the first and
stopped. Four prompt wordings were measured against the same ten: one bullet per
paper, an explicit ban on stopping early, two-to-three sentences per item, and
numbering the items in the evidence so the count was a fact rather than a rule.
Every one returned a single paper.

So the list itself was the problem. A call given one item has nothing to stop
partway through. Ten parallel per-item calls covered all ten papers in 52
seconds; the full twenty-one-item fan-out takes 109 and produces about 1,000
words with every item present.

**What the model no longer decides.** Which heading its words appear under, and
whether an item is worth reaching. Both are now decided here from the source
that returned the item.

**Source errors are copied, not summarised.** `_reported_errors` reads them
straight from the result. A source that failed and a source that found nothing
read identically otherwise, and only one of them means nothing was said.

**The token budget stopped moving.** It had been raised twice chasing the same
truncation, because it had to cover a whole fan-out. Per item it is 512 for two
or three sentences, and no longer depends on how many sources were asked for or
how much each returned.

The cost is call volume: up to thirty calls where there was one. They run
concurrently, share nothing, and each is small. On a batching local server that
is 109 seconds rather than the 59 a single call took — the trade for an answer
that covers everything it fetched.

### A week of evidence, and a limit the server sets — 2026-08-28

Community Research asked for one day and ten results per source. Both numbers
were ORIS's, and neither came from anything measured: ten is below Net-Razor's
own default of twenty-five, and one day is what starved Hacker News in every run
across a day of testing — nought to two items, against ten from X.

arXiv never had that problem, and only because Net-Razor widens that leg to a
week itself. The same correction now applies to the whole fan-out. Seven days at
twenty-five results took the same topic from 21 items to 58, and Hacker News
from 1 to 8. That was the entire cause of its thin coverage; the model was never
involved.

**Fifty-eight concurrent calls killed the run.** oMLX answered "Scheduler
waiting queue full (32/32)" with a 503. The queue is the server's to set and it
is right to enforce it; not exceeding it is ORIS's job, so item calls now run
eight at a time.

**Eight, not thirty-one, because raising it buys almost nothing.** The same 58
items took 350 seconds at eight and 319 at sixteen — nine per cent, for double
the footprint on a server the chat, the scheduler and Threat Intel also use. The
limit is how fast the model generates, not how deep the queue is.

So a full three-source run is about six minutes and three thousand words, where
it was under two minutes and one thousand. The number to turn is
`DEFAULT_RESULTS_PER_SOURCE`: lowering it costs coverage rather than quality,
because every item that is covered is still written up by its own call. The
seven-day window is the part worth keeping regardless — it is what makes Hacker
News answer at all.
