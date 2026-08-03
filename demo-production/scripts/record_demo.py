"""
Deterministic Playwright recording of the Spread of Hours Analyzer demo.

Records one continuous 1920x1080 session against the LOCAL app, driving it
with a synthetic cursor so the viewer always knows where to look. Scene
boundaries are written to scenes.json (seconds from recording start) so the
assembler can cut dead time out precisely instead of guessing.

Usage:  python record_demo.py <out_dir> [url]
"""
import json
import re
import os
import sys
import time
from playwright.sync_api import sync_playwright

URL = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8501"
OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(os.path.dirname(HERE), "assets", "demo_timesheet.xlsx")

W, H = 1920, 1080

CURSOR_JS = r"""
(() => {
  if (window.__cur) return;
  const c = document.createElement('div');
  c.id = '__democursor';
  c.style.cssText = [
    'position:fixed','z-index:2147483647','left:0','top:0','width:26px','height:26px',
    'pointer-events:none','transition:transform 0s','will-change:transform',
    'background-image:url("data:image/svg+xml;utf8,' +
      encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="26" height="26" viewBox="0 0 26 26">' +
      '<path d="M5 2 L5 20 L10 15.5 L13.2 22.5 L16.6 21 L13.4 14.2 L20 14 Z" fill="%23111827" stroke="%23ffffff" stroke-width="1.6" stroke-linejoin="round"/></svg>') + '")',
    'background-size:contain','background-repeat:no-repeat',
    'filter:drop-shadow(0 2px 4px rgba(0,0,0,.35))'
  ].join(';');
  document.body.appendChild(c);
  window.__cur = c;
  window.__curPos = {x: 960, y: 540};
  c.style.transform = 'translate(960px,540px)';

  window.__moveCursor = (x, y, ms) => new Promise(res => {
    const s = window.__curPos, t0 = performance.now();
    const step = (now) => {
      const p = Math.min(1, (now - t0) / ms);
      // easeInOutCubic - reads as an intentional hand movement, not a jump
      const e = p < 0.5 ? 4*p*p*p : 1 - Math.pow(-2*p + 2, 3) / 2;
      const cx = s.x + (x - s.x) * e, cy = s.y + (y - s.y) * e;
      window.__cur.style.transform = `translate(${cx}px,${cy}px)`;
      if (p < 1) requestAnimationFrame(step);
      else { window.__curPos = {x, y}; res(); }
    };
    requestAnimationFrame(step);
  });

  window.__ripple = (x, y) => {
    const r = document.createElement('div');
    r.style.cssText = [
      'position:fixed','z-index:2147483646','left:'+(x-22)+'px','top:'+(y-22)+'px',
      'width:44px','height:44px','border-radius:50%','pointer-events:none',
      'border:2px solid rgba(37,99,235,.9)','background:rgba(37,99,235,.18)',
      'transform:scale(.35)','opacity:1','transition:transform .45s ease-out,opacity .45s ease-out'
    ].join(';');
    document.body.appendChild(r);
    requestAnimationFrame(() => { r.style.transform='scale(1)'; r.style.opacity='0'; });
    setTimeout(() => r.remove(), 520);
  };
})();
"""


class Rec:
    def __init__(self, pg, t0):
        self.pg, self.t0, self.scenes = pg, t0, []

    def mark(self, name):
        self.scenes.append({"name": name, "t": round(time.time() - self.t0, 3)})
        print(f"  [{self.scenes[-1]['t']:7.2f}s] {name}")

    def cur(self):
        self.pg.evaluate(CURSOR_JS)

    def move_to(self, loc, ms=700, dx=0, dy=0):
        self.cur()
        box = loc.bounding_box()
        if not box:
            return None
        x = box["x"] + box["width"] / 2 + dx
        y = box["y"] + box["height"] / 2 + dy
        self.pg.evaluate("([x,y,ms]) => window.__moveCursor(x,y,ms)", [x, y, ms])
        self.pg.wait_for_timeout(ms + 90)
        return (x, y)

    def click(self, loc, ms=700, settle=1200, dx=0, dy=0):
        p = self.move_to(loc, ms, dx, dy)
        if p:
            self.pg.evaluate("([x,y]) => window.__ripple(x,y)", [p[0], p[1]])
            self.pg.wait_for_timeout(220)
        loc.click()
        self.pg.wait_for_timeout(settle)
        self.cur()

    def hold(self, ms):
        self.pg.wait_for_timeout(ms)

    def scroll_to(self, loc, ms=650):
        loc.scroll_into_view_if_needed()
        self.pg.wait_for_timeout(ms)
        self.cur()


