---
layout: post
date: 2026-12-03 10:45:00 -0600
title: "Confessions of a semi-reformed data hoarder"
description: "Money keeps me from being a proper hoarder. Free space on the NAS finally did the rest."
accent: infrastructure
tags: [homelab, storage, nas]
---

I'm not as bad as some homelab folks. That's mostly a limitation of money.

I don't replicate my NAS to my mother's house. Money. I don't keep everything I've
ever downloaded in my life. Also money. If the budget were bigger, I'd like to think
I'd show restraint. I wouldn't.

## Fall cleaning

I just went through the ROMs on the NAS, because I want to keep 25% of the pool free.

The collection had a lot of regional duplicates. Japanese and European versions of
games that also have a perfectly serviceable USA release in English, which I can
(barely) read and speak. I'm never going to learn Japanese for a platformer. Those
copies were sitting on the pool, getting snapshotted, doing nothing.

For the consoles, I let [Igir](https://igir.io) decide what stays. It checks everything
against the No-Intro and Redump catalogs, keeps retail releases only, and keeps one copy of each
game, preferring the USA release and then the rest of the English-speaking world and
Europe. Japan-only releases don't make the cut. The survivors go into the library
[RomM](https://romm.app) serves.

That cleared out about 360 GB.

MAME gets different rules. There I keep the major ROM releases, so I always have a set
that works on whatever I'm feeding: LaunchBox, Batocera, AmberELEC, whatever comes next.

## Deleting doesn't free anything

Deleting files frees nothing while a snapshot still references them. The space comes
back when the last snapshot holding it is destroyed.

## Why 25%

It's a number I made up.

The idea behind it is real, though. ZFS and NetApp's WAFL are copy-on-write systems: a
change never overwrites the old blocks, it goes to new free space. The emptier the pool,
the easier that is. Fill it up and the allocator has to hunt for room, and
fragmentation does the rest.

The old community rule of thumb for ZFS is to stay under 80% full. Newer OpenZFS
supposedly tolerates a lot more than that, and NetApp's own guidance is 10% free on
SSD aggregates and 15% on spinning disks. Combine that with needing ready amounts of
free space for some of the projects I work on, plus being possibly overly cautious,
and you get 25%. Ish. I'm not married to the number, but it works for me.

## The box of CDs

The ISOs are the harder habit to break. I keep trimming downloaded installers for old
and forgotten operating systems, because I might want one for some future endeavor.

I still have the Solaris 2.6 CDs, the physical ones. And the Veritas Volume Manager
2.x and 3.x CDs. They're in a box. Just in case?

The trouble is guessing which itch I'll want to scratch next. Solaris 2.6 on an
emulated SPARCstation 5 in QEMU? Done that. AIX 4.3 on an emulated PowerPC 603? Done
that too. Why? Reasons.

What survives the trimming is whatever I think might be useful for a future project,
whatever would be a pain to find again, and whatever is just handy to have around.
That covers most of it, which is why I keep having to trim.

## Links

- TrueNAS: [The ZFS 80% Rule: Why It Exists, and When You Can Bend It](https://www.truenas.com/blog/zfs-80-percent-rule/)
- NetApp: [What is the recommended free space for aggregates](https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/What_is_the_recommended_free_space_for_aggregates)
