#!/usr/bin/env python3

"""Given a list of .d files, output the list of source and header files
it references, not including any system headers.
"""

import re
import os
import sys

skipfile_re = re.compile (r"/usr/local/include|/usr/include|/usr/lib|/usr/local/lib|\.o:?$|\.d:?")
# SDL headers come in through a SDL2/ or SDL3/ directory of the build tree
# (or the framework); they are not pterm sources, so they are not shipped.
sdl_re = re.compile (r"^(\./)?SDL[23]/")

def main ():
    srcs = set ()
    curwd = os.path.abspath (".") + "/"
    for a in sys.argv[1:]:
        with open (a, "rt") as f:
            l = f.read ()
        l = l.replace ("\\\n", "")
        l = l.replace (curwd, "")
        for fn in l.split ():
            if skipfile_re.search (fn) or sdl_re.search (fn):
                continue
            # Absolute paths are system files; a file that is gone (a stale
            # .d entry) cannot be shipped.
            if fn.startswith ("/") or not os.path.exists (fn):
                continue
            srcs.add (fn)
    for fn in sorted (srcs):
        print (fn)

if __name__ == "__main__":
    main ()
    
