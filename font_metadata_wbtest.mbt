///|
test "Unicode TrueType name version is read from the actual table" {
  let data = b"\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00name\x00\x00\x00\x00\x00\x00\x00\x1c\x00\x00\x00\x16\x00\x00\x00\x01\x00\x12\x00\x03\x00\x01\x04\x09\x00\x05\x00\x04\x00\x00\x00V\x002"
  let report = inspect_font_metadata(data)
  assert_eq(report.outcome, "available")
  assert_eq(report.records.length(), 1)
  assert_eq(report.records[0].name_id, 5)
  assert_eq(report.records[0].value, "V2")
  assert_eq(report.records[0].language_id, 0x0409)
}

///|
test "an absent name table produces an unavailable report" {
  let data = b"\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00head\x00\x00\x00\x00\x00\x00\x00\x1c\x00\x00\x00\x00"
  let report = inspect_font_metadata(data)
  assert_eq(report.outcome, "unavailable")
  assert_eq(report.exit_code, 2)
  assert_true(report.records.is_empty())
}

///|
test "invalid Unicode name records are rejected" {
  let data = b"\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00name\x00\x00\x00\x00\x00\x00\x00\x1c\x00\x00\x00\x16\x00\x00\x00\x01\x00\x12\x00\x03\x00\x01\x04\x09\x00\x0d\x00\x04\x00\x00\xD8\x00\x00A"
  let report = inspect_font_metadata(data)
  assert_eq(report.outcome, "invalid_input")
  assert_eq(report.exit_code, 2)
  assert_true(report.records.is_empty())
}

///|
test "a truncated sfnt table produces an invalid input report" {
  let data = b"\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00name\x00\x00\x00\x00\x00\x00\x00\x1c\x00\x00\x00\x16"
  assert_eq(inspect_font_metadata(data).outcome, "invalid_input")
}
