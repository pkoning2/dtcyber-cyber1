#!/usr/bin/env python3

import sys
import re
from collections.abc import Iterable
import json

import wlist

# Module size: 3.5 x 3.5 x 0.875 inches

_re_phase = re.compile (r"t?(\d+)(b)?", re.I)

mods = dict ()

def S (slot):
    m2 = wlist._re_chslot.match (slot)
    x, row, col = m2.groups ()
    if col.startswith ('0'):
        col = col[1:]
    return "{}{}{}".format (cnum, row.upper (), col)

def TP (n):
    return "TP{}".format (n)

def T (phase, b):
    return "T{:0>2d}{}".format (phase % 100, "B" if b else "")

def wire_delay (l):
    return wlist.wire_delay (l, 20)

class Io:
    def __init__ (self, ipins, tps, outputs, keep):
        self.ipins = ipins
        self.keep = keep
        self.tps = tps
        self.outputs = outputs

    def adj (self, ipin):
        return 0

class Iohq (Io):
    def adj (self, ipin):
        if ipin == self.ipins[0]:
            return 0
        if verbose:
            print ("adjusting by 1 for", ipin, self.ipins)
        return 1

class Module:
    def __init__ (self, name, keep = True):
        self.pinset = set ()
        self.name = name
        self.keep = keep
        mods[name] = self
        self.ipins = dict ()
        self.tps = dict ()
        self.opins = dict ()
        self.chains = list ()

    def io (self, ipins, i2tp = None, tp = None, i2o = None, opins = None,
            keep = False, cls = Io, tps = (), outputs = None):
        if tps == () and tp:
            assert tp not in self.tps
            tps = ((tp, i2tp),)
        if not isinstance (ipins, Iterable):
            ipins = (ipins,)
        assert not (set (ipins) & self.pinset)
        self.pinset.update (ipins)
        if outputs is None:
            assert opins
            if not isinstance (opins, Iterable):
                opins = (opins,)
            outputs = ((opins, i2o),)
        for opins, i2o in outputs:
            assert not (set (opins) & self.pinset)
            self.pinset.update (opins)
        io = cls (ipins, tps, outputs, keep)
        self.chains.append (io)
        for ipin in ipins:
            self.ipins[ipin] = io
        for tp, i2tp in tps:
            self.tps[tp] = io
        for opins, i2o in outputs:
            for opin in opins:
                self.opins[opin] = io

class Ioinst:
    def __init__ (self, ipin, phase, b, parent, ioinfo):
        self.ipin = ipin
        self.phase = phase
        self.b = b
        self.parent = parent
        self.info = ioinfo
        self.isclock = False
        
class Minst:
    def __init__ (self, slot, name):
        self.slot = slot
        self.mtype = mods[name]
        self.ipins = dict ()

    def addin (self, ipin, phase, b):
        info = self.mtype.ipins[ipin]
        self.ipins[ipin] = Ioinst (ipin, phase, b, self, info)

# Primary clock tree modules
tc = Module ("tc", False)
tc.io ((3, 5), 0, 0, 3, (15, 7, 6, 4, 9, 11, 13, 1, 8, 10, 12, 2),
       tps = ((1, 1), (2, 2)))
tc.io ((14, 16), 0, 0, 3, (25, 23, 26, 24, 22, 20, 18, 28, 21, 19, 17, 27),
       tps = ((5, 1), (6, 2)))
