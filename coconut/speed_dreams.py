"""a track for Speed Dreams .... the free racing sim and successor of TORCS ... as its own track file

Speed Dreams builds a track from a list of segments .. straights called str with a length and arcs
called lft or rgt with a radius and an angle ...... chained from the start line which sits at 0 0 heading
along x .. its sd2-trackgen tool then makes the 3D track from that file

1 cut our 4 km centreline into 10 m pieces .... each becomes an arc with that pieces turn or a straight
  if it hardly turns ..... the turns add up to exactly one full turn so the end heading matches the start
2 nudge the piece lengths a little by least squares so the loop also ends exactly where it started
3 write <name>/<name>.xml in Speed Dreams 2.4s track format ... version 4 like its own jarama.xml
  .... rebuild() redraws it the way the game does to check
4 if Speed Dreams is installed in the project folder as speed-dreams*/ then install() copies the track
  into its circuits and runs its sd2-trackgen in the background so the track is ready to race
"""
import shutil
import subprocess
import numpy as np
from coconut import config, tracks

PIECE = 2             # centreline steps per segment ...... 2 x 5 m = 10 m
STRAIGHT_DEG = 0.05   # a piece turning less than this is a straight
CATEGORY = "circuit"  # the folder it goes in ..... <speed dreams data>/tracks/circuit/<name>/


def segments(line):
    # an unclosed evenly spaced centreline -> a list of kind and length in m and turn in rad ...... kind str lft or rgt
    d = np.diff(np.vstack((line, line[:1])), axis=0)  # chord i goes from point i to i + 1
    chord = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    step = np.linalg.norm(d, axis=1)
    n = len(d)
    full = np.round((chord[-1] - chord[0]) / (2 * np.pi)) * 2 * np.pi
    # the heading AT point i .. halfway between the chords either side .... a chord points 2.5 m further on
    # which would turn the whole track a little ...... point 0s chord before it is the last one a turn earlier
    heading = (chord + np.concatenate(([chord[-1] - full], chord[:-1]))) / 2
    # the turn over each piece is its end heading minus its start heading ..... the last piece ends where the
    # first one starts one full turn later so they add up to exactly +/- 2 pi
    starts = list(range(0, n, PIECE))
    out = []
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) else n
        h_end = heading[b] if b < n else heading[0] + full
        turn, length = h_end - heading[a], step[a:b].sum()
        kind = "str" if abs(np.degrees(turn)) < STRAIGHT_DEG else ("lft" if turn > 0 else "rgt")
        out.append((kind, length, 0.0 if kind == "str" else turn))
    # a straights tiny turn is dropped above .... give it back to the arcs so the total is a full turn again
    lost = full - sum(t for _, _, t in out)
    arcs = [i for i, s in enumerate(out) if s[0] != "str"]
    for i in arcs:
        out[i] = (out[i][0], out[i][1], out[i][2] + lost / len(arcs))
    return close(out)


def ends(segs):
    # where each segments end lands per metre of its length ... starting at 0 0 heading along x
    h, g = 0.0, []
    for kind, length, turn in segs:
        if kind == "str":
            g.append(np.array([np.cos(h), np.sin(h)]))
        else:  # an arc ...... the chord of a circle turn radians round it
            g.append(np.array([np.sin(h + turn) - np.sin(h), -np.cos(h + turn) + np.cos(h)]) / turn)
        h += turn
    return np.array(g)  # end point = sum of length_k * g_k


def close(segs):
    # the smallest length changes by least squares that put the end of the loop exactly on its start
    g = ends(segs)
    gap = (np.array([s[1] for s in segs])[:, None] * g).sum(axis=0)
    fix = -g @ np.linalg.solve(g.T @ g, gap)
    return [(kind, length + f, turn) for (kind, length, turn), f in zip(segs, fix)]


