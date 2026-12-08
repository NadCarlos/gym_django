/* CVE-2026-137992: duplicate non-ID declarations must not grow defaultAtts.
 * Exercise the public allocator API instead of relying on a timing threshold.
 */
#include <expat.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t largest;
static void *tracked_malloc(size_t size) {
    if (size > largest) largest = size;
    return malloc(size);
}
static void *tracked_realloc(void *pointer, size_t size) {
    if (size > largest) largest = size;
    return realloc(pointer, size);
}
static void parse(XML_Parser parser, const char *text, int final) {
    if (XML_Parse(parser, text, (int)strlen(text), final) != XML_STATUS_OK) {
        fprintf(stderr, "Expat regression parse failed: %s\n",
                XML_ErrorString(XML_GetErrorCode(parser)));
        exit(2);
    }
}
static size_t peak(unsigned repetitions, const char *declaration) {
    XML_Memory_Handling_Suite memory = {tracked_malloc, tracked_realloc, free};
    largest = 0;
    XML_Parser parser = XML_ParserCreate_MM(NULL, &memory, NULL);
    if (!parser) exit(2);
    parse(parser, "<!DOCTYPE root [", 0);
    for (unsigned i = 0; i < repetitions; ++i) parse(parser, declaration, 0);
    parse(parser, "]><root/>", 1);
    XML_ParserFree(parser);
    return largest;
}
int main(void) {
    const char *declarations[] = {
        "<!ATTLIST root name CDATA #IMPLIED>",
        "<!ATTLIST root name CDATA #REQUIRED>"
    };
    for (unsigned i = 0; i < 2; ++i) {
        size_t small = peak(8, declarations[i]);
        size_t large = peak(2048, declarations[i]);
        if (large > 2 * small) {
            fprintf(stderr, "CVE-2026-137992: duplicate declaration allocation grew %zu -> %zu\n",
                    small, large);
            return 1;
        }
    }
    puts("PASS CVE-2026-137992: duplicate IMPLIED/REQUIRED declarations stay bounded");
    return 0;
}