hc = Module ("hc", False)
hc.io ((7, 5), 1, 1, 2, (2, 4, 6, 8, 9, 10, 11, 12, 13, 14))
hc.io ((23, 25), 1, 5, 2, (16, 17, 18, 19, 20, 21, 22, 24, 26, 28))
hq = Module ("hq", False)
hq.io (12, 2, 1, 2, (14,))
hq.io (10, outputs = ())
hq.io ((11, 16), 1, 2, 2, (2, 4, 6, 8), cls = Iohq)
hq.io ((18, 13), 1, 3, 2, (1, 3, 5, 7), cls = Iohq)
hq.io ((17, 15), 1, 5, 2, (22, 24, 26, 28), cls = Iohq)
hq.io ((20, 19), 1, 6, 2, (21, 23, 25, 27), cls = Iohq)
td = Module ("td", False)
td.io ((1, 3), 1, 1, 2, (6, 8, 10, 12, 14))
td.io ((2, 4), 1, 2, 2, (5, 7, 9, 11, 13))
td.io ((25, 27), 1, 5, 2, (16, 18, 20, 22, 24))
td.io ((26, 28), 1, 6, 2, (15, 17, 19, 21, 23))
tp = Module ("tp", False)
tp.io (1, 1, 1, 3, (11, 9, 7, 5, 3))
tp.io (14, 2, 3, 3, (2, 4, 6, 8, 10, 12))
tp.io ((13, 15), 1, 4, 3, (17, 19, 21, 23, 25))
tp.io ((27, 28), 2, 6, 3, (16, 18, 20, 22, 24, 26))
th = Module ("th", False)
th.io (1, 1, 1, 2, (14, 8, 7))
th.io (6, 1, 2, 2, (5, 9, 11, 13))
th.io (3, 1, 3, 2, (2, 12, 10, 4))
th.io (26, 1, 4, 2, (23, 19, 17, 27))
th.io (25, 1, 5, 2, (16, 18, 20, 24))
th.io (28, 1, 6, 2, (22, 21, 15))
ti = Module ("ti", False)
ti.io ((1, 3, 5, 7), 1, 1, 1, 13)
ti.io ((2, 4, 6, 8), 1, 2, 1, 9)
ti.io ((10, 12, 14), 1, 3, 1, 11)
ti.io ((15, 17, 19), 1, 4, 1, 16)
ti.io ((21, 23, 25, 27), 1, 5, 1, 18)
ti.io ((22, 24, 26, 28), 1, 6, 1, 20)
ca = Module ("ca", False)
ca.io ((12, 14, 16), 2, 1, 3, (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28))
cb = Module ("cb", False)
cb.io ((7, 8), tps = ((2, 1), (1, 2)), outputs = (((1, 2, 3, 4, 5, 6), 3),))
cb.io ((16, 14), tps = ((5, 1), (4, 2)), outputs = (((9, 10, 11, 12, 13, 15, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28), 3),))
# Additional modules that have inverter chains and at times
# may make up part of the clock tree
ac = Module ("ac")
ac.io (10, 0, 0, 2, (5, 7), True)
ac.io (14, 1, 5, 1, (18,))
ac.io (25, 2, 3, 2, (24, 26, 28))

ag = Module ("ag")
ag.io (12, 0, 0, 1, (15,), True)

ah = Module ("ah")
ah.io (10, 0, 0, 2, (15,), True)
ah.io (17, 2, 4, 2, (24,), True)

aj = Module ("aj")
aj.io (8, 0, 0, 2, (13, 15, 17, 19), True)

an = Module ("an")
an.io (13, outputs = (((11,), 1), ((17,19), 3)))

ap = Module ("ap")
ap.io (3, 0, 0, 1, (4,), True)
ap.io (11, 0, 0, 1, (9,), True)
ap.io (13, 0, 0, 1, (14,), True)

aq = Module ("aq")
aq.io (16, 0, 0, 1, (12,), True)

ar = Module ("ar")
ar.io (6, 0, 0, 2, (1,), True)

cc = Module ("cc")
cc.io (12, 1, 3, 3, (1, 2, 3, 4, 5, 7, 9, 11, 13, 14, 15, 16, 17, 18, 19, 21, 23, 25, 27))

cd = Module ("cd")
cd.io (12, 0, 0, 2, (6,), True)

ce = Module ("ce")
ce.io (4, 1, 3, 3, (9,), True)

cf = Module ("cf")
cf.io (25, 0, 0, 2, (24,), True)
cf.io (27, 0, 0, 2, (28,), True)

ci = Module ("ci")
ci.io (19, outputs = (((18,), 1), ((20, 22), 2)))
ci.io (23, outputs = (((26,), 1), ((21, 24), 2)))

cq = Module ("cq")
cq.io (7, 2, 1, 2, (1, 3, 5))
cq.io (16, 2, 5, 2, (13, 15, 17))
cq.io (22, 2, 6, 2, (24, 26, 28))

cu = Module ("cu")
cu.io (18, 0, 0, 1, (14,))

