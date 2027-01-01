// Run inside the game's Wine process. A small timer observes the Mods page
// heartbeat so that there is no downloader process during normal gameplay.
#include <crt_externs.h>
#include <dispatch/dispatch.h>
#include <dlfcn.h>
#include <limits.h>
#include <fcntl.h>
#include <spawn.h>
#include <mach/machine.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static char marker[PATH_MAX], script[PATH_MAX];
static dispatch_source_t timer;
static pid_t child;

static void check_menu(void *unused) {
    (void)unused;
    static time_t retry;
    if (child > 0) {
        int status = 0;
        if (waitpid(child, &status, WNOHANG) == 0) return;
        if (status) retry = time(NULL) + 5;
    }
    child = 0;
    struct stat info;
    if (time(NULL) < retry || lstat(marker, &info) || !S_ISREG(info.st_mode) ||
        difftime(time(NULL), info.st_mtime) > 1) return;

    char home[PATH_MAX + 5], user[256];
    snprintf(home, sizeof home, "HOME=%s", getenv("HOME"));
    snprintf(user, sizeof user, "USER=%s", getenv("USER"));
    char *env[] = { home, user, "PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", NULL };
    char *args[] = { "/usr/bin/python3", "-I", "-B", script, NULL };
    posix_spawn_file_actions_t io;
    posix_spawn_file_actions_init(&io);
    posix_spawn_file_actions_addopen(&io, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_addopen(&io, 1, "/dev/null", O_WRONLY, 0);
    char log[PATH_MAX];
    snprintf(log, sizeof log, "%s/Library/Logs/ZERO Sievert Workshop.log", getenv("HOME"));
    posix_spawn_file_actions_addopen(&io, 2, log, O_WRONLY | O_APPEND | O_CREAT | O_NOFOLLOW, 0600);
    // Wine is translated on Apple Silicon. Apple's Python shim needs native xcrun.
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    cpu_type_t preferred[] = { CPU_TYPE_ARM64, CPU_TYPE_X86_64 };
    size_t count;
    posix_spawnattr_setbinpref_np(&attr, 2, preferred, &count);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_CLOEXEC_DEFAULT);
    if (posix_spawn(&child, args[0], &io, &attr, args, env)) retry = time(NULL) + 5;
    posix_spawnattr_destroy(&attr);
    posix_spawn_file_actions_destroy(&io);
}

__attribute__((constructor)) static void start_observer(void) {
    int game = 0;
    for (int i = 0; i < *_NSGetArgc(); ++i) {
        const char *arg = (*_NSGetArgv())[i];
        if (strcasestr(arg, "ZERO Sievert.exe")) game = 1;
        if (!strcmp(arg, "start") || strcasestr(arg, "start.exe")) return;
    }
    if (!game || !getenv("HOME") || !getenv("USER")) return;
    Dl_info info;
    char path[PATH_MAX];
    if (!dladdr((void *)start_observer, &info) || !realpath(info.dli_fname, path)) return;
    *strrchr(path, '/') = 0;
    *strrchr(path, '/') = 0;
    snprintf(marker, sizeof marker, "%s/SharedSupport/prefix/drive_c/users/Sikarugir/AppData/Local/ZERO_Sievert/zs_menu.txt", path);
    snprintf(script, sizeof script, "%s/Resources/Workshop/worker.py", path);
    timer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0,
        dispatch_queue_create("local.zerosievert.workshop", DISPATCH_QUEUE_SERIAL));
    dispatch_source_set_event_handler_f(timer, check_menu);
    dispatch_source_set_timer(timer, DISPATCH_TIME_NOW, NSEC_PER_SEC / 2, NSEC_PER_SEC / 10);
    dispatch_resume(timer);
}
