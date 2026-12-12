.text
.globl thor_guest_probe_v1
.type thor_guest_probe_v1,@function
thor_guest_probe_v1:
    sub $8, %rsp
    call thor_guest_probe_host_sum_v1@PLT
    add $8, %rsp
    mov probe_pointer(%rip), %rcx
    add (%rcx), %rax
    ret
.size thor_guest_probe_v1, .-thor_guest_probe_v1
.section .rodata
.p2align 3
probe_constant:
    .quad 0x1234
.section .data
.p2align 3
probe_pointer:
    .quad probe_constant
.section .note.GNU-stack,"",@progbits
