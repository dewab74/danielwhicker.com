---
layout: post
date: 2026-12-09 09:00:00 -0600
title: "I bought a 3D printer, and there will be no dragons"
description: "A late start on 3D printing, aimed at doo-dads, and a fix for the floppy case hinges I lost as a kid."
accent: printing
tags: [3d-printing, creality-k2, retro]
---

I just bought my first 3D printer. Yes, I'm very late to the game.

No, I'm not remotely interested in poly-chromatic dragons, a massive Benchy collection
or whatever else the cool kids are printing. I did print one Benchy, though -- yup, it worked.

What I want is doo-dads for around the house. Things to help my wife with her
[crafting channel](https://www.youtube.com/@KellyWhickerCards). Organization for my
desk and office. Items for my retro collection. Maybe cases for home automation gizmos.

## The printer

It's a Creality K2 Combo, from the Costco Black Friday deal. My wife bought it for me
for Christmas. I even told her about it after I ordered it. ;-) It's also
[on Amazon](https://www.amazon.com/s?k=Creality+K2+Combo&tag=kellywhickerc-20), if you
don't want to wait for a Costco sale.

I did look at the new multi-head
[Creality K3](https://store.creality.com/products/k3-multi-material-multicolor-3d-printer).
I suspect that's the new way to 3D print from here on. It's supposed to speed up print
times, cut filament waste, and maybe even blend filaments for more arbitrary colors. It's
also the new hotness, and priced accordingly (around $849). For a first printer, the new
hotness is probably unnecessary, at least until I figure out what I'm doing or win some
lottery somewhere.

## First prints

After the Benchy came a poop chute and tray, desiccant trays, and a few other bits.
The chute and tray catch the "poops" the printer ejects when I feed it a new spool of
filament.

## The pegs I lost as a kid

Then the real project. The hinge pegs on the old two-part floppy cases, both the 5.25" and
the 3.5", always fell out and were never seen again. I grew up with those cases.[^new]
Thanks, Mom, for keeping my old floppies and cartridges and not tossing them.

A bit of time with ChatGPT, [OpenSCAD](https://openscad.org) and a
[caliper](https://www.amazon.com/dp/B08Y8M54M9?tag=kellywhickerc-20) later, I have a
workable design.

It took several prototypes. The first had a rounded head like the original, and it
turned into printer spaghetti. The final design has a flat head that sits right on the
bed. Every print since then, the rest of the prototypes included, has come out flawlessly.

I printed three versions. A solid one, one with two slots in the tip, and one with
the slots and a slightly larger ring. All three worked, and the same peg fits both the
5.25" and the 3.5" cases. I think the slotted one with the larger ring is the winner.

<figure>
<img src="{{ '/assets/img/3d-printing/hinge-pin-render.jpg' | relative_url }}"
  width="1080" height="900"
  alt="A 3D rendering of the hinge peg: a wide flat head, a stepped shaft, a hollow tip
  with two narrow slots on opposite sides, and a small ring near the end.">
<figcaption>The winner. The two slots let the tip squeeze through the hole in the case,
and the ring keeps it from backing out.</figcaption>
</figure>

I printed all three in the Creality Hyper PLA that shipped with the printer, and made
enough for five floppy cases. They're generic cases from some no-name manufacturer in
the 80s or 90s.

<figure>
<img src="{{ '/assets/img/3d-printing/floppy-case-pegs.jpg' | relative_url }}"
  width="1600" height="1200"
  alt="A 5.25 inch case and a 3.5 inch case on an orange mat, each with a white round
  peg at the hinge. In front are four loose white printed pegs, one black original peg,
  digital calipers, and a disk from each size: Railroad Tycoon and Colonization.">
<figcaption>Two cases, four spare pegs, the calipers, and an original black peg for
comparison. The two disks deserve the effort.</figcaption>
</figure>

*Yes, my desk mat is very bright orange. Also, yes, I used AI to duplicate the color for
the renders and to fill in the rest of my desk.*

## Get the files

The STL files are small, so they live in this site's repository.
{% assign stl_c = '/assets/models/floppy-hinge-pin/C_slotted_ring_8.25.stl' | relative_url %}
{% assign stl_b = '/assets/models/floppy-hinge-pin/B_slotted_ring_8.05.stl' | relative_url %}
{% assign stl_a = '/assets/models/floppy-hinge-pin/A_solid_ring_8.05.stl' | relative_url %}

- My pick, slotted tip with a larger ring: [C_slotted_ring_8.25.stl]({{ stl_c }})
- Slotted tip: [B_slotted_ring_8.05.stl]({{ stl_b }})
- Solid: [A_solid_ring_8.05.stl]({{ stl_a }})

Print them head-down with no raft or supports. That's how I printed all three, and I
didn't change any of the default settings in Creality Print.

## Stands for the Commodores

The second print was a stand for my C=64 cartridges, by Sedor on Cults, who shares it
under a [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/) license. It's
[on Cults](https://cults3d.com/en/3d-model/gadget/c64-cartridge-stand). Thanks, Sedor.

<figure>
<img src="{{ '/assets/img/3d-printing/c64-cartridge-stand.jpg' | relative_url }}"
  width="1600" height="1200"
  alt="A red printed stand holding several Commodore 64 cartridges upright in slots, with
  Tapper at the front and Jumpman Junior behind it, on an orange desk mat.">
<figcaption>The cartridge stand, with a few of my C=64 cartridges in it.</figcaption>
</figure>

Then came stands for the computers themselves. Both are by Stampa3dmaker on MakerWorld,
who shares them under a
[Creative Commons Attribution-Noncommercial-Share Alike](https://creativecommons.org/licenses/by-nc-sa/4.0/)
license: one that fits the
[C64, C16 and VIC-20](https://makerworld.com/en/models/944485-commodore-c64-c16-vic20-shelf-stand)
and one for the
[C64C](https://makerworld.com/en/models/944545-commodore-c64-c-shelf-stand). Thanks to
Stampa3dmaker for them. The feet are separate parts. I used a friction fit for now, and
glue isn't necessary.

All three stands came out flawlessly. I used the Creality Hyper PLA that came with the
printer again.

<figure>
<img src="{{ '/assets/img/3d-printing/c64c-on-stand.jpg' | relative_url }}"
  width="1600" height="1200"
  alt="A Commodore 64C tilted back on a dark printed stand, seen from the front left, with
  the keyboard facing the viewer, on an orange background.">
<figcaption>The C64C on its new stand.</figcaption>
</figure>

*The Amazon links on this page are affiliate links. My wife earns a small commission if
you buy through them.*

[^new]: Shockingly, new floppy cases are for sale on Amazon. One is for
    [3.5" disks](https://www.amazon.com/dp/B0FPGFYH7K?tag=kellywhickerc-20) and the other
    is for [5.25" disks](https://www.amazon.com/dp/B0FTXZGFTY?tag=kellywhickerc-20), with
    dividers. Both listings say they're 3D printed -- I guess I shouldn't be surprised.
    If I ever needed one, I'd just print it myself.

    <img src="{{ '/assets/img/3d-printing/new-floppy-cases.jpg' | relative_url }}"
      width="1800" height="1000"
      alt="Two black hard-shell floppy disk cases with their lids open, on an orange
      background. The 5.25 inch case on the left holds white sleeves and a dark divider; the
      3.5 inch case on the right holds four disks in slotted rows.">
