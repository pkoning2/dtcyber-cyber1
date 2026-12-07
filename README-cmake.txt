                 Building Pterm with CMake
                 =========================

This is an alternate build for pterm, alongside the Makefile build
(Makefile.wxpterm).  Both are maintained; the Makefiles are unchanged.
See README-build.txt for the prerequisites and background.

Prerequisites (all platforms)

  * CMake 3.21 or later
  * wxWidgets 3.0 or later (core, base and adv components)
  * SDL 3, or SDL 2 (see "SDL" below)
  * libsndfile
  * Python 3 (generates the help header)
  * gettext msgfmt, optional (builds the translation catalogs)

SDL

  pterm works with SDL 3 or SDL 2.  AUTO (the default) uses SDL 3 if it
  is installed and otherwise SDL 2.  To force one:

    cmake -DPTERM_SDL_VERSION=2 <src>      (or 3)

  On macOS an SDL framework in /Library/Frameworks is preferred, as the
  Makefile does (SDL3.xcframework, then SDL3.framework; likewise SDL2).
  Set -DPTERM_SDL_FRAMEWORK=OFF to use the CMake package or pkg-config
  instead.  Other platforms use the SDL CMake package or pkg-config.

Static build

  cmake -DPTERM_STATIC=ON <src>

  This links wxWidgets, SDL and libsndfile from their static libraries,
  for distribution kits that should not depend on those shared libraries.
  It needs the static builds installed:

    * wxWidgets: wx-config --static=yes must work (a wxWidgets built with
      --disable-shared).
    * SDL: the CMake package must provide the SDL3::SDL3-static (or
      SDL2::SDL2-static) target.  The macOS framework is not used.
    * libsndfile: libsndfile.a, plus the static archives of its
      dependencies (FLAC, Ogg, Vorbis, Opus, mpg123), as pkg-config
      --static reports them.  Static builds of those are not packaged for
      Fedora, so build them from source (see below).

  A static SDL is only useful if its own dependencies are not linked
  directly.  The Debian SDL3 static library links ALSA, PulseAudio,
  PipeWire, sndio and the Wayland/DRM stack, so the kit picks up all of
  them as dependencies.  Fedora's SDL2 static library loads its audio and
  display backends at run time instead.  To get the same on Debian, build
  SDL 3 from source with -DSDL_SHARED=OFF -DSDL_STATIC=ON and each
  backend set to -DSDL_<NAME>_SHARED=ON (ALSA, PULSEAUDIO, PIPEWIRE,
  SNDIO, X11, WAYLAND, LIBDECOR, LIBDRM, KMSDRM).  Install it under the
  same prefix as the other static libraries (--libdir=lib64).

  SDL 3.2.10 needs one local fix before it links into a static pterm.
  src/tray/unix/SDL_tray.c declares g_object_ref and g_object_ref_sink
  without static.  In a static link they replace GLib's functions, and
  pterm crashes at the first GTK call.  Add static to both declarations.

  Per platform:
    * MinGW-w64: the executable is fully static (-static), so the
      installer needs no runtime DLLs.  Pterm.exe imports only Windows
      system DLLs.  The link uses a linker group, because wx-config lists
      libjpeg before libtiff, which needs it.
    * Linux: wxWidgets, SDL, libsndfile and its dependencies are linked
      with -Bstatic.  libgcc and libstdc++ are static, but the C library,
      libm and GTK stay shared, as GTK loads modules at run time and
      glibc-static is not required.  Needs libstdc++-static (Fedora) for
      -static-libstdc++.  Users need GTK installed, which a Linux desktop
      has already.
    * macOS: the static libraries are linked, but libSystem and the
      C++ runtime stay dynamic.

  Static MinGW-w64 dependencies (Fedora 39 packages where they exist, the
  rest built from source with a cross toolchain file).  The same recipe
  works for i686, with mingw32-* packages and the i686-w64-mingw32 prefix
  /usr/i686-w64-mingw32/sys-root/mingw:

    * Fedora packages: mingw64-wxWidgets3-static (wxWidgets 3.0.4),
      mingw64-SDL2-static, mingw64-libpng-static,
      mingw64-libjpeg-turbo-static, mingw64-libtiff-static and
      mingw64-zlib-static.
    * Built from the same sources as the Linux builds, into the MinGW
      prefix /usr/x86_64-w64-mingw32/sys-root/mingw, with
      --host=x86_64-w64-mingw32 (autotools) or a CMake toolchain file
      setting CMAKE_SYSTEM_NAME=Windows and the mingw64 compilers:
      libogg, libvorbis, opus, flac (-DWITH_OGG=OFF), mpg123 (dummy
      audio), and libsndfile 1.1.0 with -DCMAKE_C_FLAGS=-DFLAC__NO_DLL.
      Without that define, the static libsndfile refers to FLAC's DLL
      import symbols.

  Configure pterm with the MinGW toolchain, PTERM_STATIC=ON, and
  -DwxWidgets_CONFIG_EXECUTABLE=<prefix>/bin/wx-config-3.0.  The toolchain
  file points pkg-config at the prefix's pkgconfig directory, so the
  libsndfile dependencies come from the MinGW .pc files.

  Building the Linux static dependencies on Fedora 39 (x86_64), into /usr/local:

    * wxWidgets 3.2.4: ../configure --prefix=/usr/local --disable-shared
      --with-gtk=3 --with-opengl --with-sdl --with-libmspack
      --enable-intl --disable-rpath --disable-glcanvasegl --enable-ipv6
    * libsndfile 1.1.0: cmake -DBUILD_SHARED_LIBS=OFF
      -DBUILD_PROGRAMS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF
    * libogg 1.3.5, opus 1.3.1, flac 1.4.3 (cmake, -DBUILD_SHARED_LIBS=OFF,
      flac with -DWITH_OGG=OFF, -DBUILD_PROGRAMS=OFF): install with
      -DCMAKE_INSTALL_LIBDIR=lib64.  Opus's tarball has no
      opus_buildtype.cmake, so build it with ./configure instead
      (--disable-shared --enable-static --disable-doc
      --disable-extra-programs).
    * libvorbis 1.3.7 (configure --disable-shared --enable-static,
      --libdir=/usr/local/lib64) and mpg123 1.31.3 (configure
      --disable-shared --enable-static --with-default-audio=dummy
      --disable-modules).

  Install with --prefix=/usr/local --libdir=/usr/local/lib64 so that
  pkg-config and CMake find the archives.  Set PKG_CONFIG_PATH to
  /usr/local/lib64/pkgconfig when building pterm.

  For XP, the winpthreads runtime (libwinpthread.a, also installed as
  libpthread.a) must not call GetTickCount64.  Fedora's build does, since
  it targets Vista and later.  Rebuild it from the mingw-winpthreads source
  with CFLAGS="-D_WIN32_WINNT=0x0501 -DWINVER=0x0501".  The source then
  uses the QueryPerformanceCounter fallback.

  Tested on Fedora 39 (x86_64), as described above.  The x86_64 MinGW
  build runs under Wine, and a silent install of its NSIS kit works.  The
  i686 build with PTERM_WINXP runs under Wine and on Windows XP.  The
  default (shared) build is unchanged.

