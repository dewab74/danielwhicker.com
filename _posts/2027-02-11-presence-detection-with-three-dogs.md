---
layout: post
date: 2027-02-11 09:00:00 -0600
title: "Room presence with three dogs"
description: >-
  A radar can tell that something is in the room. It can't tell whether that something
  pays the electric bill.
accent: automation
tags: [home-assistant, presence-detection, mmwave, bluetooth]
---

I have [Akamatis mmWave presence sensors] around the house so the lights and fans can look
after themselves. I also have three dogs. mmWave only gets you so far.

*The Amazon links in this post are affiliate links. My wife earns a small commission if you buy
through them.*

A radar is very good at noticing that something is still there, even sitting on the couch
doing nothing. It has no opinion on whether that something is me. The bedroom lamps were
perfectly happy to turn themselves on for an empty house.

## Ask the phones

The easy fix was to require that a human be home before the lamps come on. That covers an
empty house, but not the dog in the bedroom while we're downstairs.

So the next step was [Bermuda], which works out which room a phone is in from its Bluetooth
signal. The presence sensors double as Bluetooth receivers, so there was nothing to buy. If
both of our phones are somewhere else, whatever is setting off the radar probably has a tail.

Probably. People leave their phones on the counter, one radar can't see the dining area, and
two rooms next door to each other kept trading me back and forth.

### Which phone is that?

Bermuda can't just be told which Bluetooth address to listen for. iPhones and Apple Watches keep
changing theirs, on purpose, so strangers can't follow you around. What Home Assistant needs
instead is each device's Identity Resolving Key (IRK), which lets it recognize the device behind
whatever address it's using today. Getting it takes some gymnastics:

Every address and key below is made up.

> **Note:** you HAVE to run these commands locally on the Mac. Through an SSH session, `security`
> fails with exit code 36, because it has no way to ask you for permission.

**1. Pick the right Mac.** It has to be one the device has already paired with. A Mac only holds
keys for its own pairings, so my wife's phone meant a trip to my wife's Mac.

**2. Get the device's Bluetooth address.** It's on the phone or watch under Settings, General,
About. The Mac knows it too:

```bash
system_profiler SPBluetoothDataType | grep -A1 "iPhone"
```

```text
          My iPhone:
              Address: AA:BB:CC:11:22:33
```

**3. Find its pairing record.** This lists the record names, not the keys:

```bash
security dump-keychain /Library/Keychains/System.keychain \
  | grep -o "Public [0-9A-F:]* Random [0-9A-F:]*"
```

```text
Public AA:BB:CC:11:22:33 Random 5A:00:00:00:00:01
Public AA:BB:CC:44:55:66 Random 5A:00:00:00:00:02
```

**4. Try the command line.** Put your device's address in the first line:

```bash
MAC="AA:BB:CC:11:22:33"
ACCT=$(security dump-keychain /Library/Keychains/System.keychain \
  | grep -o "Public $MAC Random [0-9A-F:]*" | head -1)

sudo security find-generic-password -s BluetoothLE -a "$ACCT" -w \
    /Library/Keychains/System.keychain \
  | python3 -c 'import sys, plistlib, base64
record = plistlib.loads(bytes.fromhex(sys.stdin.read().strip()))
print(base64.b64encode(record["Remote IRK"]).decode())'
```

When it works, you get the key:

```text
AAECAwQFBgcICQoLDA0ODw==
```

**5. If that doesn't work, open Keychain Access.** If it offers to open Passwords instead, decline.

```bash
open "/System/Library/CoreServices/Applications/Keychain Access.app"
```

Choose **System**, search for `BluetoothLE`, open the record with your device's address in its
name, tick **Show password** and type an admin password. Out comes XML, trimmed here:

```xml
<plist version="1.0">
<dict>
    <key>Remote IRK</key>
    <data>AAECAwQFBgcICQoLDA0ODw==</data>
</dict>
</plist>
```

The text between `<data>` and `</data>` is the key. (Home Assistant's [Private BLE Device] docs
say to look in the iCloud or Local Items keychain. Mine were in System.)

**6. If you get a wall of hex instead** (it starts with `3c3f786d6c`), decode it. Run this, paste
the hex, press Return, then Ctrl-D:

```bash
python3 -c 'import sys, plistlib, base64
record = plistlib.loads(bytes.fromhex(sys.stdin.read().strip()))
print(base64.b64encode(record["Remote IRK"]).decode())'
```

**7. Give the key to Home Assistant.** Go to Settings, Devices & services, Add integration,
**Private BLE Device**, and paste it in, `==` and all:

```text
AAECAwQFBgcICQoLDA0ODw==
```

The phone or watch has to be in range of a sensor. Setup fails if Home Assistant can't hear it.

**8. Reload Bermuda**, and the entities finally appear:

```text
sensor.my_iphone_area                      Office
sensor.my_iphone_floor                     Ground floor
sensor.my_iphone_distance                  5.2 ft
device_tracker.my_iphone_bermuda_tracker   home
```

