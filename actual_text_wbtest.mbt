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

///|
test "ActualText byte budget counts UTF-16BE BOM and surrogate pairs" {
  let ascii : Token = {
    kind: Literal(Bytes::make(256, b'A')),
    start: 7,
    end: 265,
  }
  let text = actual_value(ascii)
  assert_eq(text.unicode.length(), 256)
  assert_eq(text.decoded_end, 265)
  let pair : Token = {
    ..ascii,
    kind: Hex(b"\xFE\xFF\xD8\x3D\xDE\x00"),
    end: 21,
  }
  let emoji = actual_value(pair)
  assert_eq(emoji.unicode, ["U+1F600"])
  assert_eq(emoji.decoded_offset, 7)
  assert_eq(emoji.decoded_end, 21)
  for
    bytes in [
      Bytes::make(257, b'A'),
      b"\xFE\xFF\x00",
      b"\xFE\xFF\xDC\x00",
      b"\xFE\xFF\xD8\x00\x00\x41",
      b"\x7F",
      b"\x1F",
    ] {
    let blocked = try {
      ignore(actual_value({ ..ascii, kind: Hex(bytes), }))
      false
    } catch {
      Unsupported(_) => true
      _ => false
    }
    assert_true(blocked)
  }
}
