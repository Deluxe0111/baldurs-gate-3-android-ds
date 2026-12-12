#!/usr/bin/env bash
# Native Linux reference ONLY; does not run the ARM64 JIT.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
clang --target=x86_64-linux-gnu -fuse-ld=lld -nostdlib -shared -fPIC \
    -Wl,--hash-style=sysv,-z,max-page-size=4096 \
    -o "$tmp/thor-probe.elf" "$root/guest_probe.S"
python3 "$root/check_guest_probe.py" "$tmp/thor-probe.elf"
cat > "$tmp/harness.c" <<'EOF'
#include <stdint.h>
#include <stdio.h>
#include <dlfcn.h>

uint64_t thor_guest_probe_host_sum_v1(uint64_t a, uint64_t b, uint64_t c,
                                     uint64_t d, uint64_t e, uint64_t f) {
    return a + b + c + d + e + f;
}

int main(void) {
    void *handle = dlopen("./thor-probe.elf", RTLD_NOW);
    if (!handle) {
        fprintf(stderr, "%s\n", dlerror());
        return 1;
    }
    uint64_t (*probe)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t)
        = dlsym(handle, "thor_guest_probe_v1");
    if (!probe) {
        fprintf(stderr, "%s\n", dlerror());
        dlclose(handle);
        return 2;
    }
    uint64_t result = probe(1, 2, 3, 4, 5, 6);
    printf("Native reference: 0x%llx (expected 0x1249)\n", (unsigned long long)result);
    dlclose(handle);
    return result != 0x1249;
}
EOF
cc -rdynamic "$tmp/harness.c" -ldl -o "$tmp/harness"
(cd "$tmp" && ./harness)
