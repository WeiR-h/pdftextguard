///|
/// Run against the same reviewed exports shipped to library consumers.
fn fixture(name : String) -> Bytes raise {
  @fs.read_file_to_bytes("verification/fixtures/" + name + ".pdf")
}

///|
test "public API identifies the real PDFKit range count regression" {
  let report = @pdftextguard.check(
    fixture("pdfkit-0.18.0-300"),
    fixture("pdfkit-0.17.2-300"),
  )
  assert_eq(report.exit_code, 1)
  assert_eq(report.outcome, "regression")
  let issue = report.diagnostics[0]
  assert_eq(issue.code, "cmap_syntax")
  assert_eq(issue.side, "candidate")
  assert_eq(issue.page, Some(1))
  let evidence = issue.cmap.unwrap()
  assert_eq(evidence.cmap_object.unwrap().number, 17)
  assert_eq(evidence.span.operator, "beginbfrange")
  assert_eq(evidence.span.decoded_offset, 243)
  assert_eq(evidence.span.decoded_end, 257)
  assert_eq(evidence.declared, Some(1))
  assert_eq(evidence.observed, Some(2))
}

///|
test "a compressed quote preserves text and reports a change only on page two" {
  let original = fixture("quote-classic")
  let prepared = @pdftextguard.prepare_baseline(original)
  let compressed = fixture("quote-compressed")
  let clean = prepared.check(compressed)
  assert_eq(clean.exit_code, 0)
  assert_eq(clean.compared_glyphs, 224)
  assert_eq(clean.page_results.length(), 2)
  let changed = prepared.check(fixture("quote-wrong-unicode"))
  assert_eq(changed.exit_code, 1)
  assert_eq(changed.page_results[0].outcome, "pass")
  assert_eq(changed.page_results[1].outcome, "regression")
  assert_eq(changed.page_results[1].diagnostic_codes, ["mapping_changed"])
  assert_eq(changed.diagnostics[0].candidate.unwrap().page, 2)
  let blocked = prepared.check(fixture("quote-encrypted"))
  assert_eq(blocked.exit_code, 2)
  assert_eq(blocked.outcome, "inconclusive")
  let again = prepared.check(compressed)
  assert_eq(again.compared_glyphs, clean.compared_glyphs)
  assert_eq(again.diagnostics.length(), 0)
  assert_eq(again.exit_code, 0)
}

///|
test "position matching is explicit and keeps a changed mapping visible" {
  let baseline = fixture("pdfkit-0.18.0-300")
  let candidate = fixture("draws-reordered-wrong")
  let strict = @pdftextguard.check(baseline, candidate)
  assert_eq(strict.exit_code, 2)
  assert_eq(strict.diagnostics[0].code, "unaligned_glyph")
  let by_position = @pdftextguard.check_by_position(baseline, candidate)
  assert_eq(by_position.exit_code, 1)
  assert_eq(by_position.position_aligned_pages, 1)
  assert_true(by_position.mismatched_occurrences > 0)
  assert_true(
    by_position.page_results[0].diagnostic_codes.contains("mapping_changed"),
  )
}

///|
test "a different cross-reference encoding preserves the embedded quote font" {
  let classic = @pdftextguard.inspect_pdf_fonts(fixture("quote-classic"))
  let packed = @pdftextguard.inspect_pdf_fonts(fixture("quote-compressed"))
  assert_eq(classic.exit_code, 0)
  assert_eq(packed.exit_code, 0)
  assert_eq(packed.page_count, 2)
  assert_true(classic.pdf_sha256 != packed.pdf_sha256)
  assert_eq(classic.fonts.length(), 1)
  assert_eq(packed.fonts.length(), 1)
  let font = packed.fonts[0]
  assert_eq(font.sha256, classic.fonts[0].sha256)
  assert_eq(font.pages, [1, 2])
  assert_eq(font.draws, 224)
  assert_true(font.distinct_gids > 0 && font.distinct_gids < font.draws)
}

///|
test "distributed Liberation Sans and OFL text identify the reviewed upstream release" {
  let dir = "verification/assets/"
  let bytes = @fs.read_file_to_bytes(dir + "LiberationSans-Regular.ttf")
  let license = @fs.read_file_to_bytes(dir + "LICENSE_LIBERATION")
  assert_eq(
    @crypto.bytes_to_hex_string(@crypto.sha256(bytes)),
    "76d04c18ea243f426b7de1f3ad208e927008f961dc5945e5aad352d0dfde8ee8",
  )
  assert_eq(
    @crypto.bytes_to_hex_string(@crypto.sha256(license)),
    "93fed46019c38bbe566b479d22148e2e8a1e85ada614accb0211c37b2c61c19b",
  )
  let info = @pdftextguard.inspect_font_metadata(bytes)
  assert_eq(info.exit_code, 0)
  for
    (id, expected) in [
      (1, "Liberation Sans"),
      (5, "Version 2.1.5"),
      (13, "Licensed under the SIL Open Font License, Version 1.1"),
      (14, "http://scripts.sil.org/OFL"),
    ] {
    assert_true(info.records.any(r => r.name_id == id && r.value == expected))
  }
}
