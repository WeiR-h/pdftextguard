///|
/// One decoded FontFile2 stream reached by painted text.
/// Object references and the resource label describe its first draw.
#derive(@json.ToJson)
pub struct EmbeddedFont {
  font_file_object : ObjectRef
  first_font_object : ObjectRef?
  first_resource : String
  first_family : String
  decoded_bytes : Int32
  sha256 : String
  metadata_status : String
  pages : Array[Int32]
  mut draws : Int32
  mut distinct_gids : Int32
}

///|
pub extend EmbeddedFont with @json.ToJson::{to_json}

///|
/// Only covers fonts reached through supported text drawing operators.
#derive(@json.ToJson)
pub struct FontInventory {
  schema_version : Int32
  tool_version : String
  outcome : String
  exit_code : Int32
  pdf_sha256 : String?
  page_count : Int32
  fonts : Array[EmbeddedFont]
  message : String?
}

///|
pub extend FontInventory with @json.ToJson::{to_json}

///|
fn fingerprint(bytes : Bytes) -> String {
  @crypto.bytes_to_hex_string(@crypto.sha256(bytes))
}

///|
pub fn inventory_input_error(message : String) -> FontInventory {
  {
    schema_version: 1,
    tool_version: version,
    outcome: "invalid_input",
    exit_code: 2,
    pdf_sha256: None,
    page_count: 0,
    fonts: [],
    message: Some(message),
  }
}

///|
/// Hash the decoded font program, independent of stream compression.
/// The presence of a subset hash does not identify its upstream license.
pub fn inspect_pdf_fonts(bytes : Bytes) -> FontInventory {
  if bytes.length() > max_file_bytes {
    return inventory_input_error("PDF exceeds the 32 MiB input limit")
  }
  let scan = scan_document(bytes, "document")
  let fonts : Array[EmbeddedFont] = []
  let seen : Map[Int32, EmbeddedFont] = Map([])
  let glyphs : Map[Int32, Map[Int32, Bool]] = Map([])
  let mut message = if scan.blocked {
    Some("document scan incomplete")
  } else {
    None
  }
  if scan.blocked {
    for note in scan.diagnostics {
      if note.code == "invalid_input" || note.code == "unsupported" {
        message = Some(note.message)
        break
      }
    }
  }
  for page in scan.pages {
    for draw in page.glyphs {
      let font = draw.trace.font
      let info = font.data
      guard info.file is Some(file) else {
        message = Some("missing FontFile2 reference")
        continue
      }
      let item = match seen.get(file.number) {
        Some(cached) => cached
        None => {
          if fonts.length() >= 128 {
            message = Some("inventory exceeds 128 embedded fonts")
            break
          }
          let item : EmbeddedFont = {
            font_file_object: file,
            first_font_object: info.object,
            first_resource: font.resource,
            first_family: name_string(info.family),
            decoded_bytes: info.program.length(),
            sha256: fingerprint(info.program),
            metadata_status: inspect_font_metadata(info.program).outcome,
            pages: [],
            draws: 0,
            distinct_gids: 0,
          }
          seen.set(file.number, item)
          glyphs.set(file.number, Map([]))
          fonts.push(item)
          item
        }
      }
      item.draws += 1
      let distinct = glyphs[file.number]
      if !distinct.contains(draw.glyph.gid) {
        distinct.set(draw.glyph.gid, true)
        item.distinct_gids += 1
      }
      if item.pages.last() != Some(draw.trace.page) {
        item.pages.push(draw.trace.page)
      }
    }
  }
  if fonts.is_empty() && message is None {
    message = Some("no supported painted fonts")
  }
  {
    schema_version: 1,
    tool_version: version,
    outcome: if message is None {
      "complete"
    } else {
      "inconclusive"
    },
    exit_code: if message is None {
      0
    } else {
      2
    },
    pdf_sha256: Some(fingerprint(bytes)),
    page_count: scan.page_count,
    fonts,
    message,
  }
}
