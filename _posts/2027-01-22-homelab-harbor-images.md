---
layout: post
date: 2027-01-22 09:00:00 -0600
title: "Homelab: my own registry, and re-rolling images"
description: "Harbor outside the cluster, Trivy in three places and a weekly loop that patches images."
accent: infrastructure
tags: [homelab, containers, security, harbor, trivy, ansible]
series: homelab
series_part: 10
---

Run a vulnerability scanner against the images you trust and you may want to lie down. Plenty
of projects rebuild their image when they release, not when a fix for something inside it
ships. So a perfectly current image can sit there for weeks carrying holes that have already
been patched. I got tired of waiting.

## A registry of my own

[Harbor] runs on a Docker host, outside k3s. An Ansible playbook puts it there, and [AWX]
runs that playbook every day, so hand edits don't last. It gets its certificate from my own
CA, its secrets from Vault and its logins from single sign-on.

It does two jobs. It holds my own images, including the ones AWX runs its jobs in. It's also a
pull-through cache for Docker Hub, GitHub, Quay and the Kubernetes registry. The k3s nodes are
told to ask it first:

```yaml
mirrors:
  docker.io:
    endpoint:
      - "https://harbor.example.com"
    rewrite:
      "^(.*)$": "dockerhub/$1"
```

Manifests don't change at all, and if Harbor is down the nodes go straight to the source. An
outage costs me the cache, not the ability to pull.

A registry left alone eats its disk. Cached images that nobody has pulled lately get dropped,
my own keep only their newest few versions and every project has a quota with an alert on it.
The playbook rehearses the cleanup first and fails if it would leave anything empty.

One oddity: Harbor won't take a wildcard when copying from GitHub's registry. The playbook
reads my package list and newest tags from GitHub and writes them into the copy rules, one
rule per package, because one big filter overflowed a database column.

## Trivy, in three places

[Trivy] does the judging.

- Harbor scans each image as it arrives, and everything again daily. It also writes a
  software bill of materials for my own.
- That only says what's stored. In k3s, the [Trivy Operator] looks at what's running.
- On the Docker hosts, a nightly script scans the image behind every running container.

The nightly results end up in Prometheus, with a dashboard and alerts. There's also an alert
for a host that stops reporting, because a scanner that quietly died looks exactly like a
clean house.

## Re-rolling

Scanning is the depressing half. Here's the half that does something.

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
<figcaption>Round and round. The robot does the boring laps.</figcaption>
</figure>

There's one list of images I rebuild. Each entry says what it's built from, where it runs and,
my favorite part, how to get rid of it:

```json
{
  "name": "nginx",
  "ours": "ghcr.io/example/nginx:1.30-alpine",
  "upstream": "nginx:1.30-alpine",
  "runs": "a web app on k3s",
  "retire": "point the app back at the official image and delete the rebuild"
}
```

Most recipes are tiny. Take the official image, upgrade its packages, make sure it still
works:

```dockerfile
FROM nginx:1.30-alpine
RUN apk upgrade --no-cache \
 && nginx -t
```

Some need more. The official Postgres image carried a small helper, `gosu`, built with an old
Go that had a critical hole. No package upgrade touches that, so I compile it again:

```dockerfile
FROM golang:1.26-alpine AS gosu
RUN apk add --no-cache git \
 && git clone --depth 1 --branch 1.20 https://github.com/tianon/gosu.git /src \
 && CGO_ENABLED=0 go -C /src build -trimpath -o /gosu .

FROM postgres:18-alpine
COPY --from=gosu /gosu /usr/local/bin/gosu
RUN apk upgrade --no-cache
```

Every week GitHub Actions rebuilds them on a runner of my own, outside the cluster. Each gets
smoke tested, and the exact image that passed is the one pushed, under its usual tag and a
dated one. Harbor copies it over. If a new build misbehaves, I pin yesterday's date.

## Getting them running

A fresh image sitting in a registry fixes nothing. On k3s, a scheduled job notices that a tag
has moved and restarts the app, and puts the old image back if the new one won't start. Flux
will undo that rollback before long, so a bad build still needs fixing promptly. The Docker
hosts use Watchtower, and AWX rolls my certificate authority one node at a time, checking its
health as it goes.

## What AWX and the AI are for

AWX looks after the machinery. It keeps Harbor converged, refreshes the build runner ahead of
the weekly rebuild and rolls out the things that need care.

The weekly loop needs no help from me or an assistant. The AI comes in around it. I use Claude
to write the rebuild recipes, and to dig into whatever the Monday check throws up: which
package is at fault, and what it takes to fix it.

The Monday check scans my image and the upstream one side by side and opens an issue when
something needs a person. My build may have stopped happening, upstream may have released a new
version or upstream may now be just as clean. That last one is the good news. It told me RomM's
official image had overtaken mine, which means mine can go.

## Whenever possible

That phrase is working hard. Some findings have no fix yet. Some sit inside binaries that
would take real effort to rebuild. The weekly scan reports what's left rather than refusing to
publish, so a few fixable ones can ride along until I get to them. The
[reverse proxy out in the DMZ]({{ '/2027/01/homelab-external-access/' | relative_url }}) is
stricter and won't publish with a high or critical one that has a fix.

The aim isn't a spotless report. It's not leaving known, fixable holes lying around because
somebody else's release calendar says so.

## Links

- [Harbor]
- [Trivy] and the [Trivy Operator]
- [AWX]

[AWX]: https://github.com/ansible/awx
[Harbor]: https://goharbor.io/
[Trivy]: https://trivy.dev/
[Trivy Operator]: https://github.com/aquasecurity/trivy-operator
