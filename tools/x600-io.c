/* SPDX-License-Identifier: MIT
 * Raw configuration dump/restore helper built on spmctrl's HID code.
 * Used by the GUI backend for settings the m8mouse CLI does not expose.
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "m8mouse.h"

static void print_dump(void) {
    const int size = device_mem_size();
    const unsigned char *mem = device_mem_raw();
    for (int i = 0; i < size; i++) {
        printf("%02X", mem[i]);
    }
    printf("\n");
}

static int read_hex_file(const char *path, unsigned char *out, int capacity, int *count) {
    FILE *file = fopen(path, "r");
    if (!file) {
        return -1;
    }
    int written = 0;
    int high = -1;
    int character;
    while ((character = fgetc(file)) != EOF) {
        int value;
        if (character >= '0' && character <= '9') {
            value = character - '0';
        } else if (character >= 'a' && character <= 'f') {
            value = character - 'a' + 10;
        } else if (character >= 'A' && character <= 'F') {
            value = character - 'A' + 10;
        } else {
            continue;
        }
        if (high < 0) {
            high = value;
        } else {
            if (written >= capacity) {
                fclose(file);
                return -2;
            }
            out[written++] = (unsigned char)((high << 4) | value);
            high = -1;
        }
    }
    fclose(file);
    if (high >= 0) {
        return -3;
    }
    *count = written;
    return 0;
}

int main(int argc, char *argv[]) {
    log_set_level(LOG_FATAL);
    const char *command = argc > 1 ? argv[1] : "dump";

    if (!strcmp(command, "dump") || !strcmp(command, "read")) {
        if (device_init()) {
            fprintf(stderr, "x600-io: device not found or no permission\n");
            return 1;
        }
        if (device_query()) {
            fprintf(stderr, "x600-io: could not read device configuration\n");
            device_shutdown();
            return 1;
        }
        print_dump();
        device_shutdown();
        return 0;
    }

    if (!strcmp(command, "load")) {
        if (argc < 3) {
            fprintf(stderr, "usage: x600-io load <hexfile>\n");
            return 2;
        }
        if (device_init()) {
            fprintf(stderr, "x600-io: device not found or no permission\n");
            return 1;
        }
        if (device_query()) {
            fprintf(stderr, "x600-io: could not read device configuration\n");
            device_shutdown();
            return 1;
        }

        const int size = device_mem_size();
        unsigned char *memory = device_mem_raw();
        int count = 0;
        const int status = read_hex_file(argv[2], memory, size, &count);
        if (status || count != size) {
            fprintf(stderr, "x600-io: expected %d bytes of hex, got %d (status %d)\n",
                    size, count, status);
            device_shutdown();
            return 2;
        }
        if (device_update()) {
            fprintf(stderr, "x600-io: could not upload configuration\n");
            device_shutdown();
            return 1;
        }
        if (device_query()) {
            fprintf(stderr, "x600-io: upload verification failed\n");
            device_shutdown();
            return 1;
        }
        print_dump();
        device_shutdown();
        return 0;
    }

    fprintf(stderr, "usage: x600-io [dump|load <hexfile>]\n");
    return 2;
}