cx = Module ("cx", False)
cx.io (1, 1, 1, outputs = (((3, 6), 1), ((8, 10, 12, 14), 2)))
cx.io (2, 1, 2, outputs = (((4, 5), 1), ((7, 9, 11, 13), 2)))
cx.io (25, 1, 5, outputs = (((16, 27), 1), ((18, 20, 22, 24), 2)))
cx.io (26, 1, 6, outputs = (((15, 28), 1), ((17, 19, 21, 23), 2)))

cz = Module ("cz")
cz.io (3, 0, 0, 1, (1,))
cz.io (20, 0, 0, 1, (21,))
cz.io (22, 0, 0, 1, (23,))
cz.io (26, 0, 0, 1, (28,))

dy = Module ("dy")
dy.io (18, 1, 6, 2, (9, 19, 20), True)

fa = Module ("fa")
fa.io (11, 0, 0, 1, (10,), True)

fb = Module ("fb")
fb.io (27, 0, 0, 1, (26, 28))

fc = Module ("fc")
fc.io (1, 0, 0, 1, (2,), True)
fc.io (3, 0, 0, 1, (4,), True)
fc.io (7, 0, 0, 1, (8,), True)
fc.io (9, 0, 0, 1, (10,), True)
fc.io (13, 0, 0, 2, (11,), True)

fd = Module ("fd")
fd.io (9, 0, 0, 1, (15,), True)
fd.io (18, 0, 0, 1, (27,), True)

fe = Module ("fe")
fe.io (20, 0, 0, 2, (17,), True)

gd = Module ("gd")
gd.io (17, 1, 4, 1, (15,), True)
gd.io (22, 1, 5, 1, (24,), True)

ge = Module ("ge")
ge.io (9, 0, 0, 1, (15,), True)
ge.io (18, 0, 0, 1, (27,), True)

gi = Module ("gi")
gi.io (2, 0, 0, 2, (1,))
gi.io (3, 0, 0, 2, (4,))
gi.io (5, 0, 0, 2, (6,))
gi.io (7, 0, 0, 2, (8,))
gi.io (9, 2, 3, 2, (10,))
gi.io (11, 2, 2, 2, (12,))
gi.io (13, 2, 1, 2, (14,))
gi.io (16, 2, 6, 2, (15,))
gi.io (18, 2, 5, 2, (17,))
gi.io (20, 2, 4, 2, (19,))
gi.io (22, 0, 0, 2, (21,))
gi.io (24, 0, 0, 2, (23,))
gi.io (26, 0, 0, 2, (25,))
gi.io (27, 0, 0, 2, (28,))

hf = Module ("hf")
hf.io (1, 1, 1, 2, (10, 8, 5, 3, 9, 11, 12), True)
hf.io (16, 1, 5, 2, (21, 19, 17, 15, 26, 20, 18), True)
hf.io (28, 1, 3, 2, (27, 25, 24, 23, 2, 4, 7), True)

hg = Module ("hg")
hg.io (25, 0, 0, 1, (26,), True)

hh = Module ("hh")
hh.io (15, 0, 0, 1, (24,), True)

hj = Module ("hj")
hj.io (6, 0, 0, 1, (4,), True)
hj.io (8, 1, 5, 1, (9,), True)

hl = Module ("hl")
hl.io (18, 1, 4, outputs = (((16,), 1), ((15,), 2)))

hm = Module ("hm")
hm.io (16, 0, 0, 2, (26,), True)

hs = Module ("hs")
hs.io (2, 0, 0, 1, (5,), True)
hs.io (3, 0, 0, 1, (1,), True)
hs.io (22, 0, 0, 1, (23,), True)
hs.io (24, 0, 0, 1, (25,), True)
hs.io (27, 0, 0, 1, (28,), True)

hu = Module ("hu")
hu.io (2, 0, 0, 2, (1,), True)
hu.io (5, outputs = (((6,), 1), ((3,), 2)), keep = True)
hu.io (15, 2, 6, outputs = (((13,), 1), ((16,), 2)), keep = True)
hu.io (17, outputs = (((20,), 1), ((18,), 2)), keep = True)
hu.io (21, outputs = (((22,), 1), ((19,), 2)), keep = True)
hu.io (25, 0, 0, 2, (24,), True)
hu.io (27, 0, 0, 2, (26,), True)

hv = Module ("hv")
hv.io (12, 0, 0, 2, (10,), True)
hv.io (18, 0, 0, 1, (16,), True)
hv.io (19, 0, 0, 1, (11,), True)
hv.io (20, 0, 0, 1, (17,), True)

