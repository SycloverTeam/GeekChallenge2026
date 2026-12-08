# FaultLine

`FaultLine` is a Windows x86 CTF reverse-engineering challenge with a staged
key gate, a custom UPX runtime stub, and two PE layers:

1. The outer loader embeds an encrypted PE payload that has been transformed
   byte-by-byte across its entire ciphertext region.
2. A patched UPX 5.2.1 packs the loader and adds a small neutral x86 runtime
   repair fragment immediately before the original-entry jump.
3. At runtime, UPX decompresses the loader; the added fragment then derives the
   image base from the PEB, reverses the whole-ciphertext transform, and
   transfers control to the loader's OEP.
4. The loader asks for a four-hex-digit stage key, decrypts the inner DLL with
   that key mixed into the stream state, maps it directly from memory, and calls
   its exported flag checker.

The command-line form is:

```text
challenge.exe <stage-key> <flag>
```

The key is not a plaintext constant. It is a 16-bit value derived from the
decrypted PE's DOS/NT header fields and is intended to be recovered by trying
`0000` through `ffff`, rejecting candidates whose decrypted bytes do not form a
valid PE32 header. Only the correct key reaches the real `check_flag` routine.

Stock UPX 5.2.1 accepts the packed format because its metadata and compression
stream remain valid. Running `upx -d challenge.exe` reconstructs the correct outer
loader but never executes the target's custom runtime stub. Its output therefore
contains the globally transformed ciphertext and fails with the generic
`validation failed`.
A solver is expected to dump memory after the pre-OEP repair, then continue with
the recovered encrypted PE.

`upx -t` only tests the UPX stream and packed-file integrity. It is expected to
report `[OK]`; it does not validate the embedded payload or execute the challenge.

## Build

Requirements:

- Windows PowerShell 5+
- 32-bit MinGW GCC/G++
- Python 3
- UPX 5.2.1 source with populated `vendor/ucl`, `vendor/zlib`, and
  `vendor/lzma-sdk` trees

First build the patched UPX from a complete source tree, then point the challenge
build at it. `build.ps1` rejects builds that do not set `FAULTLINE_UPX`, because
the loader intentionally has no repair fallback:

```powershell
.\scripts\build_custom_upx.ps1 -Source E:\path\to\upx-5.2.1
$env:FAULTLINE_UPX = (Resolve-Path .\build\faultline-upx.exe).Path
.\scripts\build.ps1
```

On the current machine, CMake/Ninja cannot launch the old MinGW child compiler,
so the verified fallback compiles the source sequentially with LLVM and the local
MinGW runtime:

```powershell
# Patched packer used only by this project
.\scripts\build_custom_upx_manual.ps1 `
    -Source .\build\upx-5.2.1-stock-src

# Unmodified reference unpacker
.\scripts\build_custom_upx_manual.ps1 `
    -Source .\build\upx-5.2.1-stock-src -Stock
```

The manual script contains machine-specific LLVM and MinGW paths. The normal
CMake script is preferable on a conventional UPX build environment. Keep the
custom packer project-local; the default `upx` command should be the stock build
used to verify `-d` behavior. Both verified executables currently report 5.2.1.

Setting `FAULTLINE_UPX` selects the custom packer. The loader has no repair
fallback at all; only the custom pre-OEP runtime fragment repairs the payload.
The custom packer is specific to this final binary and is not intended for
repacking other programs.

Artifacts are written to `dist\`:

- `challenge.exe`: player-facing challenge
- `challenge-unpacked-decoy.exe`: demonstration of the intentionally wrong
  `upx -d` result
- `stage.dll`: author-only inner PE
- `manifest.json`: author-only build metadata

Distribute only `dist\challenge.exe` to players.

## Verify

```powershell
.\scripts\verify.ps1
```

The script checks all four intended behaviors:

- packed challenge accepts the real flag;
- packed challenge rejects a wrong flag;
- ordinary `upx -d` output fails before loading the inner PE.
- a wrong stage key is rejected before the flag checker is reached.

## Intended solve path

1. Recognize UPX and run to the outer OEP, or compare a manual memory dump with
   stock `upx -d` output.
2. Break before the outer OEP and compare the payload bytes immediately before and
   after the short runtime repair loop.
3. Dump the repaired payload from memory and reconstruct its file layout.
4. Brute-force the 16-bit stage key using the `MZ`, `PE\0\0`, PE32 and header
   fields as an oracle; the reference solver finds `0721` for the supplied build.
5. Reverse the stream transform with that key and extract a valid PE32 DLL.
6. Reverse the exported `check_flag` routine.

Author material is under `author/`. Do not distribute that directory or `dist`'s
author-only files to players.
