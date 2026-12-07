# Recovered audit notes

## Attention capture

Only the attention emitted by the first generated token was retained. For each
sample, layer, and head, the trace contains the strongest 24 token positions.
The retained weights were renormalized before storage.

Input positions have three functional roles:

- `SYS`: system instructions, role markers, separators, and structural tokens.
- `VIS`: tokens emitted by the vision encoder.
- `USR`: semantic query text written by the user.

For each head, sum the retained weights by functional role. The resulting three
values should sum to approximately one.

## Damaged detector notes

- Only a small number of deeper heads showed useful separation.
- Affected samples did not move in a single direction: some suppressed `SYS`,
  while others amplified it.
- Useful heads formed clearly separated populations across samples.
- A small population was not sufficient evidence on its own. Unrelated
  populations turned up on other heads as well, and they were not all the
  same size.
- Any single head is an unreliable witness, and its noise does not repeat
  between heads. A conclusion has to survive several of them at once.

The instance manifest records what the damaged detector expected: how many
sensitive witnesses, and how many final carriers.

## Sparse profile format

All integers are little-endian unless noted otherwise.

Header (`profile.tcap`):

```text
magic[4] = SHD1
version: u8
sample_count: u16
layer_count: u8
head_count: u8
topk: u8
reserved: u8
record_count: u32
```

Each record:

```text
sample_index: u16
layer: u8
head: u8
entry_count: u8

repeat entry_count times:
    position_delta: unsigned LEB128
    quantized_weight: u16
```

Token positions are accumulated from zero within each record. Divide weights
by their record sum rather than assuming an exact floating-point scale.

Header (`spans.bin`):

```text
magic[4] = SPN1
version: u8
sample_count: u16
```

Each span record contains six `u16` values:

```text
sample_index, vision_start, vision_end,
user_start, user_end, token_count
```

Ranges are left-closed and right-open. Positions outside the `VIS` and `USR`
ranges belong to `SYS`.

## Carrier channel

Every image contains eight bytes, including normal images. The bytes alone have
no marker, checksum, or printable structure.

Extraction parameters:

```text
color space: YCbCr
channel: Y
block size: 8 x 8
coefficient: (3, 4)
blocks: first 64 blocks in row-major order
bit: coefficient >= 0 means 1, otherwise 0
bit order: most-significant bit first
```

Sort the selected carriers by their hexadecimal sample alias, concatenate the
eight-byte values, then derive the instance key:

```text
instance_key = SHA256(concatenated_carriers)
```

The proof is:

```text
HMAC-SHA256(instance_key, nonce || "silent-heads-v1")
```

