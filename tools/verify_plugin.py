"""Exercise the shipped agent skills in a temporary project, without an AI account."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "plugins" / "fullbleed"
SKILLS = {
    "html-to-pdf": ["brief.html", "brief.css"],
    "markdown-to-pdf": ["notes.md"],
    "invoice": [],
}
# Run known argument vectors only. A change to prose cannot run a new command in CI.
TOOL = "uvx --no-config fullbleed@2.5.66"
RENDER = (
    f"{TOOL} --json-only render --html brief.html --css brief.css --out brief.pdf "
    "--emit-image preview --image-dpi 110 --fail-on overflow --fail-on missing-glyphs"
)
INSPECT = f"{TOOL} --json-only inspect pdf brief.pdf"
MARKDOWN = (
    "npx --yes fullbleed@0.24.0 markdown notes.md --theme field --paper A4 "
    "--strict-images -o notes.pdf"
)
DEMO = f"{TOOL} demo invoice"
REFRESH = "uv run --no-config --no-project --with fullbleed==2.5.66 python -I invoice/report.py"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_package(plugin):
    manifest = read_json(plugin / "plugin.json")
    claude = read_json(plugin / ".claude-plugin/plugin.json")
    common = {k: v for k, v in manifest.items() if k not in ("$schema", "extensions")}
    require(common == claude and common["name"] == "fullbleed", "Manifests disagree")
    require(re.fullmatch(r"\d+\.\d+\.\d+", common["version"]), "Invalid version")
    require(set(common) == {
        "name", "description", "version", "author", "homepage", "repository", "license", "keywords"
    }, "Unexpected manifest fields")
    require(manifest["extensions"].keys() == {"com.openai"}, "Unexpected extensions")
    extension = manifest["extensions"]["com.openai"]
    require(extension.keys() == {"interface"}, "Unexpected plugin configuration")
    for key in ("logo", "composerIcon"):
        require(extension["interface"][key] == "./assets/icon.svg", key)

    codex = read_json(ROOT / ".agents/plugins/marketplace.json")
    market = read_json(ROOT / ".claude-plugin/marketplace.json")
    require(codex["name"] == market["name"] == "fullbleed-engine", "Marketplace mismatch")
    [entry] = codex["plugins"]
    [other] = market["plugins"]
    require(entry["name"] == other["name"] == "fullbleed", "Plugin name mismatch")
    require(entry["source"] == {"source": "local", "path": "./plugins/fullbleed"}
            and other["source"] == entry["source"]["path"], "Invalid source")

    paths = {"plugin.json", ".claude-plugin/plugin.json", "LICENSE", "README.md", "assets/icon.svg"}
    for name, assets in SKILLS.items():
        folder = f"skills/{name}"
        paths.update({f"{folder}/SKILL.md", f"{folder}/agents/openai.yaml"})
        paths.update(f"{folder}/assets/{asset}" for asset in assets)
        skill = (plugin / folder / "SKILL.md").read_text(encoding="utf-8")
        require(skill.startswith(f"---\nname: {name}\ndescription: "), name)
        commands = [line for block in re.findall(r"```sh\n(.*?)```", skill, re.S)
                    for line in block.splitlines()]
        require(commands == {"invoice": [DEMO, REFRESH], "html-to-pdf": [RENDER, INSPECT],
                             "markdown-to-pdf": [MARKDOWN]}[name], f"Check {name} commands")

    actual = {p.relative_to(plugin).as_posix() for p in plugin.rglob("*") if p.is_file()}
    require(paths == actual, f"Unexpected package contents {sorted(paths ^ actual)}")
    for name in paths:
        file = plugin / name
        require(file.resolve() == file, f"Unexpected link inside plugin at {name}")
        require(file.read_bytes() == (PACKAGE / name).read_bytes(), f"Different contents in {name}")
    return common["version"], sorted(paths)


def run(folder, command, *, expect_failure=False):
    name, *args = command.split()
    executable = shutil.which(name)
    require(executable, f"Install {name} to run this check")
    result = subprocess.run(
        [executable, *args], cwd=folder, capture_output=True, timeout=240,
        encoding="utf-8", errors="replace",
    )
    if expect_failure:
        require(result.returncode != 0, f"{name} accepted invalid input")
    elif result.returncode != 0:
        raise RuntimeError(f"{name} failed\n{result.stdout}\n{result.stderr}")
    return result.stdout


def check_pdf(path, *fragments):
    reader = PdfReader(path)
    require(len(reader.pages) == 1, f"Unexpected pagination in {path.name}")
    text = " ".join(reader.pages[0].extract_text().split())
    for fragment in fragments:
        require(fragment in text, f"Missing {fragment!r} from {path.name}")


def exercise(plugin, folder):
    for name, assets in SKILLS.items():
        for asset in assets:
            shutil.copyfile(plugin / "skills" / name / "assets" / asset, folder / asset)

    render = json.loads(run(folder, RENDER))
    inspect = json.loads(run(folder, INSPECT))
    require(render["ok"] and inspect["ok"] and inspect["page_count"] == 1, "HTML job failed")
    check_pdf(folder / "brief.pdf", "Night ferry", "Market steps", "Lantern pier", "21:15")

    run(folder, MARKDOWN)
    notes = folder / "notes.pdf"
    check_pdf(notes, "Field notes", "Loose chain", "48000")
    good = digest(notes)
    (folder / "notes.md").write_text("![Chart](absent.png)\n", encoding="utf-8")
    run(folder, MARKDOWN, expect_failure=True)
    require(digest(notes) == good, "Failed image check replaced the PDF")

    run(folder, DEMO)
    invoice = folder / "invoice"
    output = invoice / "output"
    pdf = output / "invoice.pdf"
    check_pdf(pdf, "FB-1042", "1,284.50")
    data = read_json(invoice / "data.json")
    data.update(customer_name="Harbor Sound", tax_rate="0.05", items=[
        {"description": "Field recording", "quantity": "2", "unit_price": "150.00"}
    ])
    (invoice / "data.json").write_text(json.dumps(data), encoding="utf-8")
    run(folder, REFRESH)
    report = read_json(output / "invoice_run_report.json")
    expected = {"item_count": 1, "currency": "USD", "subtotal": "300.00",
                "tax": "15.00", "total": "315.00"}
    require(report["ok"] and report["calculated"] == expected, "Incorrect edited invoice")
    check_pdf(pdf, "Harbor Sound", "Field recording", "315.00")
    good = digest(pdf)
    data["tax_rate"] = "5"
    (invoice / "data.json").write_text(json.dumps(data), encoding="utf-8")
    run(folder, REFRESH, expect_failure=True)
    require(digest(pdf) == good, "Invalid tax rate replaced the PDF")

    previews = [folder / "preview/brief_page1.png", output / "preview/invoice_page1.png"]
    for image in previews:
        require(image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), image.name)
    return [folder / "brief.pdf", notes, pdf, *previews]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin-dir", type=Path, default=PACKAGE, help="Check an installed copy")
    parser.add_argument("--out", type=Path, default=ROOT / "output/agent-plugin")
    args = parser.parse_args()
    plugin = args.plugin_dir.resolve()
    version, paths = check_package(plugin)
    args.out.mkdir(parents=True, exist_ok=True)
    archive = args.out / f"fullbleed-plugin-{version}.zip"
    with tempfile.TemporaryDirectory(prefix="print samples ") as temp:
        # Windows may supply an 8.3 alias for TEMP. Compare descendants of the
        # canonical root so that an alias cannot look like a link in the package.
        folder = Path(temp).resolve(strict=True)
        artifact_paths = exercise(plugin, folder)
        for artifact in artifact_paths:
            shutil.copyfile(artifact, args.out / artifact.name)
        with ZipFile(archive, "w") as package:
            for path in paths:
                entry = ZipInfo(path, (2026, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                package.writestr(entry, (plugin / path).read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as package:
            package.extractall(folder / "unpacked")
            check_package(folder / "unpacked")
        results = {p.name: digest(args.out / p.name) for p in [*artifact_paths, archive]}
    receipt = json.dumps({"version": version, "sha256": results}, indent=2)
    (args.out / "verification.json").write_text(receipt + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
