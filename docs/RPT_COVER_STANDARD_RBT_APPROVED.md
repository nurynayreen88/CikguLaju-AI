# RPT cover standard: approved RBT Year 4

The approved **RBT Year 4 cover without Kumpulan A/B** supersedes older cover examples. The RPT for A/B remains a shared document; group information stays in teaching pages. Existing curriculum, SK/SP, CS/LS, timetable, activity order and references stay unchanged. Move academic notes from old covers to the rear if not already preserved.

## Required cover
- A4 landscape, double border and original centred composition.
- Reserve the original centred school crest space, with school name once directly below. Do not invent a crest or school name.
- Rancangan Pengajaran Tahunan, prominent 2027, subject and grade, with subject-specific accent. Use the actual curriculum label for each edition.
- Teacher name once, after `Disediakan oleh:`; never a separate `NAMA GURU` field.
- Leave `Disemak oleh:` and `Disahkan oleh:` blank. No Kumpulan A/B, CikguLaju branding or unrelated notes on the cover.

Design source: the approved RBT release #1639 and its cover generator `tools/qa_rbt_approved_cover_pagination_20261201.py` at `a6f95ea3f3820e158c13ef730201975880e70d2f`. Reuse the geometry, not the obsolete early BM KSSR design. Keep the correct subject and edition; do not replace textual curriculum references with other streams' labels.

## Migration guardrails
- Preserve reviewed RBT, Muzik, PSV and Sejarah covers already on this design. Verify each other active source before replacing it.
- Candidate Word is the master; generate PDF from that same Word. Preserve the teaching tables and their native directionality. Verify pagination, repeated headers, and content with the same converter.
- Keep independent release batches for KP2027, KSSR SK, KSSR SJKC/SJKT, DLP, DPK, and PPKI. Test the cover with blank and filled profiles, including a long school/teacher name and centred crest. Check that entitlement, download behavior, and old files remain intact.
- These guidelines do not automatically replace any active document or allow release without per-source checks.
