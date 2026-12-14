///|
test "decoded program fingerprint uses SHA-256" {
  assert_eq(
    fingerprint(b"abc"),
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
  )
}

///|
test "invalid PDF cannot have a complete font inventory" {
  let report = inspect_pdf_fonts(b"not a pdf")
  assert_eq(report.exit_code, 2)
  assert_eq(report.outcome, "inconclusive")
  assert_eq(report.fonts.length(), 0)
  assert_eq(report.pdf_sha256, Some(fingerprint(b"not a pdf")))
}
