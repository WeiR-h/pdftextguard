///|
test "FlateDecode accepts empty streams and exact byte budgets" {
  let empty = @zlib.compress(b"")
  assert_eq(inflate_bounded(empty, 0), b"")
  let source = Bytes::makei(49153, i => (i % 251).to_byte())
  let compressed = @zlib.compress(source[:])
  assert_eq(inflate_bounded(compressed, source.length()), source)
}

///|
test "FlateDecode keeps an exceeded budget distinct from an invalid stream" {
  let source = Bytes::make(65537, b'A')
  let compressed = @zlib.compress(source[:])
  for limit in [0, 1, 16384, source.length() - 1] {
    let exceeded = try {
      ignore(inflate_bounded(compressed, limit))
      false
    } catch {
      Unsupported(message) => message.contains("size limit")
      _ => false
    }
    assert_true(exceeded)
  }
}

///|
test "FlateDecode rejects incomplete, checksum-mismatched and surplus input" {
  let valid = @zlib.compress(b"sample")
  let damaged = valid.to_array()
  damaged[damaged.length() - 1] = damaged[damaged.length() - 1] ^ b'\x01'
  let bad_checksum = Bytes::from_array(damaged)
  let truncated = Bytes::makei(valid.length() - 1, i => valid[i])
  let trailing = Bytes::makei(valid.length() + 1, i => {
    if i == valid.length() {
      b'\x00'
    } else {
      valid[i]
    }
  })
  for input in [b"", b"bad header", truncated, bad_checksum, trailing] {
    let invalid = try {
      ignore(inflate_bounded(input, 32))
      false
    } catch {
      Invalid(_) => true
      _ => false
    }
    assert_true(invalid)
  }
}
