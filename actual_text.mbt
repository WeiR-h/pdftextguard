///|
/// A replacement declared by one inline Span. Offsets include string delimiters
/// and refer to the decoded stream in the surrounding UseSite.
#derive(@json.ToJson)
pub struct ActualText {
  unicode : Array[String]
  decoded_offset : Int32
  decoded_end : Int32
}

///|
pub extend ActualText with @json.ToJson::{to_json}

///|
priv struct Replacement {
  text : ActualText
  first : Int32
}

///|
fn actual_value(token : Token) -> ActualText raise GuardError {
  let bytes = token.as_string()
  if bytes.is_empty() || bytes.length() > 256 {
    raise Unsupported("empty or excessive ActualText")
  }
  let values : Array[Int32] = []
  if bytes.length() >= 2 && bytes[0] == b'\xFE' && bytes[1] == b'\xFF' {
    guard utf16_scalars(bytes[2:].to_owned()) is Some(scalars) else {
      raise Unsupported("invalid UTF-16BE ActualText")
    }
    values.append(scalars)
  } else {
    // Printable ASCII has the same meaning in PDFDocEncoding.
    for byte in bytes {
      if byte.to_int() < 32 || byte.to_int() > 126 {
        raise Unsupported("unverified ActualText encoding")
      }
      values.push(byte.to_int())
    }
  }
  {
    unicode: unicode_labels(values),
    decoded_offset: token.start,
    decoded_end: token.end,
  }
}

///|
fn ContentScan::begin_actual(
  self : ContentScan,
  op : String,
  args : Array[Token],
) -> Unit raise GuardError {
  if op != "BDC" ||
    self.marked_depth != 0 ||
    !self.form_path.is_empty() ||
    args.length() != 5 ||
    args[0].as_name() != b"Span" ||
    args[2].as_name() != b"ActualText" {
    raise Unsupported("unsupported ActualText scope")
  }
  self.output.has_actual = true
  self.replacement = Some({
    text: actual_value(args[3]),
    first: self.output.glyphs.length(),
  })
}

///|
fn ContentScan::end_actual(self : ContentScan) -> Unit raise GuardError {
  guard self.replacement is Some(span) else { return }
  let glyphs = self.output.glyphs
  if glyphs.length() == span.first {
    raise Unsupported("ActualText without painted text")
  }
  let first = glyphs[span.first].trace
  let last = glyphs[glyphs.length() - 1].trace
  if first.operator_offset != last.operator_offset ||
    first.string_offset != last.string_offset {
    raise Unsupported("ActualText spans multiple drawing strings")
  }
  self.replacement = None
}

///|
// First check all boundaries. A reordered run may still contain the same
// glyphs, but a span may only be compared as one ordered unit.
fn paired_actual(old : GlyphUse, current : GlyphUse) -> Bool {
  match (old.trace.actual, current.trace.actual) {
    (None, None) => true
    (Some(_), Some(_)) =>
      old.byte_index == current.byte_index &&
      old.trace.length == current.trace.length
    _ => false
  }
}

///|
fn actual_changed(old : GlyphUse, current : GlyphUse) -> Bool {
  match (old.trace.actual, current.trace.actual) {
    (Some(a), Some(b)) => old.byte_index == 0 && a.unicode != b.unicode
    _ => false
  }
}
