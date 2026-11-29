#!/usr/bin/env python3
"""
apply-sapi-msi.py  --  run from the root of the espeak-ng source tree (after apply-sapi-win7.py).

Makes the espeak-ng MSI installer register the SAPI5 engine and let the user CHOOSE the voices.
In the installer's "Custom Setup" page there is a feature "SAPI5 voices" with one check box per voice
(Persian and English-US are ticked by default; the others are off until the user ticks them).

  * 32-bit MSI (platform x86):  installs the 32-bit DLL and the chosen voices.
  * 64-bit MSI (platform x64):  the same for 64-bit programs AND ALSO installs the 32-bit DLL
                                (from src/windows/Release, so build x86 BEFORE x64) and registers each chosen voice
                                in the 32-bit registry view too, so 64-bit and 32-bit programs (JAWS, NVDA, ...)
                                both see the voices. On 64-bit Windows install only this 64-bit MSI.

To change the list of voices edit VOICES below: (eSpeak voice name, Windows language id in hex, label, ticked by default).
Every edit must match exactly once, otherwise the script stops with an error.
"""
import re
import sys
import uuid
from pathlib import Path

WXS = Path("src/windows/installer/Product.wxs")

VOICES = [
    ("fa", "429", "Persian", True),
    ("en-us", "409", "English-US", True),
    ("en-gb", "809", "English-UK", False),
    ("ar", "401", "Arabic", False),
    ("tr", "41F", "Turkish", False),
    ("de", "407", "German", False),
    ("fr-fr", "40C", "French", False),
    ("es", "40A", "Spanish", False),
    ("ru", "419", "Russian", False),
    ("hi", "439", "Hindi", False),
    ("ur", "420", "Urdu", False),
]

NS = uuid.UUID("0c6e5d1e-6b0a-4f7e-9d3a-5a1f2b8c4e70")   # fixed, so the component GUIDs never change


def fail(msg):
    print("ERROR: " + msg)
    sys.exit(1)


def guid(name):
    return str(uuid.uuid5(NS, name)).upper()


def ident(voice):
    return re.sub(r"[^A-Za-z0-9]", "_", voice)


def voice_component(cid, win64, voice, lcid, label, indent):
    lines = [
        '<Component Id="%s" Guid="%s" Win64="%s">' % (cid, guid(cid), win64),
        '  <RegistryKey Root="HKLM" Key="SOFTWARE\\Microsoft\\Speech\\Voices\\Tokens\\eSpeakNG_%s">' % voice,
        '    <RegistryValue Type="string" Value="eSpeak NG %s" KeyPath="yes"/>' % label,
        '    <RegistryValue Name="CLSID" Type="string" Value="$(var.CLSID_TtsEngine)"/>',
        '    <RegistryValue Name="Path" Type="string" Value="[INSTALLDIR]"/>',
        '    <RegistryValue Name="VoiceName" Type="string" Value="%s"/>' % voice,
        '    <RegistryKey Key="Attributes">',
        '      <RegistryValue Name="Name" Type="string" Value="eSpeak NG %s"/>' % label,
        '      <RegistryValue Name="Language" Type="string" Value="%s"/>' % lcid,
        '      <RegistryValue Name="Gender" Type="string" Value="Male"/>',
        '      <RegistryValue Name="Age" Type="string" Value="Adult"/>',
        '      <RegistryValue Name="Vendor" Type="string" Value="eSpeak NG"/>',
        '    </RegistryKey>',
        '  </RegistryKey>',
        '</Component>',
    ]
    return "".join(indent + l + "\n" for l in lines)


