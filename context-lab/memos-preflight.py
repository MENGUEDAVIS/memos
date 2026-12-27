"""Run from the Memos checkout. Check the public CERN preview without a Context.dev request."""
import json
import subprocess
import tempfile
from pathlib import Path

package = Path("internal/linkmeta").resolve(strict=True)
with tempfile.TemporaryDirectory() as folder:
    source = Path(folder) / "preflight.go"
    source.write_text("""package linkmeta

import "testing"

func TestLivePreflight(t *testing.T) {
    m, err := NewHTMLMetaFetcher().Get(t.Context(), "https://info.cern.ch/hypertext/WWW/History.html")
    if err != nil {
        t.Fatal(err)
    }
    if m == nil || m.Title != "WWW Project History" || m.Description != "" {
        t.Fatal("expected the title-only CERN preview")
    }
}
""")
    overlay = Path(folder) / "overlay.json"
    overlay.write_text(json.dumps({"Replace": {str(package / "preflight_test.go"): str(source)}}))
    raise SystemExit(subprocess.call(["go", "test", "-count=1", "-overlay=" + str(overlay),
                                      "-run", "^TestLivePreflight$", "-v", "./internal/linkmeta"]))