ia = Module ("ia")
ia.io (2, 0, 0, 1, (3,), True)

ib = Module ("ib")
ib.io (8, 0, 0, 2, (13, 15, 17, 19), True)

ic = Module ("ic")
ic.io (9, 0, 0, 1, (7,), True)

io = Module ("io")
io.io (9, 3, 3, 3, (11,), True)
io.io (19, 0, 0, 3, (13,), True)
io.io (20, 0, 0, 3, (18,), True)

iu = Module ("iu")
iu.io (2, 0, 0, 1, (4,), True)
iu.io (5, 0, 0, 1, (6,), True)
iu.io (8, 0, 0, 1, (7,), True)
iu.io (12, 1, 1, 1, (10,), True)
iu.io (14, 0, 0, 1, (16,), True)

iw = Module ("iw")
iw.io (7, 0, 0, 1, (6,), True)
iw.io (9, 0, 0, 1, (8,), True)
iw.io (11, 1, 1, 1, (10,), True)
iw.io (13, 0, 0, 1, (12,), True)
iw.io (18, 0, 0, 1, (19,), True)
iw.io (20, 0, 0, 1, (21,), True)
iw.io (22, 0, 0, 1, (23,), True)
iw.io (24, 0, 0, 1, (25,), True)

iy = Module ("iy")
iy.io (11, 0, 0, 1, (21,))
iy.io (12, 1, 3, 1, (14,))
iy.io (18, 1, 5, 1, (20,), True)
iy.io (19, 0, 0, 1, (17,), True)
iy.io (27, 0, 0, 2, (28,), True)

jc = Module ("jc")
jc.io (3, 0, 0, 1, (5,), True)
jc.io (13, 0, 0, 1, (4,), True)
jc.io (25, 0, 0, 1, (23,), True)

je = Module ("je")
je.io (1, 0, 0, 2, (6,))
je.io (20, 0, 0, 2, (21,))
je.io (25, 0, 0, 2, (26,))

jf = Module ("jf")
jf.io (2, 0, 0, 2, (1,))
jf.io (8, 2, 1, 2, (11,))
jf.io (27, 0, 0, 2, (28,))

jk = Module ("jk")
jk.io (5, 0, 0, 2, (8,), True)
jk.io (6, 0, 0, 1, (4,), True)
jk.io (23, 0, 0, 2, (14,), True)

jm = Module ("jm")
jm.io (4, 0, 0, 2, (7,), True)
jm.io (6, 0, 0, 2, (12,), True)
jm.io (8, 0, 0, 2, (3,), True)
jm.io (19, 1, 6, 2, (21, 25), True)
jm.io (22, 0, 0, 2, (15,), True)
jm.io (24, 0, 0, 2, (17,), True)
jm.io (26, 0, 0, 2, (23,), True)

jo = Module ("jo")
jo.io (2, 0, 0, 1, (4,))
jo.io (3, 0, 0, 1, (1,))
jo.io (5, 0, 0, 2, (6,), True)
jo.io (14, 0, 0, 2, (13,), True)
jo.io (24, 0, 0, 2, (23,), True)
jo.io (26, 0, 0, 1, (28,))
jo.io (27, 0, 0, 1, (25,))

jp = Module ("jp")
jp.io (3, 0, 0, 1, (1,), True)

jv = Module ("jv")
jv.io (21, 1, 6, 2, (22, 28))
jv.io (24, 1, 5, 2, (9, 15, 17, 19))

jx = Module ("jx")
jx.io (12, 1, 4, 2, (9,), True)

jy = Module ("jy")
jy.io (11, 1, 2, 1, (13,))

kb = Module ("kb")
kb.io (16, 0, 0, 1, (14,), True)

kc = Module ("kc")
kc.io (25, 0, 0, 2, (19,), True)

ko = Module ("ko")
ko.io (16, 0, 0, 1, (14,), True)

kp = Module ("kp")
kp.io (23, 0, 0, 1, (21,), True)
kp.io (24, 0, 0, 1, (26,), True)

kq = Module ("kq")
kq.io (2, 0, 0, 2, (1,), True)
kq.io (4, 0, 0, 1, (3,), True)
kq.io (6, 0, 0, 1, (5,), True)

