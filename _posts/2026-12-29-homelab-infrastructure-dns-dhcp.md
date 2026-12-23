---
layout: post
date: 2026-12-29 09:00:00 -0600
title: "Homelab: DNS, DHCP and the plumbing"
description: "The firewall, name resolution, addresses, certificates and a few Raspberry Pis."
accent: infrastructure
tags: [homelab, dns, dhcp, opnsense]
series: homelab
series_part: 4
---

This is the stuff nobody in the house cares about until it breaks.

## First, the firewall

At the edge, a few years ago, I moved from a UniFi Security Gateway to [OPNsense]. The USG was a
great piece of kit for a great price. But I wanted more control and flexibility than it could offer.

I wanted fine-grained control over firewall rules, NAT, VPNs and more. I wanted the ability to
dynamically stand up and tear down network-level VPN connections to Azure or AWS as needed, without
dealing with [Tailscale] in the mix. I wanted to have the option to enable IDS/IPS if I chose to
(and I did). I wanted to be able to set up an arbitrary number of GeoBlock rules without having to
worry about running out of memory or hitting some other limit. And I wanted to be able to do all of
this using automation so that I'm not fucking around with a Web UI all the time.

### Everybody gets a VLAN

The network is split into VLANs for home, lab, Kubernetes, DMZ, IoT and guests. Guests get the
internet and nothing else. IoT devices can't reach the rest of my network, apart from the plumbing
(DHCP, DNS and NTP) and a few exceptions like camera video. Their DNS and NTP get redirected to my
own servers, even when the firmware has other ideas, and the gear that works fine locally doesn't
get the internet at all. mDNS is repeated between home and IoT so HomeKit can still find things. The
DMZ is default-deny on the way out, and only reaches the specific services it proxies.

## It's always DNS

I run DNS and DHCP together in containers on two hosts, dns01 and dns02.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/homelab/dns-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/homelab/dns-light.svg' | relative_url }}"
  width="591" height="516" loading="lazy"
  alt="A diagram of DNS and DHCP. The home network gets names and addresses from two
  container hosts, dns01 and dns02. Each runs Technitium, Kea with a Stork agent, and
  PostgreSQL with Patroni. A Raspberry Pi witness, dns0q, breaks ties, and a Stork server
  in k3s manages DHCP.">
</picture>
<figcaption>Overbuilt? A little.</figcaption>
</figure>

I switched from [BIND] to [Technitium] because I wanted the fine-grained control of BIND, but with
[Pi-hole]-like ad blocking and a usable Web UI. dns01 is the primary and dns02 is the secondary.

<figure>
<img src="{{ '/assets/img/homelab/technitium.jpg' | relative_url }}"
  width="940" height="725" loading="lazy"
  alt="The Technitium dashboard for the last hour, showing query totals, how many were cached or
  blocked, and a graph of queries over time.">
<figcaption>Technitium, keeping score. Names changed to protect the guilty.</figcaption>
</figure>

I switched from [ISC DHCPD] to [Kea] mostly because I wanted to separate the data and application
planes... and... I had to, because ISC decided to deprecate DHCPD. It's been a bit of a rough
journey. Kea is mostly more capable... at the expense of significant added complexity and a lack of
30 years of documentation.

Kea runs as a high availability pair (DHCP01 and DHCP02). When it hands out an address, it registers
the name in Technitium using dynamic DNS, so I don't have to.

Kea's database is [PostgreSQL], with [Patroni] handling failover and a Raspberry Pi to break ties.
For managing DHCP, I also run a [Stork] server in [k3s], with an agent sitting next to each Kea.

<figure>
<img src="{{ '/assets/img/homelab/stork.jpg' | relative_url }}"
  width="1059" height="810" loading="lazy"
  alt="The Stork DHCP dashboard, showing how full each subnet is and both Kea servers healthy in
  hot-standby.">
<figcaption>Stork, with both Kea servers behaving for once. Addresses are examples.</figcaption>
</figure>

### Why not just run Pi-hole?

I'm also using public block lists with Technitium, so I get a lot of the "Pi-hole"
benefits without the "Pi-hole" limitations.

I also get my own primary and secondary zones, zone transfers and DNSSEC. I can manage both servers
as a cluster from one console, and encrypted DNS is built in, where Pi-hole's own guide has you add
another program for it.

