---
layout: post
date: 2027-01-05 09:00:00 -0600
title: "Homelab: getting in from outside"
description: "A DMZ with paired reverse proxies and SSH bastions, plus Tailscale."
accent: infrastructure
tags: [homelab, networking, security]
series: homelab
series_part: 9
---

I want to reach my stuff when I'm not home. So does everybody else on the internet. Most of
this post is about the difference.

## The front porch

Services published from home go through a DMZ, and the firewall filters what passes
between it and the inside.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/homelab/edge-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/homelab/edge-light.svg' | relative_url }}"
  width="720" height="431" loading="lazy"
  alt="A flow chart of the three ways in. From the internet, traffic passes the OPNsense
  firewall with its geoblocking, blocklists, CrowdSec and Suricata, to one of two floating
  addresses, one for the web and one for SSH. Each is backed by an active and a standby
  machine, two proxies and two bastions, which reach published services and inside hosts.
  Separately, a device away from home uses Tailscale through dns01 and dns02 to the home
  networks.">
</picture>
<figcaption>Three ways in. Please wipe your feet. Dashed lines are the understudies.</figcaption>
</figure>

Two kinds of machine live out there.

- **Edge proxies.** edge-proxy-1 and edge-proxy-2, a redundant pair of reverse
  proxies.
- **Bastions.** bastion-1 and bastion-2, a redundant pair of SSH jump hosts.

This used to be a single proxy container sitting on the same flat network as my certificate
authority and my secrets. Not anymore.

## Two of everything

Each pair runs on two different Proxmox nodes, with [keepalived] floating one address
between them. I skipped Proxmox HA. It wanted shared storage, which is just a new single
thing to break.

keepalived doesn't much care whether the VM is up. It cares whether the thing on it works.
On a proxy, that means the Caddy container says it's healthy:

{% raw %}

```bash
status="$(docker inspect --format '{{.State.Health.Status}}' caddy 2>/dev/null)"
[ "$status" = "healthy" ]
```

{% endraw %}

If that fails a couple of times in a row, the address moves next door. Pull a whole node
and I couldn't catch a dropped request. A Caddy that's running but stuck takes longer to
notice, anywhere from seconds to a minute or two, depending on how it's stuck.

One thing to get right is DNS. The plain name, like `bastion`, has to point at the floating
address. `bastion-1` and `bastion-2` are for talking to a specific box. Point the plain
name at one machine and you've quietly built failover that nobody uses.

## The reverse proxies

The proxies run [Caddy] in Docker. I build my own image because I want a rate limiting
module that the stock one doesn't have. GitHub Actions rebuilds it every week, and [Trivy]
won't let it publish with a high or critical CVE that has a fix available. The DMZ hosts
just pull the result. Nothing gets compiled out on the porch. The container has a read-only
filesystem, drops every capability except the one it needs to listen on a low port, and
can't gain new ones.