ks = Module ("ks")
ks.io (7, 0, 0, 2, (8,), True)

kw = Module ("kw")
kw.io (4, 0, 0, 2, (1,), True)

ma = Module ("ma")
ma.io (13, 0, 0, 1, (6, 14), True)

mb = Module ("mb")
mb.io (2, 0, 0, 2, (1,), True)
mb.io (12, 0, 0, 2, (7,), True)
mb.io (17, 0, 0, 2, (19,), True)

mc = Module ("mc")
mc.io (1, 0, 0, 2, (11,), True)

me = Module ("me")
me.io (25, 0, 0, 1, (27,), True)

mi = Module ("mi")
mi.io (8, 0, 0, 1, (10,), True)
mi.io (17, 0, 0, 1, (16,), True)
mi.io (21, 0, 0, 1, (18,), True)
mi.io (25, 0, 0, 1, (20,), True)
mi.io (27, 0, 0, 1, (24, 26), True)

mm = Module ("mm")
mm.io (15, 1, 2, 2, (10, 14), True)
mm.io (27, outputs = (((23, 25), 1), ((28,), 2)))

mp = Module ("mp")
mp.io (26, 0, 0, 1, (28,))

mq = Module ("mq")
mq.io (16, 0, 0, 1, (18,), True)
mq.io (17, 0, 0, 1, (15,))

mu = Module ("mu")
mu.io (8, 1, 2, 2, (1, 2, 3, 4, 6))

mv = Module ("mv")
mv.io (3, 1, 3, 2, (2, 1, 4, 6, 8))

nc = Module ("nc")
nc.io (5, 0, 0, 1, (11,), True)

ng = Module ("ng")
ng.io (18, 0, 0, 2, (17,), True)
ng.io (28, 0, 0, 2, (27,), True)

nj = Module ("nj")
nj.io (16, 0, 0, 1, (18,), True)
nj.io (17, 0, 0, 1, (15,))

nk = Module ("nk")
nk.io (18, 0, 0, 2, (17,), True)
nk.io (28, 0, 0, 2, (27,), True)

nl = Module ("nl")
nl.io (16, 0, 0, 1, (18,), True)

nm = Module ("nm")
nm.io (13, 0, 0, 2, (16,), True)

no = Module ("no")
no.io (3, 0, 0, 2, (7,), True)
no.io (17, 0, 0, 1, (15,), True)
no.io (19, 0, 0, 2, (18, 23), True)

nq = Module ("nq")
nq.io (3, 0, 0, 1, (1,))

nr = Module ("nr")
nr.io (4, 0, 0, 1, (8,), True)

ns = Module ("ns")
ns.io (2, 0, 0, 2, (1,), True)

nt = Module ("nt")
nt.io (27, outputs = (((26,), 1), ((28,), 2)))

nw = Module ("nw")
nw.io (1, 0, 0, 1, (5,), True)
nw.io (8, 0, 0, 2, (4,), True)
nw.io (28, 0, 0, 2, (23,), True)

pq = Module ("pq")
pq.io (2, 0, 0, 1, (7,), True)
pq.io (4, 0, 0, 1, (9,), True)

qd = Module ("qd")
qd.io (21, 0, 0, 2, (10, 15, 16))

qe = Module ("qe")
qe.io (6, 1, 6, 2, (9, 14, 22))

qq = Module ("qq")
qq.io (20, 0, 0, 1, (22,), True)

qs = Module ("qs")
qs.io (10, 0, 0, 1, (11,), True)

rf = Module ("rf")
rf.io (6, 0, 0, 1, (2,))
rf.io (7, 0, 0, 1, (5,))
rf.io (16, 0, 0, 1, (18,))

rh = Module ("rh")
rh.io (23, 0, 0, 1, (22,), True)
rh.io (27, 0, 0, 1, (21,), True)

rj = Module ("rj")
rj.io (6, 0, 0, 1, (4,), True)
rj.io (12, 1, 2, 3, (5, 3, 2, 1, 15, 13, 16, 14, 24, 26, 27, 28))
rj.io (17, 0, 0, 1, (11,), True)
rj.io (23, 0, 0, 1, (25,), True)

rl = Module ("rl")
rl.io (2, 0, 0, 1, (4,), True)
rl.io (7, 0, 0, 1, (5,), True)
rl.io (27, 0, 0, 1, (28,), True)

