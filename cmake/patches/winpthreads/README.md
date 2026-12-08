# winpthreads patch for Windows XP

`misc-xp-getticks.patch` changes `src/misc.c` in mingw-w64 winpthreads
(mingw-w64 v11.0.0, Fedora mingw-winpthreads 11.0.0-2 source) so that
`GetTickCount64` is looked up at run time. Without it the DLL imports
`GetTickCount64`, which Windows XP does not have, and pterm will not
start on XP.

The Windows XP kit ships the patched `libwinpthread-1.dll`. To rebuild:

    tar xjf mingw-w64-v11.0.0.tar.bz2
    cd mingw-w64-v11.0.0/mingw-w64-libraries/winpthreads
    patch -p1 < /path/to/misc-xp-getticks.patch
    mkdir ../../../../wp-build && cd ../../../../wp-build
    ../mingw-w64-v11.0.0/mingw-w64-libraries/winpthreads/configure \
        --host=i686-w64-mingw32 --enable-shared --disable-static
    make