def rebuild(segs, step_m=1.0):
    # draw the segments back as points the way the game chains them .... eg to check the gap at the start line
    x, y, h, pts = 0.0, 0.0, 0.0, [(0.0, 0.0)]
    for kind, length, turn in segs:
        n = max(int(np.ceil(length / step_m)), 1)
        for _ in range(n):
            dh = turn / n
            r = length / n
            if kind == "str":
                x, y = x + r * np.cos(h), y + r * np.sin(h)
            else:
                rad = r / dh
                x, y = x + rad * (np.sin(h + dh) - np.sin(h)), y - rad * (np.cos(h + dh) - np.cos(h))
            h += dh
            pts.append((x, y))
    return np.array(pts)


def write(genome, folder, name, author=config.TRACK_AUTHOR):
    # <folder>/<name>/<name>.xml for the track in genome ...... eg write g into data/steer as coconut-monza-1
    # -> the folder to copy into Speed Dreams tracks/circuit/ and the segments for checking
    segs = segments(tracks.centreline(genome))
    turning = sum(t for _, _, t in segs)
    out = folder / name
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, (kind, length, turn) in enumerate(segs):
        rows.append(f'      <section name="s{k:03d}">')
        rows.append(f'        <attstr name="type" val="{kind}"/>')
        if kind == "str":
            rows.append(f'        <attnum name="lg" unit="m" val="{length:.4f}"/>')
        else:
            rows.append(f'        <attnum name="radius" unit="m" val="{length / abs(turn):.4f}"/>')
            rows.append(f'        <attnum name="arc" unit="deg" val="{np.degrees(abs(turn)):.6f}"/>')
        rows.append("      </section>")
    half = config.TRACK_WIDTH_M
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- {name}: designed by {author} with Racetrack Co-Designer, a 4 km track from 10 control points,
     as {len(segs)} arcs and straights. License: {config.TRACK_LICENCE} ({config.TRACK_LICENCE_NAME}),
     {config.TRACK_LICENCE_URL} -->
<!-- in the track format of Speed Dreams 2.4 (version 4), like its own jarama.xml -->
<!DOCTYPE params SYSTEM "../../../src/libs/tgf/params.dtd" [
<!ENTITY default-surfaces SYSTEM "../../../data/tracks/surfaces.xml">
]>

<params name="{name}" type="trackdef" mode="mw">

  <section name="Surfaces">
    &default-surfaces;
  </section>

  <section name="Header">
    <attstr name="name"        val="{name}"/>
    <attstr name="category"    val="{CATEGORY}"/>
    <attnum name="version"     val="4"/>
    <attstr name="author"      val="{author}"/>
    <attstr name="description" val="Made with Racetrack Co-Designer"/>
  </section>

  <section name="Graphic">
    <attstr name="3d description" val="{name}.ac"/>
    <section name="Terrain Generation">
      <attnum name="track step" unit="m" val="20"/>
      <attnum name="border margin" unit="m" val="50"/>
      <attnum name="border step" unit="m" val="30"/>
      <attnum name="border height" unit="m" val="0"/>
      <attstr name="orientation" val="{"counter-clockwise" if turning > 0 else "clockwise"}"/>
      <attstr name="surface" val="grass"/>
    </section>
  </section>

  <section name="Main Track">
    <attnum name="width" unit="m" val="{half:.1f}"/>
    <attnum name="profil steps length" unit="m" val="4.0"/>
    <attstr name="surface" val="asphalt-lines"/>
    <section name="Left Side">
      <attnum name="width" unit="m" val="4.0"/>
      <attstr name="surface" val="grass"/>
    </section>
    <section name="Left Border">
      <attnum name="width" unit="m" val="0.5"/>
      <attnum name="height" unit="m" val="0.05"/>
      <attstr name="surface" val="curb-5cm-l"/>
      <attstr name="style" val="curb"/>
    </section>
    <section name="Left Barrier">
      <attnum name="width" unit="m" val="0.1"/>
      <attnum name="height" unit="m" val="1.0"/>
      <attstr name="surface" val="barrier"/>
      <attstr name="style" val="wall"/>
    </section>
    <section name="Right Side">
      <attnum name="width" unit="m" val="4.0"/>
      <attstr name="surface" val="grass"/>
    </section>
    <section name="Right Border">
      <attnum name="width" unit="m" val="0.5"/>
      <attnum name="height" unit="m" val="0.05"/>
      <attstr name="surface" val="curb-5cm-r"/>
      <attstr name="style" val="curb"/>
    </section>
    <section name="Right Barrier">
      <attnum name="width" unit="m" val="0.1"/>
      <attnum name="height" unit="m" val="1.0"/>
      <attstr name="surface" val="barrier"/>
      <attstr name="style" val="wall"/>
    </section>
    <section name="Track Segments">
{chr(10).join(rows)}
    </section>
  </section>