Build directories

Build outside the source tree.  CMake writes generated files
(wxversion.h, ptermhelp.h, message catalogs) into the build directory,
so the source tree stays clean.

  mkdir ../build-pterm && cd ../build-pterm
  cmake <path to this source tree>
  cmake --build .

CMakePresets.json has presets named macos, linux, windows-msvc and
mingw64-cross; "cmake --preset macos" and so on use them.

macOS

  cmake -DCMAKE_BUILD_TYPE=Release <src>
  cmake --build .
  # Pterm.app is in the build directory; it runs from there.

  To build for a specific architecture set CMAKE_OSX_ARCHITECTURES
  (for example "arm64;x86_64").  The default is the host architecture.
  wx-config is taken from the PATH; to pick a different wxWidgets set
  wxWidgets_CONFIG_EXECUTABLE=/path/to/wx-config.

Linux

  cmake -DCMAKE_BUILD_TYPE=Release <src>
  cmake --build .
  # Produces ./pterm

  Install the development packages for wxWidgets, SDL (3 or 2) and
  libsndfile first (for example wxGTK3-devel or libwxgtk3.x-dev,
  libsdl3-dev or libsdl2-dev, libsndfile-dev).

Windows, Visual Studio

  cmake -G "Visual Studio 17 2022" -A x64 <src>
  cmake --build . --config Release

  Point CMake at the wxWidgets, SDL and libsndfile installs with
  CMAKE_PREFIX_PATH or wxWidgets_ROOT_DIR.  The program is
  Release\Pterm.exe.  Runtime DLLs are found at install time; if one is
  not found, add its directory to PTERM_DLL_SEARCH_DIRS.

