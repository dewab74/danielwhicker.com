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

## If You Don't Look, Nothing Needs Fixing

If you don't monitor, then nothing needs fixing. It's a very relaxing way to run a homelab.
Unfortunately, the holes are there whether I look or not, so step one is looking.

I'm using [Trivy] to do the scanning (although you could use something else like Grype, Snyk,
whatever. This is my thought process and workflow, not a tutorial. I'm sure there's something
better). I'm probably overdoing it -- I'm being programmatically paranoid. I don't trust that the
images in Harbor are the ones that end up on the hosts.

- Harbor (my registry, more on that below) scans everything as it arrives, and then everything
  again every day. It also writes a software bill of materials for my own images.
- When I rebuild an image, it gets scanned on its way out the door.
- The [Trivy Operator] watches what's actually running in k3s.
- On the Docker hosts, a nightly script scans whatever happens to be running, and checks for
  security updates waiting on the host itself.

I, like everyone else, am using Prometheus+Grafana. I have dashboards reporting on which fixable
CVEs are in use, as reported by Trivy. Big number bad, low number good. :-)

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

## Why Not Just Wait for Upstream?

Most homelabs (mine included) run images that somebody else builds and maintains, pulled from
Docker Hub, GitHub or the fine folks at linuxserver.io. Sometimes those somebodies can be
trusted, sometimes not. Sometimes they can be bothered to keep their images up to date, and
sometimes they really can't. To be fair to them, they mostly rebuild when they have something
new to release, and a fix in some library underneath doesn't always count.

For a long time I figured that security at the edge was "good enough". These days I don't think
you get to skip defense in depth, even at home. With the proliferation of weaponized AI finding
vulnerabilities at scale and at low cost, the *illusion* of safety that came with being a small
target, not worth attacking, is simply gone. Everyone is fair game now.

If something I run has a vulnerability that *can* be fixed, I want it fixed, and I want a pipeline
to do the fixing so I don't have to.

