---
layout: post
date: 2027-01-01 09:00:00 -0600
title: "Homelab: what's under the k3s hood"
description: "Ingress, names, certificates, trust and secrets, and why each one is there."
accent: infrastructure
tags: [homelab, kubernetes, k3s, security]
series: homelab
series_part: 6
---

A fresh [k3s] cluster will happily run your container. It won't give it a sensible name, a
certificate anybody trusts or a decent place to keep a password. I covered
[what runs on mine]({{ '/2026/12/homelab-kubernetes/' | relative_url }}) already. This one
is about the parts underneath, which nobody asks about until they break. It comes in
two parts. This one gets an app onto the network with a name, a certificate and its secrets.

## The house rules

Every choice below comes back to four things.

- Lightweight. That's why it's k3s, and not full-fat upstream Kubernetes or Rancher piled
  on top. These nodes are VMs sharing hardware with everything else I run, and I'd rather
  the cluster didn't eat the lot before an app shows up.
- Quick to deploy, and to redeploy. The images, the VMs, the cluster and the apps are all
  built from code, secrets come back from Vault and databases come back from backups. I try
  to follow the Kubernetes way and treat them like cattle, not pets.
- Robust and redundant. Three control plane nodes and three workers are spread over three
  Proxmox hosts, and the things the apps lean on mostly come in pairs or better. Losing a
  box should be an annoyance.
- "Enterprise-grade", with the quotes doing some work. Nobody's paying me for uptime, but I
  still want real certificates, proper secrets handling, everything in git, hardened hosts,
  single sign-on and monitoring that tells me before my family does. Monitoring will probably
  get a post of its own.

The first and last of those argue with each other fairly often.

## Starting from nothing

The nodes start from OS images I build with
[Packer]({{ '/2027/01/packer-personal-cloud/' | relative_url }}). An Ansible playbook
provisions the VMs and hardens them, and then I deploy k3s with my fork of TechnoTim's
[k3s-ansible] scripts. k3s comes with its own ingress controller and load balancer, and I
turn both off to bring my own:

```yaml
extra_server_args: >-
  --disable servicelb
  --disable traefik

k3s_secrets_encryption: true
```

## The short version

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/k3s/parts-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/k3s/parts-light.svg' | relative_url }}"
  width="720" height="239" loading="lazy"
  alt="A flow chart of what happens when a new app appears. NGINX routes to it, using an
  address from MetalLB. external-dns names it with a record in Technitium. cert-manager gets
  it a certificate signed by step-ca. Vault Secrets Operator fetches its secrets from Vault.
  trust-manager gives it a CA bundle to mount. Technitium, step-ca and Vault are outside the
  cluster.">
</picture>
<figcaption>Everybody has one job. Most of them even do it. Dashed boxes live outside the
cluster.</figcaption>
</figure>

## Addresses

[kube-vip] holds one address for the control plane, so `kubectl` and the workers don't care
which of the three masters is alive.

A cluster at home has no cloud to hand out load balancer addresses. [MetalLB] does that from
a small pool on my own network.

## The front door

My requirements are a tool that works natively with [cert-manager] (and [step-issuer]),
[external-dns] and friends. I've tried [Contour] (with Envoy), [Traefik] (which I do use on my
Docker hosts) and [Caddy][caddy-ingress] (which I use for my edge proxies). I should probably
re-evaluate my NGINX ingress at some point soon, but it's what I use now. I may even consider
consolidating on one platform for all my use cases (one ring to rule them all?).

To be clear, mine is F5's [NGINX Ingress Controller], not the community `ingress-nginx`, which
[was retired][retirement] in March 2026. The names are close enough to cause a moment of panic. I
run two of them with `externalTrafficPolicy: Local`, so apps see the real address of whoever's
calling.

Here's how they look from inside Kubernetes:

- NGINX Ingress Controller. Pro: plain Ingress works, so Helm charts and my cert-manager
  annotations do too. Con: active health checks and some other features want the paid NGINX Plus,
  and Gateway API is a separate product.
- Contour. Pro: a CNCF project that speaks Ingress, its own HTTPProxy and Gateway API, and
  external-dns can read HTTPProxy. Con: cert-manager can't, so every HTTPProxy needs a Certificate
  written by hand. There's also Envoy to run alongside it.
- Traefik. Pro: Ingress, its own IngressRoute and Gateway API, it can read the old `ingress-nginx`
  annotations and I already know it. Con: use IngressRoute and you're writing Certificates by
  hand, and external-dns has to be told the target address.
- Caddy. Pro: HTTPS is automatic and the config is short. Con: its ingress controller still calls
  itself a work in progress, only does Ingress and is built around managing certificates itself.

## This is the way (eventually)

<figure class="figure-float">
<img src="https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSP9YJXfoc_YG-VfaGU3ZcauowknzIfwG5DJPVRcWolZg&amp;s=10"
  width="554" height="554" loading="lazy"
  alt="A poster in red, blue and cream of the Mandalorian, with the words This is the way.">