Certificates come from [Let's Encrypt] using the TLS-ALPN challenge, which only needs the
normal HTTPS port. Public DNS lives at GoDaddy, and every published service gets its own
name. No wildcard.

That setup has a catch with a pair. Let's Encrypt checks the public name, which always
lands on whichever box holds the floating address, so the standby can't get a certificate
of its own. The active one copies them across every hour. I found this out after the
standby had spent weeks unable to finish a TLS handshake, while my monitor, which only
checked that the port was open, stayed green.

A site looks about like this:

```text
app.example.com {
    reverse_proxy https://app.internal.example.com {
        transport http {
            tls_trust_pool file {
                pem_file /etc/caddy/homelab-ca.pem
            }
        }
    }
}
```

The hop from the proxy to the real service is TLS too, checked against my own CA. Login
requests get rate limited per source address, while streaming and browsing are left alone.
If you use that rate limit module, order it early, or it never runs and nothing tells you:

```text
{
    order rate_limit before handle
}
```

I also turned HTTP/3 off. The firewall only forwards TCP, and my phone kept trying QUIC
first.

## Home Assistant gets a bouncer

Home Assistant can reach into my actual house, so it gets an extra door. The proxy wants a
client certificate from my phone before it'll even show a login page. Behind that there's
still the normal login, with a second factor on mine, and a few bad guesses gets the address
banned and tattled on in Matrix.

Those client certificates come from their own tiny CA. If the proxy trusted my everyday
one, nearly every server certificate in the house would have worked as a key. Each phone
gets its own, so losing a phone doesn't mean redoing everybody.

## The bastions

The bastions do SSH and nothing else. From the internet you need a key **and** a one-time
code:

```text
AuthenticationMethods publickey,keyboard-interactive
```

From there it's an ordinary jump:

```bash
ssh -J me@bastion.example.com me@some-box
```

Both bastions present the same host key and use the same one-time code secret, pulled from
[HashiCorp Vault]. Otherwise a failover greets you with SSH's big scary "the host key has
changed" warning, and your authenticator only works on one of them. [fail2ban] deals with
the people who keep knocking.

## What the porch is allowed to touch

Not much. From the DMZ toward the inside, the firewall allows DNS, logging and the specific
services being published, and drops the rest. Only the bastions can open SSH inward,
because that's their whole job. The proxies can't.

The firewall also has opinions before anything gets that far. The edge is geoblocked
heavily, so big chunks of the planet never make it to the front door. It also drops
addresses on public lists of scanners and runs [CrowdSec], with [Suricata] watching the
traffic. CrowdSec is keen. It once decided the fallout from a firewall reboot was a port
scan and banned a website I use for hours.

## Somebody reads the logs

Everything gets logged, and the logs go off the box right away. Collecting logs is the easy
part. I'm not going to read them over coffee, so they get triaged every morning. Scripts
boil the logs and the firewall events down to what's new, what's noisy and what's gone
quiet, and post it to Matrix, with an AI agent helping to explain the odd ones. It can
recommend things. It can't change anything.

## Keeping it swept

These four VMs are assumed to be the first thing anybody gets into, so they're built from
hardened images out of my
[Packer templates]({{ '/2027/01/packer-personal-cloud/' | relative_url }}). They lose everything
they don't need and run SELinux, a default-deny `firewalld`, `auditd` and my CIS-flavored
hardening.

They patch themselves. They also reboot at night, but only if the partner is up and
serving, and on staggered slots so a pair never goes down together. A daily scan looks for
known holes in the container images and pending OS fixes, and Ansible leaves a readiness
test on each box that checks it's still what I think it is.

## The side door

I use Tailscale for remote access into my network. I tried Funnel, but it was too
bandwidth constrained. I used to have AWS VPS instances where I could have tried
Headscale, but I didn't want to keep paying for resources I could otherwise get for
free.

[Tailscale] runs on both DNS servers. Each one advertises my home networks and can act as
an exit node, so either one can do the job.

## On the drawing board: boxes nobody can scribble on

The plan is to move these hosts to ephemeral, read-only VMs. I've been looking at [openSUSE
MicroOS], SUSE's tiny variant with a read-only root. Instead of looking after each one, I'd
replace it, and an uninvited guest would find very little to hang on to.

The bastions go a step further and become ephemeral containers on those hosts. They'll allow
SSH proxying and nothing else, with no shell at all. `ssh -J` never needed a shell on the
jump host, so the command up there should carry on working.

## Closing

Next time it's back inside for part two of k3s: storage, Postgres without being a DBA, upgrades
and getting it all back.

[Caddy]: https://caddyserver.com/
[CrowdSec]: https://www.crowdsec.net/
[fail2ban]: https://github.com/fail2ban/fail2ban
[HashiCorp Vault]: https://developer.hashicorp.com/vault
[keepalived]: https://www.keepalived.org/
[Let's Encrypt]: https://letsencrypt.org/
[openSUSE MicroOS]: https://microos.opensuse.org/
[Suricata]: https://suricata.io/
[Tailscale]: https://tailscale.com/
[Trivy]: https://trivy.dev/