</params>
'''
    (out / f"{name}.xml").write_text(xml, encoding="utf-8")
    (out / "HOW_TO.txt").write_text(HOW_TO.format(name=name, category=CATEGORY), encoding="utf-8")
    (out / "README.txt").write_text(README.format(name=name, author=author, licence=config.TRACK_LICENCE,
                                                  licence_name=config.TRACK_LICENCE_NAME, url=config.TRACK_LICENCE_URL),
                                    encoding="utf-8")
    return out, segs


def find_install():
    # Speed Dreams installed in the project folder like racetrack/speed-dreams 2.4.2/ .... or None
    for d in sorted(config.ROOT.glob("speed-dreams*")):
        if (d / "bin" / "sd2-trackgen.exe").exists() or (d / "bin" / "sd2-trackgen").exists():
            return d
    return None


def install(folder, sd=None):
    # copy a written track into Speed Dreams circuits and start building its 3D track ...... about 20 s
    # in the background with output in trackgen.log ... returns where it went or None if Speed Dreams isnt here
    sd = sd or find_install()
    if sd is None:
        return None
    dest = sd / "share" / "games" / "speed-dreams-2" / "tracks" / CATEGORY / folder.name
    shutil.copytree(folder, dest, dirs_exist_ok=True)
    exe = next(p for p in [sd / "bin" / "sd2-trackgen.exe", sd / "bin" / "sd2-trackgen"] if p.exists())
    log = open(dest / "trackgen.log", "w")
    subprocess.Popen([str(exe), "-c", CATEGORY, "-n", folder.name, "-a"], cwd=exe.parent, stdout=log, stderr=log)
    return dest


HOW_TO = r"""Driving this track in Speed Dreams (free, https://www.speed-dreams.net/)

If Speed Dreams is installed in the project folder (e.g. racetrack\speed-dreams 2.4.2), Export track
already did steps 1 and 2: skip to 3 (give the 3D build about 20 s; trackgen.log shows how it went).

1. Copy this whole folder ({name}) into Speed Dreams' own circuits, next to the one it comes with (jarama):
   <Speed Dreams folder>\share\games\speed-dreams-2\tracks\{category}
2. Build the 3D track: open a command prompt in <Speed Dreams folder>\bin and run
       sd2-trackgen -c {category} -n {name} -a
   It writes {name}.ac (and -trk, -msh) into the track folder, in about 20 s.
3. Start Speed Dreams, pick a race (e.g. Practice), and choose the track: it is listed as {name}.

The track is flat and 12 m wide all the way round, as in Racetrack Co-Designer. It is {name}.xml:
400 arcs and straights that follow the designed track to within about a metre.
"""


# who made it and how it may be used .... LibreCorsa reads this to decide whether a converted copy may be shared
README = """{name}

Designed by {author} with Racetrack Co-Designer: a 4 km circuit, flat, 12 m wide.

Copyright (c) {author}
License: {licence} ({licence_name})
{url}

You may share and adapt this circuit for any purpose, as long as you credit {author}.
"""