<figcaption>This is the way. Allegedly.</figcaption>
</figure>

[Gateway API] is the new The Way. It's the successor to Ingress and clearly where everybody
is headed, so I tried to switch. I found it too cumbersome for now, mostly because almost
every existing Helm chart is written around Ingress, if it has anything at all. An AI can
re-wrap a chart these days, which makes that less of a problem. Less. Not gone.

## Names

I don't want to write DNS records by hand. [external-dns] watches for new ingresses and
services and writes the records into Technitium over RFC 2136, signed with a key. It's set
to `sync`, so it also cleans up after things I delete. It marks what it owns with a TXT
record and leaves everything else alone, which is important when the zone also has all your
hand-made records in it.

Technitium doesn't run in the cluster. It's in containers on two hosts, a primary (dns01) and a
secondary (dns02), right next to Kea, which hands out addresses and registers those names with
Technitium too. So between external-dns and Kea, I don't type many records anymore.

The rest of that story, including why I didn't just run Pi-hole, is in
[DNS, DHCP and the plumbing]({{ '/2026/12/homelab-infrastructure-dns-dhcp/' | relative_url }}).

## Certificates

[cert-manager] requests and renews certificates, and [step-issuer] points it at my own
[step-ca]({{ '/2026/12/homelab-infrastructure-dns-dhcp/' | relative_url }}). Publishing an
app comes down to a few annotations:

```yaml
metadata:
  annotations:
    cert-manager.io/issuer: step-cluster-issuer
    cert-manager.io/issuer-kind: StepClusterIssuer
    cert-manager.io/issuer-group: certmanager.step.sm
    external-dns.alpha.kubernetes.io/hostname: app.example.com
spec:
  ingressClassName: nginx
  tls:
    - hosts: [app.example.com]
      secretName: app-tls
```

Apply that and a name and a certificate show up on their own.

step-ca itself lives outside the cluster, same as DNS and Vault. The cluster leans on all
three, and none of them need the cluster to be up.

One warning about step-issuer. The chart's default CPU limit is tiny. Mine sat pinned
against it, got throttled, missed its leader election renewals and restarted over and over.
Give it more.

## Trust, but distribute

A certificate from your own CA is only good if whoever's checking it trusts the CA. I push
mine to my machines with Ansible, but containers bring their own trust stores and ignore
all that effort. [trust-manager] fills the gap. It takes a `Bundle` and copies it into
every namespace:

```yaml
apiVersion: trust.cert-manager.io/v1alpha1
kind: Bundle
metadata:
  name: homelab-ca-public
spec:
  sources:
    - useDefaultCAs: true
    - inLine: |
        -----BEGIN CERTIFICATE-----
        (my root and intermediate)
        -----END CERTIFICATE-----
  target:
    configMap:
      key: ca-certificates.crt
```

I publish two. One is only my CA, for things that ask for a CA file for one purpose, like
database backups. The other is the public roots plus mine, for apps that swap out their
whole trust store and still need to talk to the rest of the internet. The app mounts it and
gets told where to look:

```yaml
env:
  - name: SSL_CERT_FILE
    value: /etc/homelab-ca/ca-certificates.crt
volumeMounts:
  - name: ca
    mountPath: /etc/homelab-ca
volumes:
  - name: ca
    configMap:
      name: homelab-ca-public
```

The CA itself comes out of Vault. If it comes out looking wrong, the chart refuses to
render, because publishing an empty trust bundle everywhere would make for a memorable
afternoon.

## Secrets

[HashiCorp Vault] lives outside the cluster, and [Vault Secrets Operator] copies what each
app needs into ordinary Kubernetes secrets.

The old way filled secrets in at deploy time. That meant they passed through CI and ended up
in Helm's release history, and an empty variable could ship a broken config without a word
of complaint. Ask me how I know. Now each app has its own Vault role that can read its own
secrets and nobody else's, and the manifest only says where to look:

{% raw %}

```yaml
apiVersion: secrets.hashicorp.com/v1beta1
kind: VaultStaticSecret
metadata:
  name: external-dns-tsig
  namespace: external-dns
spec:
  vaultAuthRef: external-dns
  type: kv-v2
  mount: secret
  path: external-dns
  refreshAfter: 1h
  destination:
    name: external-dns-tsig-vault
    create: true
    transformation:
      templates:
        rfc2136_tsig_secret:
          text: |-
            {{- $v := get .Secrets "rfc2136_tsig_secret" -}}
            {{- if not $v -}}{{- fail "missing from Vault" -}}{{- end -}}
            {{- $v -}}
```

{% endraw %}

That `fail` is on purpose. If a key goes missing, the sync fails and the last good secret
stays put.

## Changing the locks with everyone home

