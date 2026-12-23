---
layout: post
date: 2026-12-23 09:00:00 -0600
last_edited: 2026-12-23
title: "Making dumb smoke alarms smart without touching them"
description: "Preliminary. An ESP32 and a microphone that listen for the smoke and CO alarms already in the house, and tell Home Assistant."
accent: automation
tags: [home-assistant, esphome, esp32, 3d-printing, homelab]
---

*Preliminary: this project is still a work in progress, so expect this post to change.*

I've been on a vision quest to make my house smart. I was an early adopter of the Nest
ecosystem: first-generation thermostats, cameras and the Nest Protect smoke alarms.
Frankly, I feel like only the cameras were worth the hype. Great for dog watching whilst
at work. The thermostats never really delivered on their promise of being actually smart
and reducing energy usage in any meaningful way. The G1 Protects (smoke and CO
detectors) were nothing short of nightmarish. Nest/Google eventually discontinued them,
but not before one went off (thankfully during the day) and wouldn't stop, despite
multiple attempts to silence it. It finally stopped after I destroyed it with a long
steel rod. I suspect that's not in the troubleshooting guide.

I have spent years looking for smoke detectors that replace everything the Nest Protects
did, without much success. I tried the First Alert OneLink HomeKit alarms. At least they
get the smoke part right. The smarts? Not so much. After several months(!) of fiddling to
get them to join my WiFi and HomeKit setup, they have not ONCE actually notified me of
smoke, despite my setting off the one in the family room every few weeks with cooking.
Not. Once. Ever. Despite them logging into the WiFi nightly. At least the smoke part
works, but the smart part is a complete failure.

In the interim, I got a new HVAC system installed (gas furnace included). To meet code,
the installers put in new (really dumb) Kidde smoke alarms throughout the house. They
seem to work. Not smart.

So instead of building a better mousetrap (smoke alarm), I decided to keep the dumb
alarms and make the house smart enough to listen to them. I have HomePods throughout the
house, which theoretically can listen for the alarms, but it's never worked with mine.
Perhaps because they are OG Gen 1s. Instead, I decided to build dedicated listening
devices using ESP32 boards and microphones. And that's the origin of this project.

## My first maker project

This is my first "maker" project where I'm doing all of it: hardware, software and a
custom 3D printed case.

