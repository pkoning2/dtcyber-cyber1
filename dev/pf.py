#!/usr/bin/env python3

"""Utility for accessing PLATO packs and masterfiles.

Copyright (c) 2006-2022  Paul Koning

This program can operate on PLATO packs and masterfiles.  Packs are
accessed as DtCyber disk images.  Masterfiles (CDC style virtual
packs) can be accessed directly (if you have a masterfile image copy
available) or as NOS files contained in a NOS disk image.  
"""

import os
import sys
import re
import argparse
import datetime
import tarfile

sys.path.append (os.path.normpath (os.path.join (os.path.dirname (sys.argv[0]), "..")))
import nosio

disp_dec = ':abcdefghijklmnopqrstuvwxyz0123456789+-*/()$= ,.#[]%"_!&\'?<>@\\^;'
disp_enc = { c : i for (i, c) in enumerate (disp_dec) }

DEFTS = datetime.datetime (1973, 1, 1)

packtypes = (
    "master   a",
    "backup   b",
    "general  c",
    "binary   d"
)

filetypes = (
    None,
    "tutor",
    "(2)",
    "curriculum",    # or old-style course if created before 78/11/01.
    "datafile",
    "compass",
    "group",
    "dataset",
    "plm curriculum", # or pnotes if created before 80/08/01.
    "group notes",
    "(10)",
    "nameset",
    "account",
    "catalog",
    "(14)",
    "clm module",
    "pnotes",
    "document",
    "pcd3",
    "(19)",
    "mailfile",
    "exambase"
)
    
# These file types are nameset-like
NSTYPES = { 3, 6, 8, 9, 11, 13, 16, 18 }
# These file types have "rmts" and "ndir" fields in the file info word
RMTTYPES = { 3, 6, 7, 8, 11, 13, 16, 18 }
DATASET = 7
TUTOR = 1
COMPASS = 5
SOURCE = (TUTOR, COMPASS)
GROUP = 6

blktypes = (
    "source",
    "com", 
    "chars", 
    "micro", 
    "llist", 
    "vocab", 
    "lines", 
    "text",
    "binary",
    "list",
    "access",
)

TEXTBLK = (0, 7, 9)

AMASK = 0o77777777777777000000
GMASK = 0o77777777777777770000
TOP1  = 0o77000000000000000000
TOP2  = 0o77770000000000000000

pdname = "4;;;;;;;;;"     # pack directory "name"

