---
layout: post
date: 2027-01-01 09:00:00 -0600
title: "My own personal cloud provider (population: me)"
description: "Packer rebuilds, hardens and scans my VM templates every week, so a fresh lab VM is a clone away."
accent: automation
tags: [packer, proxmox, ansible, cloud-init, scap, nuclei]
series: homelab
series_part: 5
---

I was tired of building new VMs, constantly updating previously built templates,
waiting for cloned templates to update, and recustomizing templates. I wanted to
stand up and tear down lab VMs *very* quickly, in an automated fashion, using
cloud-init. Like my own personal cloud provider.

I wrote a similar Packer template builder workflow for one of the major airlines,
running against VMware and Azure, and decided that I wanted the fun of rewriting it
for Proxmox and my homelab.

{% include get-it.html id="packer" %}

## Been there, Jumpstarted that

I've done provisioning other ways: Solaris Jumpstart, AIX NIM, Cobbler, and Kickstart
for both Linux and VMware. None of them let me customize enough, worked across enough
platforms, or got a ready-made image deployed quickly.

## The list

- RHEL 9 and 10
- Rocky Linux 9 and 10
- Ubuntu 24.04
- Windows Server 2022 and 2025, in both Core and Desktop Experience

RHEL and Rocky are separate on purpose. I need to test Red Hat technologies at times,
like Satellite, AAP and OHV. For workloads that don't require that, I don't want to
deal with Red Hat subscription management, repo provisioning, etc. etc. etc.

<figure>
<img src="{{ '/assets/img/packer/pve-templates.png' | relative_url }}"
  width="720" height="298" loading="lazy"
  alt="The Proxmox list of templates: RHEL 9 and 10, Rocky 9 and 10 and Ubuntu 24.04, each with a
  cloud template and a matching base.">
<figcaption>The Linux templates in Proxmox. The base ones are the vendor images they start from.</figcaption>
</figure>

## Sunday is rebuild day

Every Sunday GitHub Actions sets off a rebuild of the templates, one at a
time, and the builds run on my Proxmox cluster. A change to a template's own build
files rebuilds just that one. Linux gets a full package upgrade during the build and
Windows runs Windows Update until there's nothing left, so a clone boots already
patched.

Linux starts from vendor cloud images and takes minutes. ISO builds are still there
for when a cloud image won't do. Windows builds from ISO and takes about two hours
per template, because Windows. Automatic Windows builds are paused for now, since I don't
need them and they're expensive to run.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/packer/flow-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/packer/flow-light.svg' | relative_url }}"
  width="720" height="367" loading="lazy"
  alt="A flow chart of a template build in three rows. A Sunday schedule or a push to build files
  starts Packer at a scratch ID, which patches the template and configures it with Ansible. It is
  audited with SCAP on RHEL and Rocky, cloned, booted with cloud-init, checked, scanned with
  Nuclei on Linux and swapped into the live template ID, ready for lab VMs.">
</picture>
<figcaption>From Sunday morning to a disposable VM.</figcaption>
</figure>

<figure>
<img src="{{ '/assets/img/packer/pve-summary.jpg' | relative_url }}"
  width="952" height="530" loading="lazy"
  alt="The Proxmox summary page for the rocky-10-cloud template, tagged cloud-init, packer and rocky,
  with a note saying Packer generated it and when.">
<figcaption>Each build tags the template and notes when it was made.</figcaption>
</figure>

It's all in [homelab-packer] on GitHub. When I don't feel like waiting for Sunday, one
template can be built by hand:

```bash
./build.py builds/linux/rocky/10-cloud
```

## Make it nobody in particular

Anything that makes the build VM *that* VM has to go, or every clone is the same machine
wearing a different name. Before a Linux template is sealed, Ansible removes the SSH host
keys, the machine ID, cloud-init's memory of the build, and leftover network config. RHEL also
unregisters from Red Hat, and the build fails if it's still registered.

The `packer` account is the awkward one, because the build is logged in as it. On RHEL and
Rocky, a first-boot service deletes it before SSH starts, along with its sudo rule and the
build's loose SSH settings, and turns off root login. The clone check fails if the account
is still there. The heart of it:

```bash
if id "$BUILD_USER" >/dev/null 2>&1; then
  userdel -r "$BUILD_USER" 2>/dev/null || userdel "$BUILD_USER"
fi
rm -f "/etc/sudoers.d/$BUILD_USER"
```

And yes, my CA goes in. The root and intermediate certificates land in the trust store, on
Linux and Windows, so a new clone trusts my internal services from the first boot.

