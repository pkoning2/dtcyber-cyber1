#define DEBUG 1
//-----------------------------------------------------------------------------
//
// CDC 6600 model
//
// Authors: Paul Koning, Dave Redell
//
// Based on the original design by Seymour Cray and his team
//
//-----------------------------------------------------------------------------
//
// This function is invoked from VHDL code for a memory bank when
// reset is asserted.  It is used to supply initial data.
//
// Initialization files (pp0.dat .. pp9.dat for PP memory, cp.dat for
// CP memory) contain lines of the form
//
//     address : data
//
// Address and data are octal.  Data may contain embedded spaces, which
// are ignored (the CP data is written as 4 groups of 5 octal digits).
// A '#' starts a comment, which may follow data on a line or stand
// alone.  Comment-only and empty lines are ignored.  Words not listed
// in the file are zero.
//
//-----------------------------------------------------------------------------

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "vhdl.h"

#ifdef DEBUG
#define DPRINTF printf
#if DEBUG > 1
#define DDPRINTF printf
#else
#define DDPRINTF(f...)
#endif
#else
#define DPRINTF(f...)
#endif

#define PPWORDS 4096
#define CPWORDS (4096 * 32)
#define CPDIGITS 20             // 60-bit CP word in octal

typedef unsigned short ppword;
typedef unsigned long long cpword;

ppword *ppdata[10];
cpword *cpdata;
int pplen[10];
int cplen;

void storebyte (int byte, membyte memp)
{
    int i;

    // Convert 8-bit integer to bit_vector
    for (i = 0; i < 8; i++)
    {
        if (byte & 0200)
        {
            memp[i] = one;
            //DDPRINTF ("1");
        }
        else
        {
            memp[i] = zero;
            //DDPRINTF ("0");
        }
        byte <<= 1;
    }
    //DDPRINTF ("\n");
}

int getbyte (membyte memp)
{
    int i, ret = 0, bit = 0200;

    // Convert bit_vector to 8-bit integer
    for (i = 0; i < 8; i++)
    {
        if (memp[i] == one)
            ret |= bit;
        bit >>= 1;
    }

    return ret;
}

// Parse one line of an initialization file.  Returns 1 if the line
// is an entry, 0 if it is blank or comment-only, -1 if malformed.
// On success *addr is the octal address and data receives the octal
// digits of the data field with embedded white space removed.
static int parseline (char *line, unsigned long *addr, char *data,
                      int datalen)
{
    char *hash, *colon, *end, *p;
    int n = 0;

    hash = strchr (line, '#');
    if (hash != NULL)
        *hash = '\0';

    p = line;
    while (isspace ((unsigned char) *p))
        p++;
    if (*p == '\0')
        return 0;

    colon = strchr (line, ':');
    if (colon == NULL)
        return -1;
    *colon = '\0';

    *addr = strtoul (line, &end, 8);
    if (end == line)
        return -1;
    while (isspace ((unsigned char) *end))
        end++;
    if (*end != '\0')
        return -1;

    for (p = colon + 1; *p != '\0'; p++)
    {
        if (isspace ((unsigned char) *p))
            continue;
        if (*p < '0' || *p > '7' || n >= datalen - 1)
            return -1;
        data[n++] = *p;
    }
    if (n == 0)
        return -1;
    data[n] = '\0';
    return 1;
}

// Load pp<pp>.dat into ppdata[pp].  Sets pplen[pp] to 1 + the highest
// address given, or -1 if the file does not exist.
static void loadpp (int pp)
{
    FILE *f;
    char fn[20], line[512], data[32];
    unsigned long addr;
    unsigned long long v;
    int r, lineno = 0;

    sprintf (fn, "pp%d.dat", pp);
    f = fopen (fn, "r");
    if (f == NULL)
    {
        DPRINTF ("no init data %s\n", fn);
        pplen[pp] = -1;
        return;
    }
    ppdata[pp] = calloc (PPWORDS, sizeof (ppword));
    if (ppdata[pp] == NULL)
    {
        perror ("calloc");
        exit (1);
    }
    pplen[pp] = 0;
    while (fgets (line, sizeof line, f) != NULL)
    {
        lineno++;
        r = parseline (line, &addr, data, sizeof data);
        if (r == 0)
            continue;
        v = strtoull (data, NULL, 8);
        if (r < 0 || addr >= PPWORDS || v > 0177777)
        {
            DPRINTF ("%s line %d: bad entry ignored\n", fn, lineno);
            continue;
        }
        ppdata[pp][addr] = (ppword) v;
        if (addr + 1 > (unsigned long) pplen[pp])
            pplen[pp] = addr + 1;
    }
    fclose (f);
}