Windows, MinGW-w64 cross build (from Linux or macOS)

  Requires the x86_64-w64-mingw32 compilers and a Windows build of
  wxWidgets (built with --host=x86_64-w64-mingw32), plus SDL and
  libsndfile for the same target, all installed under one prefix.

  cmake -G Ninja \
        -DCMAKE_TOOLCHAIN_FILE=<src>/cmake/toolchains/mingw-w64-x86_64.cmake \
        -DMINGW_PREFIX=/path/to/mingw-prefix \
        -DwxWidgets_CONFIG_EXECUTABLE=/path/to/mingw-prefix/bin/x86_64-w64-mingw32-wx-config \
        -DCMAKE_BUILD_TYPE=Release <src>
  cmake --build .
  # Produces bin/Pterm.exe.  Copy the wxWidgets, SDL and libsndfile DLLs
  # next to it to run it under Wine or on Windows.

Windows code signing (two steps, for a signing key held elsewhere)

  Authenticode signing needs a code-signing certificate, which the
  signer holds.  The build does not sign.  The usual sequence is:

    1. Build, then send the unsigned Pterm.exe from the build tree to
       the signer and get the signed copy back.
    2. Reconfigure with PTERM_SIGNED_EXE set to the signed file, then
       package.  The install replaces the built Pterm.exe with the
       signed copy, so the ZIP and NSIS installer contain it.  The build
       tree keeps the unsigned program.
    3. Send the NSIS installer (the pterm-<version>-Windows-*.exe file)
       to the signer.  Its signature is applied after packaging, so the
       installer is not rebuilt.

    cmake -DPTERM_SIGNED_EXE=/path/to/Pterm-signed.exe .
    cmake --install . --prefix /path/to/staging    # or cpack -G NSIS;ZIP

  The DLLs next to Pterm.exe are not signed by this process.  Sign them
  as well if the signer's policy requires it.

  Windows XP (32-bit):
    cmake -G Ninja \
          -DCMAKE_TOOLCHAIN_FILE=<src>/cmake/toolchains/mingw-w64-x86_64.cmake \
          -DMINGW_ARCH=i686 \
          -DMINGW_PREFIX=/usr/i686-w64-mingw32/sys-root/mingw \
          -DwxWidgets_CONFIG_EXECUTABLE=<prefix>/bin/wx-config-3.0 \
          -DPTERM_STATIC=ON -DPTERM_WINXP=ON -DPTERM_SDL_VERSION=2 <src>

  MINGW_ARCH selects the target: x86_64 (the default) or i686.  The
  toolchain file is the same for both.  PTERM_WINXP sets the API level
  to Windows XP (_WIN32_WINNT=0x0501) and marks the image as OS and
  subsystem version 5.1.  It also builds pterm_winxp.c, which supplies
  wcscpy_s and wcscat_s: msvcrt.dll on XP does not export them, and the
  wxWidgets 3.0.4 static library calls them.  Check an XP build's imports
  with objdump -p; the XP-only APIs to watch for are GetTickCount64 and
  the Vista-era condition variable and SRW lock functions.

  The toolchain file restricts library and header search to MINGW_PREFIX
  and takes programs from the host.  DLLs are copied at install time from
  MINGW_PREFIX/bin and the compiler's runtime directories (objdump reads
  the imports; CMake's own resolver does not work for Windows programs
  from a non-Windows host).

  How the MinGW prefix was made (tested with mingw-w64 14 from Homebrew):
    libsndfile 1.2.2: cmake with the toolchain file, -DBUILD_SHARED_LIBS=ON,
      -DBUILD_PROGRAMS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF,
      -DENABLE_EXTERNAL_LIBS=OFF -DENABLE_MPEG=OFF,
      -DCMAKE_POLICY_VERSION_MINIMUM=3.5 (1.2.2 predates CMake 4)
    wxWidgets 3.2.8: ../configure --host=x86_64-w64-mingw32
      --prefix=<prefix> --enable-shared --disable-tests --without-subdirs
      --disable-webview --with-zlib=builtin --with-libpng=builtin
      --with-expat=builtin --with-libjpeg=builtin --with-libtiff=builtin
      (installs <prefix>/bin/wx-config; pass wxWidgets_CONFIG_EXECUTABLE)
    SDL3: unpack SDL3-devel-<ver>-mingw.tar.gz from libsdl.org and copy its
      x86_64-w64-mingw32 directory into the prefix.

Kits

