---
layout: post
date: 2027-01-12 09:00:00 -0600
title: "Side project: I wrote my own df"
description: "dfx is a df that works and looks the way I wanted it to. Claude did the typing."
accent: automation
tags: [cli, macos, linux, golang, ai]
---

Side project: I wrote my own `df`. It's not something that hasn't been done before. I don't
intend on other people using it, although you're welcome to. It doesn't do anything
revolutionary. I mostly did it because I wanted something that worked the way I wanted it to, and
I wanted it to look like I wanted it to. It's [dfx], and it's on GitHub.

When I say I wrote it, I mean I told Claude what I wanted, and it wrote it for me. This is not
something that I want to waste a lot of time on myself.

{% include get-it.html id="dfx" %}

<figure>
<img src="{{ '/assets/img/dfx/demo.gif' | relative_url }}"
  width="944" height="518"
  alt="A terminal recording of dfx. It lists six filesystems, then every mount with -a, then only
  those over 90 percent full. It redraws them in two other layouts and ends with JSON output.">
<figcaption>The filesystems are made up for the recording, so you don't get a tour of mine. You
can also <a href="{{ '/assets/casts/dfx-demo.cast' | relative_url }}">download the recording</a>
and play it with <code>asciinema play</code>.</figcaption>
</figure>

## Why Not Use What's Out There?

I had [duf] and [dysk] installed, and they're both good tools. On my Mac, though, they didn't do
what I wanted:

- **Too much junk.** Both listed things I don't care about, like the Recovery volume. dysk also
  listed my iOS simulator runtimes.
- **I couldn't filter it out in duf.** The version I have (0.9.1) ignores `-hide-mp`, and
  `-only-mp` only seems to match `/`.
- **The same numbers over and over.** APFS volumes that share a container all report the same used
  space, so I couldn't tell what any one of them was holding. macOS `df` gets this right.
- **I couldn't make them look how I wanted.** duf has a few built-in themes, dysk has no theme
  option, and neither has a config file to save my settings in.

## What I Asked For

So I asked Claude for my own. I didn't think of everything up front, so here's what I asked
for along the way, rolled into one prompt:

```text
Create our own df tool that:

* Works on both macOS & Linux
* Can offer all of the filtering capabilities of df, dysk, duf, etc.
* Can output in ASCII, JSON, ANSI (full 256-color support) and POSIX
* Is fully themeable, attractive and colorful
* Supports different "attractive" display styles, and lets me choose
* Has a choice of bar graph styles (like braille), with blocks as the default
* Is fully configurable using an XDG compliant configuration file
* For macOS has sensible defaults to filter out non-real filesystems, and collapses APFS
  containers into one row (but still displays everything with added options)
* Allows for selectable columns (hide uncommon ones, but allow them to be added back)
* Allows for reporting in SI, Base2, etc. (TB, TiB, etc.)
* Keeps df's -h as "human readable", so I can alias df to it
* Has a watch mode, with the interval configurable
* Has shell completion (zsh, fish, bash), including the values for options
* Is not a TUI
* Is MIT licensed
* Installs with brew, with CI to build, sign and publish releases for macOS and Linux
  (amd64, arm64)
```

## My "System Prompt"

That list isn't everything Claude was working from. I have some defaults that apply without my
typing them into the prompt. They live in a skill, saved preferences and instruction files, so
this is them gathered into one place:

```text
Every new repo gets, before the first commit:
* pre-commit, actually installed, not only a config file
* linting for every language in the repo
* secret scanning (gitleaks and detect-secrets)
* a README with real content
* a .gitignore that matches the stack

Lint and scan for secrets locally, before the commit exists. CI is only a
backstop. Never commit credentials, private keys, token files or .env files.
Never use --no-verify to get past a secret finding.

Never assume success. Exit code 0 isn't proof that anything happened. Fail
loudly rather than skip quietly.

Use Conventional Commits (feat:, fix:, chore:).

Be blunt and keep answers short. Lead with the recommendation. Tell me when
something is a bad idea, and skip the flattery.

Hand mechanical work to a cheaper model (Sonnet) to save tokens.
```

