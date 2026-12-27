# ORIS

ORIS—**O**rchestration + **R**esearch + analys**IS**—is a private, local-first
assistant built with Python and LangGraph. Its goal is to handle ad-hoc
questions and scheduled research with predictable workflows, cited evidence,
durable local history, and local traces that make its activity easy to inspect.

The current application is a local assistant and web researcher, usable from a
plain command line or a simple web site. It can
chat directly, research the open web, collect community and preprint
information from X, Hacker News and arXiv, summarize recent episodes from
configured podcast feeds, and search earlier conversations and scheduled
reports. It is read-only with respect to external systems.

## What is built

- A constrained LangGraph router selects one of five fixed paths: direct chat,
  Web Research, Community Research, Podcast Catch-up, or Local Knowledge.
- Web Research searches through Net-Syphon, retrieves up to three pages, and
  returns a cited answer from their content. No tool-calling synthesis loop.
- Community Research uses the local Net-Razor MCP server to collect bounded X,
  Hacker News, and arXiv evidence.
- Podcast Catch-up uses Net-Razor to discover recent episodes from configured
  feeds, prefers the publisher's own transcript, and falls back to local Whisper
  transcription. Every episode says which it was, because machine transcription
  mangles the names and version numbers a summary then repeats as fact. A
  scheduled run may transcribe its whole budget; in chat only a named show does,
  because that is one episode rather than five.
- Threat Intel runs bounded defensive ThreatSyft lookups behind the explicit
  `/threat` command and stores the full evidence for every run. The router never
  selects it, because enrichment sends indicators to third-party providers.
- SQLite stores resumable chat sessions and a separate searchable archive of
  successful chat exchanges and scheduled reports.
- APScheduler runs validated jobs from the `schedule` section of your
  `~/.oris/settings.json` and writes timestamped Markdown reports and JSON run records.
- Optional Phoenix tracing stays on the local machine. LangSmith tracing is
  disabled by configuration.