Kubernetes is very relaxed about a changed secret. An app that read its password into an
environment variable at startup will cheerfully keep using the old one until something
restarts it. [Reloader] is that something. It watches secrets and does a rolling restart of
whatever asked to be told:

```yaml
metadata:
  annotations:
    secret.reloader.stakater.com/reload: "app-db,app-api-key"
```

Put that together with the operator and rolling a secret takes care of itself:

1. Something writes a new value to Vault. That could be me or a job on a timer.
2. Vault Secrets Operator picks it up within the hour and updates the Kubernetes secret.
3. Reloader sees the secret change and restarts the app, one pod at a time.

That means the setup is ready for secrets to be rolled on a schedule, should I ever get
around to it. Whatever does the rolling would only need to know about Vault and would never
touch the cluster. Reloader marks the restart with an annotation, so Flux, which deploys
everything and gets its turn in part two, doesn't mistake it for somebody's hand edit.

There are two catches. First, this works on secrets stored as Kubernetes `Secret` objects.
Files mounted straight in by the Secrets Store CSI driver don't count unless you turn on
Reloader's support for them, which I have for Grafana.

Second, it can't change a password that's baked into a database. Restarting the app hands it
the new password, but the database is still expecting the old one, and now the app is locked
out. That takes some additional work, like having the same job change it in the database
too.

## Putting It All Together

Here's how that looks in one of my own Helm charts, trimmed and with the names changed. The
ingress gets the certificate and the DNS record:

{% raw %}

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app
  annotations:
    # cert-manager: get a certificate from step-ca
    cert-manager.io/issuer: step-cluster-issuer
    cert-manager.io/issuer-kind: StepClusterIssuer
    cert-manager.io/issuer-group: certmanager.step.sm
    # external-dns: write the DNS record
    external-dns.alpha.kubernetes.io/hostname: {{ .Values.ingress.hostname }}
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - {{ .Values.ingress.hostname }}
      secretName: app-tls
  rules:
    - host: {{ .Values.ingress.hostname }}
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app
                port:
                  name: http
```

{% endraw %}

The deployment asks Reloader to watch its secret and my CA, and mounts both:

{% raw %}

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app
  annotations:
    # Reloader: restart when the secret or the CA bundle changes
    secret.reloader.stakater.com/reload: {{ .Values.vault.secretName | quote }}
    configmap.reloader.stakater.com/reload: "homelab-ca-public"
spec:
  template:
    spec:
      containers:
        - name: app
          env:
            - name: SECRET_KEY # from Vault, by way of the operator
              valueFrom:
                secretKeyRef:
                  name: {{ .Values.vault.secretName }}
                  key: SECRET_KEY
            - name: SSL_CERT_FILE # public roots plus mine
              value: /etc/homelab-ca/ca-certificates.crt
          volumeMounts:
            - name: ca
              mountPath: /etc/homelab-ca
      volumes:
        - name: ca
          configMap:
            name: homelab-ca-public
```

{% endraw %}

And the only part I change from one environment to the next lives in the values:

```yaml
ingress:
  hostname: app.example.com
vault:
  secretName: app-vault
```

One gotcha: newer versions of `external-dns` dropped `.alpha` from that prefix. Mine still reads
the old one because I turned on `--enable-legacy-annotation-prefix`, so if you're starting fresh,
use `external-dns.kubernetes.io/`.

## Closing

That's an app with an address, a name, a certificate and its secrets. Part two is about keeping it
alive: storage, Postgres, deploys, upgrades and getting it all back.

Before that, though, a detour outside: how I reach my stuff when I'm not home, without letting
everybody else in.

## Links

- [k3s]
- TechnoTim's [k3s-ansible]
- [kube-vip] and [MetalLB]
- [NGINX Ingress Controller] and [external-dns]
- [cert-manager], [step-issuer] and [trust-manager]
- [Vault Secrets Operator] and [Reloader]

[caddy-ingress]: https://github.com/caddyserver/ingress
[cert-manager]: https://cert-manager.io/
[Contour]: https://projectcontour.io/
[external-dns]: https://github.com/kubernetes-sigs/external-dns
[Gateway API]: https://gateway-api.sigs.k8s.io/
[HashiCorp Vault]: https://developer.hashicorp.com/vault
[k3s]: https://k3s.io/
[k3s-ansible]: https://github.com/timothystewart6/k3s-ansible
[kube-vip]: https://kube-vip.io/
[MetalLB]: https://metallb.io/
[NGINX Ingress Controller]: https://github.com/nginx/kubernetes-ingress
[Reloader]: https://github.com/stakater/Reloader
[retirement]: https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/
[step-issuer]: https://github.com/smallstep/step-issuer
[Traefik]: https://traefik.io/traefik/
[trust-manager]: https://cert-manager.io/docs/trust/trust-manager/
[Vault Secrets Operator]: https://developer.hashicorp.com/vault/docs/platform/k8s/vso
