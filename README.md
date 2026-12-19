# Hello Computer 1.0

I think I figured out why the mouse didn't work. I had it plugged into an Apple II.

[Download the boot disks](https://github.com/rperissi/hello-computer/releases/latest) · [Watch the scene at 1:35](https://www.youtube.com/watch?v=LkqiDu1BQXY&t=95s)

In *Star Trek IV: The Voyage Home*, Scotty needs a tank big enough for two humpback whales. He sits down at a Macintosh at Plexicorp and types out the formula for transparent aluminum. I wanted to sit down at my Apple II and do that.

So I turned the computer display from the movie into a bootable Apple II demo. You supply the typing. The computer supplies the chemistry.

<img src="screenshots/desktop-iie.png" width="48%" alt="Plexicorp desktop on a 128K Apple IIe"> <img src="screenshots/transparent-aluminum-iie.png" width="48%" alt="The finished transparent aluminum diagram on the IIe">

*The 140K disk on an Apple IIe, from the first screen to the last.*

## How to make transparent aluminum, laddie

1. Boot one of the disks below. Wait for the desktop.
2. Pick up the mouse and say hello.
3. Use the keyboard. Type anything you like, preferably very fast.
4. When the molecule starts turning, put the mouse back before anyone notices.

The last screen holds for three seconds, then the labeled molecule rocks back and forth. I allowed for a little extra typing at the end. Stop typing for five seconds and the next key brings back the desktop.

- **[140K disk](https://github.com/rperissi/hello-computer/releases/download/v1.0/Hello-Computer-1.0.po)** for a 128K IIe with double hi-res, a IIc or a IIgs. Boot as a 5.25-inch floppy. Use monochrome for the 560 × 192 display. A composite color monitor will show false colors.
- **[800K disk](https://github.com/rperissi/hello-computer/releases/download/v1.0/Hello-Computer-GS-1.0.po)** for a IIgs with at least 512K. Boot as a 3.5-inch floppy for 320 × 200 grayscale Super Hi-Res.

Both disks start in keyboard mode. No hard drive or network card required. The mouse is optional.

**Open-Apple-D** starts a repeating demo, handy if you're going to be away from the keyboard for, say, 300 years. Press it again to go back to typing.

**Open-Apple-H** or **Open-Apple-I** pauses for help. Tap a key to resume. **Open-Apple-Q** quits to ProDOS. In Ample use left Option on the IIe and Command on the IIgs.

<img src="screenshots/formula-iigs.png" width="48%" alt="Formula in the IIgs chemical simulation window"> <img src="screenshots/rotation-iigs.png" width="48%" alt="Labeled wireframe molecule partway through a turn on the IIgs">

*The 800K disk on a IIgs. [See the finished diagram full size.](screenshots/transparent-aluminum-iigs.png)*

## What happened when the camera cut away?

I had to make some of it up. I stepped through the scene frame by frame to time the windows and the turn. When the camera went back to the people in the room, I filled in the missing steps. Some of the small print was anybody's guess. It's all in [art.py](art.py) if you can read it better than I could.

[build.py](build.py) draws the screens ahead of time and packs just the changes between them. On the IIe, each pixel byte uses seven bits. The eighth bit marks the end of a run. That trick freed up enough memory to leave ProDOS intact so you can quit.

[player.s](player.s) runs the whole show from RAM. It counts vertical retraces even while drawing and clicking the Apple II speaker. Listen for the eleven little chirps as the molecule turns. One pass takes about 31 seconds at 60 Hz. A 50 Hz machine runs slower.

## Build it

Install Python 3.11 or later and [cc65](https://cc65.github.io/) with `ca65` and `ld65` on your path. In a Python virtual environment, run:

```sh
python3 -m pip install -r requirements.txt
python3 build.py
```

That builds both players and checks two passes of the animation against the artwork. To make bootable images, install the [AppleCommander `ac` CLI](https://github.com/AppleCommander/AppleCommander/releases/tag/13.0) and supply a bootable ProDOS 8 `.po` disk with `PRODOS` at the root. The 140K release disk works as a donor. Keep it outside `build/`.

```sh
AC=/absolute/path/to/ac python3 build.py --disk Hello-Computer-1.0.po
```

Only the boot blocks and `PRODOS` come from that disk. The results are `build/IIe/Hello Computer.po` and `build/IIgs/Hello Computer.po`. Set `AL_BUILD` to use another output directory.

## Test it

With MAME on your path and your Apple II ROMs in `roms/`, run:

```sh
python3 test.py apple2ee
python3 test.py apple2gs
HC_DHGR=1 python3 test.py apple2gs
```

Set `MAME` and `MAME_ROMS` to absolute paths for a different executable or ROM directory. The tests also cover `apple2e`, `apple2c` and `apple2gsr1`. Each boots a scratch copy, checks all 172 display updates, measures the speaker pitches and tries the shortcuts through to the ProDOS selector.

To record a run, use `HC_RECORD=1 python3 test.py apple2ee` for the demo or `HC_RECORD=keyboard` for typing. With FFmpeg installed, run `python3 review.py /tmp/hc-apple2ee-EXAMPLE /tmp/hello-review` using the printed run directory and a fresh output directory. The recording includes speaker audio and corrects the display to 4:3.

## Credits

By Rob Perissi, 2026. [a2cogs.com](https://a2cogs.com/)

My code is under the [MIT License](LICENSE). This is an unofficial fan project. The license doesn't cover ProDOS, Apple trademarks or the original *Star Trek* material. The demo draws its own screens and generates the sound on the Apple II. No footage or recorded audio is included.
