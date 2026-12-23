---
layout: post
date: 2027-01-28 09:00:00 -0600
title: "A Home Assistant floor plan, with no floor plans"
description: >-
  A phone with LiDAR, a free app, a pile of photos and a long game of 20 questions
  with Claude.
accent: automation
tags: [home-assistant, lidar, floor-plan, claude]
---

My house was built while I was still in middle school. I bought it 26 years ago. Never once
have I had, or even seen, the floor plans. There are so many uses for a floor plan of your
home: renovations, Wi-Fi coverage, furniture layout and more. It's also a problem when you're
a home automation nerd and want one of those fancy Home Assistant floor plan dashboards that
everyone seems to post in [r/homeassistant], where you tap a lamp on a picture of your house and
the lamp turns on.

## Scan the thing

I have an iPhone 17 Pro Max, which has LiDAR, so I walked around the house with [Magicplan]
for iOS (no, I didn't pay anything extra). It exports USDZ files. USDZ is Pixar's 3D scene
format, [USD], zipped into a single file. Apple uses it for 3D and AR, so an iPhone can open
one directly.

What you get is the shape of the place: walls, doors, windows, and gray boxy versions of the
furniture. It doesn't know what color anything is, or which room is which. Check that every
room made it in. My first pass at the ground floor left out the garage, the laundry room and a
bathroom, so I did it again.

## Force-feeding Claude

Then I force-fed everything to [Claude]:

- The USDZ files.
- About a bazillion photos of the inside of my house.
- Only a hundred or so photos of the outside, collected over the years.
- A Google Earth screenshot of the house from above.
- Some room measurements I took years ago, when I was thinking about renovating the kitchen.
- The property appraisal, which lists the square footage.

Claude used the measurements and the appraisal to correct the dimensions. When it was done,
the two floors together were within a square foot of the appraisal, and the garage matched.

## What Claude did with it

1. Unzipped the USDZ files and wrote a script to pull out the walls, doors, windows and
   furniture, flattened to 2D.
2. Named the rooms from my description of which door went where.
3. Traded the gray boxes for drawings of sofas, beds, the range, [the arcade cabinet]({% post_url
   2026-11-24-arcade-cabinet-home-assistant %}) and so on, going by the photos.
4. Took floor tile, carpet and furniture colors from the photos too.
5. Turned the upstairs scan so the front of the house is at the top, like downstairs, and
   filled in closets I hadn't scanned by looking at the doors that open into them.
6. Added the yard, patios and driveway from the outside photos, the Google Earth shot and the
   views from my cameras. These aren't to scale. I care about the house.

The plan itself is an SVG drawn by a script, so fixing something meant telling Claude what was
wrong and looking at the new drawing.

<figure class="figure-narrow">
<img src="{{ '/assets/img/floorplan/aerial.jpg' | relative_url }}"
  width="764" height="1360" loading="lazy"
  alt="A satellite view of the house from straight above, front at the top. A grey shingled
  roof, a car in the driveway, lawn around it and a small white shed in the back yard.">
<figcaption>Google Earth, turned so the front is at the top, like the plan.</figcaption>
</figure>

## Twenty questions

Scans and photos only go so far, so I had Claude ask me simple questions until it ran out. I
typed "More questions" a lot. At one point it lettered the unknown spaces upstairs and asked
what each one was ("H is Kelly's closet, J is mine"). Others were about things no scan would
catch, like which way each door swings, or that the stairs go down seven steps, hit a landing,
turn around and go down seven more.

It also needed correcting:

- The living room couches are blue, not black.
- There is no coffee table in the family room. I think a photo caught a blanket.
- The desks in the office were the wrong size, so I gave it the real ones.
- There is no wall between the HVAC closet and the coat closet. I said so, circled it in red,
  and then had to say so again.

Once the walls were mostly right, I asked Claude to "sex it up" with the colors and tiles from
the photos.

## Before and after

The scan is on the left and the dashboard drawing is on the right. Click for the big version.

<figure>
<a href="{{ '/assets/img/floorplan/ground-floor.jpg' | relative_url }}">
<img src="{{ '/assets/img/floorplan/ground-floor.jpg' | relative_url }}"
  width="2404" height="1620" loading="lazy"
  alt="The ground floor twice, on an orange background. On the left, a gray 3D scan seen
  from above, with bare floors and boxy furniture. On the right, a colored floor plan of the
  same rooms with tile floors, furniture, room names, a fenced yard, patios and a shed."></a>
<figcaption>Downstairs. The scan did not know about the yard.</figcaption>
</figure>

<figure>
<a href="{{ '/assets/img/floorplan/second-floor.jpg' | relative_url }}">
<img src="{{ '/assets/img/floorplan/second-floor.jpg' | relative_url }}"
  width="2089" height="1620" loading="lazy"
  alt="The upstairs twice, on an orange background. On the left, the gray 3D scan. On the
  right, a colored floor plan showing the office, scrapbook room, bedrooms, bathrooms,
  closets and stairs, with carpet, tile and furniture."></a>
<figcaption>Upstairs. Yes, the middle bedroom really is mostly boxes.</figcaption>
</figure>

## Making it do something

A pretty picture is only half of it. The dashboard is a stock Home Assistant picture elements
card with the drawing as its background.

- A room glows warm when its lights are on, and goes dark when it's empty or off.
- A dotted outline means a presence sensor sees someone.
- Tap a light to switch it. Tap a room name to open that room's page.
- The HVAC closet glows orange when heating and blue when cooling.
- Washer, dryer and leak icons only show up while something is running, or wet.

Rooms show their temperature. They showed humidity too, until that got in the way on my phone.

## How accurate is it?

Good enough for what I want it for. The walls come from the scan, scaled to the appraisal.
The upstairs sits over the downstairs to within about six inches. Wall thickness is a standard
number, vaulted ceiling heights are rough, and the yard is for decoration. I wouldn't order
cabinets from it without a tape measure.

## Not just for Home Assistant

Since the plan is now data, Claude also exported it as scaled drawings, DXF, JSON and CSV. The
plain drawings are 100 pixels to the meter, which is handy for a Wi-Fi planner. That should
cover renovations and furniture layout too.

## If you want to try it

- Scan every floor, then look at the result before you put the phone down.
- Take far more photos than seems reasonable.
- Dig up any measurements you have, and your appraisal.
- Let the AI ask the questions. It's easier than trying to think of everything.
- When words fail, circle it in red.

## Was it worth it?

It took an evening and the next morning, plus a few fixes later. After 26 years I finally have
floor plans, and when I tap the lamp, the lamp turns on.

## Closing

Next up is getting the lights and fans to look after themselves, with three dogs who don't help.

[r/homeassistant]: https://www.reddit.com/r/homeassistant/
[Magicplan]: https://www.magicplan.app/
[USD]: https://openusd.org/
[Claude]: https://claude.ai/
