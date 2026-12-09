#include <Foundation/NSUserDefaults.h>

void fixmenu (void)
{
    [[NSUserDefaults standardUserDefaults] setBool:YES forKey:@"NSDisabledDictationMenuItem"];
    [[NSUserDefaults standardUserDefaults] setBool:YES forKey:@"NSDisabledCharacterPaletteMenuItem"];
}

#include <stdlib.h>
#include <string.h>
#include <AppKit/NSPasteboard.h>

/*
**  Text on the general pasteboard, as UTF-8, or NULL if there is none.
**  The caller frees the result.  wxWidgets' Cocoa clipboard does not see
**  text copied by other applications, so pterm's paste reads it here.
*/
char *ptermMacPasteboardText (void)
{
    char *result = NULL;

    @autoreleasepool
    {
        NSString *s = [[NSPasteboard generalPasteboard]
                          stringForType:NSPasteboardTypeString];
        if (s != nil)
        {
            const char *u = [s UTF8String];
            if (u != NULL)
            {
                result = strdup (u);
            }
        }
    }
    return result;
}

/* Non-zero if the general pasteboard holds text. */
int ptermMacPasteboardHasText (void)
{
    int result = 0;

    @autoreleasepool
    {
        result = [[NSPasteboard generalPasteboard]
                     availableTypeFromArray:[NSArray arrayWithObject:NSPasteboardTypeString]]
                 != nil;
    }
    return result;
}
