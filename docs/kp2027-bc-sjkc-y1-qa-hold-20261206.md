# KP2027 Bahasa Cina SJKC Tahun 1 — QA HOLD (2026-12-06)

## Source & timetable
- BPK DK ISBN 978-967-420-804-2: 10 SK, 19 SP.
- Textbook 语航家 ISBN 978-629-476-272-5: 21 units, instructional printed pages 1–127.
- 12 periods per week: [Dewan Rakyat Hansard, 26 November 2026](https://hansard.parlimen.gov.my/hansard/dewan-rakyat/2026-11-26?search=undefined).
- [Official 2027 academic calendar](https://www.kabinet.gov.my/storage/2026/12/Kalendar-Akademik-Tahun-2027.pdf).
- **Working assumption only:** 30 min periods grouped into two periods per RPH; six RPH per nominal week. Using CikguLaju cutoffs 14 May / 5 November, excluding CNY, March/August term break and assessment week, planning envelope 17+21 weeks = up to 228 nominal sessions **before** school/public-holiday and actual timetable exclusions. Neither official annual total nor an approved PPPBT allocation.
- 87 core RPH candidates cover all 21 units and 19 SP; 4.3.1 is reserved for second half. Additional differentiated practice, integrated sessions and assessments require a verified annual schedule.

## Reproduction and QA
Install python-docx, PyMuPDF, LibreOffice Writer and Noto CJK fonts. Run:
```sh
python tools/build_kp2027_bc_sjkc_y1.py --output /tmp/kp2027-bc-core
```
Local QA: 87 DOCX, 87 PDFs from DOCX, each single A4 page; title, objectives, success criteria, SK/SP and required labels checked. Six contact sheets visually inspected; sample PDP036 rendered.
Private draft archive: https://drive.google.com/file/d/18fDWJbvZvOoGHP3bQ1p5zC-t3DhEpptC/view
SHA256: 808f1be7bc1a95cc9c3e4323bf642516acb059eb1fa7aef0bec63144a0509fcf

## Release gates
- [x] Source audit and crosswalk.
- [x] Draft core pack, Word/PDF local technical QA.
- [ ] Official PPPBT/teachers' guide or approved annual unit allocations; confirmed school timetable.
- [ ] Full annual week-to-PdP map and expanded RPH; academic review.
- [ ] Isolated staging integration and authenticated teacher export test.
- [ ] Explicit release readiness.
No production registration, feature flag, route or LIVE change.

## Annual proposal update
216 proposed sessions: 96 first half, 120 second half, plus 12 reserve slots. 87 core, 87 specific reinforcement, 39 second-half applications, 3 consolidation. Unit order, 21 units and 19 SP preserved. 4.3.1 starts in second half.
216 DOCX and 216 Word-derived single-page A4 PDFs validated locally; common draft RPT 33 pages, all 216 titles and objectives checked and no blank page. Visual samples inspected. Actual school timetable and academic approval pending.
[Annual proposed ZIP](https://drive.google.com/file/d/1cwEa0WItOFTFLpkoSYQWwtruTiEPDpEy/view), SHA256 dc34c6a1eb3659951d7811d4953190d45ad2157d29d6aa509a7de0f342aa9b60.
Build: `python tools/annual_bc.py --output annual_draft && python tools/render_annual_bc.py`. Draft-only CI configured; not LIVE.


## 7 December teacher-review revision — still on hold

- All 216 RPH contain the actual measurable success criterion in the reflection field, not a generic goal count. Unit numbers appear with the official Chinese unit titles. Word→PDF local verification passed all 216 one-page plans.
- Common A/B RPT preserves the verified textbook order, 21 units, 19 standards and second-half-only constraint for 4.3.1. Its 33 pages no longer include nominal lesson dates or weeks that could be mistaken for a school-specific timetable. The appendix uses the current KPM official circular, [Surat Siaran KPM Bil. 1 Tahun 2026: Kalendar Akademik 2027](https://www.moe.gov.my/surat-siaran-kpm-bil1-tahun-2027-kalendar-akademik), and distinguishes product cutoffs from official school breaks.
- The Deputy Minister's 26 November Hansard confirms the weekly 12-period reference, not 216 annual lessons or paired sessions. Await school timetable, teacher guide/PPPBT or academic unit allocation confirmation before public release.
- Local archive QA: 216 RPH Word/PDF pairs, shared RPT Word/PDF, data and evidence. No routing, access/quota, web flag or production changes.
