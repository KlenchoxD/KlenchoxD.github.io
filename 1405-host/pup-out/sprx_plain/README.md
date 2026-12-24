# Plain part of the 14.05 SPRX modules

These files hold every byte that is readable without a key: the SCE
header, the inner ELF header, the program headers and the segment
records. The code bodies are AES ciphertext and are not here.

No decryption was done, because the key is not in the files and not in
the PUP. On a retail console the secure processor holds it. See
`SPRX_1405_DECRYPT_STATE.md` in the folder above.

Key is not derived, not guessed, not copied from another firmware.

## Files

| module | size in bytes | what holds it |
|---|---|---|
| libkernel.sprx | 161949 | `libkernel.hdr`, `libkernel.self.json`, `libkernel.layout.md` |
| libkernel_web.sprx | 185070 | `libkernel_web.hdr`, `libkernel_web.self.json`, `libkernel_web.layout.md` |
| libkernel_sys.sprx | 166619 | `libkernel_sys.hdr`, `libkernel_sys.self.json`, `libkernel_sys.layout.md` |
| libSceNKWebKit.sprx | 31537116 | `libSceNKWebKit.hdr`, `libSceNKWebKit.self.json`, `libSceNKWebKit.layout.md` |

`.hdr` is the raw plaintext header (0x0..0x360). `.self.json` is the parsed report. `.layout.md` is the same layout in tables.