def build_fragments():
    out = ["\n  <!-- SAPI5 engine and voices (added by apply-sapi-msi.py) -->\n"]
    # voices for the architecture of this MSI
    out.append('  <Fragment>\n    <DirectoryRef Id="INSTALLDIR">\n')
    for v, lcid, label, _ in VOICES:
        out.append(voice_component("SapiVoice_" + ident(v), "$(var.Win64)", v, lcid, label, "      "))
    out.append("    </DirectoryRef>\n  </Fragment>\n")
    # 64-bit MSI only: the 32-bit DLL and the voices in the 32-bit registry view
    out.append("  <?if $(var.Platform) = x64 ?>\n  <Fragment>\n")
    out.append('    <DirectoryRef Id="TARGETDIR">\n      <Directory Id="ProgramFilesFolder">\n')
    out.append('        <Directory Id="INSTALLDIR32" Name="eSpeak NG">\n')
    out.append(
        '          <Component Id="Sapi32_DLL" Guid="%s" Win64="no">\n'
        '            <File Id="libespeak_ng_x86_DLL" Name="libespeak-ng.dll" Source="$(var.ProjectDir)\\..\\Release\\libespeak-ng.dll" KeyPath="yes"/>\n'
        '            <RegistryKey Root="HKLM" Key="Software\\Classes\\CLSID\\$(var.CLSID_TtsEngine)">\n'
        '              <RegistryValue Type="string" Value="eSpeakNG.TtsEngine"/>\n'
        '              <RegistryKey Key="InprocServer32">\n'
        '                <RegistryValue Type="string" Value="[INSTALLDIR32]libespeak-ng.dll"/>\n'
        '                <RegistryValue Name="ThreadingModel" Type="string" Value="Both"/>\n'
        '              </RegistryKey>\n'
        '            </RegistryKey>\n'
        '          </Component>\n' % guid("Sapi32_DLL")
    )
    for v, lcid, label, _ in VOICES:
        out.append(voice_component("Sapi32_Voice_" + ident(v), "no", v, lcid, label, "          "))
    out.append("        </Directory>\n      </Directory>\n    </DirectoryRef>\n  </Fragment>\n  <?endif ?>\n")
    return "".join(out)


def build_features():
    out = ['    <Feature Id="Sapi" Title="SAPI5 voices (JAWS, NVDA, Narrator ...)" Level="1" Display="expand"\n'
           '             Description="Tick the voices you want to use in screen readers and other SAPI5 programs.">\n']
    for v, lcid, label, default in VOICES:
        i = ident(v)
        out.append('      <Feature Id="FeatVoice_%s" Title="%s (%s)" Level="%d">\n' % (i, label, v, 1 if default else 1000))
        out.append('        <ComponentRef Id="SapiVoice_%s"/>\n' % i)
        out.append("        <?if $(var.Platform) = x64 ?>\n")
        out.append('        <ComponentRef Id="Sapi32_Voice_%s"/>\n' % i)
        out.append("        <?endif ?>\n")
        out.append("      </Feature>\n")
    out.append("    </Feature>\n")
    return "".join(out)


def main():
    if not WXS.exists():
        fail("%s not found -- run this from the espeak-ng source root" % WXS)
    raw = WXS.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if "apply-sapi-msi.py" in text:
        print("Product.wxs: SAPI5 already patched")
        return

    old = '<ComponentGroupRef Id="Data"/>\n    </Feature>'
    if text.count(old) != 1:
        fail("could not find the 'All' feature end in Product.wxs exactly once (found %d)" % text.count(old))
    new = ('<ComponentGroupRef Id="Data"/>\n'
           '      <?if $(var.Platform) = x64 ?>\n'
           '      <ComponentRef Id="Sapi32_DLL"/>\n'
           '      <?endif ?>\n'
           '    </Feature>\n' + build_features())
    text = text.replace(old, new)

    if text.count("</Wix>") != 1:
        fail("could not find </Wix> exactly once")
    text = text.replace("</Wix>", build_fragments() + "</Wix>")

    if crlf:
        text = text.replace("\n", "\r\n")
    WXS.write_bytes(text.encode("utf-8"))
    print("Product.wxs: SAPI5 engine added, %d voices selectable (x86 MSI: 32-bit; x64 MSI: 64-bit + 32-bit)" % len(VOICES))


if __name__ == "__main__":
    main()
