---
layout: post
date: 2027-01-08 09:00:00 -0600
title: "Homelab: keeping k3s alive"
description: "Storage, Postgres, deploys, logins, upgrades and getting it all back."
accent: infrastructure
tags: [homelab, kubernetes, k3s, security]
series: homelab
series_part: 7
---

[Part one]({{ '/2027/01/homelab-k3s-under-the-hood/' | relative_url }}) got an app onto the
network with a name, a certificate and its secrets. Now it needs somewhere to keep its data, a
way to get deployed and a plan for the day it all goes wrong.

## Somewhere to keep things

Most volumes live on the NAS. The [NFS CSI driver] turns each request for storage into its
own directory on an NFS share, and the volume follows the app to whichever node it lands on.
It's the default:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: nas-nfs
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: nfs.csi.k8s.io
parameters:
  server: nas.example.com
  share: /export/k8s
mountOptions:
  - nfsvers=4
```

Two things stay off the NAS. Databases use their node's own disk. That's less risky than it
sounds, because CloudNativePG replicates each one and spreads the copies across nodes, so
losing a disk or a whole node doesn't take the data with it. Prometheus gets a separate SSD
on each worker, which spares it the trip over the network and stops it filling up the system
disk.

## Postgres, without being a DBA

Plenty of apps want a Postgres. Rather than hand-rolling each one, I let
[CloudNativePG] do it. It's an operator, so I describe the database I want and it looks after
the replication and failover.

```yaml
apiVersion: postgresql.cnpg.io/v1
kind: Cluster
metadata:
  name: app-postgres
spec:
  instances: 2
  imageName: ghcr.io/cloudnative-pg/postgresql:<pinned tag>
  storage:
    size: 10Gi
    storageClass: local-path
  postgresql:
    parameters:
      jit: "off"
  plugins:
    - name: barman-cloud.cloudnative-pg.io
      isWALArchiver: true
      parameters:
        barmanObjectName: app-postgres-backup
```

The two instances sit on different nodes, each with its own copy. The [Barman Cloud plugin]
ships the write-ahead log and scheduled backups to S3-compatible storage outside the
cluster. A backup that says it worked is only a rumor, so I have an Ansible playbook that
restores one somewhere else, starts Postgres on it and checks there's something in there.

Things I learned the annoying way:

- **Pin the image.** Otherwise each database stays on whatever was current the day you made
  it, collecting vulnerabilities.
- **Give the operator resource requests.** Without them it got starved on a busy node and
  kept falling over.
- **Turn JIT off for small apps.** A login page was taking seconds while Postgres compiled a
  query that runs in milliseconds.

## From `git push` to a running app

The cluster runs whatever git says it should. [Flux] does the watching, so deploying
something is a commit.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/k3s/flux-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/k3s/flux-light.svg' | relative_url }}"
  width="733" height="76" loading="lazy"
  alt="A flow chart. A git push is picked up by Flux, which checks every minute. The app's
  HelmRelease is applied, and the app runs.">
</picture>
<figcaption>No clicking, and no kubectl apply from my laptop.</figcaption>
</figure>

Every app gets its own folder, holding a `HelmRelease` that says which chart and which
settings:

```yaml
apiVersion: helm.toolkit.fluxcd.io/v2
kind: HelmRelease
metadata:
  name: searxng
  namespace: searxng
spec:
  interval: 30m
  chart:
    spec:
      chart: ./searxng/chart
      reconcileStrategy: ChartVersion
      sourceRef:
        kind: GitRepository
        name: homelab-k8s-workloads
        namespace: flux-system
  upgrade:
    remediation:
      retries: 3
      remediateLastFailure: true
  driftDetection:
    mode: enabled
```

Push a change and Flux upgrades that one app. If the upgrade fails it retries, rolls back and
complains in Matrix, while everything else carries on. Change something by hand in the
cluster and Flux puts it back. The catch with charts kept in the repo is that you have to
bump the chart version when you edit a template, or Flux shrugs.

## One login, kubectl included

[authentik] is my single sign-on, and it lives outside
the cluster. Apps like Grafana,
AWX and NetBox hand their logins to it, passkeys first. So does `kubectl`, using the
[kubelogin] plugin. When it needs a login it opens a browser, I touch a passkey and I'm in.

```yaml
users:
  - name: me
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1beta1
        command: kubectl
        args:
          - oidc-login
          - get-token
          - --oidc-issuer-url=https://auth.example.com/application/o/kubernetes/
          - --oidc-client-id=kubernetes