The result is [smoke-listener](https://github.com/dewab74/smoke-listener). It listens for
the smoke and CO alarms and tells Home Assistant. The audio is analyzed on the board, and
nothing is recorded or sent anywhere.

It's a backup to the alarms. It is never a replacement for them.

<figure>
<img src="{{ '/assets/img/smoke-listener/case.jpg' | relative_url }}"
  width="1800" height="1200"
  alt="Renders of the listener on an orange background. On the left, the closed case, a
  tall white box with vent slots. On the right, the same thing pulled apart: the case
  shell, the round microphone, the ESP32 board, the back plate and two screws.">
<figcaption>Closed and pulled apart. These are renders, which always look better than the
real thing.</figcaption>
</figure>

## The hardware

Here's the bill of materials for one listener:

| Qty | Part | Notes |
| --- | --- | --- |
| 1 | [ESP32-S3 board][board] | N16R8, 44 pins, two USB-C ports |
| 1 | [INMP441 microphone][mic] | The round 14 mm one |
| 6 | [Jumper wires][jumpers] | Female to female, 20 cm. 10 cm is too short |
| 1 | USB-C cable and phone charger | Any spare will likely do |
| 2 | M3 x 10 countersunk screws | Holds the case together |
| 2 | [M3 heat-set brass inserts][inserts] | 4.2 mm wide, 4 mm long, from a kit |
| 1 | Wall screw | Head up to 7.5 mm |
| about 40 g | PLA or PETG filament | Case plus the fit test |

You'll also need a soldering iron, hot glue and something to print the case with.

*The Amazon links in this post are affiliate links. My wife earns a small commission if
you buy through them.*

[board]: https://www.amazon.com/dp/B0HR129WH6?tag=kellywhickerc-20
[mic]: https://www.amazon.com/dp/B0F946159X?tag=kellywhickerc-20
[jumpers]: https://www.amazon.com/dp/B07GD1XFWV?tag=kellywhickerc-20
[inserts]: https://www.amazon.com/dp/B0D2KB8743?tag=kellywhickerc-20

The only soldering is the microphone's pins. Everything else plugs together. The mic
hears through a tiny hole in the blank side of its board, so put tape over it before the
iron comes out.

## The software

It runs ESPHome, plus a detector that goes by the rhythm of the alarm and not the brand:

- **Smoke:** three half-second beeps, then a pause.
- **CO:** four quick beeps, then about five seconds of quiet.

It wants to hear the pattern twice before it says anything, which is about seven seconds.
It won't hear the low-tone (520 Hz) alarms.

One wrinkle: with the microphone's data wire unplugged, the board picked up enough noise
to pass for live audio, and happily reported the mic as fine. A broken listener shouldn't
look like a quiet house, so now it has to hear three seconds of unbroken sound first.

In Home Assistant you get a smoke alarm sensor, a CO alarm sensor and a "Microphone"
sensor that turns to a problem if the mic goes dead. There's also the last beep pitch,
Wi-Fi signal, uptime, the last restart reason and a status light you can turn off. From
there it's an ordinary automation. A notification on my phone is the bar, and the OneLink
never cleared it.

<figure class="figure-narrow">
<img src="{{ '/assets/img/smoke-listener/ha-device.png' | relative_url }}"
  width="807" height="1512"
  alt="The upstairs listener's page in Home Assistant. CO and smoke alarm sensors both read
  Clear, the status light is on, and the diagnostics show the microphone OK and the listener
  connected.">
<figcaption>A listener in Home Assistant on a quiet day.</figcaption>
</figure>

## Testing it without burning anything

Triggering each alarm over and over is no way to test anything. It's more likely to get me
murdered in my sleep by my upset wife. So I had Claude scour the internet for smoke alarm
sounds, recordings and documentation, to pin down the pitch of each maker's horn and the
timing of the patterns. First Alert sits around 3,100 Hz, and some of theirs sweep from
2,200 to 3,400. X-Sense says 3.2 kHz. Kidde doesn't say.

Testing went in layers:

1. **Fake alarms.** I had Claude synthesize them under various conditions: echoey rooms,
   background noise, talking and music, two alarms at once, an alarm behind a closed door.
   Some are a little fast or slow, sweeping, faint or loud enough to clip. The tests feed
   them to the same detector code that runs on the board, compiled on a computer.
2. **Things that aren't alarms.** Kitchen timers, a microwave, a dryer, the low-battery
   chirp. None of them may set it off.
3. **Real recordings.** 35 of them from the internet. They turned up two misses: one alarm
   ran 15% fast, and a fainter alarm at the same pitch chopped up a louder one's beeps.
4. **Household noise.** 157 recordings, three hours of it, with no false alarms. Before
   that, steady beeping passed for smoke and a cricket passed for CO. A cricket!
5. **Real alarms.** A Kidde S9440 and an X-Sense SC07.

<figure>
<img src="{{ '/assets/img/smoke-listener/ha-detected.png' | relative_url }}"
  width="874" height="566"
  alt="Home Assistant's activity list for the upstairs listener. The smoke alarm and then the CO
  alarm change to Detected, and about a minute later both change to Clear.">
<figcaption>During testing, it hears smoke and CO, then gives the all clear.</figcaption>
</figure>

The automated tests, 78 of them now, run before every commit.

## The case

Two printed pieces, 38 x 88 x 36 mm, drawn in OpenSCAD. It hangs on one wall screw with
the microphone at the top. The USB ports sit at the bottom, right at the back, so the
cable hangs flat against the wall. Two M3 screws go into heat-set brass inserts, so it
can be opened more than once.

It slices for [my new K2]({% post_url 2026-12-09-first-3d-printer-floppy-case-pegs %})
with no supports. It printed fine, although it still needs some refinement.

<figure>
<video controls muted loop playsinline preload="metadata" width="960" height="540"
  poster="{{ '/assets/img/smoke-listener/case-timelapse.jpg' | relative_url }}"
  aria-label="Timelapse of the case printing on the K2. The back plate and the shell grow layer
  by layer until the shell shows its vent slots.">
  <source src="{{ '/assets/img/smoke-listener/case-timelapse.mp4' | relative_url }}"
    type="video/mp4">
</video>
<figcaption>The case printing, sped way up. Press play.</figcaption>
</figure>

Here are the STL files. GitHub shows each one in 3D before you download it.

| File | What it is | Time | Filament |
| --- | --- | --- | --- |
| [fit-test.stl][fit] | Checks your parts fit. Print this first | 17 min | 5 g |
| [shell.stl][shell] | The body of the case | 1 h 20 min | 30 g |
| [plate.stl][plate] | The back plate that holds the board | 20 min | 7 g |

Times are estimates for PETG on the K2. Print the fit test first, because the board sizes
came from shop listings and yours may differ. If they do, the
[OpenSCAD source](https://github.com/dewab74/smoke-listener/blob/main/case/case.scad) has
the measurements at the top.

[fit]: https://github.com/dewab74/smoke-listener/blob/main/case/stl/fit-test.stl
[shell]: https://github.com/dewab74/smoke-listener/blob/main/case/stl/shell.stl
[plate]: https://github.com/dewab74/smoke-listener/blob/main/case/stl/plate.stl

## Where it stands

It runs on a real board and has been tested with real alarms. Unplugging the microphone
shows up as a problem, like it should. The case exists in real plastic now, and the next job
is tidying up its design.

The [build guide](https://github.com/dewab74/smoke-listener#build-one) has the parts
list, wiring diagrams and case files.

## Closing

Next up, back to the homelab: DNS and DHCP.
