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