class Pack:
    """Encapsulates a disk pack (container file), either in classic
    or packed encoding.
    """
    def __init__ (self, p, pname = None, writable = False):
        self.packed = not p.unpacked
        self.mf = p.nos_file
        if self.mf:
            if writable:
                raise ValueError ("writing to a NOS file is not supported")
            ui = p.user_index or 0o377773
            self.nospack = nosio.nosdisk (p.pack)
            if self.mf == "*":
                # Hack to print the NOS catalog.  Also ident while
                # we're at it.
                self.nospack.ident ()
                self.nospack.catlist ()
                self.nospack.close ()
                sys.exit (0)
            self.pack = self.nospack.open (self.mf, ui)
            p.flaw_map = False
            self.name = pname or self.mf
        elif p.master_file:
            # Masterfile container (as pf.c -m): 480 byte sectors with
            # no control words, and no flaw map.
            if writable:
                raise ValueError ("writing to a masterfile is not supported")
            self.pack = nosio.masterdisk (p.pack, "rb")
            p.flaw_map = False
            self.name = pname or p.pack
        else:
            self.pack = nosio.platodisk (p.pack, "r+b" if writable else "rb")
            self.name = pname or p.pack

    def readpd (self, p):
        "Read the pack directory"
        pdstart = 12 if p.flaw_map else 1
        pdir = self.pack.readblk (pdstart)
        self.pdhdr = pdir[:5]
        self.packname = wtostr (pdir[0])
        self.packtype = wtostr (pdir[1])
        self.pdtype, self.pdsize, self.stotal, self.sused = \
             getvfd (pdir[2], 6, 6, -12, 18, 18)
        ft, self.fused = getvfd (pdir[3], -24, 18, 18)
        self.ftotal = ft
        self.inflth = il = pdir[4]
        bmlen, bmbits = divmod (self.stotal, 48)
        if bmbits:
            bmlen += 1
        self.pdblks = (self.inflth + (self.ftotal * 2) + 320 - 1) // 320
        self.pdparts = (self.pdblks + 6) // 7
        if self.pdparts > 10 or self.stotal > 20000:
            # Pack dir or total parts counts look way out of line, fail
            raise ValueError ("Not a valid pack directory")
        for i in range (1, self.pdblks):
            pdir.extend (self.pack.readblk (i + pdstart))
        self.pdir = pdir
        self.pdstart = pdstart
        self.bitmap = pdir[5:5 + bmlen]
        if bmbits:
            self.bitmap[-1] &= ~((1 << bmbits) - 1)
        self.names = pdir[il:il + ft]
        self.infos = pdir[il + ft:il + 2 * ft]

    def isfree (self, k):
        "True if part k (7 blocks) is unallocated"
        return (self.pdir[5 + k // 48] >> (47 - k % 48)) & 1 != 0

    def setfree (self, k, free):
        "Mark part k free (True) or allocated (False) in the pack bitmap"
        i = 5 + k // 48
        bit = 1 << (47 - k % 48)
        if free:
            self.pdir[i] |= bit
        else:
            self.pdir[i] &= ~bit

    def allocate (self, n):
        """Find n contiguous free parts, first fit.  Returns the first
        part number, or None if there is no such run.
        """
        run = 0
        for k in range (1, self.stotal):
            if self.isfree (k):
                run += 1
                if run == n:
                    return k - n + 1
            else:
                run = 0
        return None

    def writepd (self):
        "Write the in-memory pack directory back to the pack"
        for i in range (self.pdblks):
            self.pack.writeblk (self.pdstart + i, self.pdir[320 * i:320 * (i + 1)])

    def dowrite (self, p):
        "Write local files into PLATO files (the pf write options)"
        if p.no_last_edit:
            lastedit = None
        else:
            lastedit = p.last_edit or ("*pf*", "*pf*")
        if not p.file:
            print ("Nothing to write")
            return
        if p.name and len (p.file) > 1:
            print ("-n can only be used with one file")
            return
        self.readpd (p)
        failed = 0
        for lf in p.file:
            pname = p.name or os.path.basename (lf).lower ()
            try:
                if p.block is not None:
                    self.writeblock (lf, pname, p)
                elif p.image:
                    self.writeimage (lf, pname, lastedit)
                else:
                    self.writefile (lf, pname, p.modwords, lastedit)
                print ("{} written to {}".format (lf, pname))
            except (OSError, ValueError) as e:
                print ("{}: {}".format (lf, e), file = sys.stderr)
                failed += 1
        return failed

    def find_file (self, pname):
        "Find PLATO file pname: returns its index, type, parts and start"
        if len (pname) > 10:
            raise ValueError ("PLATO names are at most 10 characters; use -n")
        try:
            fnw = dtow (pname)
        except KeyError:
            raise ValueError ("name has characters not allowed in PLATO")
        try:
            idx = self.names.index (fnw)
        except ValueError:
            raise ValueError ("PLATO file {} not found".format (pname))
        ftype, oparts, ostart = getvfd (self.infos[idx], -24, 6, 6, -6, 18)
        return idx, ftype, oparts, ostart

    def replace_space (self, ostart, oparts, nparts):
        """Free the old parts of a file and allocate nparts new ones.
        Returns the first new part, or raises with the old space put
        back if there is no room.
        """
        for k in range (ostart, ostart + oparts):
            self.setfree (k, True)
        newstart = self.allocate (nparts)
        if newstart is None:
            for k in range (ostart, ostart + oparts):
                self.setfree (k, False)
            raise ValueError ("no room on the pack for {} parts".format (nparts))
        for k in range (newstart, newstart + nparts):
            self.setfree (k, False)
        return newstart

    def finish_space (self, idx, oparts, nparts, newstart):
        "Record the new parts of file idx in the pack directory"
        fiw = self.infos[idx]
        self.sused += nparts - oparts
        self.pdir[2] = (self.pdir[2] & ~((1 << 18) - 1)) | self.sused
        self.pdir[self.inflth + self.ftotal + idx] = \
            (fiw & ~((0o77 << 24) | ((1 << 18) - 1))) | (nparts << 24) | newstart
        self.writepd ()

    def writefile (self, lf, pname, modwords = False, lastedit = None):
        """Replace the contents of PLATO file pname with the contents of
        local file lf.  The file keeps its name, type and other info
        words; its blocks are replaced, its space is reallocated, and
        the last editor is set (if lastedit is not None).  Nothing on
        the pack is changed unless the whole new file could be built.
        """
        idx, ftype, oparts, ostart = self.find_file (pname)
        if ftype not in SOURCE:
            raise ValueError ("PLATO file {} is not a source file".format (pname))

        with open (lf, encoding = "ascii") as f:
            lines = f.read ().splitlines ()
        blocks = parse_local (lines, pname, modwords)
        total = (len (blocks) + 1 + 6) // 7 * 7
        nparts = total // 7
        if nparts > MAXPARTS:
            raise ValueError ("file too large: {} blocks, maximum is {}"
                              .format (total, MAXPARTS * 7))

        # Keep the existing block directory (for the info words),
        # and rebuild its block table.
        hdr = list (self.pack.readblk (ostart * 7))
        now = datetime.datetime.now ()

        # The directory keeps its format.  An old format directory has
        # its block info and name tables after the 5 word header, and the
        # extra info after them, so when the block count changes the
        # extra info moves.  Anything that would not fit is an error,
        # checked before any space is allocated.
        old_base = info_base (hdr)
        old_tail = hdr[old_base:]
        fmt_new = bool (hdr[3] >> 59)
        hdr[2] = total
        hdr[3] = ((1 << 59) if fmt_new else 0) | (total - 1)
        ibase, nbase = (64, 192) if fmt_new else (5, 5 + total)
        new_base = info_base (hdr)
        keep = 320 - new_base
        if any (old_tail[keep:]):
            raise ValueError ("no room in the old format directory for {} blocks"
                              .format (total))
        hdr[new_base:] = (old_tail[:keep] + [0] * keep)[:keep]

        newstart = self.replace_space (ostart, oparts, nparts)

        bnow = (((now.year - 1973) % 100) << 47) | (now.month << 43) | \
               (now.day << 38) | (now.hour << 33) | (now.minute << 27)
        for k in range (1, total if not fmt_new else 128):
            hdr[ibase + k] = k
            hdr[nbase + k] = 0
        for k, (name, btype, partial, words, date, blkcnt) in enumerate (blocks, 1):
            hdr[ibase + k] = (int (partial) << 59) | (btype << 54) | \
                             (date if date is not None else bnow) | \
                             (blkcnt << 18) | (len (words) << 9) | k
            hdr[nbase + k] = codeswords (name)[0]
        if lastedit is not None:
            set_last_edit (hdr, lastedit, now)

        # Write the new blocks, then the header, then the directory.
        for k, (name, btype, partial, words, date, blkcnt) in enumerate (blocks, 1):
            self.pack.writeblk (newstart * 7 + k,
                                words + [0] * (BLKLTH - len (words)))
        self.pack.writeblk (newstart * 7, hdr)
        self.finish_space (idx, oparts, nparts, newstart)

    def writeimage (self, lf, pname, lastedit = None):
        """Replace PLATO file pname with the blocks of image file lf, in
        physical block order (as pf.c -i writes them).  The image holds
        the whole file including its directory block, so the account
        word of the existing file is kept, and the last edit is set as
        for a normal write (if lastedit is not None).
        """
        idx, ftype, oparts, ostart = self.find_file (pname)
        with open (lf, "rb") as f:
            data = f.read ()
        if not data or len (data) % (BLKLTH * 15 // 2):
            raise ValueError ("image is not a whole number of blocks")
        nb = len (data) // (BLKLTH * 15 // 2)
        if nb % 7:
            raise ValueError ("image is not a whole number of parts (7 blocks)")
        nparts = nb // 7
        if nparts > MAXPARTS:
            raise ValueError ("image too large: {} blocks, maximum is {}"
                              .format (nb, MAXPARTS * 7))
        words = unpack15 (data)
        blocks = [ words[i:i + BLKLTH] for i in range (0, len (words), BLKLTH) ]
        hdr = blocks[0]
        if hdr[2] != nb:
            raise ValueError ("image directory says {} blocks, image has {}"
                              .format (hdr[2], nb))
        old = list (self.pack.readblk (ostart * 7))
        hdr[info_base (hdr) + 36] = old[info_base (old) + 36]
        if lastedit is not None:
            set_last_edit (hdr, lastedit, datetime.datetime.now ())

        newstart = self.replace_space (ostart, oparts, nparts)
        for k, blk in enumerate (blocks):
            self.pack.writeblk (newstart * 7 + k, blk)
        self.finish_space (idx, oparts, nparts, newstart)

    def readblockset (self, names, infos, sblk, blks, p, f):
        """Block read (pf(pb,...)): copy the first set of contiguous blocks
        with the block name and type given by p.  Text blocks are
        printed as source lines, other types as a dump.
        """
        want = block_name_word (p.block)
        def match (k):
            partial, btype, blkcnt, blklen, dblk = \
                getvfd (infos[k], 1, 5, -27, 9, 9, 9)
            return blklen and names[k] == want and btype == p.block_type
        first = next ((k for k in range (1, blks) if match (k)), None)
        if first is None:
            print ("no block {} of the requested type in the file"
                   .format (p.block), file = sys.stderr)
            return
        k = first
        data = [ ]
        while k < blks and match (k):
            partial, btype, blkcnt, blklen, dblk = \
                getvfd (infos[k], 1, 5, -27, 9, 9, 9)
            d = self.pack.readblk (sblk + dblk)[:blklen]
            if p.block_type in TEXTBLK:
                fmtsource (d, p, f)
            else:
                data.extend (d)
            k += 1
        if p.block_type not in TEXTBLK:
            nosio.dump (data, f)

    def writeblock (self, lf, pname, p):
        """Block write (pf(write,pb,...)): write the text of local file lf
        into the blocks of file pname with block name and type given by p.
        The blocks with that name and type are used first, then empty
        blocks; any of the old blocks not used are emptied.  The file's
        space is not changed.  The last editor is set for a source block
        (or as given by --last-edit), as for pf(write,pb).
        """
        idx, ftype, oparts, ostart = self.find_file (pname)
        if p.block_type not in TEXTBLK:
            raise ValueError ("block writes are for text block types only")
        with open (lf, encoding = "ascii") as f:
            lines = f.read ().splitlines ()
        for n, ln in enumerate (lines, 1):
            if label_match (ln, p.modwords):
                raise ValueError ("line {} is a block label; a block write takes "
                                  "plain text".format (n))
        items = [ srcline (ln, p.modwords, n) for n, ln in enumerate (lines, 1) ]
        chunks = textwords (items, BLKLTH) or [ [ 1 << 17 | 1 ] ]
        want = block_name_word (p.block)

        hdr = list (self.pack.readblk (ostart * 7))
        now = datetime.datetime.now ()
        if hdr[3] >> 59:
            ibase, nbase = 64, 192
        else:
            ibase, nbase = 5, 5 + hdr[2]
        match_k = [ ]
        empty_k = [ ]
        for k in range (1, hdr[2]):
            info = hdr[ibase + k]
            if ((info >> 9) & 0o777) == 0:
                empty_k.append (k)
            elif hdr[nbase + k] == want and ((info >> 54) & 0o37) == p.block_type:
                match_k.append (k)
        avail = match_k + empty_k
        if len (chunks) > len (avail):
            raise ValueError ("not enough blocks for the text: need {}, have {}"
                              .format (len (chunks), len (avail)))
        targets = avail[:len (chunks)]
        for k in match_k:
            if k not in targets:
                hdr[ibase + k] = k
                hdr[nbase + k] = 0
        bnow = (((now.year - 1973) % 100) << 47) | (now.month << 43) | \
               (now.day << 38) | (now.hour << 33) | (now.minute << 27)
        for k, words in zip (targets, chunks):
            hdr[ibase + k] = (p.block_type << 54) | bnow | (1 << 18) | \
                             (len (words) << 9) | k
            hdr[nbase + k] = want
            self.pack.writeblk (ostart * 7 + k, words + [0] * (BLKLTH - len (words)))

        if p.no_last_edit:
            le = None
        elif p.last_edit:
            le = p.last_edit
        elif p.block_type == blktypes.index ("source"):
            le = ("*pf*", "*pf*")
        else:
            le = None
        if le is not None:
            set_last_edit (hdr, le, now)
        self.pack.writeblk (ostart * 7, hdr)

    def doimage (self, fn, idx, p):
        """Write PLATO file idx as an image: all of its blocks in physical
        order, 15 bytes for each pair of 60 bit words (as pf.c -i).
        """
        ftype, blks, sblk = getvfd (self.infos[idx], -24, 6, 6, -6, 18)
        if p.pipe:
            f = sys.stdout.buffer
        else:
            if os.path.isdir (p.output):
                ofn = os.path.join (p.output, fn)
            else:
                ofn = p.output
            f = open (ofn, "wb")
        for b in range (blks * 7):
            f.write (pack15 (self.pack.readblk (sblk * 7 + b)))
        if f is not sys.stdout.buffer:
            f.close ()

    def finfo (self, d, ftype):
        "Read the directory block information"
        ret = list ()
        blocks = d[2]
        if d[3] >> 59:
            # New format
            names = d[192:192 + blocks]
            infos = d[64:64 + blocks]
            extrai = 4
        else:
            infos = d[5:5 + blocks]
            names = d[5 + blocks:5 + 2 * blocks]
            extrai = 5 + 2 * blocks
        ctime = wtostr (d[extrai], 9)
        if ctime:
            try:
                ctime = datetime.datetime.strptime (ctime, " %m/%d/%y")
            except Exception:
                print ("bad creation time", ctime, "in", wtostr (d[0]))
                ctime = DEFTS
        else:
            ctime = DEFTS            
        mtime = wtostr (d[extrai + 1], 9) + wtostr (d[extrai + 23])
        if mtime:
            try:
                mtime = datetime.datetime.strptime (mtime, " %m/%d/%y %H.%M.%S.")
            except Exception:
                print ("bad last edit time", mtime, "in", wtostr (d[0]))
                mtime = ctime
        else:
            # If there is no last edit date/time (never
            # edited?) use the create time.
            mtime = ctime
        for s, off, count, *extra in infotab:
            fun = wtostr
            chktype = None
            if extra:
                fun = extra[0]
                if len (extra) > 1:
                    check = extra[1]
                    if isinstance (check, int):
                        if ftype != check:
                            continue
                    else:
                        if ftype not in check:
                            continue
            words = (count + 9) // 10
            ret.append (s)
            if off is None:
                ret.append (self.packname)
            else:
                if off < 0:
                    off += 4
                else:
                    off += extrai
                ret.append (fun (d[off:off + words], count))
        return "".join (ret), names, infos, ctime, mtime
        
    def doinfo (self, p):
        self.readpd (p)
        print ("pack {}, type {}".format (self.packname, self.packtype))
        print ("pack directory size {} ({} parts)".format (self.pdblks, self.pdparts))
        print (" {} files used, {} total".format (self.fused, self.ftotal))
        print (" {} parts used, {} total".format (self.sused, self.stotal))
        print (" pinflth", self.inflth)
        print (" pack model {}, pack dir size {}".format (self.pdtype, self.pdsize))
        
    def dolist (self, p):
        self.doinfo (p)
        for fn, fiw in zip (self.names, self.infos):
            fn = wtostr (fn)
            rmts, ndir, ftype, blks, sblk = getvfd (fiw, -12, 6, 6, 6, 6, -6, 18)
            if p.verbose:
                sblk *= 7
                blks *= 7
                nftype = ftype
                if ftype < 0o40:
                    dblk = self.pack.readblk (sblk)
                    acct = wtostr (dblk[40] & AMASK)
                    ftype = disp_dec[ftype]
                else:
                    acct = ""
                    ftype = " "
                if nftype == DATASET:
                    print ("{:<10s}  {:>3d} {}  {:>5d} {:0>20o} {:>3d}     {}"
                           .format (fn, blks, ftype, sblk, fiw,
                                    rmts, acct))
                elif nftype in RMTTYPES:
                    print ("{:<10s}  {:>3d} {}  {:>5d} {:0>20o} {:>3d} {:>3d} {}"
                           .format (fn, blks, ftype, sblk, fiw,
                                    rmts, ndir, acct))
                else:
                    print ("{:<10s}  {:>3d} {}  {:>5d} {:0>20o}         {}"
                           .format (fn, blks, ftype, sblk, fiw, acct))
            else:
                print (fn)
            if fn == pdname:
                break

    def doread (self, p):
        if not p.file:
            print ("Nothing to copy")
            return
        if not p.output:
            if p.info:
                p.pipe = True
            else:
                p.output = "."
        if not p.file and (len (p.file) > 1 or p.file[0] == "*") and \
           not os.path.isdir (p.output):
            print ("Multiple file transfer but output is not a directory")
            return
        self.readpd (p)
        count = 0
        for fn in p.file:
            if fn == "*":
                for idx in range (self.ftotal):
                    fn = wtostr (self.names[idx])
                    if fn == pdname:
                        break
                    fiw = self.infos[idx]
                    if (fiw >> 30) > 0o37:
                        # Not a normal file, skip it
                        continue
                    if self.doread1 (fn, idx, p):
                        count += 1
                        if p.verbose and not p.info:
                            print ("copied", fn, file = sys.stderr)
            else:
                fnw = dtow (fn)
                try:
                    idx = self.names.index (fnw)
                except ValueError:
                    print ("PLATO file {} not found".format (fn))
                    continue
                self.doread1 (fn, idx, p)
        if count:
            print (count, "files copied")
            
    def doread1 (self, fn, idx, p):
        if p.image:
            return self.doimage (fn, idx, p)
        fiw = self.infos[idx]
        ftype, blks, sblk = getvfd (fiw, -24, 6, 6, -6, 18)
        if ftype > 0o37:
            print ("Not a valid file", fn, "type", ftype)
            return False
        sblk *= 7
        blks *= 7
        if p.pipe:
            f = sys.stdout
        else:
            if os.path.isdir (p.output):
                ofn = os.path.join (p.output, fn)
            else:
                ofn = p.output
            f = open (ofn, "wt")
        dirblk = self.pack.readblk (sblk)
        s, names, infos, ctime, mtime = self.finfo (dirblk, ftype)
        if p.block is None:
            print (s, file = f)
        # Now transfer the file content, either a block by block copy
        # if this is a source type file, or a dump of the data blocks
        # (as a unit) if not.  But if -d was specified, dump the
        # requested blocks a block at a time, for any file type.
        if p.info:
            # Nothing else to do
            pass
        elif p.block is not None:
            self.readblockset (names, infos, sblk, blks, p, f)
        elif ftype in SOURCE:
            blki = iter (range (1, blks))
            for blk in blki:
                name = names[blk]
                info = infos[blk]
                partial, btype, blkcnt, blklen, dblk = \
                    getvfd (info, 1, 5, -27, 9, 9, 9)
                if not blklen:
                    continue
                print (blklabel (name, info, blk), file = f)
                d = self.pack.readblk (sblk + dblk)[:blklen]
                if btype in TEXTBLK:
                    # Some sort of text block, format that
                    fmtsource (d, p, f)
                else:
                    for i in range (blkcnt - 1):
                        blk = next (blki)
                        info2 = infos[blk]
                        partial, btype, blkcnt, blklen, dblk = \
                            getvfd (info2, 1, 5, -27, 9, 9, 9)
                        d.extend (self.pack.readblk (sblk + dblk)[:blklen])
                    nosio.dump (d, f)
        else:
            # Non-source file, just read all the data and dump that.
            print (file = f)
            data = list ()
            for blk in range (1, blks):
                data.extend (self.pack.readblk (sblk + blk))
            nosio.dump (data, f)
        if f is not sys.stdout:
            f.close ()
            if p.dates:
                ctime = ctime.timestamp ()
                mtime = mtime.timestamp ()
                # There doesn't seem to be a way to set just mtime, so
                # instead set both mtime and atime to the saved value.
                if sys.platform == "darwin":
                    # On MacOS, there exists a creation time
                    # attribute, with a somewhat odd way of setting
                    # it.  It's taken from the mtime value provided
                    # that is less than the currently saved create
                    # time.  So we set create time first, then modify
                    # time.
                    os.utime (ofn, (mtime, ctime))
                os.utime (ofn, (mtime, mtime))
        return True

def getvfd (w, *fields):
    """Extract listed fields from the word.  The field arguments give
    field sizes in bits, negative means skip this (no return value),
    positive is a returned data item.
    """
    ret = list ()
    pos = 60
    for f in fields:
        if f < 0:
            pos += f
            assert pos >= 0, pos
        else:
            pos -= f
            assert pos >= 0, pos
            ret.append ((w >> pos) & ((1 << f) - 1))
    return ret

def wtostr (w, count = 99999):
    if isinstance (w, list):
        s = "".join (nosio.wtod (i, False) for i in w)
    else:
        s = nosio.wtod (w, False)
    return s[:count].rstrip (":")

def showuse (w, count):
    if w[0] == 1:
        return "multi-lesson -use-"
    return wtostr (w, count)

def wtostat (w, x):
    return "{}-{}".format (*divmod (w[0] & 0o7777, 32))

def fmtnum (w, x):
    return str (w[0])

def codewd (w, x):
    w = w[0]
    if not w:
        return "blank--open to all"
    if w & TOP1:
        return "**********"
    w <<= 6
    if w & TOP1:
        return "//////////"
    w <<= 6
    if w & TOP1:
        s = wtostr (w)
        if s == "'n'o'n'e":
            return "no match permitted"
        return "group {}".format (wtostr (w))
    w <<= 6
    if w & TOP1:
        return "account {}".format (wtostr (w))
    return "//////////"

def blklabel (name, info, blk):
    """Return the block label string given name, info word, and block
    number.
    """
    part, pb = divmod (blk, 7)
    part += 1
    pb = disp_dec[pb + 1]
    partial, btype, eyr, emon, eday, ehr, emin = \
        getvfd (info, 1, 5, 7, 4, 5, 5, 6)
    if partial:# and btype == 0:
        partout = " out"
    else:
        partout = ""
    if blk:
        try:
            btype = blktypes[btype]
        except IndexError:
            btype = "({})".format (btype)
    else:
        btype = "fileinfo"
    return "*/ ---   block={:0>2d}-{} {}           {:0>2d}/{:0>2d}/{:0>2d}. {:0>2d}.{:0>2d}    {} {}" \
           .format (part, pb, wtostr (name), (eyr + 1973) % 100, emon, eday, 
                    ehr, emin, btype, partout)

def sysacc (w, x):
    if w[0] >> 59:
        return "restricted"
    return "allowed"

def dtow (d):
    d = d[:10]
    d += ":" * (10 - len (d))
    ret = 0
    for c in d:
        ret = (ret << 6) | disp_enc[c]
    return ret

def strtow (s):
    ret = list ()
    for i in range (0, len (s), 10):
        ret.append (dtow (s[i:i + 10]))
    if not ret or (ret[-1] & 0o7777):
        ret.append (0)
    return ret

def fmtsource (data, p, f = sys.stdout):
    "Format a block of source text"
    off = 0
    end = len (data)
    while off < end:
        m = 0
        if (data[off] & TOP2) == 0 and (data[off] & 0o77):
            # modword (as in pf.c: first two characters zero, last
            # character not zero; an all zero word is a blank line)
            m = data[off]
            off += 1
        for eol in range (off, end):
            if (data[eol] & 0o7777) == 0:
                eol += 1
                break
        else:
            eol = end
        if ((m >> 17) & 1) and not p.deleted:
            # Deleted line, skip it
            off = eol
            continue
        if p.modwords:
            if m:
                who = wtostr (m << 12, 5)
                dbit, myr, mmon, mday = getvfd (m, -42, 1, -1, 7, 4, 5)
                dbit = "D" if dbit else " "
                myr = (myr + 73) % 100
                modw = "{:<5s} {}{:0>2d}.{:0>2d}.{:0>2d}" \
                       .format (who, dbit, myr, mmon, mday)
            else:
                modw = "               "
            print (modw, wtostr (data[off:eol]), file = f)
        else:
            print (wtostr (data[off:eol]), file = f)
        off = eol

BLKLTH = 320        # words per PLATO block
MAXPARTS = 18       # max parts (7 blocks each) in one file (as in pf.c)

# Block label line, as written by blklabel() above.  The year may be
# two digits (pf.c) or four digits (the pf2 extracts in faa/).
# The label start is written as "*/ ---" (not "**/---", which is a
# Modify deck comment problem on NOS).  Writing also accepts "**/---"
# and the "* /---" form that older pf output used.
LABEL_RE = re.compile (r"^(?:\*/ ---|\*\*/---|\* /---)   block=\d+-\S (?P<name>.*?) {11}"
                       r"(?P<yy>\d\d(?:\d\d)?)/(?P<mo>\d\d)/(?P<dy>\d\d)\. "
                       r"(?P<hr>\d\d)\.(?P<mn>\d\d)\s+(?P<type>\S+)(?P<out>\s+out)?\s*$")
# Modword prefix of a source line with -m (as pf.c prints it): who in
# 5 characters, deleted flag, date, then a space.  A line with no
# modword has 16 blanks instead.
BLANK16 = " " * 16
MODPFX_RE = re.compile (r"^(.{5}) ([ D])(\d\d)\.(\d\d)\.(\d\d) $")

def label_match (ln, modwords):
    """Match a block label line.  With modwords, a label may have the
    16 character modword prefix in front of it.
    """
    m = LABEL_RE.match (ln)
    if m is None and modwords and len (ln) > 16 and \
       (ln[:16] == BLANK16 or MODPFX_RE.match (ln[:16])):
        m = LABEL_RE.match (ln[16:])
    return m

def modword (who, dbit, yy, mm, dd):
    """Encode a modword as fmtsource decodes it: chars 0 and 1 zero,
    chars 2 to 6 the who name, then the deleted bit (17), the date
    (year offset from 1973 in bits 9-15, month 5-8, day 0-4).
    """
    codes = tocodes (who)
    if len (codes) > 5:
        raise ValueError ("who name {!r} is longer than 5 characters".format (who))
    # Month and day are 1 based, so zero is not a valid date
    if not (1 <= mm <= 12 and 1 <= dd <= 31):
        raise ValueError ("bad modword date {:02d}.{:02d}.{:02d}".format (yy, mm, dd))
    m = 0
    for c in codes + [0] * (5 - len (codes)):
        m = (m << 6) | c
    m <<= 18
    m |= (dbit << 17) | (((yy - 73) % 100) << 9) | (mm << 5) | dd
    return m

def srcline (ln, modwords, lineno):
    """Split a source line into (modword, text).  The modword is None
    if the line has no modword.  Without modwords, the line is all text,
    and a line that looks like it has a modword prefix is an error.
    """
    if not modwords:
        if len (ln) >= 16 and MODPFX_RE.match (ln[:16]):
            raise ValueError ("line {} has a modword prefix; use -m to "
                              "write modwords".format (lineno))
        return None, ln
    if len (ln) < 16:
        if ln.strip ():
            raise ValueError ("line {} has no modword prefix (-m was given)"
                              .format (lineno))
        return None, ""
    pre = ln[:16]
    if pre == BLANK16:
        return None, ln[16:]
    m = MODPFX_RE.match (pre)
    if not m:
        raise ValueError ("line {} has no modword prefix (-m was given)"
                          .format (lineno))
    return modword (m[1].strip (), m[2] == "D", int (m[3]), int (m[4]),
                    int (m[5])), ln[16:]
# Repeat line in a dump, as written by nosio.dump()
SAME_RE = re.compile (r"^\s+lines ([0-7]+) through ([0-7]+) same as above\s*$")
DUMP_RE = re.compile (r"^[0-7]{6}/ ")

def tocodes (s, lineno = None):
    """Convert text to a list of PLATO display codes.  The text uses
    the same convention as the read side: the shift code is written
    as an apostrophe, so 'a is A and '7 is apostrophe.  An uppercase
    ASCII letter is written as shift plus lowercase letter.
    """
    ret = [ ]
    for ch in s:
        if "A" <= ch <= "Z":
            ret.append (disp_enc["'"])
            ch = ch.lower ()
        try:
            ret.append (disp_enc[ch])
        except KeyError:
            where = " on line {}".format (lineno) if lineno else ""
            raise ValueError ("character {!r} is not in the PLATO character set{}"
                              .format (ch, where))
    return ret

def codeswords (codes):
    """Pack display codes, 10 to a 60 bit word, zero padding the last
    word.
    """
    codes = list (codes)
    codes += [0] * (-len (codes) % 10)
    ret = [ ]
    for i in range (0, len (codes), 10):
        w = 0
        for c in codes[i:i + 10]:
            w = (w << 6) | c
        ret.append (w)
    return ret

def pack_chars (codes, n):
    """Pack the first n display codes (zero padded) into an integer,
    the first code in the high bits.
    """
    v = 0
    for c in (list (codes) + [0] * n)[:n]:
        v = (v << 6) | c
    return v

def info_base (d):
    """Index of the first extra info word of a directory block (as
    finfo's extrai): 4 for the new format, else after the old format
    block info and name tables.
    """
    if d[3] >> 59:
        return 4
    return 5 + 2 * d[2]

def parse_last_edit (s):
    """Parse a --last-edit argument, USER/GROUP.  The user name may
    contain spaces and apostrophes, so the group follows the last /.
    """
    user, sep, group = s.rpartition ("/")
    try:
        ucodes = tocodes (user)
        gcodes = tocodes (group)
    except ValueError as e:
        raise argparse.ArgumentTypeError (str (e))
    if not sep or not user or len (ucodes) > 18:
        raise argparse.ArgumentTypeError ("last edit must be USER/GROUP, with "
                                          "a user name of at most 18 characters")
    if not group or len (gcodes) > 8:
        raise argparse.ArgumentTypeError ("last edit group must be 1 to 8 characters")
    return (user, group)

def set_last_edit (hdr, lastedit, now):
    """Set the last edit date/time and last editor in directory block hdr
    (lastedit is (user, group)).  The fields are at the extra info words
    relative to info_base, as finfo reads them.  The editor field (extrai
    + 48) is a different thing and is not set.
    """
    extrai = info_base (hdr)
    user, group = lastedit
    hdr[extrai + 1] = codeswords (tocodes (now.strftime (" %m/%d/%y")))[0]
    hdr[extrai + 23] = codeswords (tocodes (now.strftime (" %H.%M.%S.")))[0]
    # Name: 18 characters over words extrai+24 and the first 8
    # characters of extrai+25.  A name with one word leaves the rest of
    # the name zero.
    ucodes = tocodes (user) + [0] * 18
    hdr[extrai + 24] = pack_chars (ucodes[:10], 10)
    # The low 12 bits are the station number, which is cleared so the
    # station shows as 0-0 as in PF.
    hdr[extrai + 25] = pack_chars (ucodes[10:18], 8) << 12
    # Group: 8 characters in word extrai+26; the low 12 bits are not
    # used and are cleared
    gcodes = tocodes (group) + [0] * 8
    hdr[extrai + 26] = pack_chars (gcodes[:8], 8) << 12

def block_name_word (name):
    "The directory word for a block name (10 characters)"
    if len (name) > 10:
        raise ValueError ("block names are at most 10 characters")
    return codeswords (tocodes (name))[0]

def parse_btype (s):
    "A block type, by name (as in blktypes) or number"
    if s.isdigit ():
        return int (s)
    if s in blktypes:
        return blktypes.index (s)
    raise argparse.ArgumentTypeError ("unknown block type " + s)

def pack15 (words):
    """Pack 60 bit words into image form: each pair of words is 15 bytes,
    the first word in the high bits (as pf.c writeimg).
    """
    out = bytearray ()
    for i in range (0, len (words), 2):
        out += ((words[i] << 60) | words[i + 1]).to_bytes (15, "big")
    return bytes (out)

def unpack15 (data):
    "Inverse of pack15: 15 bytes give two 60 bit words"
    words = [ ]
    for i in range (0, len (data), 15):
        v = int.from_bytes (data[i:i + 15], "big")
        words.append (v >> 60)
        words.append (v & ((1 << 60) - 1))
    return words

def textwords (items, limit = BLKLTH):
    """Convert source lines to PLATO text block contents.  Each item is
    a (modword, text) pair, the modword being None for a line with no
    modword.  Each line takes whole words, and is terminated by a zero
    character in its last word (two or more zero characters at the
    end).  Returns a list of word lists, each at most limit words,
    split between lines.
    """
    chunks = [ ]
    cur = [ ]
    for i, (mod, line) in enumerate (items, 1):
        codes = tocodes (line, i)
        n = len (codes)
        w = codeswords (codes + [0] * ((n + 11) // 10 * 10 - n))
        if len (w) + (mod is not None) > limit:
            raise ValueError ("line {} is longer than a block".format (i))
        if mod is not None:
            w = [ mod ] + w
        elif n >= 2 and codes[0] == 0 and codes[1] == 0:
            # A line starting with two zero characters would be taken
            # as a modword on read, so put a placeholder modword first
            w = [ 1 ] + w
        if cur and len (cur) + len (w) > limit:
            chunks.append (cur)
            cur = [ ]
        cur.extend (w)
    if cur:
        chunks.append (cur)
    return chunks

def dumpwords (lines):
    """Convert the body of a non-text block dump (as written by
    nosio.dump) back to the words it was made from.
    """
    ret = [ ]
    prev = None
    for ln in lines:
        m = SAME_RE.match (ln)
        if m:
            if prev is None:
                raise ValueError ("dump repeat line with no previous line")
            start, end = int (m[1], 8), int (m[2], 8)
            ret.extend (prev * ((end - start) // 2 + 1))
            continue
        if not DUMP_RE.match (ln):
            raise ValueError ("unrecognized dump line: " + ln)
        w = [ ]
        for base in (8, 33):
            if not ln[base:base + 24].strip ():
                break
            f = [ int (ln[base + 6 * k:base + 6 * k + 5], 8) for k in range (4) ]
            w.append ((f[0] << 45) | (f[1] << 30) | (f[2] << 15) | f[3])
        prev = w
        ret.extend (w)
    return ret

def parse_local (lines, pname, modwords = False):
    """Split the lines of a local file into PLATO blocks.  If the file
    has block label lines (from a read with blabel information) they
    define the blocks, and the text before the first label (the file
    info lines) is not used.  Otherwise the whole file is one source
    file.  With modwords, each source line starts with the 16 character
    modword prefix that a read with -m gives it (blank if none), and
    the prefix is written back as a modword.  Returns a list of
    (name codes, block type, partial, words, date, blkcnt).
    """
    # Output of a read starts with the file info lines, which end with
    # the description line.  They are not written (the info words of
    # the file are kept as they are).
    start = 0
    if lines and lines[0].startswith ("file name -------- "):
        for i, ln in enumerate (lines):
            if ln.startswith ("description ------ "):
                start = i + 1
                break
    numbered = list (enumerate (lines[start:], start + 1))
    if not any (label_match (ln, modwords) for _, ln in numbered):
        name = tocodes (pname)
        items = [ srcline (ln, modwords, n) for n, ln in numbered ]
        return [ (name, 0, False, ch, None, 1) for ch in textwords (items, BLKLTH) ]
    groups = [ ]
    for n, ln in numbered:
        m = label_match (ln, modwords)
        if m:
            groups.append ((m, [ ]))
        elif groups:
            groups[-1][1].append ((n, ln))
    blocks = [ ]
    for m, body in groups:
        tname = m['type']
        if tname == "fileinfo":
            continue
        if tname in blktypes:
            btype = blktypes.index (tname)
        else:
            mt = re.fullmatch (r"\((\d+)\)", tname)
            if not mt:
                raise ValueError ("unknown block type " + tname)
            btype = int (mt[1])
        name = tocodes (m['name'])[:10]
        partial = m['out'] is not None
        # Keep the date from the label: the year field is offset from 1973
        yr = int (m['yy']) % 100
        mo, dy, hr, mn = (int (m[k]) for k in ('mo', 'dy', 'hr', 'mn'))
        date = (((yr - 73) % 100) << 47) | (mo << 43) | (dy << 38) | \
               (hr << 33) | (mn << 27)
        if btype in TEXTBLK:
            # Text blocks are read one at a time.  A block with no text
            # gets one deleted line, which reads back as nothing, so the
            # label is still written and the block is still there.
            items = [ srcline (ln, modwords, n) for n, ln in body ]
            for ch in (textwords (items, BLKLTH) or [ [ 1 << 17 | 1 ] ]):
                blocks.append ((name, btype, partial, ch, date, 1))
        else:
            # Non-text blocks are read as a group: the first block of
            # the group carries the block count, the others carry zero
            # (as in the common blocks of pf.c), and the group gets one
            # label line on read.  The dump lines have no modwords.
            words = dumpwords ([ srcline (ln, modwords, n)[1] for n, ln in body ])
            chunks = [ words[i:i + BLKLTH] for i in range (0, len (words), BLKLTH) ]
            for j, ch in enumerate (chunks):
                blocks.append ((name, btype, partial, ch, date,
                                len (chunks) if j == 0 else 0))
    return blocks

infotab = (
     (  "file name -------- ", -4, 10),
     ("\nfile type -------- ", -3, 9),
     ("\npack name -------- ", None, 10),
     ("\naccount ---------- ", 36, 7),
     ("\nupdate level ----- ", 49, 10, fmtnum),
     ("\ncreated ----------", 0, 9),
     ("\nlast edited ------", 1, 9),
     ("", 23, 10),
     ("\n         by ------ ", 24, 18),
     (" of ", 26, 8),
     ("\n         at ------ ", 25, 10, wtostat),
     ("\nchange code ------ ", 2, 10, codewd),
     ("\ninspect code ----- ", 3, 10, codewd),
     ("\ncommon code ------ ", 27, 10, codewd, TUTOR),
     ("\nfile access code - ", 27, 10, codewd, COMPASS),
     ("\ndata file -------- ", 27, 10, wtostr, GROUP),
     ("\n-use- code ------- ", 28, 10, codewd, TUTOR),
     ("\nrouter lesson ---- ", 28, 10, wtostr, GROUP),
     ("\n-jumpout- code --- ", 29, 10, codewd, TUTOR),
     ("\ninstructor file -- ", 29, 10, wtostr, GROUP),
     ("\n-attach- code ---- ", 41, 10, codewd, TUTOR),
     ("\nsystem access ---- ", 34, 10, sysacc),
     ("\n-use-d lesson ---- ", 35, 10, showuse, TUTOR),
     ("\nsubmit block ----- ", 35, 10, wtostr, COMPASS),
     ("\ncharset lesson --- ", 30, 10, wtostr, SOURCE),
     ("\ncharset block ---- ", 31, 10, wtostr, SOURCE),
     ("\ntemplate record -- ", 31, 18, wtostr, GROUP),
     ("\nmicro lesson ----- ", 32, 10, wtostr, SOURCE),
     ("\nmicro block ------ ", 33, 10, wtostr, SOURCE),
     ("\nnotes file ------- ", 38, 10, wtostr, TUTOR),
     ("\nprocessor -------- ", 44, 10, wtostr, SOURCE),
     ("\neditor ----------- ", 48, 10, wtostr, SOURCE),
     ("\nauthor name ------ ", 4, 30),
     ("\nauthor dept. ----- ", 7, 20),
     ("\nauthor phone ----- ", 9, 20),
     ("\nsubject ---------- ", 11, 20),
     ("\naudience --------- ", 13, 20),
     ("\ndescription ------ ", 15, 80)
)

class octint (int):
    def __new__ (cls, val):
        v = int (val, 8)
        if 0 < v <= 0o377777:
            return int.__new__ (cls, v)
        raise ValueError ("Value {} is out of range".format (val))
    
pfparser = argparse.ArgumentParser ()
pfparser.add_argument ("pack", help = "File name of pack container file")
pfparser.add_argument ("file", nargs = "*", help = "PLATO file to read")
pfparser.add_argument ("--model", default = "di",
                       help = "Drive model")
pfparser.add_argument ("--tar-file", "-t", metavar = "T",
                       help = "Tar archive containing pack container file")
pfparser.add_argument ("-o", "--output", metavar = "O",
                       help = """Output file or directory.  Default is
                                 current directory for file copy, output
                                 to terminal (stdout) for other commands""")
pfparser.add_argument ("-p", "--pipe", action = "store_true", default = False,
                       help = "Send file output to stdout")
pfparser.add_argument ("--unpacked", action = "store_true", default = False,
                       help = "Unpacked (old style) container file")
pfparser.add_argument ("-l", "--list", action = "store_true",
                       default = False, help = "List the file names")
pfparser.add_argument ("-i", "--info", action = "store_true",
                       default = False, help = "Show pack information")
pfparser.add_argument ("-v", "--verbose", action = "store_true",
                       default = False, help = "Display more details")
pfparser.add_argument ("-m", "--modwords",
                       action = "store_true", default = False,
                       help = "Show modwords in text output; with --write, "
                              "the local files have modword prefixes")
pfparser.add_argument ("-D", "--deleted",
                       action = "store_true", default = False,
                       help = "Include deleted lines (implies --modwords)")
pfparser.add_argument ("-F", "--flaw-map",
                       action = "store_true", default = False,
                       help = "Pack has a flaw map")
pfparser.add_argument ("-M", "--master-file", action = "store_true",
                       default = False,
                       help = "Pack is a masterfile (no flaw map, 480 byte "
                              "sectors), as pf.c -m")
pfparser.add_argument ("--nos-file", metavar = "NF", dest = "nos_file",
                       help = "Name of master file on the NOS pack. "
                              "Use '*' to print NOS file catalog.")
pfparser.add_argument ("-U", "--user-index", metavar = "UI",
                       default = 0o377773, type = octint,
                       help = "User index of master file on the NOS pack")
pfparser.add_argument ("--dates", action = "store_true", default = False,
                       help = "Preserve file modify date")
pfparser.add_argument ("-w", "--write", action = "store_true", default = False,
                       help = "Write local files into PLATO files of the same "
                              "name (the file arguments are local files)")
# Block mode and image mode are alternatives
mode = pfparser.add_mutually_exclusive_group ()
mode.add_argument ("-B", "--block", metavar = "NAME", default = None,
                   help = "Block read or write: the block name (with "
                          "--block-type)")
mode.add_argument ("-I", "--image", action = "store_true", default = False,
                   help = "Image (binary) mode: read or write the file's "
                          "blocks in physical block order")
pfparser.add_argument ("--block-type", metavar = "TYPE", type = parse_btype,
                       default = 0,
                       help = "Block type name or number for --block (default "
                              "source)")
# The last edit fields are either set or left alone
lastedit = pfparser.add_mutually_exclusive_group ()
lastedit.add_argument ("--last-edit", metavar = "USER/GROUP", type = parse_last_edit,
                       default = None,
                       help = "Last editor name and group to record in the "
                              "file (default *pf*/*pf*)")
lastedit.add_argument ("--no-last-edit", action = "store_true", default = False,
                       help = "Do not change the last editor or the file "
                              "modify date when writing")
pfparser.add_argument ("-n", "--name", metavar = "N",
                       help = "PLATO file name to write, for a single local file "
                              "(default is the local file name)")


def main ():
    p = pfparser.parse_args ()
    if p.write:
        pack = Pack (p, writable = True)
        failed = pack.dowrite (p)
        pack.pack.close ()
        if failed:
            sys.exit (1)
        return
    pack = Pack (p)
    if p.file:
        pack.doread (p)
    elif p.list:
        pack.dolist (p)
    elif p.info:
        pack.doinfo (p)

if __name__ == "__main__":
    main ()
    
