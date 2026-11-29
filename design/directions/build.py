"""Write the three design-direction prototypes. Run: python3 design/directions/build.py, then serve design/directions/."""

from pathlib import Path

import a_quiet
import b_editorial
import c_index
import d_mix
from content import load

HERE = Path(__file__).resolve().parent

d = load()
for key, mod in (("a", a_quiet), ("b", b_editorial), ("c", c_index), ("d", d_mix)):
    out = HERE / key
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(mod.home(d))
    (out / "essay.html").write_text(mod.essay(d))
print("wrote", ", ".join(f"{k}/index.html {k}/essay.html" for k in "abcd"))