The model is accessed through oMLX's OpenAI-compatible API. The model name and
server address are configuration, so the same application can run on the
development MacBook or move to the Mac mini without source-code changes.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- An accessible oMLX server with a compatible instruction model loaded
- A local Net-Syphon checkout for Web Research
- A local [Net-Razor](https://github.com/rppalmer/net-razor) checkout for
  Community Research and Podcast Catch-up
- `ffmpeg` on `PATH` and Apple Silicon, for podcast transcription only. Without
  them Net-Razor reports `not_configured` and episodes with no published
  transcript become caveats.

Net-Syphon, Net-Razor and Phoenix are optional if their capabilities are not used.
Configure Net-Syphon's providers under its own runtime account in
`~/.net-syphon/.env`: ORIS does not hold or forward provider credentials.
The new Web Research path is fixture-tested; live verification remains pending
Net-Syphon configuration. Existing running services have not been reconfigured.
Web Research allows one search plus one three-page batch, using at most 8,000
characters per successful page. Failed pages are omitted; if all fail, research
stops. Partial coverage and truncation are disclosed to synthesis. Hosted date
filters do not verify publication dates. Existing ORIS traces/checkpoints and
evaluation reports may retain page text, unlike Net-Syphon's metadata-only audit.

## Setup

Install the project and create the settings file:

```shell
uv sync
mkdir -p ~/.oris
install -m 600 settings.example.json ~/.oris/settings.json
```

Edit `~/.oris/settings.json` with your own values, or edit them later on the
web site's Settings page. It lives outside the checkout on purpose: ORIS reads
it from there whatever directory it is started in, so the interactive session
and the scheduler always agree about which conversation history and knowledge
index are live. Only that file is read; environment variables do not override
it, so the Settings page always shows what ORIS uses. It holds the API key, so
keep it readable only by you.

Upgrading from an older ORIS that used `~/.oris/.env`: run this once, as the
account that runs ORIS, then check the Settings page and delete the `.env`.
It refuses to overwrite a settings file that already exists.

```shell
.venv/bin/oris-settings import
```

If you also had `~/.oris/schedules.toml`, move its jobs in the same way. This
deletes `schedules.toml` once the jobs are in `settings.json`, and refuses if
`settings.json` already has jobs.

```shell
.venv/bin/oris-settings import-schedule
```

| Setting | Purpose |
| --- | --- |
| `local_llm_base_url` | oMLX API base URL reachable from the machine running ORIS |
| `local_llm_model` | Model ID reported by oMLX |
| `local_llm_api_key` | Local oMLX API credential |
| `local_llm_timeout_seconds` | Ceiling on one model call (default 600) |
| `local_llm_max_history_tokens` | Conversation tokens sent per turn; raise it for a larger context window |
| `net_syphon_enabled`, `net_syphon_python_executable` | Whether Net-Syphon is used, and the absolute path to its virtual-environment Python |
| `net_razor_enabled`, `net_razor_python_executable` | The same for Net-Razor |
| `threatsyft_enabled`, `threatsyft_python_executable`, `threatsyft_root` | The same for ThreatSyft, plus its checkout |
| `threat_report_retention_days` | Days to keep full Threat Intel evidence reports (default 30) |
| `local_tracing_enabled` | Set to `true` only when local Phoenix tracing is wanted |
| `phoenix_collector_endpoint` | Where traces are sent; the Phoenix UI address is derived from it (default `http://127.0.0.1:6006/v1/traces`) |
| `phoenix_working_directory` | Where Phoenix keeps its data; the web site's Troubleshooting page reads traces from here (default `~/.oris/traces/phoenix`) |
| `checkpoint_database_path` | Conversation state (default `~/.oris/data/checkpoints.sqlite`) |
| `knowledge_database_path` | The `/recall` archive (default `~/.oris/data/knowledge.sqlite`) |
| `read_state_database_path` | Which podcast episodes have been handled (default `~/.oris/data/read_state.sqlite`) |
| `threat_report_directory` | Stored Threat Intel evidence (default `~/.oris/artifacts/threat`) |
| `schedule` | The time zone and the scheduled jobs; see [Scheduled jobs](#scheduled-jobs) (default: no jobs) |
| `prompts` | System prompts edited on the Prompts page, by name; only those that differ from the shipped ones (default: none) |

A server that is turned off is never started, and the features that need it
say so. Every storage path already defaults to somewhere under `~/.oris`; the
last five exist to point an installation at directories it already has. A
leading `~` is expanded. A misspelt setting is refused at startup rather than
ignored.

ORIS refuses to start if the environment sets `LANGSMITH_TRACING=true`. The
LangSmith library reads that variable itself, and ORIS keeps traces on this
machine.

## Installing on another machine

The same application runs on the development MacBook or the Mac mini through
configuration only. Nothing below is a code change.

```shell
brew install uv ffmpeg

mkdir -p ~/Projects && cd ~/Projects
git clone https://github.com/rppalmer/net-razor.git
git clone https://github.com/rppalmer/ORIS.git

cd ~/Projects/net-razor && uv sync --extra whisper
cd ~/Projects/ORIS && uv sync
```

`uv` fetches the pinned Python. `ffmpeg` and the `whisper` extra are only needed
for podcast transcription, and the extra is Apple Silicon only.

Configuration lives outside both checkouts and is not in git, so copy it across:

```shell
# from the machine that already works
scp ~/.oris/settings.json     <host>:~/.oris/settings.json
scp ~/.net-razor/.env         <host>:~/.net-razor/.env
scp ~/.net-razor/podcasts.txt <host>:~/.net-razor/

# on the new machine
mkdir -p ~/.oris ~/.net-razor
chmod 600 ~/.oris/settings.json ~/.net-razor/.env
```

Three settings in `~/.oris/settings.json` are machine-specific and must be checked:

| Setting | What to do |
| --- | --- |
| `net_razor_python_executable` | Repoint at the new checkout's `.venv/bin/python`. It must be absolute; a relative path is rejected at startup. |
| `threatsyft_python_executable`, `threatsyft_root` | Repoint, or turn ThreatSyft off. Threat Intel then says it is off; nothing else is affected. |
| `local_llm_base_url` | Point at `http://127.0.0.1:8000/v1` when oMLX runs on the same machine. A model call has no retry, so removing the network hop removes a way for a whole run to fail. |

Verify cheapest first:

```shell
cd ~/Projects/ORIS
uv run pytest -q
uv run oris
```

Then `/podcasts linux unplugged`. It exercises discovery, the transcript path,
paging, and the summary against a single episode, so a broken install fails in
seconds. Pick a show that publishes its own transcript for this: naming one that
does not will transcribe it, which works but takes minutes. Follow it with a
bare `/podcasts` for the full catch-up, which never transcribes.

### What does not come with the code

Everything ORIS knows lives in `~/.oris` on the machine it runs on. A new
install starts empty, and from that moment the two machines diverge.

- `~/.oris/data/` — conversations and the `/recall` archive.
- `~/.net-razor/data/` — every cached transcript and the list of episodes
  already acknowledged. Copying it means the new machine does not re-transcribe
  work already done.

Copy them only as a deliberate decision about which machine is the system of
record, not as part of routine setup.

### Remote use

The [web site](#web-site) is the one interface you connect to over the network.
The command line talks to a local SQLite database, so using it from another
machine means an SSH session:

```shell
ssh <host> -t 'tmux new -A -s oris'
cd ~/Projects/ORIS && uv run oris
```

`tmux new -A` reattaches to the same session each time, so a dropped connection
does not kill a long turn.

## Use the assistant

Start the command-line interface from the project root:

```shell
uv run oris
```

Ordinary messages use the constrained router. These commands bypass it when
you want an explicit path:

- `/research <question>` — search and retrieve public pages through Net-Syphon.
- `/community [x|hn|arxiv|all] <topic>` — research the previous week on X,
  Hacker News and arXiv, 25 results per source. Name one or more sources in
  front of the topic to search only those: `/community hn arxiv agent
  frameworks`. With no source named, all three are searched.
- `/recall <question>` — search earlier successful chats and scheduled reports.
- `/podcasts` — catch up on new episodes from every configured feed. One
  episode per feed before a second from any, so a show that publishes daily
  cannot crowd out one that publishes weekly.
- `/podcasts <show>` — the newest episode of one configured show, summarised on
  its own. Matched on the show's name, so no feed URL is needed. This is the one
  chat command that will transcribe: a named show is a single episode, and most
  feeds publish no transcript, so refusing would make the command useless.
  Expect minutes rather than seconds when it has to.
- `/threat report <anything>` — return the collected evidence pivoted by field
  instead of a written summary. No model call, so nothing is lost to summarising.
  Composes with the keywords below: `/threat report enrich <ip>`.
- `/threat <question>` — defensive ThreatSyft lookup. One constrained model call
  picks the capability. Never chosen by the router; you must ask for it.
- `/threat enrich <indicator>` — force indicator reputation only. Egresses the
  indicator to third-party providers and consumes API credits.
- `/threat ref <term>` — force defensive reference lookup only across ATT&CK,
  KEV, LOLBAS, and NVD. Stays local; nothing egresses. `mitre` is an alias.
- `/threat show [id] [source]` — print stored evidence in the terminal, newest
  report by default, optionally one provider only. Every `/threat` run stores
  its evidence, so this always works. Never sent to the model, so a large
  report costs nothing in context.
- `/help` — show the command list. `/help <command>` or `<command> --help`
  narrows it to one command.
- `/session` — show the active conversation ID.
- `/new` — start a blank conversation without deleting older sessions.
- `/exit` — stop the application.

The CLI invokes the compiled graph directly; a LangGraph development server is
not required. A failed request reports the component and reason, then returns
to the prompt without adding the failed turn to chat history or Local
Knowledge.

## Local data

Your own data lives under `~/.oris`, not in the checkout, so that it survives a
re-clone and is the same data whatever directory ORIS was started in:

- `~/.oris/data/checkpoints.sqlite` stores durable conversation state.
- `~/.oris/data/current_session` identifies the conversation resumed at startup.
- `~/.oris/data/knowledge.sqlite` indexes successful chats and scheduled reports
  for `/recall`.
- `~/.oris/artifacts/threat/` contains full Threat Intel evidence reports, named
  `<timestamp>-<id>-<subject>-<conversation>.json`. Deleting a conversation on
  the web site deletes the reports it produced. Otherwise they are
  deleted after `threat_report_retention_days` (default 30); copy one
  elsewhere to keep it. The sweep runs when a report is written.
- `~/.oris/traces/phoenix/` contains local Phoenix data when tracing is enabled.
  The web site reads `phoenix.db` from here, read-only.

Two directories stay in the checkout, because they belong to the project rather
than to you and are read alongside `evaluations/`:

- `artifacts/scheduled/<job-id>/` contains scheduled Markdown reports and JSON
  run records.
- `artifacts/evaluations/` contains retained live-evaluation results.

Ad-hoc answers are kept in the conversation and searchable knowledge database;
they are not written as separate Markdown reports. Older sessions are not
automatically inserted into a new session's context.

## Scheduled jobs

Recurring jobs are the `schedule` section of `~/.oris/settings.json`. Edit
them on the web site's Schedules page, or in the file. A new
installation has none. `settings.example.json` has three to start from: a
weekday Web Research job, an overnight Podcast Catch-up job, and a daily
Community Research job that starts switched off.

```json
"schedule": {
  "timezone": "America/Detroit",
  "jobs": [
    {
      "id": "weekday-ai-news",
      "enabled": true,
      "cron": "0 7 * * mon-fri",
      "task": "web_research",
      "prompt": "Research the most important AI-agent developments from yesterday.",
      "date_window": "previous_day",
      "search_category": "news"
    },
    {
      "id": "overnight-podcast-catch-up",
      "enabled": true,
      "cron": "0 3-6 * * *",
      "task": "podcast_catch_up",
      "days": 3,
      "max_episodes": 8
    }
  ]
}
```

Every job has an `id` of lower-case words joined by hyphens, an `enabled`
switch, a `cron` time in standard five-field cron format, and a `task`:

- `web_research` takes a `prompt`, `date_window` (only `previous_day`) and
  `search_category` (such as `news`).
- `podcast_catch_up` takes `days`, how far back to look, and `max_episodes`,
  the most episodes one run handles. The feed list stays in Net-Razor.
- `community_research` takes `terms`, a list of subjects. Each term gets its
  own section, researched on X, Hacker News and arXiv over the past 7 days,
  the same as `/community`. Each item is reported once per term: a run leaves
  out anything an earlier run already reported, before the model reads it, and
  a section with nothing new says so. A term that fails says so in its section
  while the others still run, and its items come back next time. The first run
  takes about 6 minutes per term; later runs only read what is new.

A job is checked when it is saved, cron included, and a wrong one is named and
not saved. The scheduler reads the jobs when it starts, so restart it after a
change; the Settings page's **Restart now** does that.

`max_episodes` and `cron` are related numbers. A run handles up to
`max_episodes` and stops, and the next firing takes whatever is left. Episodes
are taken round-robin across feeds, so a budget below the number of feeds that
are publishing never reaches the ones at the back, and their episodes pass the
`days` limit unread. A budget of 2 did exactly that on 14 and 15 September. A
scheduled run is the only one that transcribes a whole catch-up. Eight episodes
take about 40 minutes when every one needs Whisper, which fits inside an hourly
firing. A job still running when its next firing is due has that firing skipped
in silence. A scheduled run also acknowledges its episodes, which is one-way:
they leave the queue and do not come back.

Run one enabled job immediately by its configured ID:

```shell
uv run oris-run-scheduled weekday-ai-news
```

Run all enabled schedules in the foreground:

```shell
uv run oris-scheduler
```

On macOS, `orisctl` installs the scheduler as a system service (a
LaunchDaemon). It starts when the machine boots, with nobody logged in, and runs
as your own account, not as root. Run these from the project folder:

```shell
cd ~/Projects/ORIS
.venv/bin/orisctl scheduler status
.venv/bin/orisctl scheduler restart
sudo .venv/bin/orisctl scheduler stop
sudo .venv/bin/orisctl scheduler start
sudo .venv/bin/orisctl scheduler install
sudo .venv/bin/orisctl scheduler uninstall
```

Checking the status needs no special rights. Everything else that changes the
service needs `sudo`, because macOS only lets root manage system services, even
ones that run as an ordinary account.

Restarting a running service is the exception, because it is the one you do
often. `orisctl restart` asks `sudo` for itself, for exactly one command:
`launchctl kickstart -k system/local.oris.<service>`. Your password is asked for
as usual. To let the account the services run as restart them with no
password, and do nothing else as root, add a sudoers rule from an admin
account. Name the file without a dot, or macOS ignores it:

```shell
sudo visudo -f /etc/sudoers.d/oris-restart
```

```text
<account> ALL=(root) NOPASSWD: /bin/launchctl kickstart -k system/local.oris.scheduler
<account> ALL=(root) NOPASSWD: /bin/launchctl kickstart -k system/local.oris.phoenix
<account> ALL=(root) NOPASSWD: /bin/launchctl kickstart -k system/local.oris.web
```

This gives that account nothing new. The services already run as it, and their
definitions are root-owned files it cannot change. A stopped service still
needs `sudo .venv/bin/orisctl <service> start`. Call `orisctl` from `.venv/bin` rather
than through `uv run` when using `sudo`. Under `sudo`, `uv run` itself runs as
root and can leave files in the project that your account then cannot change.

Restart the scheduler after pulling new code or changing `~/.oris/settings.json`. It is
the only ORIS process that keeps running between requests, so it keeps using
the old code and settings until it restarts.

`render` writes the service file to `artifacts/launchd/` without installing it,
if you want to read it first. The machine has to be awake for a job to run. A
job whose time passes while it sleeps, or while the scheduler is stopped, is
skipped, not caught up.

## Local tracing

Phoenix is installed separately from ORIS, pinned, because ORIS talks to it
over the network and never imports it:

```shell
uv tool install "arize-phoenix==19.6.0"
```

Run it as a system service, managed the same way as the scheduler:

```shell
cd ~/Projects/ORIS
.venv/bin/orisctl phoenix status
sudo .venv/bin/orisctl phoenix install
.venv/bin/orisctl phoenix restart
sudo .venv/bin/orisctl phoenix stop
sudo .venv/bin/orisctl phoenix uninstall
```

Every service renders an absolute executable inside `.venv/bin`, logs to
`logs/<service>.stdout.log`, and is otherwise independent: stopping Phoenix
does not affect the scheduler, and the collector being down never fails a run.

Or start it in the foreground for one session:

```shell
./start-phoenix.sh
```

Turn on Phoenix tracing on the Settings page, or set `local_tracing_enabled` in
`~/.oris/settings.json`, restart ORIS, and open
`http://127.0.0.1:6006`. ORIS does not start Phoenix automatically,
and requests made while tracing is disabled are not added retroactively.
Phoenix binds to loopback, disables telemetry, stores data under
`~/.oris/traces/phoenix/`. Retention is a 14-day rule swept by a weekly job, so
traces can legitimately be up to about three weeks old.

## Development

Run the deterministic checks before committing changes:

```shell
uv run ruff format --check .
uv run ruff check .
uv run pytest
```

Live contracts under `tests/live/` are opt-in because they contact the local
model or external services.

Evaluation sets live in `evaluations/`, one file per specialist, and are run
with `uv run python -m oris.evaluation <specialist>` — `web_research` (the
default), `local_knowledge`, `community_research`, or `threat_intel`. Each run
contacts the real services that specialist depends on, so it consumes search,
retrieval credits or provider lookups, and Threat Intel additionally stores an evidence
report. Reports are written to `artifacts/evaluations/` for human review; there
is no automatic scoring, and the way to judge a prompt change is to put two
reports on the same case file side by side.

Task-specific system prompts are version-controlled in `src/oris/prompts/`.
Those files are the defaults. An edit made on the web site's Prompts page is
kept in `settings.json` instead, and is used from the next restart.

## Web site

ORIS can serve a small web site to your local network:

```shell
uv run oris-web
```

Then open `https://<oris-machine>:8420` from that machine or any other device
on the network. The whole site is behind one password, and it only runs over
HTTPS, so the password is never sent unencrypted. It will not start without a
certificate.

### Make the certificate

The certificate comes from [mkcert](https://github.com/FiloSottile/mkcert),
which makes certificates your own devices trust. Do this once, from an admin
account on the ORIS machine, in a folder that account can write to. Name every
address you will open the site by:

```shell
brew install mkcert
cd ~
mkcert -cert-file cert.pem -key-file key.pem <oris-machine>.local <ip-address> localhost
```

The first run also creates mkcert's own certificate authority, which your
devices trust below. `mkcert -install` is not needed: it only makes the ORIS
machine itself trust the certificate, and over SSH it fails, because macOS
asks for permission on the screen.

Then give both files to the account the site runs as, readable only by it, and
remove the copies:

```shell
sudo install -d -o <account> -m 700 ~<account>/.oris/tls
sudo install -o <account> -m 600 cert.pem key.pem ~<account>/.oris/tls/
rm cert.pem key.pem
```

Make a new certificate if the machine's name or address changes, and when this
one expires, after a couple of years.

### Trust it on each device

Each device that opens the site trusts mkcert's root certificate once. Find it
with `mkcert -CAROOT`; the file is `rootCA.pem`. Copy only that file. The
`rootCA-key.pem` beside it must never leave the ORIS machine.

- **Mac:** open `rootCA.pem`, then in Keychain Access set it to Always Trust.
- **iPhone or iPad:** AirDrop it, install the profile in Settings, then turn on
  full trust under Settings › General › About › Certificate Trust Settings.

### The password

The first visit shows a page to set the password. **Set it straight after
installing**: until a password exists, anyone on the network could set one. A
login lasts 30 days on each device, and every page has a Log out link.

If you forget it, run this as the account the site runs as, then open the site
and set a new one:

```shell
.venv/bin/oris-web --reset-password
.venv/bin/orisctl web restart
```

The restart also logs out every device, because the reset replaces the key that
signs logins.

### Run it in the background

To keep it running, install it as a system service, managed the same way as the
scheduler. It then starts at boot with nobody logged in and restarts if it
crashes.

```shell
cd ~/Projects/ORIS
.venv/bin/orisctl web status
sudo .venv/bin/orisctl web install
.venv/bin/orisctl web restart
sudo .venv/bin/orisctl web stop
sudo .venv/bin/orisctl web uninstall
```

The service runs as the account it was installed for, so it shows that
account's conversations. Restart it after pulling new code, as with the
scheduler.

**Chat** answers each message the way `oris` does. Buttons above the message
box choose how:

- **Auto** lets the router decide between chat, web research, recall,
  community research and podcasts. It is the default.
- **Chat** asks the model alone.
- **Research** searches the web.
- **Recall** searches answers ORIS has given before.
- **Community** searches a week of X, Hacker News and arXiv. A tick box for
  each lets you leave some out.
- **Podcasts** has two menus and nothing to type. The first chooses what to do:
  catch up on new episodes, summarise episodes already caught up on again, or
  list your shows with how many episodes each has and whether it needs
  transcribing. The second chooses all shows or one. These are the same as
  `/podcasts`, `/podcasts summarize_prev` and `/podcasts list`. The show menu
  asks Net-Razor for the show names. If that fails, it still offers all shows.
- **Threat Intel** looks things up with ThreatSyft, as `/threat` does. It warns
  that any indicator in the message may be sent to outside providers and use
  paid credits. The router never picks Threat Intel; only this button does.
  Under it, choose **Indicator reputation** or **CVE or threat actor** to force
  one kind of lookup, or leave **Let ORIS decide**. Tick **Raw evidence report**
  to get the collected evidence instead of a written answer. These are the
  `enrich`, `ref` and `report` words of `/threat`.

The choice goes back to Auto after each message, so a Threat Intel choice
cannot carry over to the next question by accident. Slash commands are not used
here; the buttons replace them.

While ORIS works, the page shows the step it is on and how long it has taken.
**Stop** ends the turn. A stopped or failed message is not kept, and its text is
put back in the box. Any provider calls made before Stop were still made.
Closing the tab does not stop a turn: it finishes and is saved.

Each answer is labelled with the route that produced it, and with "chosen
automatically" when Auto picked it. Answers are added to the `/recall` archive,
as they are from `oris`.

Each conversation has its own address, so refreshing keeps your place, and
**New chat** starts another. Conversations are saved with the ones from `oris`,
so all of them appear in the list beside the chat, newest first.
Opening one from the list continues it here.

After a new conversation's first answer, the model gives it a short name, such
as "LaunchAgent vs LaunchDaemon". This happens once, from any interface, and
adds a second or two to that first answer. The name does not change as the
conversation moves on. A conversation from before this, or one the model could
not name, is listed by its most recent request instead.

The bin beside a conversation deletes it, after asking. Deleting removes the
conversation, the answers it added to the `/recall` archive, and the evidence
it collected. It cannot be undone. Phoenix traces are kept and expire on their
own.

Images in an answer appear as links and are not loaded. Answers can carry text
from the open web, and a browser fetches an image as soon as it appears, so a
planted image address could send conversation text to someone else's server.

The answer appears all at once when it is finished. If you close the tab during
a turn, you may not see that answer until you reload the conversation.

**Tools** looks up an IP address, domain, URL, file hash, or `company:<name>`
through ThreatSyft and lists what every source returned. The model is not
involved, so ORIS adds no score or verdict. Sources that failed are shown with
the reason. ThreatSyft must be configured, as it is for `/threat`; if it is not,
the page says so and chat still works.

Switch to **CVE or threat actor** to look up something like `CVE-2024-3400` or
`APT29`. These come from ThreatSyft's local catalogs plus NVD, so they spend no
API credits. Catalogs with no record are grouped into one folded line at the
bottom, because some of them carry a caveat worth reading.

Each indicator lookup sends the indicator to outside providers and can spend API
credits, so a lookup only runs when you press **Look up**. Reloading never repeats it. Results
are not saved, and text from providers is shown as plain text with nothing
clickable.

**Search** looks through Hacker News, X, arXiv and GitHub through Net-Razor, one
at a time or all at once, with links to the originals. Menus choose how far back
to look, from 1 day to 1 year, and how many results to show from each source, up
to 50. It starts at 7 days and 10 results. arXiv is always searched over at least
a week, because it only announces on weekdays, and each heading shows the date
that source searched from. The model is not involved, and results are not ranked
or merged, so **All** lists each source under its own heading. A source that fails shows its reason and the others still appear. A search only runs
when you press **Search**, because X searches use your own account. Net-Razor must
be configured, as it is for `/community`; if it is not, the page says so and chat
still works. GitHub search needs a current version of Net-Razor, and without one
the GitHub and All choices report an error.

**Runs** lists the scheduled jobs with when each next runs, then the run history,
newest first. Choose 20, 50 or 100 runs per page, step through older pages, or
narrow the list to one job. A failed run shows its reason, and opening a run shows
its report. The filter and page are kept in the address, so returning from a
report lands in the same place.

**Run now** beside a job starts it straight away, the same as `/schedule run
<job>`. A job can take minutes and calls live providers. Leaving the page does
not stop it, and it appears in the history when it finishes. Pressing **Run now**
again while that job is still running does nothing. The job runs inside the web
server, not the scheduler, so it does not wait for the scheduler or stop it.

The page shows the history of the machine serving the site. It shows the jobs
the site started with, so a change saved on the Settings page appears after
**Restart now**. It reads the history
from `artifacts/scheduled` in the folder the site was started in, so start
`oris-web` from the project folder.

**Settings** shows and changes `~/.oris/settings.json`: the model and its
server, the API key, tracing, how long Threat Intel reports are kept, each
MCP server, with a switch to turn it off. The API key is never shown, only
replaced. The model is picked from the models the server reports. A change is
checked before it is saved, and a wrong one is named and not saved. Storage
paths are shown but can only be changed in the file, because a wrong one can
stop the site that would fix it. Saved changes take effect after **Restart
now**, which restarts the scheduler and then the site; a restart stops any
scheduled job that is running, so pick the moment.

**Schedules** changes the scheduled jobs. The time zone is at the top, and the
jobs are on two tabs: **Research jobs**, for Web Research and Community
Research, and **Podcast jobs**. Each job is its own section with its ID, an
on/off switch, a cron box that shows the next three run times as you type, and
the fields its kind needs: a prompt, a list of terms, or the days and episode
limit. An ID is fixed once saved, because run history is filed under it; to
rename a job, delete it and add it again. Deleting a job keeps its past
reports. A problem is named beside the field it belongs to and nothing is
saved. Saved jobs run after **Restart now** on the Settings page.

**Prompts** shows the 13 system prompts ORIS gives the model, and changes them.
The shipped prompts are the defaults. An edited one is stored in the `prompts`
section of `settings.json` and marked "edited", and it no longer follows
changes to the shipped prompt. **Reset to default** puts the shipped text back,
and saving then removes the edit. Five prompts make a decision ORIS acts on:
routing, search planning, source selection, and the two planners. A wording
change there can send work to the wrong place, and the page says so beside
them. An empty prompt is refused. Like Settings, a saved prompt is used after
**Restart now**.

**Troubleshooting** is for checking that ORIS is working and seeing what it did.

- **Services** shows whether the scheduler, Phoenix and the web site are running, when the
  next scheduled job is due, and when Phoenix last recorded a trace. A trace
  that is days old while Phoenix says it is running means tracing has stopped
  somewhere. The page only shows status. Restarting a service is done with
  `orisctl`, as described under [Scheduled jobs](#scheduled-jobs).
- **ThreatSyft** shows how many providers are ready and how many local
  catalogs are downloaded. The details list which API keys are missing, when
  each catalog was downloaded, and the command that refreshes it. This only
  reads local configuration, so it contacts no provider and spends no credits.
  Key values never appear, only whether each key is set.
- **Activity** lists the last 50 runs from the traces Phoenix collected,
  newest first, optionally narrowed to one conversation. Choose a run to see
  its steps with their time and tokens, the system prompt each model call was
  given, and any evidence the run stored. Only Threat Intel and Podcast
  Catch-up store evidence. The prompt shown is the one that reached the model,
  after every substitution. ThreatSyft lookups made from the Tools page are
  traced too, but are not listed, because they are not conversation turns.
  Under a run's steps, **Open this run in Phoenix** opens Phoenix's own view of
  it. Phoenix only accepts connections from the machine running ORIS, so the
  link only works in a browser on that machine.

Activity reads Phoenix's database directly and read-only, so it works even when
Phoenix is stopped, as long as tracing has been on at some point.

## LangGraph development server

`langgraph.json` exposes `oris`, `web_research`, and
`community_research` for local LangGraph development-server or Studio use. The
normal CLI and scheduler do not depend on that server. It declares no `env`
file: ORIS reads `~/.oris/settings.json` itself wherever it is started, so no separate
process needs to be handed the whole file.

## Project documentation

- [Active implementation plan](docs/implementation-plan.md)
- [Red-team evaluation](docs/red-team.md)
- [Implementation history](docs/implementation-history.md)
- [Portable local-first architecture](docs/architecture/001-portable-local-first-foundation.md)
- [Scheduling architecture](docs/architecture/002-project-owned-scheduling.md)