Pi-hole does do per-client rules better. It has groups built in, and Technitium needs an extra app
for that. It's also still only DNS blocking. A device that brings its own encrypted DNS will walk
right past it unless the firewall stops it.

## Certificates

Everything gets a real, signed certificate. Externally that's [Let's Encrypt]. Internally I run my
own certificate authority with [step-ca]. The root key is kept offline, and an intermediate does the
day-to-day signing. step-ca runs as a pair on dns01 and dns02, with its database in PostgreSQL under
Patroni, and dns0q breaking ties there too.

Things get their certificates a few different ways:

- In k3s, [cert-manager] asks for them through [step-issuer].
- [Proxmox] speaks ACME to it, the same protocol Let's Encrypt uses.
- For things like Vault and the Technitium web UI, Ansible requests and renews them.

Most are only good for 30 days, so all of this has to renew on its own.

A private CA is only useful if things trust it. I have Ansible playbooks that distribute and update
the CA and intermediate certificates to the various places I need them, including every Linux host
(Proxmox nodes too) and my Macs. The Macs make me do the last step in person, because Apple says so.

Containers don't care what the host trusts. In k3s, [trust-manager] publishes my CA bundle to every
namespace, and the containers that need it mount it. That, [cert-manager] and [external-dns]
will probably get their own k3s post.

For everything else, there's an internal web page with the certificates in various formats, and
install steps for iPhone and iPad, Apple TV, Mac, Windows and Linux, with commands to copy and
paste.

<figure>
<img src="{{ '/assets/img/homelab/ca-page.jpg' | relative_url }}"
  width="1000" height="1254" loading="lazy"
  alt="The internal CA certificates page, with cards for PEM trust stores, iPhone and iPad and
  Apple TV, then Mac instructions with commands to download, check and trust the root
  certificates.">
<figcaption>Pick a platform, follow along.</figcaption>
</figure>

step-ca also signs SSH host certificates for my Linux boxes. Each one keeps its own keys, gets them
signed for 60 days, and renews weekly. The point is that a client only has to trust the CA, instead
of a pile of individual host keys. Rebuild a VM and its keys change, but the trust doesn't.

The step-ca image itself gets rebuilt every week, and [AWX] rolls it out. It's backed up nightly,
and a weekly job makes sure the backup can actually start a CA.

### Where the secrets live

[HashiCorp Vault] holds them: API tokens, database and service passwords, the passwords step-ca
needs, the key that's allowed to update DNS, registry and chat bot tokens, backup storage keys and
my Zigbee network key. Ansible, AWX and k3s pull what they need from it when they run.

I also run a directory and single sign-on with passkeys.

## The Raspberry Pis

I also have a few Raspberry Pis doing odd jobs. dns0q is the tie-breaker for the DHCP database.
rpi-usbip is my print and scan server, where [CUPS] shares the Dell laser printer using AirPrint and
[AirSane] shares the USB scanner. The last one runs [Batocera] for arcade and retro games. Critical
infrastructure, obviously.

## Closing

Next up is my own personal cloud provider (population: me), where Packer rebuilds my VM templates
every week so I don't have to.

[AirSane]: https://github.com/SimulPiscator/AirSane
[AWX]: https://github.com/ansible/awx
[Batocera]: https://batocera.org/
[BIND]: https://www.isc.org/bind/
[cert-manager]: https://cert-manager.io/
[external-dns]: https://github.com/kubernetes-sigs/external-dns
[CUPS]: https://openprinting.github.io/cups/
[HashiCorp Vault]: https://developer.hashicorp.com/vault
[ISC DHCPD]: https://www.isc.org/dhcp/
[k3s]: https://k3s.io/
[Kea]: https://www.isc.org/kea/
[Let's Encrypt]: https://letsencrypt.org/
[OPNsense]: https://opnsense.org/
[Patroni]: https://github.com/patroni/patroni
[Pi-hole]: https://pi-hole.net/
[PostgreSQL]: https://www.postgresql.org/
[Proxmox]: https://www.proxmox.com/
[step-ca]: https://smallstep.com/docs/step-ca/
[step-issuer]: https://github.com/smallstep/step-issuer
[Stork]: https://www.isc.org/stork/
[Tailscale]: https://tailscale.com/
[trust-manager]: https://cert-manager.io/docs/trust/trust-manager/
[Technitium]: https://technitium.com/dns/