Doing that reliably and affordably (I'm rebuilding a fair number of images) takes a few pieces.

## The Pieces I Need

- GitHub Actions, to rebuild images on a schedule.
- My own Actions runners, to run those jobs at home.
- BuildKit, to build images without waiting all day.
- Harbor, to hold my images and to cache everybody else's while it's at it.
- Trivy, to scan things, because "trust, but verify".
- AWX and Ansible, to set things up and do the chores.
- A sprinkling of AI.

## To Re-roll, or Not to Re-roll? <img src="{{ '/assets/img/harbor/d20.svg' | relative_url }}" class="heading-icon" alt="" width="40" height="40"> {#to-re-roll-or-not-to-re-roll}

Not everything with a red number next to it gets rebuilt. Every image I take over is one more
thing that can break, and then it's my problem. So, roughly, here's what I ask first.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/harbor/logic-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/harbor/logic-light.svg' | relative_url }}"
  width="720" height="1201" loading="lazy"
  alt="A decision chart. If nothing is fixable, stay on upstream. If a newer upstream tag has the
  fix and passes Trivy, bump the tag. If I can't fix it myself, live with it for now. Otherwise
  write a recipe and repeat until it builds and passes its tests. AI then rewrites the chart or
  compose file to use my image. Each week, if upstream is just as clean, go back to it and delete
  the rebuild, and if not, keep rebuilding.">
</picture>
<figcaption>Most of the exits down the right-hand side mean less for me to look after.
</figcaption>
</figure>

The boring answer is often the right one. If upstream already has a newer tag with the fix, and
it passes Trivy scans of highs/criticals, I take it and get on with my life.

## Somewhere to Put Them

Whilst you could use GHCR or Docker Hub directly to host your re-rolled images, I opted to stand up
my own registry using [Harbor]. I wanted more control over caching, cleanup, access policies and
image scanning than the public registries give me, and a local cache is faster, too.

Harbor runs on a bare-metal Docker host, outside of k3s. I followed my configuration-as-code
approach, so AWX and Ansible deploy it and look after it. It gets its certificate from my own CA,
its secrets from Vault and its logins from single sign-on (Authentik).

It holds my own images, including the ones AWX runs its jobs in, and it's a pull-through cache for
Docker Hub, GitHub, Quay and the Kubernetes registry. The k3s nodes ask it first:

```yaml
mirrors:
  docker.io:
    endpoint:
      - "https://harbor.example.com"
    rewrite:
      "^(.*)$": "dockerhub/$1"
```

None of my manifests had to change, which was nice. If Harbor is down, the nodes go straight to the
source, so all I lose is the cache.

A registry will eat whatever disk you give it, so cached images that nobody has pulled in a while
get tossed, I only keep the last few versions of my own and everything has a quota with an alert on
it. The playbook does a dry run of the cleanup first, and fails if it would leave anything empty.

### But Harbor Won't Take a Wildcard

My rebuilt images get pushed to GHCR, and Harbor copies them down from there. Unfortunately, it
won't accept "just copy all of my stuff" for that registry. Instead, the playbook asks GitHub for my
packages and their newest tags and writes them into the copy rules. That's one rule per package,
because one giant rule overflowed a database column (of course it did).

## Building Things

I was rebuilding these images using the free tier on GitHub. I burned through my free 2,000 minutes
in a little over two weeks. That isn't going to work for me. If you're not re-rolling 60-plus images
a week, it might be fine for you -- if so, better to burn their electricity than your own.

Instead, the rebuilds now run on my own runner on a Docker host, one image at a time, using the
BuildKit that comes with Docker. My other builds use runners in my k3s cluster, which come and go
as they're needed. I didn't want long builds tying up my k3s nodes, though, so those runners hand
off the actual building to [BuildKit] on a Docker host running on bare metal. That BuildKit runs
without root, is first in line to be killed if that box runs short on memory and can only reach
the internet, DNS and Harbor. If it doesn't answer, there's a spare BuildKit in the cluster.

I also turn the cache off for the security rebuilds. I like a fast build as much as anyone, but if
BuildKit thinks it has already run `apk upgrade`, it won't run it again, and I end up with a brand
new image full of last week's packages.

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

Everything I rebuild is on one list. Each entry says what it's built from, how to build and tag
it, where it runs and (my favorite part) how to get rid of it.

```json
{
  "name": "nginx",
  "ours": "ghcr.io/example/nginx:1.30-alpine",
  "upstream": "nginx:1.30-alpine",
  "version": { "mode": "static", "value": "1.30-alpine" },
  "version_arg": "NGINX_TAG",
  "moving_tag": "1.30-alpine",
  "runs": "a web app on k3s",
  "retire": "point the app back at the official image and delete the rebuild"
}
```

Most of the recipes are tiny. Grab the official image, upgrade its packages and make sure it
still works.

```dockerfile
ARG NGINX_TAG=1.30-alpine
FROM nginx:${NGINX_TAG}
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

### Show Me the YAML

Every week Actions rebuilds the lot. One workflow reads the list and starts a job for each entry,
and a second one does the building.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/harbor/rebuild-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/harbor/rebuild-light.svg' | relative_url }}"
  width="720" height="239" loading="lazy"
  alt="A flow chart. A Sunday schedule, a push or a manual run reads the list and starts one job
  per image. Each job works out the upstream version and builds with a fresh base and no cache.
  If it fails to build or fails its tests it stops, and last week's image stays put. Otherwise
  it is scanned, pushed with the usual tag and a dated one, and picked up by Watchtower or k3s.">
</picture>
<figcaption>If a build fails, nothing changes.</figcaption>
</figure>

The list turns into a build matrix (these are all trimmed):

{% raw %}

```yaml
# publish-derived-images.yml
on:
  schedule:
    - cron: "0 17 * * 0" # Sundays
  push:
    branches: [main]
    paths: ["build/**"]
  workflow_dispatch: # or just one, by name
    inputs:
      only:
        type: string

jobs:
  plan:
    runs-on: homelab-builds
    outputs:
      images: ${{ steps.list.outputs.images }}
    steps:
      - uses: actions/checkout@v4
      - id: list
        env:
          ONLY: ${{ inputs.only }}
        run: |
          echo "images=$(jq -c --arg only "$ONLY" \
            '[.[] | select($only == "" or .name == $only)]' \
            build/derived-images.json)" >> "$GITHUB_OUTPUT"

  build:
    needs: plan
    strategy:
      fail-fast: false # one bad image doesn't stop the rest
      matrix:
        image: ${{ fromJson(needs.plan.outputs.images) }}
    uses: ./.github/workflows/build-derived-image.yml
    with:
      name: ${{ matrix.image.name }}
      moving_tag: ${{ matrix.image.moving_tag }}
      version_arg: ${{ matrix.image.version_arg }}
      version: ${{ toJson(matrix.image.version) }}
```

{% endraw %}

The version is either written in the list, like nginx's, or looked up as the newest upstream
release that matches a pattern, like Synapse's:

```json
"version_arg": "SYNAPSE_VERSION",
"version": {
  "mode": "github-release",
  "repo": "element-hq/synapse",
  "match": "^v1\\.[0-9]+\\.[0-9]+$"
}
```

Then the build:

{% raw %}

```yaml
- uses: docker/setup-buildx-action@v3
  with:
    driver: docker # Docker's own BuildKit

- uses: docker/build-push-action@v6
  with:
    context: ./build/${{ inputs.name }}
    build-args: >-
      ${{ inputs.version_arg != '' &&
      format('{0}={1}', inputs.version_arg, steps.v.outputs.version) || '' }}
    platforms: linux/amd64
    no-cache: true # or the upgrades get skipped
    pull: true # a fresh base image, every time
    provenance: false
    load: true # keep it here until it's been tested
    tags: ${{ inputs.name }}:test
```

{% endraw %}

So for nginx, what BuildKit gets is the folder with that little Dockerfile in it and, more or
less, this:

```bash
docker buildx build ./build/nginx \
  --build-arg NGINX_TAG=1.30-alpine \
  --platform linux/amd64 \
  --no-cache --pull --provenance=false \
  --load --tag nginx:test
```

If it passes, the image that was tested is the one that gets pushed. No second build.

```yaml
- name: Push
  run: |
    for tag in "$MOVING_TAG" "$VERSION-$DATE"; do
      docker tag "$NAME:test" "$IMAGE:$tag"
      docker push "$IMAGE:$tag"
    done
```

If a new build misbehaves, I pin an older date and deal with it later.

### Why Wait for Sunday?

I'm re-rolling weekly today, but it would be trivial to have CI kick off a rebuild as soon as
Trivy spots a new high or critical CVE that has a fix. The workflow already lets me build a single
image by name, so something only has to ask:

```bash
gh workflow run publish-derived-images.yml -f only=nginx
```

That may even be the smarter way to do it, since the work gets spread out through the week instead
of landing all at once. I'd want it to fire only for *new* findings, or an image with something a
rebuild can't fix would get rebuilt over and over.

As for how quickly it would know, [Trivy's database][trivy-db] is rebuilt every 6 hours, and by
default a downloaded copy counts as good for 24 hours. With daily scans, I should hear about a new
CVE within a day or two of Trivy knowing about it.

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

The tag now stays put while the image underneath it changes, so the pull policy has to change too,
or a node will happily keep using the copy it already has. The AI also added the app to the job
that restarts things when a tag moves, and left a note on how to go back.

## A New Image! Now What?

A shiny new image doesn't help much if nothing runs it. On k3s, a scheduled job notices that a
tag has moved and restarts the app. If the new one won't start, it puts the old one back (Flux
will undo that before long, so I can't ignore it for too long). The Docker hosts use
Watchtower, and AWX walks my certificate authority through its update one node at a time,
checking that each is healthy before moving on.

AWX does the other chores too. It keeps Harbor the way I described it and updates the build runner
ahead of the weekly rebuild.

## So Where's the AI?

Not in the weekly rebuild. That runs whether I'm paying attention or not, with no help from me or
any assistant. I use Claude to write the rebuild recipes, to move apps over to my images and to
dig into whatever a Monday check turns up. "Which package is it, and what's it going to take to
fix it?" is a question I'm very happy to hand off.

That Monday check scans my image and the upstream one side by side, and opens an issue if
something needs a human. Maybe my build stopped running, maybe upstream has a new release or maybe
I pinned a date and forgot all about it. My favorite is when upstream is now just as clean as
mine. It told me that about RomM (my game library), which means I get to delete something.

## Is It All Fixed Then?

No. Some findings don't have a fix yet. Some are buried in binaries that would take real work to
rebuild. The weekly rebuild reports what's left over and publishes anyway, so a few fixable ones
can hang around until I get to them. (The
[reverse proxy out in the DMZ]({{ '/2027/01/homelab-external-access/' | relative_url }}) is
pickier, and won't publish with a high or critical that has a fix.)

That said, the numbers are a lot smaller than they were, which I'll happily take.

## Closing

Next time, something with fewer CVEs: a Home Assistant floor plan for a house I've never seen a
floor plan of.

## Links

- [Harbor]
- [Trivy] and the [Trivy Operator]
- [BuildKit]
- [Nuclei]
- [Trivy DB][trivy-db], for how often the vulnerability data is built
- [Actions Runner Controller], for the runners in k3s
- [AWX]

[Actions Runner Controller]: https://github.com/actions/actions-runner-controller
[AWX]: https://github.com/ansible/awx
[BuildKit]: https://github.com/moby/buildkit
[Harbor]: https://goharbor.io/
[Nuclei]: https://github.com/projectdiscovery/nuclei
[trivy-db]: https://github.com/aquasecurity/trivy-db
[Trivy]: https://trivy.dev/
[Trivy Operator]: https://github.com/aquasecurity/trivy-operator
