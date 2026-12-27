// Sayhop.app: starts the agent as a child, so that macOS gives and shows the permissions under the name of Sayhop.
// It stays alive while the agent runs and passes on the order to stop.
#include <CoreFoundation/CoreFoundation.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;
static volatile pid_t child;

static void stop(int sig) { if (child > 0) kill(child, sig); }

static void in_home(char *out, size_t n, const char *rest) { snprintf(out, n, "%s/%s", getenv("HOME"), rest); }

int main(void) {
    char log[1024], dir[1024], pid_file[1100];
    in_home(log, sizeof log, "Library/Logs/Sayhop.log");
    in_home(dir, sizeof dir, "Library/Application Support/Sayhop");
    snprintf(pid_file, sizeof pid_file, "%s/pid", dir);
    mkdir(dir, 0700);
    int fd = open(log, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd >= 0) { dup2(fd, STDOUT_FILENO); dup2(fd, STDERR_FILENO); close(fd); }
    // programs opened from the Finder do not get the PATH of the shell
    setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", 1);
    setenv("SAYHOP_APP", "1", 1);
    if (chdir(SAYHOP_HOME "/agent")) { perror("chdir"); return 1; }

    struct sigaction on_stop = { .sa_handler = stop };
    sigaction(SIGTERM, &on_stop, NULL);
    sigaction(SIGINT, &on_stop, NULL);
    char *argv[] = { SAYHOP_HOME "/.venv/bin/python", "-u", "-m", "sayhop", NULL };
    pid_t pid;
    int e = posix_spawn(&pid, argv[0], NULL, NULL, argv, environ);
    if (e) { fprintf(stderr, "spawn: %s\n", strerror(e)); return 1; }
    child = pid;
    FILE *f = fopen(pid_file, "w");
    if (f) { fprintf(f, "%d", getpid()); fclose(f); }
    int status = 0;
    while (waitpid(pid, &status, 0) < 0) {} // a signal interrupts the wait
    unlink(pid_file);
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
