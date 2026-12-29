# Immediate instruction fault plan

Use the prior 248-row pilot witness without changing guest state.
Compare the MASKED model with six individual changes, one per opcode.
All 248 rows must match exactly in every build, including all five
diagnostic flags. Require these numbers of changed destination values
relative to the baseline. All other fields must be identical.
These are behavioral tests only.

| Change | Changed destinations | Expected output SHA-256 |
|---|---:|---|
| Baseline | 0 | 203b59333ce1dcfa795981a3d851ddb6827169332c4dac9c3fbb7bd9405a21cf |
| ORI truncate source | 16 | f0d81afda944640ed943a70544495756112cfcf967781cafe39dbf2ee418b067 |
| ANDI sign extend immediate | 12 | 51fd363065539071fe7cc1f2839cf9a8168f31eac7b5f8a1aee457fa9f7d0332 |
| XORI use OR | 12 | ac515e4bb0f6c81456f5e3eb39f6052c14846a380eeb447164312f962435c185 |
| LUI zero extend result | 8 | 13a9ab0cd2466f6160aa641f6e0ff2ddaa362dcda8ee829fb9a9d4b24e5bf611 |
| ADDIU zero extend result | 12 | 903db6059d302f74b354985abdac9ba3e86ec998186a3fc426bdbb475aa9ca9d |
| DADDIU zero extend immediate | 24 | e00b31ecdb5a756c7517b9311cce4bc3dfc159a29929f612040e35ebce7b49ac |