Then repeat for every phone and watch. Treat those keys like passwords, since anyone who has
one can recognize that device.

## Weighing the clues

A single rule kept being wrong, so now each room weighs a few clues whenever its radar sees
something. A phone in the room counts heavily in favor of a person. A phone that is clearly
somewhere else counts against, though less so if it might just have been left there. The TV
being on, or somebody pressing a wall button, counts for a person, since the dogs haven't
figured those out yet.

It takes both of us being surely elsewhere, with no other sign of life, to write off the radar
as a dog.

Overnight the bedroom ignores all of this and trusts the radar, because a sleeping person
shouldn't lose the fan to arithmetic. There is also a Guests switch, since to this system a
visitor on their own looks exactly like a dog.

## Show me the YAML

These are trimmed, the names are changed and the times are made up. The idea is the same.

The presence sensor that everything else uses is a template. The radar is `_presence`, the
version with the dogs taken out is `_occupied`.

{% raw %}

```yaml
template:
  - binary_sensor:
      - name: Bedroom occupied
        device_class: occupancy
        delay_on:
          seconds: 5
        state: >-
          {% set here = 'Bedroom' %}
          {% set radars = {
               'Bedroom': 'binary_sensor.bedroom_presence',
               'Living Room': 'binary_sensor.living_room_presence'} %}
          {% set ns = namespace(score=3) %}
          {% for p in ['person_one', 'person_two'] %}
            {% set phone = states('sensor.' ~ p ~ '_phone_area') %}
            {% if states('person.' ~ p) not in ['home', 'unknown', 'unavailable'] %}
              {% set ns.score = ns.score - 2 %}
            {% elif phone == here %}
              {% set ns.score = ns.score + 2 %}
            {% elif phone in radars %}
              {% set ns.score = ns.score - (2 if is_state(radars[phone], 'on') else 1) %}
            {% endif %}
          {% endfor %}
          {% if is_state('media_player.bedroom_tv', 'on') %}
            {% set ns.score = ns.score + 2 %}
          {% endif %}
          {% set time = now().strftime('%H:%M') %}
          {% set overnight = time >= '23:00' or time < '06:00' %}
          {{ is_state(radars[here], 'on')
             and (overnight
                  or is_state('input_boolean.guests_home', 'on')
                  or ns.score >= 0) }}
```

{% endraw %}

### Fans

The office fan waits a couple of minutes before starting, so walking through doesn't count, and
only bothers if it's warm.

```yaml
automation:
  - alias: Office fan follows presence
    mode: restart
    trigger:
      - platform: state
        entity_id: binary_sensor.office_occupied
        from: "off"
        to: "on"
        for: "00:02:00"
        id: occupied
      - platform: state
        entity_id: binary_sensor.office_occupied
        from: "on"
        to: "off"
        for: "00:05:00"
        id: vacant
    action:
      - choose:
          - conditions:
              - condition: trigger
                id: occupied
              - condition: numeric_state
                entity_id: sensor.office_temperature
                above: 71
              - condition: numeric_state
                entity_id: zone.home
                above: 0
              - condition: state
                entity_id: fan.office_ceiling_fan
                state: "off"
            sequence:
              - service: fan.set_percentage
                target:
                  entity_id: fan.office_ceiling_fan
                data:
                  percentage: 33
          - conditions:
              - condition: trigger
                id: vacant
            sequence:
              - service: fan.turn_off
                target:
                  entity_id: fan.office_ceiling_fan
```

### Lights

The bedroom lamps come on when somebody walks into a room that has been empty for a while, after
dark. They only turn themselves off if they turned themselves on. Touch them by hand and they're
yours.

{% raw %}

```yaml
automation:
  - alias: Bedroom lamps on when someone walks in after dark
    trigger:
      - platform: state
        entity_id: binary_sensor.bedroom_occupied
        from: "off"
        to: "on"
    condition:
      - condition: template
        value_template: >-
          {{ (now() - trigger.from_state.last_changed).total_seconds() >= 600 }}
      - condition: state
        entity_id: sun.sun
        state: below_horizon
      - condition: numeric_state
        entity_id: zone.home
        above: 0
      - condition: state
        entity_id: light.bedroom_lamps
        state: "off"
    action:
      - service: light.turn_on
        target:
          entity_id: light.bedroom_lamps
        data:
          brightness_pct: 50
          color_temp_kelvin: 2700
          transition: 4
      - service: input_boolean.turn_on
        target:
          entity_id: input_boolean.bedroom_lamps_auto

  - alias: Bedroom lamps off when empty
    trigger:
      - platform: state
        entity_id: binary_sensor.bedroom_occupied
        from: "on"
        to: "off"
        for: "00:15:00"
    condition:
      - condition: state
        entity_id: input_boolean.bedroom_lamps_auto
        state: "on"
    action:
      - service: light.turn_off
        target:
          entity_id: light.bedroom_lamps
      - service: input_boolean.turn_off
        target:
          entity_id: input_boolean.bedroom_lamps_auto

  - alias: Bedroom lamps were touched by a person
    trigger:
      - platform: state
        entity_id: light.bedroom_lamps
        to: ["on", "off"]
    condition:
      - condition: template
        value_template: >-
          {{ trigger.from_state.state in ['on', 'off']
             and trigger.to_state.context.parent_id is none }}
    action:
      - service: input_boolean.turn_off
        target:
          entity_id: input_boolean.bedroom_lamps_auto
```

