#!/usr/bin/env python3
# Build the "eSpeak NG US Accent" NVDA add-on (espeak_glm project).
#
# Assembles the add-on from:
#   - <source>/            : manifest.ini, readme.md, synthDrivers/, globalPlugins/
#   - x86 asset (zip or dir): x86/libespeak-ng.dll + espeak-ng-data/
#   - x64 asset (zip or dir): x64/libespeak-ng.dll
#
# Also writes the Persian translation catalog (locale/fa/LC_MESSAGES/nvda.mo)
# and runs a battery of validations (syntax, manifest, translation round-trip,
# PE headers, byte-identity of espeak-ng-data).  Stdlib only.
#
# Usage:
#   python scripts/build_nvda_addon.py --source nvda-addon \
#       --x86 <dir|zip> --x64 <dir|zip> --out <outdir>

import argparse
import ast
import configparser
import hashlib
import io
import os
import py_compile
import re
import shutil
import struct
import sys
import tempfile
import zipfile

# ---------------------------------------------------------------------------
# Persian (fa) translation catalog for the add-on.
# Keys must match the strings in the source EXACTLY (checked via AST below).
# ---------------------------------------------------------------------------

TRANSLATIONS = [
    # manifest
    (
        "eSpeak NG US Accent for Persian text",
        "eSpeak NG با لهجه‌ی آمریکایی برای متن فارسی",
    ),
    (
        "Adds a second synthesizer that reads English words inside Persian text with an American accent. "
        "NVDA stock eSpeak NG stays untouched so the British accent stays available too. "
        "Includes a settings panel and quick gestures. Works with 32-bit and 64-bit NVDA and modifies no NVDA file.",
        "یک دستگاه گفتار دوم اضافه می‌کند که کلمه‌های انگلیسی داخل متن فارسی را با لهجه‌ی آمریکایی "
        "می‌خواند. eSpeak NG فابریک NVDA دست‌نخورده می‌ماند پس لهجه‌ی بریتانیایی هم در دسترس می‌ماند. "
        "شامل پنجره‌ی تنظیمات و میان‌برهای سریع. با NVDAهای ۳۲ و ۶۴ بیتی کار می‌کند و هیچ فایلی از "
        "NVDA را تغییر نمی‌دهد.",
    ),
    # driver + plugin
    ("eSpeak NG US Accent", "eSpeak NG با لهجه‌ی آمریکایی"),
    ("American accent (default)", "لهجه‌ی آمریکایی (پیش‌فرض)"),
    ("British accent (like NVDA's built-in eSpeak)", "لهجه‌ی بریتانیایی (مثل eSpeak فابریک NVDA)"),
    ("Off (default)", "خاموش (پیش‌فرض)"),
    ("Flag emojis only", "فقط پرچم‌ها"),
    ("All emojis", "همه‌ی ایموجی‌ها"),
    ("Accent of English &words inside Persian text", "&لهجه‌ی کلمه‌های انگلیسی داخل متن فارسی"),
    ("&Emoji reading in Persian text", "خواندن &ایموجی‌ها در متن فارسی"),
    (
        "Changes apply to new speech immediately; neither NVDA nor the synthesizer needs a restart.",
        "تغییرها بلافاصله روی گفتار جدید اعمال می‌شوند و نه NVDA و نه دستگاه گفتار به راه‌اندازی دوباره نیاز ندارند.",
    ),
    (
        "Toggles the accent of English words inside Persian text between American and British.",
        "تعویض لهجه‌ی کلمه‌های انگلیسی داخل متن فارسی بین آمریکایی و بریتانیایی.",
    ),
    (
        "Cycles the emoji reading mode in Persian text between off, flags only, and all emojis.",
        "چرخش حالت خواندن ایموجی در متن فارسی: خاموش، فقط پرچم‌ها، همه‌ی ایموجی‌ها.",
    ),
    ("Emoji reading in Persian text: off", "خواندن ایموجی در متن فارسی: خاموش"),
    ("Emoji reading in Persian text: flags only", "خواندن ایموجی در متن فارسی: فقط پرچم‌ها"),
    ("Emoji reading in Persian text: all emojis", "خواندن ایموجی در متن فارسی: همه‌ی ایموجی‌ها"),
]

# Strings intentionally left untranslated (translations live in NVDA core).
IGNORED_MSGIDS = {"none"}  # pgettext("espeakVarient", "none") -> NVDA core string


# ---------------------------------------------------------------------------
# minimal GNU .mo writer (sorted keys, optional msgctxt, UTF-8 header)
# ---------------------------------------------------------------------------

MO_MAGIC = 0x950412DE


