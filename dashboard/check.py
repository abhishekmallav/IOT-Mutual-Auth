"""Check the archived view and optionally prepare a local browser smoke test."""
from build import data, page, HERE
import sys
runs, notes = data()
assert (HERE/"index.html").read_text(encoding="utf8") == page()
for r in runs:
    assert 0 <= r["replies"] <= r["sent"] <= r["planned"]
    if r["received"] is not None:
        assert 0 <= r["received"] <= r["sent"]
recheck = next(r for r in runs if r["name"]=="recheck" and r["test"]=="normal")
assert (recheck["sent"], recheck["received"], recheck["replies"]) == (79,79,69)
assert any("optimized/rate2" in entry for entry in notes)
print(len(runs), "rows verified")
if "--browser" in sys.argv:
    script = """<script>
    function check(x){if(!x)throw Error('smoke check failed')}
    choose("Controls");$("set").value="controls";render();
    check(shown.length===4); document.querySelectorAll(".trial")[0].click();
    check($("detail").textContent.includes("Tag and replay"));
    choose("Baselines");$("rate").value="50";render();check(shown.length>=10);
    choose("Rate trials");$("set").value="recheck";render();
    check(shown[0].replies===69);
    let captured;URL.createObjectURL=b=>{captured=b;return "blob:test"};
    HTMLAnchorElement.prototype.click=()=>{};$("save").click();
    check(captured.size>300);
    choose("Rate trials");document.body.dataset.smoke="pass";
    </script>"""
    (HERE/"smoke.html").write_text(page().replace("</html>",script+"</html>"), encoding="utf8")

