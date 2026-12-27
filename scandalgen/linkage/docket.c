/* POSIX client. No case data, generator or scoring code is linked into this binary. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static int send_request(int fd, const char *s, FILE *input) {
    size_t n = strlen(s);
    while (n > 0) {
        ssize_t k = write(fd, s, n);
        if (k <= 0) return -1;
        s += k;
        n -= (size_t)k;
    }
    if (write(fd, "\n", 1) != 1) return -1;
    char *response = NULL;
    size_t cap = 0;
    ssize_t count = getline(&response, &cap, input);
    int ok = count > 0 && fwrite(response, 1, (size_t)count, stdout) == (size_t)count;
    free(response);
    return ok && fflush(stdout) == 0 ? 0 : -1;
}

int main(int argc, char **argv) {
    const int batch = argc == 2 && !strcmp(argv[1], "stream");
#ifdef OPEN_WORLD
    if (!batch && !(argc == 2 && !strcmp(argv[1], "start")) &&
        !(argc == 3 && (!strcmp(argv[1], "lookup") || !strcmp(argv[1], "company") || !strcmp(argv[1], "index") ||
        !strcmp(argv[1], "document") || !strcmp(argv[1], "links") || !strcmp(argv[1], "search")))) {
        fputs("usage: ./docket start | lookup NAME | company NUMBER | index NUMBER | document ID | links ID | search TOKEN | stream\n", stderr);
#else
    if (!batch && !(argc == 2 && !strcmp(argv[1], "start")) &&
        !(argc == 3 && (!strcmp(argv[1], "book") || !strcmp(argv[1], "advice") ||
                        !strcmp(argv[1], "manifest") || !strcmp(argv[1], "confirm") ||
                        !strcmp(argv[1], "filing") || !strcmp(argv[1], "tray") || !strcmp(argv[1], "terms") || !strcmp(argv[1], "company")))) {
        fputs("usage: ./docket start | book DATE | advice DATE | tray DATE/NN | manifest DATE | confirm CODE | filing CODE | terms TOPIC | company NUMBER | stream\n", stderr);
#endif
        return 2;
    }
    struct sockaddr_un endpoint = {0};
    endpoint.sun_family = AF_UNIX;
    strcpy(endpoint.sun_path, "desk.sock");
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0 || connect(fd, (struct sockaddr *)&endpoint, sizeof(endpoint))) {
        perror("desk.sock");
        return 2;
    }
    FILE *input = fdopen(fd, "r");
    if (!input) return 2;
    int status = 0;
    if (batch) {
        char *line = NULL;
        size_t cap = 0;
        ssize_t n;
        while ((n = getline(&line, &cap, stdin)) > 0) {
            if (line[n-1] == '\n') line[--n] = 0;
            if (n && line[n-1] == '\r') line[--n] = 0;
            if (n > 128 || strlen(line) != (size_t)n) line[0] = 0;
            if (send_request(fd, line, input)) { status = 2; break; }
        }
        free(line);
    } else {
        char query[129];
        int n = snprintf(query, sizeof query, "%s%s%s", argv[1], argc == 3 ? " " : "",
                         argc == 3 ? argv[2] : "");
        if (n < 0 || n > 128 || strpbrk(query, "\r\n") || send_request(fd, query, input))
            status = 2;
    }
    fclose(input);
    return status;
}
