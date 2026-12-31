"""Build the no-install demo: the dashboard running the package in the browser.

Usage: python tools/build_demo.py [output-directory]
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cronheron.ui import PAGE  # noqa: E402

PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"

# Stands in for the server: same routes, answered by Python compiled to WebAssembly.
LOADER = """<script src="__CDN__pyodide.js"></script>
<script>
(() => {
  const ready = (async () => {
    const python = await loadPyodide({indexURL: "__CDN__"});
    await python.loadPackage("tzdata");
    const source = await fetch("cronheron.zip");
    if (!source.ok) throw new Error("could not load cronheron.zip");
    python.unpackArchive(await source.arrayBuffer(), "zip");
    return python.pyimport("cronheron.api").browser_call;
  })();
  window.cronheronApi = async (path, params, body) => {
    const call = await ready;
    const reply = JSON.parse(call(path, JSON.stringify(params || {}),
      body === undefined ? "" : JSON.stringify(body)));
    if (reply.error) throw new Error(reply.error);
    return reply.data;
  };
})();
</script>
""" .replace("__CDN__", PYODIDE)


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    page = PAGE.replace(' nonce="__NONCE__"', "")
    head = "<script>"
    if head not in page:
        raise SystemExit("the dashboard page has no script to hook into")
    page = page.replace(head, LOADER + head, 1)
    (out / "index.html").write_text(page, encoding="utf-8")
    with zipfile.ZipFile(out / "cronheron.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for module in sorted((ROOT / "cronheron").glob("*.py")):
            bundle.write(module, f"cronheron/{module.name}")


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
