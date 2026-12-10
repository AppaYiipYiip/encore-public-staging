"""The test server's data the replica pages show (rig/make_music.py, and what the walker made on it): never a placeholder name.
Not named design_*.py: a library.
"""
# Road trip, riley's playlist of 23 songs (the walker's): Low Tide's four first, downloaded (the tick), then the rest.
ROAD_TRIP = [("Salt Wind", "Quiet Harbor", "Low Tide", True), ("Old Pier", "Quiet Harbor", "Low Tide", True),
             ("Gulls at Six", "Quiet Harbor", "Low Tide", True), ("Net and Rope", "Quiet Harbor", "Low Tide", True),
             ("Paper Moon", "The Lanterns", "Night Market", False), ("Copper Street", "The Lanterns", "Night Market", False),
             ("Lantern Row", "The Lanterns", "Night Market", False), ("Last Tram", "The Lanterns", "Night Market", False),
             ("Sugar and Smoke", "The Lanterns", "Night Market", False), ("Small Waves", "The Lanterns", "Paper Boats", False),
             ("Harbour Light", "The Lanterns", "Paper Boats", False), ("Folded Map", "The Lanterns", "Paper Boats", False),
             ("Rain on Tin", "The Lanterns", "Paper Boats", False), ("Cedar Smoke", "Quiet Harbor", "Salt and Cedar", False),
             ("The Long Field", "Quiet Harbor", "Salt and Cedar", False), ("Lamp Oil", "Quiet Harbor", "Salt and Cedar", False),
             ("Home by Dark", "Quiet Harbor", "Salt and Cedar", False), ("Dawn Signal", "Marlow Park", "Slow Light", False),
             ("Glass Hours", "Marlow Park", "Slow Light", False), ("Soft Machine", "Marlow Park", "Slow Light", False),
             ("Quiet Orbit", "Marlow Park", "Slow Light", False), ("Blue Static", "Marlow Park", "Slow Light", False),
             ("Bright Wire", "Marlow Park", "Slow Light", False)]
# The order of the covers in the mosaic is the playlist's (most songs first, then first seen: MosaicLayout.pickCovers); the walker's
# capture shows it, and MosaicLayout.compute puts the five tiles where the capture has them.
ROAD_TRIP_COVERS = ["Slow Light", "Night Market", "Low Tide", "Paper Boats", "Salt and Cedar"]
MINI = ("Dawn Signal", "Marlow Park", "Slow Light", False, 0.73)   # the walker's mini player: the dump's progress bar says 73
# Names the walker gave on the rig (not in make_music.py) and the monograms the app draws from them; Bright Wire is the rig's lyrics song
# (rig/make_lyrics_song.py takes its title on the command line); Twinkle Twinkle Little Star by Super Simple Songs is the song the walker
# added from the catalogue (design-captures/S-12).
WALKER_WORDS = {"Road trip", "riley", "Sunday drive", "sara", "RT", "SD", "Empty for now", "EF", "Bright Wire",
                "Twinkle Twinkle Little Star", "Super Simple Songs", "TT", "Maple Street"}