<figure>
<img src="{{ '/assets/img/packer/pve-cloudinit.jpg' | relative_url }}"
  width="570" height="250" loading="lazy"
  alt="The Cloud-Init tab of the rocky-10-cloud template: default user, no password, no SSH key,
  package upgrades on and DHCP.">
<figcaption>No password, no key, DHCP. A clone gets its identity later.</figcaption>
</figure>

## What gets nuked

On RHEL and Rocky:

- Cockpit, which was listening on every version 10 clone until the Nuclei scan caught it
- Red Hat Insights and `rhc`, which lets Red Hat's cloud run playbooks on the box
- Bluetooth, setroubleshoot, udisks2, PackageKit and kexec-tools

On Ubuntu:

- snapd and the LXD installer
- VMware tools, ModemManager, and the multipath and iSCSI packages
- The crash reporter, `pollinate` and the login banner news, plus other things that phone home
- The telnet and FTP clients

`rpcbind` stays installed for NFS but doesn't start at boot. `tcpdump`, `strace` and
`lsof` stay on Ubuntu, because I will want them at the worst possible moment. Windows gets
its logs and update leftovers cleared, then Sysprep.

## Trust, but clone it

A template that builds cleanly can still be useless. So every pipeline finishes by
cloning the new template, handing it cloud-init data, booting it, and checking that it
actually configured itself: the login user, remote access, the hostname and my CA.
Then the clone gets destroyed.

New templates are also built off to the side, and only swapped into place after that
check. A failed rebuild leaves the old one alone. An earlier Windows path destroyed
first and built second, got stuck in an update loop, and the templates never came
back.

The gate in `build.py` is short, trimmed here:

```python
if args.no_verify:
    ...
elif not run_clone_verify(scratch):
    ...
    return 1

if not promote_scratch(prox, scratch, target):
    return 1
```

## Harden it, then poke at it

RHEL and Rocky templates get a SCAP baseline during the build. The same Ansible roles that harden my
running hosts apply it, then [OpenSCAP] audits the result, and the build fails if anything doesn't
pass. The report is saved with the build, and the scanner comes back out before the template ships.

The audit has to come back clean, and "we didn't check that one" doesn't count as clean:

```yaml
- name: Require a clean scan apart from the open decisions
  ansible.builtin.assert:
    that:
      - scap_template__unexpected | length == 0
      - scap_baseline__summary.error | int == 0
      - scap_baseline__summary.notchecked | int == 0
```

SCAP reads configuration, so I also point [Nuclei] at a booted clone to see what it actually exposes
on the network. Anything medium or worse fails it, unless I've written down why I'm living with it,
along with a date to look again. A template only gets published once it gets past that.

Here's a real one. Nuclei's SSH client can't talk to my hardened Ubuntu, so some of its
checks can't run:

```yaml
- templateId: homelab-ssh-javascript-blind
  os: "ubuntu 24"
  port: 22
  reason: >-
    nuclei's SSH client has no ETM MAC and the Ubuntu baseline allows only ETM
    MACs; the JavaScript SSH checks cannot run against it (found 2026-12-09).
  reviewBy: "2027-03-09"
```

Ubuntu gets the Nuclei scan but no SCAP baseline yet. Windows doesn't get either one yet.

<figure>
<picture>
<source media="(prefers-color-scheme: dark)"
  srcset="{{ '/assets/img/packer/decision-dark.svg' | relative_url }}">
<img src="{{ '/assets/img/packer/decision-light.svg' | relative_url }}"
  width="720" height="626" loading="lazy"
  alt="A decision tree for publishing a template. It must build, pass the SCAP audit on RHEL and
  Rocky, and produce a clone that sets itself up. On Linux, a Nuclei finding of medium or worse
  blocks it unless it has been accepted and the acceptance is still in date. Any failure keeps
  the old template and sends a Matrix message. Otherwise the new one is published.">
</picture>
<figcaption>Every way a template can get turned away. Checks that don't apply are skipped, and
Nuclei is OK if anything medium or worse has been accepted and the date hasn't passed.</figcaption>
</figure>

## Using them

Ansible clones lab VMs from the templates, cloud-init does the personal touches, and
the VMs get torn down when I'm done with them.

## Closing

Next up is what's under the k3s hood, and what it takes to give an app an address, a name, a
certificate and its secrets.

[Nuclei]: https://github.com/projectdiscovery/nuclei
[OpenSCAP]: https://www.open-scap.org/
[homelab-packer]: https://github.com/dewab-org/homelab-packer