```

On the cluster side, the API server is told to trust authentik, and being a cluster admin
means being in one group:

```yaml
subjects:
  - kind: Group
    name: "oidc:Kubernetes Admins"
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-admin
```

Who's an admin is managed in one place, and my everyday kubeconfig has no password or
permanent certificate in it to leak. The certificate one k3s generates stays tucked away for
the day authentik is having a bad day.

## Upgrades without holding my breath

On top of TechnoTim's [k3s-ansible] I added a playbook for rolling upgrades. It won't start unless
the cluster is healthy. Then it goes one node at a time, control plane first. Each node is
cordoned, gets the new k3s binary, restarts, and has to come back `Ready` on the new version
before the next one is touched.

```bash
ansible-playbook -i inventory/k3s/hosts.ini upgrade.yml --check
ansible-playbook -i inventory/k3s/hosts.ini upgrade.yml
```

The first line only runs the health checks. If a node fails, everything stops with that node
left cordoned. Fix it and run it again, and nodes that are already done get skipped. It
doesn't drain by default, since restarting k3s leaves the running containers alone.

Upgrades aren't limited to k3s itself. The system pieces underneath, like MetalLB and
kube-vip, have pinned versions too. I bump the number and run the main playbook, which
restarts the control plane one node at a time.

Operating system updates are a separate job that k3s has no part in. An Ansible job in [AWX]
updates the nodes every night and deliberately leaves the rebooting alone.

## What else I've bolted on

Rolling upgrades aren't the only thing my fork has picked up on top of
[TechnoTim's repo][k3s-ansible]:

- The main playbook is safe to run against a live cluster.
- Secrets can be encrypted at rest, even on a cluster that's already running.
- The API server accepts single sign-on logins.
- etcd snapshots can go to S3 storage somewhere else.
- Nodes pull container images through a local mirror.
- Logs and old images get capped before they eat the disk.
- kube-vip and MetalLB get resource requests and priority, so a busy node can't starve
  them.
- The control plane pieces expose metrics for Prometheus.

I should probably send Tim a pull request at some point.

## Housekeeping

- [kured] reboots the nodes that need it after updates. It takes them one at a time, and
  holds off if the cluster already looks unwell.
- [pod-reaper] puts down pods that are running but haven't been ready in a good while.

## Getting it all back

This is where the cattle-not-pets rule earns its keep. Between the pre-baked OS templates, the Ansible
playbooks, GitOps with Flux and the backups in S3 buckets outside the cluster, re-rolling the
whole thing is a matter of running the deployment in order. I put those exact steps in a
markdown document that lives in git. In short:

1. Clone the VMs from the templates.
2. Prepare and harden them with Ansible.
3. Install k3s, one node at a time.
4. Restore etcd from a snapshot, or start fresh.
5. Let Flux put the apps back.
6. Restore the databases from their backups.

The etcd and database restores have both been rehearsed.

None of this is the fun part. It's the reason the fun part takes an afternoon instead of a
weekend.

## Closing

Next up is a side project: I wrote my own `df`. After that it's back to the cluster, and how I
ended up on Flux.

## Links

- TechnoTim's [k3s-ansible]
- [NFS CSI driver]
- [CloudNativePG] and [Barman Cloud plugin]
- [Flux] and [kured]
- [authentik] and [kubelogin]

[authentik]: https://goauthentik.io/
[AWX]: https://github.com/ansible/awx
[Barman Cloud plugin]: https://cloudnative-pg.io/plugin-barman-cloud/
[CloudNativePG]: https://cloudnative-pg.io/
[Flux]: https://fluxcd.io/
[k3s-ansible]: https://github.com/timothystewart6/k3s-ansible
[kubelogin]: https://github.com/int128/kubelogin
[kured]: https://kured.dev/
[NFS CSI driver]: https://github.com/kubernetes-csi/csi-driver-nfs
[pod-reaper]: https://github.com/target/pod-reaper
