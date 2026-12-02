/*--------------------------------------------------------------------------
**
**  Name: pterm_winxp.c
**
**  Description:
**      Windows XP support for the MinGW build (PTERM_WINXP).  The secure
**      string functions wcscpy_s and wcscat_s are not exported by the
**      msvcrt.dll that ships with XP, so an XP build cannot load them.  The
**      wxWidgets static libraries call them through their import slots.
**      This file defines those slots and points them at plain versions, so
**      the linker never creates the msvcrt imports.
**
**--------------------------------------------------------------------------*/

#include <stddef.h>

/* errno_t values used by the secure versions. */
#define PTERM_EINVAL 22
#define PTERM_ERANGE 34

static int pterm_wcscpy_s (wchar_t *dst, size_t size, const wchar_t *src)
{
    size_t i;

    if (dst == NULL || src == NULL || size == 0)
        return PTERM_EINVAL;
    for (i = 0; i < size; i++) {
        dst[i] = src[i];
        if (src[i] == 0)
            return 0;
    }
    dst[0] = 0;
    return PTERM_ERANGE;
}

static int pterm_wcscat_s (wchar_t *dst, size_t size, const wchar_t *src)
{
    size_t len = 0;

    if (dst == NULL || src == NULL)
        return PTERM_EINVAL;
    while (len < size && dst[len] != 0)
        len++;
    if (len == size)
        return PTERM_EINVAL;
    return pterm_wcscpy_s (dst + len, size - len, src);
}

/* The import slots that the wxWidgets objects reference.  The asm labels
   give the exact symbol names: plain C names would get an extra leading
   underscore on i386. */
void *pterm_imp_wcscpy_s __asm__ ("__imp__wcscpy_s") = (void *) pterm_wcscpy_s;
void *pterm_imp_wcscat_s __asm__ ("__imp__wcscat_s") = (void *) pterm_wcscat_s;
