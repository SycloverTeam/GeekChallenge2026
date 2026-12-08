# Pak Encryptor

Windows x64 reverse-engineering challenge.

The supplied `flag.png.pak` is a custom AES-256-ECB ciphertext. The executable is
an encryptor, not a normal unpacker:

```text
PakUnpacker.exe --encrypt <input_file> <output_file>
```

It asks for a 64-hex-character key. Recover the key and the exact AES
implementation from the PE, then decrypt the supplied pak offline. The normal
profile starts with two non-zero tweaks: one is folded into AES-256 key
expansion and one into every AddRoundKey operation. Debug probes switch those
values. The encryption path is a useful known-plaintext oracle. There is no
built-in decryption entry point; recover the inverse algorithm and decrypt the
pak offline.