def main():
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-device-scale-factor=1", "--hide-scrollbars"])
        ctx = b.new_context(
            viewport={"width": W, "height": H},
            record_video_dir=OUT, record_video_size={"width": W, "height": H},
            accept_downloads=True, device_scale_factor=1,
        )
        pg = ctx.new_page()
        pg.goto(URL, wait_until="networkidle", timeout=90000)
        pg.wait_for_selector("text=Try Sample Data", timeout=90000)
        pg.wait_for_timeout(1500)

        t0 = time.time()
        r = Rec(pg, t0)
        r.cur()

        # ---------------- Scene 1: the product -------------------------------
        r.mark("s1_hero")
        r.hold(3800)

        # ---------------- Scene 2: upload + processing -----------------------
        r.mark("s2_upload")
        drop = pg.locator('[data-testid="stFileUploaderDropzone"]').first
        r.move_to(drop, 900)
        r.pg.evaluate("([x,y]) => window.__ripple(x,y)", [960, 520])
        pg.set_input_files('input[type="file"]', SAMPLE)
        pg.wait_for_timeout(600)
        r.mark("s2_processing")
        try:
            pg.wait_for_selector("text=Analysis completed", timeout=90000)
        except Exception:
            pass
        pg.wait_for_timeout(1400)
        r.cur()

        # ---------------- Scene 3: summary + KPIs ----------------------------
        r.mark("s3_summary")
        r.hold(2600)
        vr = pg.get_by_role("button", name="View Results  →")
        r.click(vr, ms=800, settle=2600)
        r.mark("s3_kpis")
        r.hold(3200)

        # ---------------- Scene 4: eligible workday + timeline ---------------
        r.mark("s4_eligible_tab")
        r.click(pg.get_by_role("tab", name="Eligible Workdays"), ms=650, settle=2200)
        r.hold(1800)

        grid = pg.locator('[data-testid="stDataFrame"]').first
        gb = grid.bounding_box()
        r.cur()
        # Maya Levin is the first eligible row - tick its selection box.
        tx, ty = gb["x"] + 16, gb["y"] + 56
        pg.evaluate("([x,y,ms]) => window.__moveCursor(x,y,ms)", [tx, ty, 850])
        pg.wait_for_timeout(950)
        pg.evaluate("([x,y]) => window.__ripple(x,y)", [tx, ty])
        pg.wait_for_timeout(200)
        pg.mouse.click(tx, ty)
        pg.wait_for_timeout(2600)
        r.cur()
        r.mark("s4_details")

        tl = pg.locator(".tl-track").first
        try:
            r.scroll_to(tl, 900)
            r.hold(3400)
        except Exception:
            r.hold(2600)

        # ---------------- Scene 5: data issues -------------------------------
        r.mark("s5_issues")
        r.click(pg.get_by_role("tab", name="Data Issues"), ms=700, settle=2400)
        r.hold(3200)

        # ---------------- Scene 6: export ------------------------------------
        r.mark("s6_export")
        r.click(pg.get_by_role("tab", name="Export"), ms=700, settle=2200)
        r.hold(2200)
        dl_btn = pg.locator('[data-testid="stDownloadButton"] button').first
        try:
            with pg.expect_download(timeout=60000) as dl:
                r.click(dl_btn, ms=800, settle=800)
            dl.value.save_as(os.path.join(OUT, "payroll_audit_report.xlsx"))
            r.mark("s6_downloaded")
        except Exception as e:
            print("  download note:", e)
            r.mark("s6_downloaded")
        r.hold(2600)

        r.mark("end")
        pg.wait_for_timeout(400)

        video = pg.video.path()
        ctx.close()
        b.close()

    final = os.path.join(OUT, "raw.webm")
    if os.path.exists(final):
        os.remove(final)
    os.rename(video, final)
    with open(os.path.join(OUT, "scenes.json"), "w", encoding="utf-8") as f:
        json.dump({"video": final, "scenes": r.scenes}, f, indent=2)
    print("\nvideo:", final, os.path.getsize(final), "bytes")


if __name__ == "__main__":
    main()