def write_mo(entries, path):
    """entries: list of (msgctxt_or_None, msgid, msgstr) -> writes valid GNU .mo."""
    catalog = {}
    for ctxt, msgid, msgstr in entries:
        key = (ctxt + "\x04" + msgid) if ctxt else msgid
        if key in catalog:
            raise SystemExit(f"Duplicate translation key: {key[:60]}")
        catalog[key] = msgstr
    # header entry is required so readers can find the charset
    catalog.setdefault("", "Content-Type: text/plain; charset=UTF-8\n"
                           "Content-Transfer-Encoding: 8bit\nLanguage: fa\n"
                           "Plural-Forms: nplurals=2; plural=(n > 1);\n")
    keys = sorted(catalog.keys())
    n = len(keys)
    id_bytes = [k.encode("utf-8") for k in keys]
    str_bytes = [catalog[k].encode("utf-8") for k in keys]
    orig_table_off = 28
    trans_table_off = orig_table_off + 8 * n
    strings_off = trans_table_off + 8 * n
    out = io.BytesIO()
    out.write(struct.pack("<IIIIIII", MO_MAGIC, 0, n,
                          orig_table_off, trans_table_off, 0, strings_off))
    # key/value index tables
    id_off = strings_off
    str_off = strings_off + sum(len(b) + 1 for b in id_bytes)
    for b in id_bytes:
        out.write(struct.pack("<II", len(b), id_off))
        id_off += len(b) + 1
    for b in str_bytes:
        out.write(struct.pack("<II", len(b), str_off))
        str_off += len(b) + 1
    for b in id_bytes:
        out.write(b + b"\x00")
    for b in str_bytes:
        out.write(b + b"\x00")
    data = out.getvalue()
    assert len(data) == str_off, (len(data), str_off)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return len(keys)


def validate_mo(path, samples):
    """Round-trip the written .mo with CPython's gettext (the reader NVDA uses)."""
    import gettext
    with open(path, "rb") as f:
        t = gettext.GNUTranslations(f)
    for msgid, expected in samples:
        got = t.gettext(msgid)
        if got != expected:
            raise SystemExit(f".mo round-trip FAILED for msgid {msgid[:40]!r}: got {got[:40]!r}")
    # msgctxt round-trip
    t.pgettext("x", "y")  # must not raise
    print(f".mo OK: round-trip verified with gettext ({len(samples)} samples)")


# ---------------------------------------------------------------------------
# AST helpers: extract every translatable string from the add-on sources
# ---------------------------------------------------------------------------

def extract_msgids(path):
    """Return set of msgids used with _() in the given python file."""
    with open(path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    msgids = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else None)
        if name != "_":
            continue
        if not node.args:
            continue
        arg = node.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            msgids.add(arg.value)
    return msgids


# ---------------------------------------------------------------------------
# asset loading (zip or directory)
# ---------------------------------------------------------------------------

class Asset:
    """Read-only view over either a zip file or a directory tree."""

    def __init__(self, spec):
        self.is_zip = spec.lower().endswith(".zip")
        if self.is_zip:
            self.z = zipfile.ZipFile(spec)
            self.names = set(i.filename for i in self.z.infolist())
        else:
            self.root = spec
            self.names = set()
            for dirpath, _dirnames, filenames in os.walk(spec):
                for fn in filenames:
                    full = os.path.join(dirpath, fn)
                    rel = os.path.relpath(full, spec).replace(os.sep, "/")
                    self.names.add(rel)

    def read(self, name):
        if self.is_zip:
            return self.z.read(name)
        with open(os.path.join(self.root, name.replace("/", os.sep)), "rb") as f:
            return f.read()

    def exists(self, name):
        return name in self.names