// Load cp.dat into cpdata.  Sets cplen to 1 + the highest address
// given, or -1 if the file does not exist.
static void loadcp (void)
{
    FILE *f;
    char line[512], data[32];
    unsigned long addr;
    unsigned long long v;
    int r, lineno = 0;

    f = fopen ("cp.dat", "r");
    if (f == NULL)
    {
        DPRINTF ("no init data cp.dat\n");
        cplen = -1;
        return;
    }
    cpdata = calloc (CPWORDS, sizeof (cpword));
    if (cpdata == NULL)
    {
        perror ("calloc");
        exit (1);
    }
    cplen = 0;
    while (fgets (line, sizeof line, f) != NULL)
    {
        lineno++;
        r = parseline (line, &addr, data, sizeof data);
        if (r == 0)
            continue;
        v = strtoull (data, NULL, 8);
        if (r < 0 || addr >= CPWORDS || strlen (data) > CPDIGITS)
        {
            DPRINTF ("cp.dat line %d: bad entry ignored\n", lineno);
            continue;
        }
        cpdata[addr] = v;
        if (addr + 1 > (unsigned long) cplen)
            cplen = addr + 1;
    }
    fclose (f);
}

void meminit (int bnum, int offset, membyte memp)
{
    int i, pp, byte, bank;

    // bnum is (2 * pp number) + byte number for pp memory,
    // or 100 + (8 * bank) + byte number for cp memory.
    // byte number is 0..n from high to low (0..1 for pp, 0..7 for cp)

    if (bnum < 100)
    {
        pp = bnum / 2;
        byte = bnum % 2;
        DDPRINTF ("meminit pp %d byte %d\n", pp, byte);
        if (ppdata[pp] == NULL && pplen[pp] == 0)
        {
            loadpp (pp);
        }
        if (pplen[pp] >= 0)
        {
            if (offset < PPWORDS)
            {
                if (byte)
                {
                    storebyte (ppdata[pp][offset], memp);
                }
                else
                {
                    storebyte (ppdata[pp][offset] >> 8, memp);
                }
            }
        }
    }
    else
    {
        bnum -= 100;
        bank = bnum / 8;
        byte = bnum % 8;
        DDPRINTF ("meminit cp bank %d byte %d\n", bank, byte);
        if (cpdata == NULL && cplen == 0)
        {
            loadcp ();
        }
        if (cplen >= 0)
        {
            offset = offset * 32 + bank;
            if (offset < CPWORDS)
            {
                storebyte ((cpdata[offset] >> ((7 - byte) * 8)) & 0xff, memp);
            }
        }
    }
}


void memwrite (int bnum, int offset, membyte memp)
{
    int i, pp, byte, bank;
    char fn[20];
    FILE *f;
    static ppword p[10];
    static cpword c[32];
    cpword t;
    static int lastppoffset[10];
    static int lastcpoffset[32];

    // bnum is (2 * pp number) + byte number for pp memory,
    // or 100 + (8 * bank) + byte number for cp memory.
    // byte number is 0..n from high to low (0..1 for pp, 0..7 for cp)

    if (bnum < 100)
    {
        pp = bnum / 2;
        byte = bnum % 2;
        DDPRINTF ("memwrite pp %d byte %d\n", pp, byte);
        // PP memory is written bank 0 to 1
        if (byte == 0)
        {
            p[pp] = 0;
        }
        if (byte)
        {
            p[pp] |= getbyte (memp);
        }
        else
        {
            p[pp] |= getbyte (memp) << 8;
        }
        if (byte == 1)
        {
            DPRINTF ("pp%d write %04o: %04o\n", pp, offset, p[pp]);
        }
    }
    else
    {
        bnum -= 100;
        bank = bnum / 8;
        byte = bnum % 8;
        // CP memory is written bank 7 to 0
        if (byte == 7)
        {
            c[bank] = 0;
        }
        t = ((cpword) (getbyte (memp))) << ((7 - byte) * 8);
        DDPRINTF ("memwrite cp bank %d byte %d is %020llo\n", bank, byte, t);
        c[bank] |= t;
        if (byte == 0)
        {
            DPRINTF ("cp write %06o: %020llo\n",
                     bank + (offset * 32), c[bank]);
        }
    }
}


