# ADR 004: One settings file, edited from the web site

- Status: Accepted
- Date: 2026-12-26

## Context

ORIS's settings are split between two files. `~/.oris/.env` holds the model,
tracing, retention, MCP server paths and storage paths. `~/.oris/schedules.toml`
holds the scheduled jobs. Changing either means opening a terminal on the ORIS
machine, editing by hand, and restarting the right services.

Ryan wants everything ORIS configures itself to be changeable from the web
site. Settings that belong to the MCP servers or to oMLX stay with them. The
site has had a login since ADR 003, which is what makes editing the model
server address and the API key from a page acceptable.

This ADR covers the settings file, the settings page and, since 2026-12-26,
the schedule editor. The system prompt editor is ADR 005.

## Decision

### One file

All of ORIS's settings move into `~/.oris/settings.json`, readable only by the
account ORIS runs as, because it holds the API key.

Amended 2026-12-26: the jobs are now the file's `schedule` section, holding the
time zone and the job list. `schedules.toml` is no longer read anywhere.
`oris-settings import-schedule` moves an existing one in once and deletes it.
A fallback that read `schedules.toml` when the section was missing was
rejected, because it would be permanent code for a one-time move, and it would
leave a second file that looked like it still mattered.

The Settings page first edited the section as JSON in one text box. Amended
2026-12-27: a Schedules page replaced it, with a form for each job on two tabs,
Research jobs and Podcast jobs, and the next three run times under each cron.
Ryan asked for it after seeing the box; the form's cost, a little page code for
each new kind of job, turned out worth paying. It saves through the same
Settings save, so there is one check and one write. A cron that cannot be read is refused on save, along with every
other check the scheduler makes. Before this, a bad cron loaded fine and only
failed when the scheduler next started.

The scheduler, the Runs page and its Run now button all use the jobs the
process started with. The page used to re-read the file on every visit, which
would show jobs the scheduler was not running.

JSON rather than TOML, because Python's standard library both reads and writes
JSON. It reads TOML but cannot write it, so a page that saves TOML would need a
new dependency. JSON has no comments. The page explains each setting instead.

Environment variables no longer override the file. With overrides, the page
could show one value while ORIS used another. Tests keep constructing settings
directly, as they do today. That leaves nothing for `pydantic-settings` to do,
so it is no longer a dependency: plain Pydantic validation reads the file.

One environment check stays. ORIS refuses to start if the process environment
sets `LANGSMITH_TRACING=true`, because that is the variable the LangSmith
library itself reads, and ORIS must not send traces off the machine (ADR 001).

`.env` is no longer read once the import below has run.

### Moving to the file

`oris-settings import` reads the existing `.env`, checks
them with the same rules ORIS applies at startup, and writes `settings.json`.
It refuses to overwrite an existing `settings.json`. It is run once on each
machine, as the account that runs ORIS.

ORIS refuses to start without `settings.json`, and the error names the import
command. Importing automatically at startup was rejected. It would hide a
one-time change inside every start, and the import code could never be removed.

### The page

A Settings page, linked from the menu, behind the login like every other page.

Editable:

- **Model:** server address, model name, timeout, and how much chat history is
  sent. The model name is chosen from the models the server reports, so a model
  that does not exist cannot be picked. If the server cannot be reached, the
  current name is kept and the page says why.
- **API key:** never shown. The page says whether it is set and offers a field
  to replace it. An empty field leaves the key unchanged.
- **Tracing:** Phoenix on or off, and the Phoenix collector address.
- **Threat Intel:** how many days reports are kept.
- **Each MCP server** (Net-Syphon, Net-Razor, ThreatSyft): on or off, and its
  Python path. ThreatSyft also has its project folder. Each server is a named
  setting rather than an entry in a list: there are exactly three, each wired
  to particular features, and a list would only serve servers that cannot be
  used yet (see "Adding MCP servers").

Shown but not editable: the storage paths for the conversation, knowledge and
read-state databases, threat reports and Phoenix data. A wrong one can stop the
site from starting, and then the page cannot be used to fix it. They change
only when data moves between machines, and can still be edited in the file.

LangSmith has no switch. ORIS refuses to start with LangSmith tracing on,
because it would send traces off the machine (ADR 001). A switch that can only
break startup does not belong on the page.

### Saving

The page sends the whole set of values. ORIS checks them with the same rules it
applies at startup. If any value is wrong, the page names it and the file is
not touched. Otherwise the file is replaced in one step, by writing a new file
and renaming it over the old one, so a crash cannot leave half a file.

### Applying a change

ORIS reads its settings when each service starts, so a saved change takes
effect only after a restart. After a save the page says "Restart needed" and
offers a Restart button. It restarts the scheduler, then the site, through the
service account's sudo rule. Phoenix is not restarted: nothing it reads is
editable.

Restarting automatically on save was rejected. A restart stops any job that is
running, and overnight podcast jobs run for up to 40 minutes. The person
choosing the moment avoids that. Re-reading settings on every request was
rejected as the largest change for the least gain: the model and the MCP
clients are built once at startup throughout ORIS.

### Turning an MCP server off

A server that is off is never started. A request that needs it, whether chosen
by the person or by the router, ends with a plain message naming the feature and
saying it is turned off in Settings. The router and its prompt are unchanged.

Removing the route from the router's choices was rejected for now. It means
building the router's schema and prompt from whichever servers are on, which
changes what the model is told and needs the routing evaluation set re-run. It
can follow if the message turns out to be annoying.

### Adding MCP servers

Not included. Every ORIS specialist is wired to particular tools on a particular
server, so a server added from the page would connect and never be called. A
specialist that chooses among whatever tools are available, the backlog's
flexible exploration specialist, is what would use one. Changing the servers
into a list belongs with that specialist, when there is something to add.

## Consequences

- Each machine runs `oris-settings import` once before upgrading past this
  change, and deletes `.env` after checking the page.
- A setting is changed in one place, the page, and applied with one button.
- The README's `.env` instructions are replaced by the import command and the
  page. `.env.example` gives way to an example settings file.