def pe_magic(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    return struct.unpack_from("<H", data, pe + 24)[0]


# ---------------------------------------------------------------------------
# main build
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="add-on source directory")
    ap.add_argument("--x86", required=True, help="x86 asset (zip or artifact dir)")
    ap.add_argument("--x64", required=True, help="x64 asset (zip or artifact dir)")
    ap.add_argument("--out", required=True, help="output directory")
    args = ap.parse_args()

    src = args.source
    print(f"Source: {src}")

    # 1. parse the manifest first (need name/version)
    # NVDA manifests are section-less ini files; give configparser a fake header.
    manifest_path = os.path.join(src, "manifest.ini")
    cp = configparser.ConfigParser(strict=False)
    cp.optionxform = str  # manifest keys are case-sensitive
    with open(manifest_path, "r", encoding="utf-8") as f:
        cp.read_string("[manifest]\n" + f.read())
    required = ("name", "summary", "description", "author", "version",
                "minimumNVDAVersion", "lastTestedNVDAVersion")
    vals = dict(cp["manifest"]) if cp.has_section("manifest") else dict(cp.defaults())
    missing = [k for k in required if k not in vals]
    if missing:
        raise SystemExit(f"manifest.ini is missing required keys: {missing}")
    if vals["minimumNVDAVersion"] > vals["lastTestedNVDAVersion"]:
        raise SystemExit("minimumNVDAVersion must be <= lastTestedNVDAVersion")
    if not re.match(r"^[0-9A-Za-z][0-9A-Za-z._-]*$", vals["version"]):
        raise SystemExit(f"bad version: {vals['version']}")
    name, version = vals["name"], vals["version"]
    print(f"manifest OK: {name} {version}")

    # 1b. simulate NVDA's own manifest validation: NVDA reads manifest.ini with
    # configobj (list_values=True by default) and validates every field against
    # its _manifestSpec where summary/description/... are string().  A value
    # containing a comma is parsed as a LIST and install fails with
    # "Manifest file has errors" (seen on real NVDA 2026.3.1).  Catch it here.
    try:
        import configobj
        nvda_like = configobj.ConfigObj(manifest_path, list_values=True, default_encoding="utf-8")
        for field in ("name", "summary", "description", "author", "version", "url", "docFileName"):
            v = nvda_like.get(field)
            if v is not None and not isinstance(v, str):
                raise SystemExit(
                    f"manifest field '{field}' would be a {type(v).__name__} for NVDA "
                    f"(configobj splits on commas) -> rewrite the value without commas: {v}"
                )
        print("manifest OK: configobj/NVDA validation passes (no comma-list values)")
    except ImportError:
        # configobj not installed (e.g. CI runner without the wheel): fall back to a
        # simple comma scan so the guard is never silently skipped.
        with open(manifest_path, "r", encoding="utf-8") as f:
            for line in f:
                if "=" in line and "," in line.split("=", 1)[1]:
                    raise SystemExit(
                        "manifest.ini value contains a comma; NVDA (configobj) would parse it "
                        "as a list and reject the manifest: " + line.strip()
                    )
        print("manifest OK: comma scan passes (configobj unavailable)")

    # 2. syntax-check all python sources (bytecode goes to a temp dir so the
    # source tree never gains __pycache__ that could leak into the package)
    py_files = []
    pycache_tmp = tempfile.mkdtemp(prefix="espeakNGUS-pyc-")
    for dirpath, _d, files in os.walk(src):
        if "__pycache__" in dirpath.split(os.sep):
            continue
        for fn in files:
            if fn.endswith(".py"):
                py_files.append(os.path.join(dirpath, fn))
    for i, pf in enumerate(py_files):
        py_compile.compile(pf, cfile=os.path.join(pycache_tmp, f"{i}.pyc"), doraise=True)
    print(f"python OK: {len(py_files)} files compile")

    # 3. translation coverage: every _() string in the sources must be translated
    used = set()
    for pf in py_files:
        used |= extract_msgids(pf)
    used |= {vals["summary"], vals["description"]}
    untranslated = sorted(m for m in used if m not in dict(
        (msgid, fa) for _c, msgid, fa in _flat_translations()
    ) and m not in IGNORED_MSGIDS)
    if untranslated:
        raise SystemExit("Untranslated msgids (add them to TRANSLATIONS):\n  " +
                         "\n  ".join(untranslated))
    print(f"translations OK: all {len(used)} msgids covered")

    # 4. assemble the add-on tree (skip __pycache__, normalise text EOLs to LF
    # so CI-built and locally-built packages are byte-identical in content)
    build = tempfile.mkdtemp(prefix="espeakNGUS-addon-")
    text_exts = {".py", ".md", ".ini"}
    for dirpath, _d, files in os.walk(src):
        if "__pycache__" in dirpath.split(os.sep):
            continue
        for fn in files:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, src)
            dst = os.path.join(build, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.splitext(fn)[1].lower() in text_exts:
                with open(full, "rb") as f:
                    data = f.read().replace(b"\r\n", b"\n")
                with open(dst, "wb") as f:
                    f.write(data)
            else:
                shutil.copy2(full, dst)

    ax86 = Asset(args.x86)
    ax64 = Asset(args.x64)
    dll_x86 = "x86/libespeak-ng.dll"
    dll_x64 = "x64/libespeak-ng.dll"
    for a, p in ((ax86, dll_x86), (ax64, dll_x64)):
        if not a.exists(p):
            raise SystemExit(f"missing {p} in asset")
    dst = os.path.join(build, "synthDrivers", "espeakNGUS", "lib", "x86", "espeak-ng-faus.dll")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(ax86.read(dll_x86))
    dst = os.path.join(build, "synthDrivers", "espeakNGUS", "lib", "x64", "espeak-ng-faus.dll")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(ax64.read(dll_x64))
    m86 = pe_magic(ax86.read(dll_x86))
    m64 = pe_magic(ax64.read(dll_x64))
    if m86 != 0x10B or m64 != 0x20B:
        raise SystemExit(f"unexpected PE magics: x86={hex(m86)} x64={hex(m64)}")
    print("DLL OK: x86 PE32 + x64 PE32+")

    # espeak-ng-data: prefer the x86 asset, fall back to the x64 asset.
    # IMPORTANT: the data MUST live inside the synthDrivers/espeakNGUS package
    # because the driver passes _MODULE_DIR (= that package dir) to
    # espeak_Initialize, which appends "espeak-ng-data" to it.  shipping the
    # data at the add-on root instead makes espeak_ng_InitializePath silently
    # accept the (directory) package dir itself as path_home and fail reading
    # phontab -> espeak_Initialize returns 0 (seen on real NVDA 2026.3.1).
    driver_pkg = os.path.join(build, "synthDrivers", "espeakNGUS")
    data_asset = ax86 if any(n.startswith("espeak-ng-data/") for n in ax86.names) else ax64
    data_names = sorted(n for n in data_asset.names if n.startswith("espeak-ng-data/") and not n.endswith("/"))
    if not data_names:
        raise SystemExit("no espeak-ng-data in assets")
    h_src, h_dst = hashlib.md5(), hashlib.md5()
    for n in data_names:
        blob = data_asset.read(n)
        h_src.update(hashlib.md5(blob).digest())
        dst = os.path.join(driver_pkg, n)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(blob)
        h_dst.update(hashlib.md5(open(dst, "rb").read()).digest())
    if h_src.digest() != h_dst.digest():
        raise SystemExit("espeak-ng-data copy mismatch")
    data_dir = os.path.join(driver_pkg, "espeak-ng-data")
    if not os.path.isfile(os.path.join(data_dir, "phontab")) or \
       not os.path.isfile(os.path.join(data_dir, "phonindex")) or \
       not os.path.isfile(os.path.join(data_dir, "phondata")) or \
       not os.path.isfile(os.path.join(data_dir, "lang", "ira", "fa")) or \
       not os.path.isfile(os.path.join(data_dir, "lang", "gmw", "en")):
        raise SystemExit("espeak-ng-data is missing key files")
    print(f"espeak-ng-data OK: {len(data_names)} files inside synthDrivers/espeakNGUS, checksums identical")

    # 5. Persian catalog
    mo_path = os.path.join(build, "locale", "fa", "LC_MESSAGES", "nvda.mo")
    count = write_mo(_flat_translations(), mo_path)
    validate_mo(mo_path, [(vals["summary"], dict((m, s) for _c, m, s in _flat_translations())[vals["summary"]]),
                          ("eSpeak NG US Accent", "eSpeak NG با لهجه‌ی آمریکایی")])
    print(f"fa catalog OK: {count} entries")

    # 6. package as .nvda-addon (files at the root of the zip)
    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, f"{name}-{version}.nvda-addon")
    if os.path.exists(out_path):
        os.remove(out_path)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _d, files in os.walk(build):
            for fn in sorted(files):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, build).replace(os.sep, "/")
                z.write(full, rel)
    size = os.path.getsize(out_path)
    with zipfile.ZipFile(out_path) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"corrupt entry in package: {bad}")
        listing = z.namelist()
    for must in ("manifest.ini", "synthDrivers/espeakNGUS/__init__.py",
                 "synthDrivers/espeakNGUS/_espeak_faus.py",
                 "synthDrivers/espeakNGUS/espeak-ng-data/phontab",
                 "synthDrivers/espeakNGUS/espeak-ng-data/phonindex",
                 "synthDrivers/espeakNGUS/espeak-ng-data/phondata",
                 "synthDrivers/espeakNGUS/espeak-ng-data/lang/ira/fa",
                 "synthDrivers/espeakNGUS/espeak-ng-data/voices/!v/Storm",
                 "synthDrivers/espeakNGUS/lib/x86/espeak-ng-faus.dll",
                 "synthDrivers/espeakNGUS/lib/x64/espeak-ng-faus.dll",
                 "globalPlugins/espeakNGUSSettings.py",
                 "locale/fa/LC_MESSAGES/nvda.mo", "readme.md"):
        if must not in listing:
            raise SystemExit(f"package is missing {must}")
    # guard against the old bug ever coming back: data must NOT sit at the root
    if any(n.startswith("espeak-ng-data/") for n in listing):
        raise SystemExit("espeak-ng-data leaked at add-on root; it must live inside synthDrivers/espeakNGUS")
    shutil.rmtree(build, ignore_errors=True)
    print(f"PACKAGE OK: {out_path} ({size/1e6:.1f} MB, {len(listing)} files)")


def _flat_translations():
    """TRANSLATIONS entries as (None, msgid, fa) tuples."""
    for item in TRANSLATIONS:
        if len(item) == 2:
            yield (None, item[0], item[1])
        else:
            yield item


if __name__ == "__main__":
    main()
