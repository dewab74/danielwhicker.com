---
layout: post
date: 2027-01-22 09:00:00 -0600
title: "Homelab: my own registry, and re-rolling images"
description: "Why I rebuild other people's container images, and the pile of tools it takes."
accent: infrastructure
tags: [homelab, containers, security, harbor, trivy, ansible]
series: homelab
series_part: 10
---

If you're like me, you've pointed a vulnerability scanner at the containers you run and
immediately wished you hadn't. New holes get found a lot faster than images get rebuilt, so if
you just wait on upstream you end up with gaps. Sometimes big ones. I got tired of watching the
pile of fixable critical and high CVEs grow, so I started rebuilding the images myself.

## Why not just rely on upstream updates?

Most homelabs (mine included) run images that somebody else builds and maintains, pulled from
Docker Hub, GitHub or the fine folks at linuxserver.io. Sometimes those somebodies can be
trusted, sometimes not. Sometimes they can be bothered to keep their images up to date, and
sometimes they really can't. To be fair to them, they mostly rebuild when they have something
new to release, and a fix in some library underneath doesn't always count.

For a long time I figured that security at the edge was "good enough". These days I don't think
you get to skip defense in depth, even at home. If something I run has a vulnerability that
*can* be fixed, I want it fixed, and I want a pipeline to do the fixing so I don't have to.

Doing that reliably and affordably (I'm rebuilding a fair number of images) takes a few pieces.

## The components I need

- GitHub Actions, to rebuild images on a schedule.
- My own Actions runners, to run those jobs at home.
- BuildKit, to build images without waiting all day.
- Harbor, to hold my images and to cache everybody else's while it's at it.
- Trivy, to scan things, because "trust, but verify".
- A sprinkling of AI.

## Somewhere to Put Them

[Harbor] runs on a Docker host, outside of k3s. An Ansible playbook puts it there and [AWX]
runs that playbook again every day, so any clever hand edit I make gets undone (as it should).
It gets its certificate from my own CA, its secrets from Vault and its logins from single
sign-on.

Besides holding my own images, including the ones AWX runs its jobs in, it's a pull-through
cache for Docker Hub, GitHub, Quay and the Kubernetes registry. The k3s nodes ask it first:

```yaml
mirrors:
  docker.io:
    endpoint:
      - "https://harbor.example.com"
    rewrite:
      "^(.*)$": "dockerhub/$1"
```

The nice part is that none of my manifests had to change. If Harbor is down, the nodes shrug and
go straight to the source, so all I lose is the cache.

Left to its own devices, a registry will happily eat every disk you give it. Cached images that
nobody has pulled in a while get tossed, my own only keep the last few versions and everything
has a quota with an alert on it. The playbook does a dry run of the cleanup first, and fails if
it would leave anything empty.

### But Harbor Won't Take a Wildcard

My rebuilt images get pushed to GitHub's registry, and Harbor copies them down from there.
Unfortunately, it won't accept "just copy all of my stuff" for that registry. Instead, the
playbook asks GitHub for my packages and their newest tags and writes them into the copy rules.
That's one rule per package, because one giant rule overflowed a database column (of course it
did).

## Building Things

My own images get built by runners in k3s that come and go as they're needed. They hand the
actual building to [BuildKit] on a Docker host, which runs without root, is first in line to be
killed if that box runs short on memory and can only reach the internet, DNS and Harbor. If it
doesn't answer, there's a spare BuildKit in the cluster.

Caching is BuildKit's party trick, and it makes those builds quick. It's also exactly what you
*don't* want when you're rebuilding for security. If the cache decides that `apk upgrade`
already ran last week, it hands you last week's packages and doesn't say a word. The security
rebuilds run with the cache turned off.

Those weekly rebuilds don't run in k3s, either. They have a runner of their own on a Docker
host, with its own Docker daemon, because testing an image means starting it and my k3s runners
can't do that. They used to run on GitHub's runners, which was fine right up until December,
when I ran out of free minutes and CI stopped on all of my private repos. Runners at home don't
burn minutes.

## Trust, but Verify

[Trivy] does the scanning, and it does it all over the place.

- Harbor scans everything as it arrives, and then everything again every day. It also writes a
  software bill of materials for my own images.
- The weekly rebuild scans each image on its way out the door.
- Neither of those says anything about what's actually running, so the [Trivy Operator] watches
  k3s.
- On the Docker hosts, a nightly script scans whatever happens to be running.

What's running ends up in Prometheus, and I keep a Grafana dashboard that tracks it. Criticals
are split up by where they live (the internet-facing ones get top billing), along with a graph
of the fixable ones over time. That's the line I want to see heading down. There are alerts too,
including one for a host that quits reporting, since a dead scanner reports zero problems and
I'd be tempted to believe it.

<figure>
<a href="{{ '/assets/img/harbor/dashboard.jpg' | relative_url }}">
<img src="{{ '/assets/img/harbor/dashboard.jpg' | relative_url }}"
  width="1360" height="467" loading="lazy"
  alt="A Grafana dashboard of vulnerability counts for internet-facing hosts, k3s and Docker,
  scan status, open alerts, and a graph of fixable criticals that drops off a cliff in the
  middle of December.">
</a>
<figcaption>That cliff in mid-December is mostly Harbor. The registry I set up to hold patched
images turned out to be running the worst ones in the house.</figcaption>
</figure>

## To Re-roll, or Not to Re-roll?

