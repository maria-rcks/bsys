# usage: python3 build/small.py FOLDER     Blood's LLVM files, before clang compiles them
# Blood asks for speed everywhere, and inlines 880 functions wherever they are called. Only what
# works through long texts and archives needs that; the rest runs a few times and should be small:
# what isn't there needn't be read from a slow disk, and takes no memory.
import pathlib, re, sys
fast = re.compile(r'@"?blood\$(std\.(bytes|rt|simd|slice|num|mem|bits|compress|crypto|text\.find|text\.utf|sort)|xz|bsys_bsys\.(search|scan|find_|lines|Match|glob|md5|read_part|index))')
n = 0
for p in pathlib.Path(sys.argv[1]).glob("*.ll"):
    out = []
    for l in p.read_text().split("\n"):
        if l.startswith("define ") and not fast.search(l):
            head, _, words = l.rpartition(") ")
            words = re.sub(r"\balign 64 |\binlinehint ", "", words)
            if "nounwind {" not in words: words = words.replace("alwaysinline ", "")
            words, k = re.subn(r"(#\d+|nounwind)", r"minsize \1", words, count=1)
            n += k
            l = head + ") " + words
        out.append(l)
    p.write_text("\n".join(out))
if n < 1000: sys.exit("small.py: Blood's LLVM files look different now")