{% endraw %}

## Things that didn't make the cut

- **Smarter radar.** Some sensors count several targets, but not reliably dogs versus people.
- **PIR sensors.** Aim one above dog height and it ignores them. It also ignores anyone
  sitting still, which is why I have mmWave.
- **Bed pressure strips.** Mostly on or off, and a thick foam mattress blurs the difference
  between me and a big dog.
- **Load cells under the bed.** Would work, but that's a lot of wiring under the furniture, and
  it still misses a dog on the floor.

## What's next

I'm thinking about adding BLE tags to the dogs' collars. [Bermuda] could then track them the
way it tracks our phones, and each room could rule them out instead of guessing from where we
are.

I'm even considering how to tell whether they've snuck out the doggie door. Automating the
door itself is another project for another day.

I'm also trying to decide whether presence sensors in the bathrooms would be useful, or just
plain creepy.

## Side note: building my own

I may just make my own sensors in the future, as the Akamatis ones are just ESP32s with a
mmWave sensor. That would be an [LD2410C radar module] and a [Seeed XIAO ESP32C3] board in a
[3D printed]({% post_url 2026-12-09-first-3d-printer-floppy-case-pegs %}) enclosure. On paper
they get along fine: [ESPHome] supports that radar, and the Akamatis uses the same Seeed board,
paired with the radar's sibling, the LD2410B.

When I priced it in December, the board was $9.90 and the radars $21.99 for four, so about
$15.40 a sensor in parts, with the board's external antenna in the box. The Akamatis three-pack
is $65.99, or $22 each, and arrives with a case and firmware. Building saves about 30%, and
costs me some soldering and a case design. I'm thinking of adding light sensors, too, for
giggles.

### Running them with ESPHome

I already run my own ESPHome build on the Akamatis sensors, so home-made ones would be managed
the same way: one shared config, plus a tiny file for each room.

1. Clip on the antenna, then wire four pins: 5V, ground, radar TX to D7 (GPIO20) and radar RX
   to D6 (GPIO21).
2. Flash each board over USB the first time, from ESPHome Device Builder or the command line.
3. Add it to Home Assistant, which should discover it by itself.
4. Tune the hold time and ranges from Home Assistant. The radar stores them, so there's no
   reflashing.
5. Send updates over Wi-Fi from then on, and keep the configs in Git.

The file for a room is this short:

```yaml
substitutions:
  room: office
  room_name: Office

packages:
  presence: !include common/presence.yaml
```

And the shared `common/presence.yaml` does the work. It's a starting point,
not yet tried on real hardware:

```yaml
esphome:
  name: ${room}-presence
  friendly_name: ${room_name} Presence

esp32:
  board: esp32-c3-devkitm-1
  framework:
    type: esp-idf

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password

api:
  encryption:
    key: !secret api_key

ota:
  - platform: esphome

logger:
  hardware_uart: USB_SERIAL_JTAG  # keeps the log off the radar's pins

# Lets Bermuda hear the phones (and, one day, the dogs)
esp32_ble_tracker:
bluetooth_proxy:

uart:
  rx_pin: GPIO20
  tx_pin: GPIO21
  baud_rate: 256000
  parity: NONE
  stop_bits: 1

ld2410:

binary_sensor:
  - platform: ld2410
    has_target:
      name: Presence

sensor:
  - platform: ld2410
    detection_distance:
      name: Distance
    light:
      name: Light level  # only reports in engineering mode

number:
  - platform: ld2410
    timeout:
      name: Hold time
    max_move_distance_gate:
      name: Motion range
    max_still_distance_gate:
      name: Stillness range

switch:
  - platform: ld2410
    engineering_mode:
      name: Engineering mode
```

## Closing

That's all I have queued up for now. If you want to see what I was writing back in 2014, it's
in the [archive]({{ '/archive/' | relative_url }}).

[Akamatis mmWave presence sensors]: https://www.amazon.com/dp/B0GKZ18Q86?tag=kellywhickerc-20
[Bermuda]: https://github.com/agittins/bermuda
[Private BLE Device]: https://www.home-assistant.io/integrations/private_ble_device/
[ESPHome]: https://esphome.io/components/sensor/ld2410/
[Seeed XIAO ESP32C3]: https://www.amazon.com/dp/B0B94JZ2YF?tag=kellywhickerc-20
[LD2410C radar module]: https://www.amazon.com/dp/B0H4QK9D3S?tag=kellywhickerc-20