ro = Module ("ro")
ro.io (7, 0, 0, 1, (5,), True)
ro.io (27, 0, 0, 1, (28,), True)

rq = Module ("rq")
rq.io (7, 0, 0, 1, (5,), True)
rq.io (27, 0, 0, 1, (28,), True)

rr = Module ("rr")
rr.io (9, 0, 0, 2, (16,), True)
rr.io (20, 0, 0, 2, (13,), True)

ru = Module ("ru")
ru.io (8, 0, 0, 1, (13,))
ru.io (18, 0, 0, 1, (22,))

sl = Module ("sl")
sl.io (13, 0, 0, 2, (9,), True)

tl = Module ("tl")
tl.io (8, 1, 1, 1, (12,))
tl.io (21, 1, 6, 1, (19,))
tl.io (22, 1, 5, 1, (14,))
tl.io (23, 0, 0, 1, (13,))
tl.io (24, 0, 0, 1, (16,))
tl.io (25, 0, 0, 1, (15,))
tl.io (26, 0, 0, 1, (18,))
tl.io (27, 0, 0, 1, (17,))
tl.io (28, 0, 0, 1, (20,))

to = Module ("to")
to.io (2, 0, 0, 2, (9, 11, 13))
to.io (3, 0, 0, 1, (1,))

tq = Module ("tq")
tq.io (2, 0, 0, 2, (1, 3))
tq.io (5, 0, 0, 2, (4, 6))
tq.io (7, 1, 3, 2, (8, 10))
tq.io (12, 1, 1, 2, (9, 11))
tq.io (13, 1, 2, 2, (14, 16))
tq.io (18, 1, 5, 2, (15, 17, 19))
tq.io (21, 1, 6, 2, (20, 22))
tq.io (24, 1, 4, 2, (23, 25))
tq.io (27, 0, 0, 2, (26, 28))

ts = Module ("ts")
ts.io (15, 1, 2, 2, (10, 14), True)
ts.io (27, outputs = (((23, 25), 1), ((28,), 2)))

tt = Module ("tt")
tt.io (15, 1, 2, 2, (10, 14), True)
tt.io (27, 0, 0, 1, (23, 25))

xi = Module ("xi")
xi.io (12, 0, 0, 2, (14,))
xi.io (19, 0, 0, 2, (17,))

