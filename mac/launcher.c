/* Copyright © 2026 Mo3ty. All rights reserved. */
/* Starts the bundled Python inside this process, so macOS sees one app: K708, with its own icon and permissions. */
#include <dlfcn.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef __arm64__
#define CHIP "arm64"
#else
#define CHIP "x86_64"
#endif

int main(int argc, char **argv) {
    char raw[PATH_MAX], exe[PATH_MAX], root[PATH_MAX], lib[PATH_MAX + 64], home[PATH_MAX + 64], path[2 * PATH_MAX + 64], script[PATH_MAX + 64], plugins[PATH_MAX + 64];
    uint32_t size = sizeof raw;
    if (_NSGetExecutablePath(raw, &size) || !realpath(raw, exe)) return 1;
    strcpy(root, exe);
    for (int i = 0; i < 2; i++) *strrchr(root, '/') = 0;            /* .../Contents */
    snprintf(home, sizeof home, "%s/Resources/" CHIP "/python", root);
    snprintf(lib, sizeof lib, "%s/lib/libpython3.12.dylib", home);
    snprintf(path, sizeof path, "%s/Resources/" CHIP "/site:%s/Resources/both", root, root);
    snprintf(script, sizeof script, "%s/Resources/app/k708_mac.py", root);
    snprintf(plugins, sizeof plugins, "%s/Resources/both/PySide6/Qt/plugins", root);
    setenv("QT_PLUGIN_PATH", plugins, 1);
    setenv("PYTHONHOME", home, 1);
    setenv("PYTHONPATH", path, 1);
    setenv("PYTHONNOUSERSITE", "1", 1);
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);                      /* writing into the app would break its signature */
    setenv("K708_EXE", exe, 1);
    void *python = dlopen(lib, RTLD_NOW | RTLD_GLOBAL);
    int (*run)(int, char **) = python ? (int (*)(int, char **))dlsym(python, "Py_BytesMain") : NULL;
    if (!run) {
        fprintf(stderr, "K708: %s\n", dlerror());
        return 1;
    }
    char *args[4] = {exe, script, NULL, NULL};
    if (argc > 1 && !strcmp(argv[1], "--mic")) args[2] = argv[1];
    return run(args[2] ? 3 : 2, args);
}
