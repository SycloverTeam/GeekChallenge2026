# Web archive notes

## Provenance and mapping

Seven challenge directories were matched against the **local Markdown export** at `E:\GEEK2026出题\官方wp\第十七届极客大挑战官方Writeup.md`:

| Week | Challenge |
| --- | --- |
| Week1 | 术之尽头; 丹特丽安の書架 |
| Week2 | 三真借宝法; 丹特丽安の書架_revenge |
| Week3 | pickle_40K |
| Week4 | gateway_dashboard; RCE_all |

Each `wp.md` contains only its matching official Web section. Each challenge directory contains only `wp.md` and a `source/` copy; original challenge source directories are left unchanged.

## Known reproduction caveats

- Docker Desktop's Linux engine was not available during archive preparation, so no container build or end-to-end exploit was claimed as verified.
- The original `gateway_dashboard` PHP image does not explicitly install PHP's curl extension, although the datasource handler calls `curl_init()`; inspect the built image before expecting the SSRF stage to work.
- The original `RCE_all` nginx allow-list does not expose `/uploads/`, although the official exploit reads its flag output from that path. Reproducing the WP path may require publishing the PHP service directly.
- The official `RCE_all` exploit targets a pinned PHP 8.4.26 Alpine layout. Do not treat its offsets as portable to a different PHP image or SAPI.
- No images from other tracks were copied into Web challenge folders; the selected official Web sections do not embed images.

## Local-only build inputs

`.archive-work/` is intentionally excluded from Git. It contains the local official-WP extraction scratch copy, archive preparation script, source-copy manifest, and temporary analysis files. Do not commit or upload it.
