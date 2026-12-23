---
layout: post
date: 2014-03-25 09:00:00 -0500
title: "Connecting a Mac to Console Devices"
description: "Adapters, cables, a driver and a terminal emulator, for when the IP address was fat-fingered."
accent: infrastructure
tags: [macos, serial, networking]
---

*From the archives: I wrote this in March 2014. Drivers, prices and products have moved on.*

If you’re like me, you regularly find yourself needing direct access to some device or
another, either to perform an initial configuration or to fix that fat-fingered IP-address
or net mask that you didn’t catch until you can’t connect to the device. In ye days of
old, you’d launch Windows HyperTerm and connect it to the serial port of your Laptop.

With Macs becoming more popular, and serial ports being relegated to the heap of
obsolescent connectors that seem to only be used by IT geeks (like us), I thought I’d put
together a comprehensive post about connecting serial devices to Macs.

## How do I add a Serial Port?

Once upon a time, the DB-9 serial port was ubiquitous on laptops. Nowadays, however, the
only ubiquitous port is the USB port. In order to connect to serial devices like most
console ports, you’ll need to add a serial port. The most cost-effective way that I’ve
found is to use the [Manhattan USB-to-Serial
Adapter](https://www.amazon.com/dp/B0007OWNYA?tag=kellywhickerc-20) available for around
$10 from Amazon. It works well, and is cheap enough that you can buy two (I find that I’m
never working on just a single device at a time). If you don't have two available USB
ports, you can use a small unpowered USB hub to connect more than one.

## I Don't Have a Serial Cable

Almost all devices that require console access for configuration come with the appropriate
serial cable or adapter. If you haven't managed to pilfer one from an install already (who
would do such a thing?!), you can purchase them fairly inexpensively at Amazon. You can
purchase an equivalent of the light blue [Cisco console
cable](https://www.amazon.com/dp/B000GL3MOY?tag=kellywhickerc-20) that we all know so well
for about $4. A better option may be to purchase (or steal) an [RJ45-to-DB9
adapter](https://www.amazon.com/dp/B0062D058G?tag=kellywhickerc-20). The adapter option
allows you to use any standard length of Ethernet cable to connect between your serial
port and the end device. The big advantage with this is that allows you to find a more
comfortable place to work in the data center. (Such as a table, chair, hot aisle, etc.).
Anything that makes the data center more comfortable is a good thing.

## But that USB Adapter Isn’t Recognized on my Mac

Most of these USB-to-Serial adapters use a common set of brains — a Prolific-2303 chip.
Unfortunately, Mac OS X does not include a driver for that chip out of the box. The good
news is that there is a publicly supported open source driver available at
[Sourceforge](http://sourceforge.net/projects/osx-pl2303/) that can be installed and
provide you with a driver.

*Note*:  You'll most likely receive a message about a kernel extension being unsigned.
This is a result of the new code verification included in Mac OS X. The developer does not
sign this driver with an Apple provided code certificate, and the operating system is
letting you know that it can't validate whether this code is from the original developer
or not. This is expected with this driver, and you can safely accept it.

After you've installed the driver and connected the USB-to-Serial for the first time, you
can drop down to a command line and see the new kernel extension installed and the new
device file. Take note of the device file, as you'll need to feed it into your terminal
emulator of choice.

```console
$ kextstat | grep -v com.apple
Index Refs Address            Size       Wired      Name (Version)
  60    0 0xffffff7f808fc000 0x47000    0x47000    at.obdev.nke.LittleSnitch (4050)
  141    0 0xffffff7f8269f000 0xb000     0xb000     NoZAP.Driver-PL2303 (1)

$ ls -al /dev/tty.*2303*
 crw-rw-rw-  1 root  wheel   33,  10 Mar 25 09:00 /dev/tty.NoZAP-PL2303-00002014
```

## It's Installed.  Now What?

Now that you have a serial port on your Mac, and the device driver installed for the
adapter, you'll need to decide upon a terminal emulator program to use. On Windows, many
folks used the dilapidated HyperTerm. Even when I used Windows, I had a hard time dealing
with HyperTerm. It just wasn't terribly functional. Looking at my Windows 8.1 desktop, I
don't believe that it's even included with the operating system anymore.

### GNU Screen

Fortunately the Mac has software built-in that can connect to the serial port. Mac ships
with [GNU Screen](http://www.gnu.org/software/screen/) by default. It has the advantage of
being ubiquitous. Unfortunately for most folks, that may be the only advantage. I like the
command line more than most folks, but there are times when you want the ease and
capabilities of a GUI.

You can connect to your serial port using the screen command followed by the device file
from earlier and then followed by the baud rate you'd like to connect at. As most devices
still use 9600 bps for their console port, you'll typically use a command like the
following:

```console
screen /dev/tty.NoZAP-PL2303-00002014 9600
```

The biggest disadvantage of *screen* is that its command structure is quite esoteric. It's
not very approachable by folks who are not old-school Unix geeks.

### VanDyke SecureCRT

The grand-daddy of all terminal emulators for Windows has always been (in my mind)
VanDyke's excellent [SecureCRT](http://www.vandyke.com/products/securecrt/) product.
Recently, VanDyke has released SecureCRT for the Mac and Linux platforms, offering the
same rich experience that was once only available on Windows. It offers a fully featured
GUI with telnet, ssh, and serial support. It allows for tabs (to connect both of the
serial ports from earlier) and saved sessions. And very important, to me, is the ability
to automatically log sessions to file with date and session information in the filename.

The primary disadvantage of SecureCRT is that it is quite pricey. With a single year of
software updates, it costs $100. With three years of updates, that brings the cost up to
$140. That's quite a bit of scratch for a single tool if you're only going to use it for
console connectivity. Also, the Mac version does not feel as polished as the Windows
version.

### Emtec ZOC Terminal

The terminal program that I find myself using on my Mac for serial access is [Emtec's ZOC
Terminal](http://www.emtec.com/zoc/). Whilst I don't feel that it is as fully featured as
VanDyke's SecureCRT, it is considerably more affordable at $80 with free upgrades within
the same major version and paid upgrades between major versions. According to ZOC's change
log, the current major release of ZOC, v6, has been available since 2009. If you're only
using ZOC for console access, the lower price over SecureCRT may be easier to swallow.

### My Choice

As I noted before, I only use ZOC for serial access on my Mac. For ssh and telnet access,
I find that the built in tools work exceptionally well. On windows, however, I use
SecureCRT for everything. ZOC is available for Windows as well, but I find that I like
SecureCRT better overall. And if you can pair it with
[SecureFX](http://vandyke.com/products/securefx/index.html) for a little bit more, you get
a fairly comprehensive tool set. (SecureFX is a graphical FTP/SFTP client that will
integrate with SecureCRT's sessions.)

## Tips &amp; Tricks

### Buffers Get in the Way

One of the biggest issues I've found with any of these is that when I'm pasting large
configurations into the console (say Cisco MDS zoning configuration), I can fairly easily
overrun a buffer somewhere and get an incomplete paste. Using SecureCRT's "Send ASCII..."
command can mitigate this somewhat, but I still run into the issue. The best approach I've
found to address this issue is to stage my changes in smaller chunks -- pasting only 15-20
lines at a time.

### Multiple Systems

I find that I'm working with multiple systems and platforms all the time. Sometimes it's
easier to work with a customer from within a VM. As ZOC and SecureCRT have both Windows
and Mac versions, I keep the configuration files for both of them in my shared Dropbox.

### Enable Logging in your Sessions/Profiles

You never want to get back from a customer site to realize that you've forgotten to
capture the *show run* or configuration output from whatever device you're working on.
Enabling logging in all your sessions will reduce those chances. As the output is just
text, they don't consume much precious disk space, and compress quite well. I have a cron
entry on my Mac to gzip those outputs after 24 hours to reduce their footprint further.
Make sure to use the program's variables to insert dates and other specifics into the
filename.

## Links

* [USB to Serial Adapter](https://www.amazon.com/dp/B0007OWNYA?tag=kellywhickerc-20)
* [OS-X PL2303 Driver](http://sourceforge.net/projects/osx-pl2303/)
* [GNU Screen](http://www.gnu.org/software/screen/)
* [SecureCRT Terminal Emulator](http://www.vandyke.com/products/securecrt/)
* [ZOC Terminal Emulator](http://www.emtec.com/zoc/)
* [SecureFX FTP/SFTP Client](http://vandyke.com/products/securefx/index.html)

*Note*:  This is my first attempt at using Markdown to write a post. Please forgive any
formatting issues. As for grammar, typing, or spelling errors, those are my own -- deal
with it. :-)

*The Amazon links on this page are affiliate links. My wife earns a small commission
if you buy through them.*