## What I Got

### No More Fake Filesystems

macOS mounts a pile of things I never want to see. It also already flags most of them as "don't
browse", so dfx listens to that flag instead of guessing from the path. Volumes that share one
APFS container show up as a single row. `-a` brings everything back.

### Filtering

```bash
dfx -f 'local & use > 90%'
dfx -f 'mount ~ volumes'
dfx -f snapshot
dfx -T noapfs
dfx -o +source,+type
```

### Output Formats

There's a framed table (`--layout box`), a frameless one (`airy`), one line per filesystem
(`compact`) and a grouped view (`group`). For other programs there's POSIX output (`-P`) and
`--json`:

```bash
dfx --json -f 'type = smbfs' | jq -c '.filesystems[] | {mount_point, capacity}'
```

```json
{"mount_point":"/Users/me/.mnt/backups","capacity":0.5}
{"mount_point":"/Volumes/photos","capacity":0.18181818181818182}
```

### Theming

It ships with `ansi` (which follows your terminal), `none` and two Catppuccin themes. Or make
your own:

```toml
[theme.mine]
header  = "bold #cba6f7"
dim     = "#6c7086"
track   = "#45475a"
low     = "#a6e3a1"
mid     = "#f9e2af"
high    = "#f38ba8"
mid_at  = 0.75
high_at = 0.90
```

### Tab Completion

It completes the values too, which I appreciate, because I never remember them:

```text
dfx --layout <TAB>    airy  box  compact  group
dfx --theme <TAB>     ansi  catppuccin-latte  catppuccin-mocha  none
dfx -T <TAB>          apfs  autofs  devfs  hfs  smbfs
```

## In My Profile

This lives in [my zsh profile]({% post_url 2026-09-28-zsh-profile-overbuilt %}). I didn't write
this part either:

```text
Add dfx to my ~/.profile.d as an application and to the installation manifest.
add an alias from df
```

`applications/dfx.zshrc`, with the comments trimmed:

```zsh
is-executable dfx || return

alias df='dfx'

# dfx generates its own completion, so cache it rather than vendoring one.
autoload -Uz _dfx command-completion
(( ${+_comps} )) || typeset -g -A _comps
_comps[dfx]=_dfx
command-completion "${ZSH_CACHE_DIR}/completions/_dfx" dfx completion zsh &|
```

The entry in the tool manifest, so a new machine gets it:

```json
{
  "name": "dfx",
  "provider": "github",
  "repo": "dewab-org/dfx",
  "bin": "dfx",
  "brew": "dewab-org/custom/dfx",
  "match": {
    "darwin": "dfx_.*_darwin_{arch}\\.tar\\.gz",
    "linux": "dfx_.*_linux_{arch}\\.tar\\.gz"
  }
}
```

And my `~/.config/dfx/config.toml`, minus the comments:

```toml
[defaults]
theme     = "catppuccin-mocha"
layout    = "box"
bar       = true
bar_style = "blocks"
```

If you want it without the rest of my profile:

```bash
brew install dewab-org/custom/dfx
```

## Make Your Own Tools

You can do this too. If some tool almost does what you want, you can have AI make you one that
does. It only has to suit you. This is what works for me, not a tutorial:

- Start with something that annoys you.
- Ask what already exists first. It may save you the trouble.
- Write down what you want as a list, including how you want it to look.
- Don't try to think of everything. Use it, then ask for what's missing.
- Ask for suggestions and mockups. You don't have to take them.
- Drop whatever turns out not to be worth the effort.
- Save your defaults somewhere the AI will read them, so you don't type them every time.
- Read what it's going to run, especially anything that deletes.

## Closing

Next up: how I moved the cluster from Helmfile to Flux.

## Links

- [dfx]
- [duf] and [dysk], which you may well like better
- [asciinema]

[asciinema]: https://asciinema.org/
[dfx]: https://github.com/dewab-org/dfx
[duf]: https://github.com/muesli/duf
[dysk]: https://github.com/Canop/dysk
