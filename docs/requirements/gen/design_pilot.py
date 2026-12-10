"""design-pilot.html: where the replica pilot (D-87) went. The lead accepted it on 10 Dec 2026; its two screens now live on their area pages
(S-17 on design-lst.html, S-31 on design-plr.html), so one screen has one home. The page stays because the baseline's menu links it.
"""
import os

import design_common as dc
import gen

PAGE = "design-pilot.html"


def write():
    body = (dc.style_block() + '<div class="dset">'
            + gen.p("The pilot (the playlist page and Now playing rebuilt from the code of build 183 and checked against captures of the real "
                    "app) was accepted by the lead on 10 Dec 2026 and became the method of every area page. Its frames moved to their areas, "
                    "where every state of each screen is drawn:")
            + gen.ul(['S-17, a playlist: <a href="design-lst.html#S-17">design-lst.html</a>',
                      'S-31, Now playing: <a href="design-plr.html#S-31">design-plr.html</a>',
                      'Every design page, its counts and the drawings that fail the visual check: <a href="design-index.html">design-index.html</a>'])
            + "</div>\n")
    gen.page(PAGE, "Designs: the replica pilot", "Designs", "The replica pilot moved to its area pages",
             "The pilot of the replica method (D-87), accepted on 10 Dec 2026: its screens are now on the lists and player pages.", dc.BANNER, body)
    return [f"{PAGE}: {m}" for m in dc.tag_problems(open(os.path.join(dc.OUT, PAGE), encoding="utf-8").read())]


if __name__ == "__main__":
    probs = write()
    for p in probs:
        print("  " + p)
    if probs:
        raise SystemExit(1)
    print("ok")
