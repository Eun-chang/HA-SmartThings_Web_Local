"""Apply the maintained patch to a trusted upstream release asset."""
import json
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

root = pathlib.Path(__file__).resolve().parents[1]
archive = pathlib.Path(sys.argv[1]).resolve()
version = sys.argv[2]
target = pathlib.Path(sys.argv[3]).resolve()
with tempfile.TemporaryDirectory() as temporary:
    work = pathlib.Path(temporary)
    with tarfile.open(archive) as tar:
        tar.extractall(work, filter="data")
    component = work / "smartthings_web"
    assert json.loads((component / "manifest.json").read_text())["version"] == version
    for args in (["--check"], []):
        subprocess.run(["git", "apply", *args, str(root / "patches/local.patch")], cwd=work, check=True)
    for test in ("test_media_player", "test_fan", "test_catalog_command_controls",
                 "test_binary_sensor", "test_sensor", "test_models"):
        subprocess.run([sys.executable, str(component / "tests" / (test+".py"))], check=True)
    subprocess.run([sys.executable, "-m", "compileall", "-q", str(component)], check=True)
    for name in ("tests", "brand"):
        shutil.rmtree(component / name, ignore_errors=True)
    for path in component.rglob("__pycache__"):
        shutil.rmtree(path)
    # The base integration's upstream attribution and a local repository issue URL
    # are retained separately; do not send local fork bug reports to upstream.
    manifest = component / "manifest.json"
    meta = json.loads(manifest.read_text())
    if len(sys.argv) > 4:
        repo = sys.argv[4]
        meta["documentation"] = "https://github.com/" + repo
        meta["issue_tracker"] = "https://github.com/" + repo + "/issues"
        meta["codeowners"] = []
    manifest.write_text(json.dumps(meta, indent=2) + "\n")
    shutil.copytree(component, target)
    shutil.copyfile(root / "LICENSE", target / "LICENSE")
