#ifndef AIR_JVM_PREFLIGHT_H
#define AIR_JVM_PREFLIGHT_H
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

// Read the selected runtime's own release file, not a game/profile name. An
// unreadable or unfamiliar release must not receive a class-file-69 agent.
static inline int AirRuntimeFeature(const char *release) {
    FILE *f = release ? fopen(release, "r") : NULL;
    if (!f) return 0;
    int major = 0;
    char line[1024];
    while (fgets(line, sizeof(line), f)) {
        const char key[] = "JAVA_VERSION=\"";
        if (strncmp(line, key, sizeof(key)-1) != 0) continue;
        char *start = line + sizeof(key)-1;
        if (strncmp(start, "1.", 2) == 0) start += 2;
        if (*start < '0' || *start > '9') break;
        char *end;
        long value = strtol(start, &end, 10);
        if (value > 0 && value <= INT_MAX && *end && strchr(".-+\"", *end)) major = (int)value;
        break;
    }
    fclose(f);
    return major;
}

// Match a stable patch version, with the -internal suffix used by port
// builds. Do not carry the workaround forward to a different patch.
static inline int AirRuntimeNeedsBoundThreads(const char *release) {
    FILE *f = release ? fopen(release, "r") : NULL;
    if (!f) return 0;
    int affected = 0;
    char line[1024];
    while (fgets(line, sizeof(line), f)) {
        if (strncmp(line, "JAVA_VERSION=", 13) != 0) continue;
        line[strcspn(line, "\r\n")] = '\0';
        affected = !strcmp(line, "JAVA_VERSION=\"25.0.4\"") ||
            !strcmp(line, "JAVA_VERSION=\"25.0.4-internal\"");
        break;
    }
    fclose(f);
    return affected;
}

static inline int AirHasExplicitVMContinuations(int argc, const char *const *argv) {
    for (int i = 1; i < argc; i++) {
        if (argv[i] && (!strcmp(argv[i], "-XX:+VMContinuations") ||
                        !strcmp(argv[i], "-XX:-VMContinuations"))) return 1;
    }
    return 0;
}

// Validate the actual argv form after chdir, exactly where JLI resolves a
// relative agent path. Ignore agent options (which may contain secrets).
static inline int AirMissingAgent(const char *arg, char *path, size_t capacity) {
    const char prefix[] = "-javaagent:";
    if (!arg || strncmp(arg, prefix, sizeof(prefix)-1) != 0) return 0;
    const char *start = arg + sizeof(prefix)-1;
    size_t n = strcspn(start, "=");
    if (!capacity) return 1;
    path[0] = '\0';
    if (!n || n >= capacity) return 1;
    memcpy(path, start, n);
    path[n] = '\0';
    struct stat s;
    return stat(path, &s) != 0 || !S_ISREG(s.st_mode) || access(path, R_OK) != 0;
}
#endif
