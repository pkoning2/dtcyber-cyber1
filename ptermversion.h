// Versions and related information for pterm, updated by setversion.py
#define FILEVER             6,1,0,0
#define PRODUCTVER          6,1,0,0
#define STRFILEVER          "6.1.0"
#define STRPRODUCTVER       "6.1.0"
#define STRFILEDESC         "PLATO Terminal Emulator"
#define STRPRODUCTNAME      "PLATO Terminal Emulator"
// The copyright is split into two lines because otherwise it runs off
// the edge of the About box, at least on Mac.
#define STRLEGALCOPYRIGHT   "Copyright \u00A9 2005-2026, Paul Koning,\nJoe Stanton, Dale Sinder"
// The CMake build generates wxversion.h into its build directory and
// selects it with the include path; the quoted form would find a stale
// copy left in the source tree by the Makefile build.
#if defined(PTERM_CMAKE_BUILD)
#include <wxversion.h>
#else
#include "wxversion.h"
#endif
