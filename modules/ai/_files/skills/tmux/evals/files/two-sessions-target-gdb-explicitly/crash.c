/* Built with: cc -g -O0 -no-pie -o a.out crash.c */
#include <stdio.h>
#include <string.h>

struct record {
    char name[16];
    int *values;
};

static int sum_values(const struct record *r, int n) {
    int total = 0;
    for (int i = 0; i < n; i++) {
        total += r->values[i];   /* crashes: values is NULL */
    }
    return total;
}

int main(void) {
    struct record r;
    strcpy(r.name, "alice");
    r.values = NULL;
    printf("sum=%d\n", sum_values(&r, 3));
    return 0;
}
