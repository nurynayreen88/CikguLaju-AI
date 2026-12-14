# KP2027 Bahasa Cina SJKC Year 1 — 语航家 academic hold

**Status: DRAFT / DO NOT PUBLISH.** Source audit and draft bank prepared on 2026-12-06. This is not an approved annual RPT/RPH or release to production.

## Verified source evidence

- Official DK BPK PDF: ISBN 978-967-420-804-2, 82 PDF pages. Printed DK pp. 23, 29, 35–37, 43–44. [Official source](https://bpk.moe.gov.my/kurikulum/kp2027/dokumen-kurikulum/sekolah-rendah/tahun-1/530-bahasa-cina-sjk-tahun-1/file). SHA-256 `f3e54a6ca04bf365bf7069d665782f0fd669e7b49ce989dcb8bcf5dbc749cdc8`.
- KPM textbook 语航家, ISBN 978-629-476-272-5, printed first edition 2026, The Malaya Press. All printed pages 1–130 visually checked, including reference material pp. 128–130. PDF p. 21 is printed pp. 42–43 and is out of sequence; PDF p. 27 is a non-textbook advertisement, excluded from instructional mapping. SHA-256 `a7549d41e898fb8bad1b03d3aeeebddc70a3fce2a425618a6c4d879c5e3c35f3`.
- Parliament Hansard, 26 Nov 2026: [12 periods per week for Bahasa Cina Tahap 1 SJKC](https://hansard.parlimen.gov.my/hansard/dewan-rakyat/2026-11-26?search=undefined). This does not establish annual planned PdP.
- 10 SK, 19 SP. DK stipulates that 4.3.1 begins during the second half of Year 1. All candidates with that SP carry an explicit constraint.

## Draft PdP mapping (common A/B, no week/date allocation)

| Unit | Printed pages | PdP numbers |
|---|---|---|
| 1. 新的开始 | 1–3 | 1–3 |
| 2. 生活中的韵母 | 4–7 | 4–6 |
| 3. 声母小镇 | 8–17 | 7–15 |
| 4. 数字王国 | 18–24 | 16–20 |
| 5. 图文王国 | 25–30 | 21–24 |
| 6. 部件王国 | 31–36 | 25–28 |
| 7. 生活王国 | 37–42 | 29–32 |
| 8. 我是安全小超人 | 43–48 | 33–36 |
| 9. 健康守卫站 | 49–54 | 37–40 |
| 10. 温暖的爱 | 55–60 | 41–44 |
| 11. 让友情开花 | 61–66 | 45–48 |
| 12. 和情绪做朋友 | 67–72 | 49–52 |
| 13. 最重要的东西 | 73–78 | 53–55 |
| 14. 平安回家 | 79–84 | 56–59 |
| 15. 走进绿色天地 | 85–92 | 60–63 |
| 16. 大自然的旅客 | 93–100 | 64–68 |
| 17. 屏幕内外的生活 | 101–106 | 69–72 |
| 18. 餐桌上的故事 | 107–112 | 73–76 |
| 19. 我是谁？ | 113–116 | 77–79 |
| 20. 纸上的春天 | 117–122 | 80–83 |
| 21. 好多的为什么？ | 123–127 | 84–87 |

87 original Chinese-language candidate lessons reference printed textbook pages and DK SK/SP; they cover 127/127 instructional pages and 19/19 SP. The 60-minute design is provisional. Supplementary picture-book resource for 3.2.1 is separately identified, not asserted to be in the scanned book.

Local structural QA passed: `KP2027_BC_SJKC_DRAFT_QA_OK units=21 lessons=87 SK=10 SP=19 pages=127/127`.

## Release gates

- [ ] Verify official teacher guide / PPPBT and annual teaching allocation, rather than inventing an annual RPH count.
- [ ] Validate content and timing academically (including second-half writing).
- [ ] Integrate approved bank and one complete A/B RPT with production generator. 
- [ ] Run CI, genuine authenticated teacher RPH and RPT outputs and validate Chinese fonts.
- [ ] Enable production feature only after approval and QA.

No feature flags or production routes changed in this draft.
