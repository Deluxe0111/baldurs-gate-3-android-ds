"""Verify the project-authored probe stays inside the loader's narrow ABI."""
import re
import subprocess
import sys

def inspect(path):
    return subprocess.check_output(["readelf", "-W", "-h", "-l", "-d", "-r", "--dyn-syms", path], text=True)

def validate(report):
    if not re.search(r"Class:\s+ELF64", report) or not re.search(r"Machine:\s+Advanced Micro Devices X86-64", report):
        raise ValueError("Expected x86-64 ELF64")
    if not re.search(r"Type:\s+DYN\b", report):
        raise ValueError("Expected shared ELF")
    if re.search(r"\((NEEDED|INIT|INIT_ARRAY|FINI|FINI_ARRAY|RELR|RELRSZ|REL|TEXTREL)\)", report):
        raise ValueError("Unexpected runtime dependency, constructor or relocation table")
    if re.search(r"^\s+(TLS|INTERP)\s", report, re.M):
        raise ValueError("Unexpected TLS or interpreter")
    types = set(re.findall(r"\bR_X86_64_[A-Z0-9_]+\b", report))
    if types != {"R_X86_64_RELATIVE", "R_X86_64_JUMP_SLOT"}:
        raise ValueError(f"Unexpected relocations: {types}")
    undefined = set(re.findall(r"\bUND[ \t]+(\S+)", report))
    if undefined != {"thor_guest_probe_host_sum_v1"}:
        raise ValueError(f"Unexpected imports: {undefined}")
    if not re.search(r"\bFUNC\s+GLOBAL\s+DEFAULT\s+\d+\s+thor_guest_probe_v1\b", report):
        raise ValueError("Missing exported entry")

if __name__ == "__main__":
    validate(inspect(sys.argv[1]))
    print("THOR_PROBE static ELF checks passed")
