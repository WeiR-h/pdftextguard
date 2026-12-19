///|
test "ActualText accepts printable ASCII and UTF-16BE but never guesses byte encodings" {
  let token : Token = { kind: Literal(b"6"), start: 10, end: 13, }
  let a = actual_value(token)
  let b = actual_value({ ..token, kind: Hex(b"\xFE\xFF\x00\x36"), })
  assert_eq(a.unicode, ["U+0036"])
  assert_eq(a.unicode, b.unicode)
  assert_eq(a.decoded_offset, 10)
  assert_eq(a.decoded_end, 13)
  for bytes in [b"", b"\xFE\xFF", b"\xFE\xFF\xD8\x00", b"\x80", b"\x00"] {
    let rejected = try {
      ignore(actual_value({ ..token, kind: Literal(bytes), }))
      false
    } catch {
      _ => true
    }
    assert_true(rejected)
  }
}
