# ADR 005: System prompts edited from the web site

- Status: Accepted
- Date: 2026-12-26

## Context

ORIS has 13 system prompts. Each is a text file shipped in the code, read once
when the code loads. Changing one means editing the checkout, which the next
`git pull` either overwrites or conflicts with.

Ryan wants every prompt editable from the site, with the shipped prompt as the
default and a way back to it. This is the last piece of "everything ORIS
configures itself is changeable from the site" (ADR 004).

## Decision

### Where edits live

An edited prompt goes in the `prompts` section of `~/.oris/settings.json`,
keyed by the prompt's name. Only prompts that differ from the shipped text are
stored. Saving text identical to the shipped prompt removes the entry, so
there is one rule for "reset" and nothing to keep in step. The shipped files
stay the defaults, and a `git pull` never touches an edit.

A separate file for each edited prompt under `~/.oris` was rejected. It would
put files back beside `settings.json` that ADR 004 had just removed.

An edited prompt does not follow later improvements to its shipped version.
The page marks each edited prompt so this is visible. Detecting that the
shipped version has changed since the edit was rejected for now: it needs the
shipped text stored at edit time, for a case that has not happened yet.

### Which prompts

All 13. Five of them make a decision the code acts on: routing, search
planning, source selection, and the Local Knowledge and Threat Intel planners.
A wording change there can send a request to the wrong specialist or search
for the wrong thing, and the failure shows up somewhere else. The page says so
beside those five. Limiting the page to the prompts that only shape prose was
considered and rejected by Ryan, who wants all of them.

### How ORIS uses them

Each prompt is now looked up by name when it is used: the edited text if there
is one, otherwise the shipped file. The edits are installed once at startup,
from the settings every service already loads. Tests never install them, so
they always run against the shipped prompts.

Passing the prompts through every graph factory was rejected as a large change
across ten modules for the same result. Reading `settings.json` from inside
the prompt loader was rejected because tests would then pick up whatever the
developer's own machine had edited.

### Applying a change

As with every other setting, a saved prompt takes effect after **Restart
now** on the Settings page. The Prompts page says so after a save.

## Consequences

- A prompt is changed on the Prompts page and put back with **Reset to
  default**.
- The prompt text files remain the reviewed, tested defaults. Prompt
  improvements still ship through the repository.
- An edit is the user's responsibility. ORIS checks only that a prompt is not
  empty and that the name is one it uses.