def main ():
    global verbose, cnum
    if len (sys.argv) < 2:
        print (f"usage: {sys.argv[0]} jsonspec")
        sys.exit(1)
    with open (sys.argv[1], "rt") as f:
        j = json.loads (f.read ().lower ())
    verbose = wlist.verbose = j.get ("verbose", False)
    fn = j["input"]
    print ("reading", fn)
    header, text = wlist.readfile (fn)
    m = wlist._re_wmod.search (text)
    if m:
        # Looks like a chassis definition.  Pick up the chassis number.
        m2 = wlist._re_chslot.match (m.groupdict ()["slot"])
        if m2 and m2.group (1):
            cnum = int (m2.group (1))
        else:
            error ("Chassis number not found in {}", fn)
        ch = wlist.parse_chassis (cnum, text)
        chassis = { cnum : (header, ch) }
    # Now look for any corrections files, and apply whatever changes
    # those call for.
    for fn in j.get ("patch", []):
        print ("reading correction file", fn)
        header, text = wlist.readfile (fn)
        wlist.process_corr (header, text, chassis)

    result = list ()

    startslot, startpin, startphase = j["start"]
    startslot = slot = wlist.normslot (cnum, startslot)
    slotdata = ch[slot]
    pin = startpin
    phase = startphase
    # phase overrides (module and test point -> phase)
    ophases = j.get ("phase", { })
    ophases_used = set ()
    
    top = Minst (slot, slotdata.modtype)
    top.addin (pin, phase, 0)
    clocktree = { slot : top }

    print ("clock tree root module", top.mtype.name, "at", slot)
    more = True
    while more:
        more = False
        if verbose:
            print ("examining clock tree")
        # use "list" here because clocktree changes in the loop
        for m in list (clocktree.values ()):
            if verbose > 1:
                print ("looking at", m.slot)
            slotdata = ch[m.slot]
            slotpins = slotdata.pins
            # use "list" here because m.ipins changes in the loop
            for pnum, i in list (m.ipins.items ()):
                if verbose > 1:
                    print ("looking at", m.slot, "input pin", pnum)
                info = i.info
                complete = True
                for i2 in info.ipins:
                    if i2 not in m.ipins and slotpins[i2 - 1] is not None \
                      and slotpins[i2 - 1][1] != "x":
                        complete = False
                if complete and not i.isclock:
                    if verbose:
                        print ("complete", m.slot, pnum)
                    # This I/O is now recognized as a clock
                    i.isclock = True
                    if verbose > 1:
                        print (m.slot, "input pin", pnum, "is a clock")
                    # See if an earlier pin (in the Io input list order)
                    # has a clock input too
                    for i2 in info.ipins:
                        if i2 == pnum:
                            break
                        if slotpins[i2 - 1] is not None and slotpins[i2 - 1][1] != 'x':
                            pnum = None
                            break
                    if pnum is None:
                        continue
                    # See if there is a phase override
                    ph = None
                    if info.tps:
                        for tp, i2tp in info.tps:
                            phk = f"{m.slot}_tp{tp}"
                            if phk in ophases:
                                name = f"tp {tp}"
                                break
                    else:
                        phk = f"{m.slot}_p{info.ipins[0]}"
                        name = f"pin {info.ipins[0]}"
                        i2tp = 0
                    ph = ophases.get (phk, None)
                    if ph is not None:
                        ophases_used.add (phk)
                        i.phase = (ph - i2tp * 5) % 100
                        if verbose:
                            print ("slot", m.slot, name, "set phase", ph)
                    # Apply phase adjustment if needed
                    adj = 0
                    adj = info.adj (pnum)
                    if adj:
                        i.phase = (i.phase + 5 * adj) % 100
                        i.b = i.b ^ adj & 1
                    # Now process the outputs
                    for opins, i2o in info.outputs:
                        for o in opins:
                            if verbose > 1:
                                print ("for", m.slot, "input pin", pnum, "output pin", o)
                            dest = slotpins[o - 1]
                            if dest:
                                dslot, dpin, wlen = dest
                                dslot = wlist.normslot (cnum, dslot)
                                dslotdata = ch[dslot]
                                dpin = int (dpin)
                                wdelay = wire_delay (wlen) * 5
                                ophase = i.phase + i2o * 5 + wdelay
                                ob = i.b ^ (i2o & 1)
                                try:
                                    dmod = clocktree[dslot]
                                except KeyError:
                                    mt = dslotdata.modtype
                                    mod = mods.get (mt, None)
                                    if mod and dpin in mod.ipins:
                                        if verbose:
                                            print ("new tree module", mt, "at", dslot)
                                        dmod = clocktree[dslot] = Minst (dslot, mt)
                                        more = True
                                    else:
                                        if verbose > 1:
                                            print ("leaf connection to", mt, "at", dslot)
                                        continue
                                try:
                                    dio = dmod.ipins[dpin]
                                except KeyError:
                                    if dpin not in dmod.mtype.ipins:
                                        if verbose > 1:
                                            print ("leaf connection to", mt, "at", dslot)
                                        continue
                                    if verbose > 1:
                                        print ("new clock input", dpin, T (ophase, ob), "slot", dslot)
                                    more = True
                                    dmod.addin (dpin, ophase, ob)

    # At this point, "clocktree" is a dictionary containing all the modules
    # that participate in the clock distribution tree.  There are a couple
    # of cases:
    #
    # 1. Intermediate module: all outputs go to other modules in the tree.
    # 2. Leaf module: at least some outputs go to modules that are not
    #    clock tree modules.
    # a. Clock only modules: every section of this module is part of the
    #    clock tree.
    # b. Mixed modules: some sections of this module handle other (non-clock)
    #    signals.
    #
    # The way we handle these:
    # 1. Intermediate modules are ignored, since we are going to generate
    #    final clocks direct to the clock users.
    # 2. For leaf modules, we ask for the correct clock phase (since the
    #    calculation here is only approximate) and generate the correction
    #    line for that clock phase (adjusted for delays) for each output pin
    #    that doesn't go to another clock module.
    # a. Clock only modules are deleted.
    # b. In mixed modules, the inputs for clock sections are disconnected
    #    (which leaves that whole section unused since its outputs are no
    #    longer used).

    delmodules = list ()
    delinputs = list ()
    leafoutputs = list ()
    clockinputs = list ()
    for slot, m in sorted (clocktree.items ()):
        mi = m.mtype
        inputs = set ()
        clocksections = 0
        slotdata = ch[slot]
        slotpins = slotdata.pins
        # We want to visit each section of the module once.  We saw
        # individual inputs during the tree walk, which gives sections
        # multiple times for sections that have more than one input.  So
        # use the chain definitions (Io objects) from the module
        # definition instead.
        chains = sorted (mi.chains, key = lambda x : x.ipins[0])
        for cc in chains:
            for pnum in cc.ipins:
                if pnum in m.ipins:
                    break
            else:
                pnum = None
            if pnum in m.ipins:
                # Ok, this section is a clock section.
                i = m.ipins[pnum]
                if not i.isclock:
                    continue
                clocksections += 1
                # Remember the input pin numbers so we can disconnect
                # them, if we don't delete the whole module.
                inputs.update (m.ipins)
                # Find the leaf outputs (ones that connect to places that
                # are not part of the clock tree)
                outputs = list ()
                for opins, i2o in cc.outputs:
                    for o in opins:
                        dest = slotpins[o - 1]
                        if not dest:
                            continue
                        dslot, dpin, wlen = dest
                        dslot = wlist.normslot (cnum, dslot)
                        dpin = int (dpin)
                        if not wlen:
                            wlen = 0
                        try:
                            dmod = clocktree[dslot]
                            try:
                                dsec = dmod.ipins[dpin]
                                if dsec.isclock:
                                    continue
                            except KeyError:
                                pass
                        except KeyError:
                            pass
                        # If we get here, either the module isn't in the clock
                        # tree, or the particular section this wire goes to
                        # isn't.
                        outputs.append ((dslot, dpin, wlen, i2o))
                # We've walked through the outputs. See if there are any
                # leaf outputs.
                if outputs:
                    if 0:#tpnum:
                        c = "# {} {} {}".format (S (slot), TP (tpnum),
                                                 T (tpphase, tpb))
                    else:
                        c = "# {} P{} {}".format (S (slot), cc.ipins[0],
                                                 T (i.phase, i.b))
                    leafoutputs.append (c)
                    #print (c)
                    for dslot, dpin, wlen, i2o in outputs:
                        ophase = i.phase + i2o * 5
                        ob = i.b ^ (i2o & 1)
                        wldelay = wire_delay (wlen) * 5
                        c = "{}\t{}\t{}".format (S (dslot), dpin,
                                                 T (ophase + wldelay, ob))
                        leafoutputs.append (c)
                        #print (c)
        # Done with this module.  See if it is all clock
        if not mi.keep and clocksections == len (mi.chains):
            # Every section was clock, so delete this module
            delmodules.append ("{}\t--".format (S (slot)))
        else:
            # Disconnect the sections that are clock
            for i in inputs:
                if not mi.ipins[i].keep:
                    delinputs.append ("{}\t{}\t--".format (S (slot), i))
                else:
                    # Output the clock signal for this pin since it
                    # was suppressed earlier
                    ii = m.ipins[i]
                    c = f"{S (slot)}\t{i}\t{T (ii.phase, ii.b)}"
                    clockinputs.append (c)
                    if verbose:
                        print ("keeping clock input", S(slot), i)

    # Now write the output file
    print ("writing output to", j["output"])
    with open (j["output"], "wt") as f:
        print ("# Clock signals, replacing clock tree for chassis", cnum, file = f)
        print (f"# Tree root: slot {startslot} pin p{startpin} phase {startphase}", file = f)
        print ('\n'.join (leafoutputs), file = f)
        if clockinputs:
            print ("# Additional clock inputs", file = f)
            print ('\n'.join (clockinputs), file = f)
        if delmodules:
            print ("# Delete unused clock tree modules", file = f)
            print ('\n'.join (delmodules), file = f)
        if delinputs:
            print ("# Disconnect unused clock tree inputs", file = f)
            print ('\n'.join (delinputs), file = f)
    missed = sorted (ph for ph in ophases if ph not in ophases_used)
    if missed:
        print ("missed phase adjusts:", " ".join (missed))

if __name__ == "__main__":
    main ()
