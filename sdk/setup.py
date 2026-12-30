"""Install the paired prebuilt library; never compile the model engine at pip install."""
import hashlib
import json
import re
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.errors import SetupError
from wheel.bdist_wheel import bdist_wheel

ROOT = Path(__file__).resolve().parent


class BuildSDK(build_py):
    def run(self):
        try:
            pairing = json.loads((ROOT / "native-library.json").read_text(encoding="utf-8"))
            revision = pairing["source_revision"]
            if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
                raise ValueError("Invalid native source revision")
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise SetupError(
                "Native SDK build information is missing or invalid. Use a fresh clone of the Demo to install the SDK."
            ) from error
        library = ROOT / "lib" / pairing["filename"]
        if library.is_symlink() or not library.is_file():
            raise SetupError("The bundled native SDK library is missing. Use a fresh clone of the Demo to install the SDK.")
        payload = library.read_bytes()
        if payload[:4] != b"\x7fELF" or int.from_bytes(payload[18:20], "little") != 183:
            raise SetupError("The SDK payload must be a Linux AArch64 ELF")
        if hashlib.sha256(payload).hexdigest() != pairing["sha256"]:
            raise SetupError("Native SDK SHA256 does not match native-library.json")
        notices = ("LICENSE", "THIRD_PARTY_NOTICES.txt", "LICENSES")
        for name in notices:
            if not (ROOT / "lib" / name).exists():
                raise SetupError("Missing native SDK licensing: " + name)

        pnpu_dir = ROOT / "lib/pnpu"
        pnpu_expected = pairing.get("pnpu_backend_files", {})
        if pnpu_dir.is_symlink() or not pnpu_dir.is_dir() or not isinstance(pnpu_expected, dict) or not pnpu_expected:
            raise SetupError("Missing bundled PNPU DSP runtime libraries")
        actual = {str(p.relative_to(pnpu_dir)) for p in pnpu_dir.rglob("*") if p.is_file() or p.is_symlink()}
        if actual != set(pnpu_expected.keys()):
            raise SetupError("Bundled PNPU runtime file closure differs from native-library.json")
        for fname, expected_digest in pnpu_expected.items():
            rel = Path(fname)
            fpath = pnpu_dir / rel
            if (
                rel.is_absolute()
                or ".." in rel.parts
                or fpath.is_symlink()
                or not fpath.is_file()
                or hashlib.sha256(fpath.read_bytes()).hexdigest() != expected_digest
            ):
                raise SetupError("Bundled PNPU runtime integrity mismatch: " + fname)

        super().run()
        target = Path(self.build_lib) / "pandora_hy_mt2_1_8b" / "_runtime"
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(library, target / library.name)
        shutil.copytree(pnpu_dir, target / "pnpu", dirs_exist_ok=True)
        shutil.copy2(ROOT / "native-library.json", target / "native-library.json")
        for name in notices:
            source = ROOT / "lib" / name
            if source.is_dir():
                shutil.copytree(source, target / name, dirs_exist_ok=True)
            else:
                shutil.copy2(source, target / name)


class LinuxAArch64Wheel(bdist_wheel):
    def finalize_options(self):
        super().finalize_options()
        self.root_is_pure = False
        self.plat_name = "linux_aarch64"

    def run(self):
        with TemporaryDirectory(prefix="pandora-wheel-") as scratch:
            base = Path(scratch)
            build = self.reinitialize_command("build", reinit_subcommands=True)
            build.build_base = str(base / "build")
            self.bdist_dir = str(base / "wheel")
            self.skip_build = False
            super().run()

    def get_tag(self):
        return "py3", "none", "linux_aarch64"


setup(cmdclass={"build_py": BuildSDK, "bdist_wheel": LinuxAArch64Wheel})
