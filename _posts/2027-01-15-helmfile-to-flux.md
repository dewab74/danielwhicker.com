---
layout: post
date: 2027-01-15 09:00:00 -0600
title: "Homelab: from Helmfile to Flux"
description: >-
  Every push used to send Helmfile through the whole cluster. Now Flux deploys each
  workload on its own.
accent: infrastructure
tags: [homelab, kubernetes, k3s, flux, gitops, helmfile]
series: homelab
series_part: 8
---

## Change one thing, check everything

I deployed the workloads on [my k3s cluster]({% post_url 2026-12-22-homelab-kubernetes %})
with [Helmfile], run by a GitHub Actions workflow on every push to `main`. It worked, in that
things got deployed. It also meant that a one-line fix to one app sent Helmfile through all
thirty-odd of them. (In fairness, `helmfile apply` only upgrades what differs, but it has to
render and compare the lot to find out.)

I wanted to deploy things one at a time, and to do GitOps properly instead of having CI shove
changes at the cluster.

## The symptoms

The workflow had grown a collection of bandages.

- A run took 4 to 17 minutes, however small the change.
- One stack that failed to render blocked all the others.
- Anything changed by hand stayed changed until somebody pushed something.
- Eight pushes in one hour once produced 14 failed runs. Impressive, really.
- GitHub once delivered two pushes 15 minutes late, and an older commit briefly rolled
  workloads back.
- The CI runner lived in the cluster it was deploying, so upgrading the runner could kill the
  job doing the upgrading.
- About half the stacks read their secrets from Vault at render time, so the values passed
  through CI and ended up in Helm's release records.

## Why Flux and not Argo CD

Argo CD has the nicer UI. It also renders charts with `helm template`, which would have
orphaned the Helm releases I already had and changed how their hooks behave. It's about a
gigabyte of components, too, plus a UI to hook up to single sign-on.

[Flux] makes real Helm releases, so it could adopt mine where they sat. It pulls from Git, so
CI doesn't need the keys to the cluster. It's small, about 170 MiB of memory requests for four
controllers. I gave up the UI, and get by with the `flux` command and k9s.

## Moving in

Each workload moved the same way:

1. Get its secrets coming from the Vault Secrets Operator.
2. Write a `HelmRelease` and a Flux `Kustomization` for it.
3. Let Flux adopt the running release, under the same name.
4. Remove it from Helmfile in the same commit, so the two don't fight over it.

I started with SearXNG, which is small and has no database. To check that Flux was paying
attention, the deployment got scaled to two by hand, and Flux put it back to one. Everything
else moved the same day, in waves. That includes Flux, which now deploys Flux. It's as
circular as it sounds.

## What I have now

Each workload deploys, fails and alerts by itself. Flux checks the repo every minute and puts
back what gets changed by hand (at least the fields the chart sets). A failed upgrade gets a
few retries and is then rolled back, and I hear about it in Matrix.

The GitHub runners still build and check things. They just don't deploy anything.

## What bit me

- The first upgrade of an adopted release was rejected. Flux couldn't remove fields Helmfile
  had set, so adopted releases use `upgrade.serverSideApply: disabled`.
- Flux only upgrades a chart kept in my repo when its `version` changes. Edit a template,
  forget the bump, and nothing happens. A pre-commit hook now nags me.
- Deleting a file in Git can uninstall what it described. The pieces Flux itself depends on
  have pruning turned off.
- "Git will rebuild the cluster" needs an asterisk. In a cold start test, the CRDs had to go
  in first and the databases had to be held back, or Flux would cheerfully create empty ones.

## Was it worth it?

Much faster, much more granular deployments on k3s. Less churn in the environment. I get to
keep my Helm configuration. What's not to love?

## Closing

Next up: why I rebuild other people's container images, and the registry I set up to hold them.

[Flux]: https://fluxcd.io/
[Helmfile]: https://github.com/helmfile/helmfile