PGP signatures (any platform)

  cmake -DPTERM_GPG_KEY=<key id or email> <src>
  cmake --build . ; cpack -G <generator>

  Each kit gets a detached, ASCII-armored signature (<kit>.asc).  The
  build also writes SHA256SUMS, covering all the kits, and signs it
  (SHA256SUMS.asc).  The key must be in the keyring of the user running
  the build; gpg prompts for its passphrase unless gpg-agent has it.
  Signing runs from cmake/PtermGpgSign.cmake.in, which CPack calls after
  each package.  Users verify with:
    gpg --verify <kit>.asc <kit>
    sha256sum -c SHA256SUMS

macOS (Makefile-style DMG)

  cmake --build . --target pterm-kit
  # -> pterm-<ver>.dmg

  Same layout as the Makefile's pterm-kit: a disk image holding
  pterm.pkg, which installs Pterm.app in /Applications.  The package is
  built with pkgbuild and productbuild from pterm-pkgbuild.plist and
  pterm-distribution.plist (the version is filled in), and the license
  is pterm-license.rtf.

  Or through CPack, which stages the install and then runs the same steps:
    cpack -G External                      -> pterm.pkg and pterm-<ver>.dmg

  Features not carried over from the Makefile: none in the kit itself.
  The CPack productbuild generator cannot use pterm-distribution.plist
  (it writes its own distribution with no package in it), so the kit
  runs pkgbuild and productbuild itself.  The DragNDrop DMG (cpack -G
  DragNDrop) is a plain drag-to-Applications image with no installer
  pages, no OS or architecture check, and no license page.

  Signing (optional).  Gatekeeper (spctl) accepts only Developer ID
  signatures, and notarized disk images.  Use these three identities:

    cmake -DPTERM_CODESIGN_IDENTITY="Developer ID Application: <name> (<team>)" \
          -DPTERM_INSTALLER_IDENTITY="Developer ID Installer: <name> (<team>)" \
          -DPTERM_NOTARY_PROFILE=<notarytool profile> <src>

  The app and its frameworks are signed inside out (no --deep), with the
  hardened runtime and a secure timestamp; the app is verified after
  signing.  pterm.pkg is signed by productbuild with the installer
  identity.  The DMG is signed, notarized with Apple (notarytool, needs
  the profile from "xcrun notarytool store-credentials"), and stapled.
  Notarization uploads the image to Apple, so it runs only when
  PTERM_NOTARY_PROFILE is set.

  "Paul Koning" in the Makefile is a self-signed certificate on this Mac
  (listed as not trusted), so a kit signed with it can never pass spctl.
  Development certificates ("Mac Developer", "Apple Development") are
  refused by Gatekeeper too; the build warns about identities that are
  not Developer ID.

  Without these settings nothing is signed.

Windows installer (NSIS)

  cmake --build . --config Release
  cmake --install . --prefix <staging dir>   (optional)
  cpack -G NSIS                              -> pterm-<ver>-Windows-*.exe
  cpack -G ZIP                               -> pterm-<ver>-Windows-*.zip

  The NSIS settings mirror pterm.iss (the Inno Setup script): the same
  AppId-based upgrade, license page, wizard artwork, Start menu entry,
  desktop shortcut option, "launch Pterm" option, README on the last page,
  and the .ppf/.trc/.mte file associations.  They are in
  cmake/CPackProjectConfig.cmake.  Program files are in bin\; documents
  are at the top of the install directory.

  Differences from Inno Setup: NSIS shows a Start Menu folder page, which
  Inno did not; and the desktop shortcut checkbox is CPack's built-in
  option, whose default is set by CPack.

  Needs NSIS (makensis) on the build machine.  Not yet run on Windows.

Linux packages

  cpack -G DEB ; cpack -G RPM            -> .deb and .rpm

  Needs dpkg-deb and rpmbuild.  Not yet run on Linux.

MinGW cross build

  cpack -G NSIS ; cpack -G ZIP           -> installer and zip (makensis runs
                                            on the build host; the DLLs come
                                            from MINGW_PREFIX/bin; objdump
                                            comes from the toolchain)

Source tarball

  cmake --build . --target pterm-source-tarball

  This writes pterm-<ver>.tar.bz2 to the build directory.  It holds the
  same files as the Makefile's pterm tarball, plus the CMake files, and
  it builds with either system.  The file list is in CMakeLists.txt
  (PTERM_TARBALL_FILES).

Notes

  * PTERM_WERROR (off by default) makes the dtnetsubs.c build fail on
    warnings, as the Makefile does.
  * Translations are built from nl/pterm.po with msgfmt; the .pot file is
    still maintained with the Makefile (make pterm.pot).
  * The version comes from ptermversion.h.  The git revision shown in the
    About box is taken from the checkout; a tarball build shows none.