Not everything with a red number next to it gets rebuilt. Every image I take over is one more
thing that can break, and then it's my problem. So, roughly, here's what I ask first.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/harbor/logic-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/harbor/logic-light.svg' | relative_url }}"
  width="720" height="1201" loading="lazy"
  alt="A decision chart. If nothing is fixable, stay on upstream. If a newer upstream tag has
  the fix, bump the tag. If I can't fix it myself, live with it for now. Otherwise write a
  recipe and repeat until it builds and passes its tests. AI then rewrites the chart or compose
  file to use my image. Each week, if upstream is just as clean, go back to it and delete the
  rebuild, and if not, keep rebuilding.">
</picture>
<figcaption>The exits down the right-hand side are the good news. Less for me to look after.
</figcaption>
</figure>

The boring answer is often the right one. If upstream already has a newer tag with the fix, I
take it and get on with my life.

## Re-rolling

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/harbor/loop-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/harbor/loop-light.svg' | relative_url }}"
  width="720" height="177" loading="lazy"
  alt="A flow chart of a loop. A weekly rebuild is smoke tested and scanned, pushed to GHCR
  and copied into Harbor, then rolled out. A Monday watch checks the images and, when
  something needs a person, AI and I fix the rebuild.">
</picture>
<figcaption>Round and round we go. (I mostly get involved on the way back.)</figcaption>
</figure>

Everything I rebuild is on one list. Each entry says what it's built from, where it runs and (my
favorite part) how to get rid of it.

```json
{
  "name": "nginx",
  "ours": "ghcr.io/example/nginx:1.30-alpine",
  "upstream": "nginx:1.30-alpine",
  "runs": "a web app on k3s",
  "retire": "point the app back at the official image and delete the rebuild"
}
```

Most of the recipes are tiny. Grab the official image, upgrade its packages and make sure it
still works.

```dockerfile
FROM nginx:1.30-alpine
RUN apk upgrade --no-cache \
 && nginx -t
```

Some need more work. The official Postgres image ships a little helper called `gosu` that was
built with an old version of Go with a critical hole in it. No amount of package upgrading will
touch that, so I build it again myself.

```dockerfile
FROM golang:1.26-alpine AS gosu
RUN apk add --no-cache git \
 && git clone --depth 1 --branch 1.20 https://github.com/tianon/gosu.git /src \
 && CGO_ENABLED=0 go -C /src build -trimpath -o /gosu .

FROM postgres:18-alpine
COPY --from=gosu /gosu /usr/local/bin/gosu
RUN apk upgrade --no-cache
```

Every week Actions rebuilds the lot. Each image gets smoke tested, and the exact one that passed
is the one that gets pushed, tagged both the usual way and with the date. If a new build
misbehaves, I pin an older date and deal with it later.

## Moving Day

Once something moves from their image to mine, whatever runs it has to be told. I let the AI do
that part. It rewrites the Helm chart or the docker-compose file to pull my image instead of
theirs. On the Docker side that's mostly the `image:` line. Helm charts have a few more places
to trip, so here's what it changed for nginx:

```diff
-  repository: nginx
-  tag: 1.30.8-alpine
-  pullPolicy: IfNotPresent
+  # To go back: repository nginx, tag 1.30.8-alpine, pullPolicy IfNotPresent
+  repository: ghcr.io/example/nginx
+  tag: 1.30-alpine
+  pullPolicy: Always
```

The tag now stays put while the image underneath it changes, so the pull policy has to change
too, or a node will happily keep using the copy it already has. It also added the app to the job
that restarts things when a tag moves, and left a note on how to go back.

## A New Image! Now What?

A shiny new image doesn't help much if nothing runs it. On k3s, a scheduled job notices that a
tag has moved and restarts the app. If the new one won't start, it puts the old one back (Flux
will undo that before long, so I can't ignore it for too long). The Docker hosts use
Watchtower, and AWX walks my certificate authority through its update one node at a time,
checking that each is healthy before moving on.

## So Where's the AI?

Not in the weekly loop. That runs whether I'm paying attention or not, with no help from me or
any assistant. I use Claude to write the rebuild recipes, to move apps over to my images and to
dig into whatever the Monday check turns up. "Which package is it, and what's it going to take
to fix it?" is a question I'm very happy to hand off.

That Monday check scans my image and the upstream one side by side, and opens an issue if
something needs a human. Maybe my build quit happening, maybe upstream has a new release or
maybe I pinned a date and forgot all about it. My favorite is when upstream is now just as clean
as mine. It told me that about RomM, which means I get to delete something.

AWX, meanwhile, does the chores. It keeps Harbor the way I described it, updates the build
runner ahead of the weekly rebuild and handles the rollouts that need some care.

## Is It All Fixed Then?

No. Some findings don't have a fix yet. Some are buried in binaries that would take real work to
rebuild. The weekly rebuild reports what's left over and publishes anyway, so a few fixable ones
can hang around until I get to them. (The
[reverse proxy out in the DMZ]({{ '/2027/01/homelab-external-access/' | relative_url }}) is
pickier, and won't publish with a high or critical that has a fix.)

That said, the numbers are a lot smaller than they were, which I'll happily take.

## Links

- [Harbor]
- [Trivy] and the [Trivy Operator]
- [BuildKit]
- [Actions Runner Controller], for the runners in k3s
- [AWX]

[Actions Runner Controller]: https://github.com/actions/actions-runner-controller
[AWX]: https://github.com/ansible/awx
[BuildKit]: https://github.com/moby/buildkit
[Harbor]: https://goharbor.io/
[Trivy]: https://trivy.dev/
[Trivy Operator]: https://github.com/aquasecurity/trivy-operator
