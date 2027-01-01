# usage: python3 build/small.py FOLDER [all]     Blood's LLVM files, before clang compiles them
# Blood asks for speed everywhere, and inlines 880 functions wherever they are called. Only what
# works through long texts and archives needs that; the rest runs a few times and should be small:
# what isn't there needn't be read from a slow disk, and takes no memory. With `all`, everything is made small.
import pathlib, re, sys
fast = re.compile(r'@"?blood\$(std\.(bytes|rt|simd|slice|num|mem|bits|compress|crypto|text\.find|text\.utf|sort)|xz|bsys_bsys\.(search|scan|find_|lines|Match|glob|md5|read_part|index))')
every = sys.argv[2:] == ["all"]
# Blood's runtime carries a profiler, a checker for locks and one for memory. Only a variable in the
# environment turns them on, and bsys has no such variables: the question whether they are on is answered here.
off = re.compile(r'(?m)^(define [^@\n]*(?:i1|i8|i64) @blood\$std\.rt\.(?:rt_prof_active|rt_prof_init_env|rt_prof_init_env_with|rt_prof_ensure_init_cold|rt_prof_try_late_init|rt_prof_record_alloc|rt_prof_record_site|rt_guard_alloc|blood_rt_profile_exit|rt_sanitize_flags|rt_sanitize_init|lockdep_maybe_on|lockdep_maybe_retire|lockdep_active_tls|lockdep_is_ready)\$[^\n]*\{)\n[\s\S]*?\n\}')
n = looks = asked = 0
for p in pathlib.Path(sys.argv[1]).glob("*.ll"):
    # The word of flags is the one that link.sh sets: no checker, and blocks that are malloc's.
    text, k = off.subn(lambda m: m[1] + "\n  ret " + re.search(r"(i1|i8|i64) @", m[1])[1] + (" 2684354560" if ".rt_sanitize_" in m[1] else " 0") + "\n}", p.read_text())
    asked += k
    out, small = [], False
    for l in text.split("\n"):
        if l.startswith("define "):
            small = every or not fast.search(l)
            head, _, words = l.rpartition(") ")
            if small:
                words = re.sub(r"\balign 64 |\binlinehint ", "", words)
                if "nounwind {" not in words: words = words.replace("alwaysinline ", "")
                words, k = re.subn(r"(#\d+|nounwind)", r"minsize \1", words, count=1)
                n += k
            else:
                # The linker moves what is said twice into functions of its own, but not out of these.
                words = re.sub(r"(#\d+|nounwind)", r'"nooutline" \1', words, count=1)
            l = head + ") " + words
        elif small:
            # The function that frees a text looks itself whether there is something to free.
            l, k = re.subn(r"br i1 %sdst_(\d+), label %sddn_\1, label %sdfr_\1(, !prof .*)?$", r"br label %sdfr_\1", l)
            looks += k
        out.append(l)
    p.write_text("\n".join(out))
if asked < 9 or not every and (n < 1000 or looks < 5000): sys.exit(f"small.py: Blood's LLVM files look different now ({n}, {looks}, {asked})")
