///|
/// One Unicode name record from a TrueType name table.
#derive(@json.ToJson)
pub struct FontNameRecord {
  name_id : Int32
  platform_id : Int32
  encoding_id : Int32
  language_id : Int32
  value : String
}

///|
pub extend FontNameRecord with @json.ToJson::{to_json}

///|
/// Observed metadata for a standalone TrueType font.
#derive(@json.ToJson)
pub struct FontMetadata {
  schema_version : Int32
  tool_version : String
  outcome : String
  exit_code : Int32
  records : Array[FontNameRecord]
  skipped_records : Int32
  message : String?
}

///|
pub extend FontMetadata with @json.ToJson::{to_json}

///|
fn relevant_name(id : Int32) -> Bool {
  match id {
    0 | 1 | 2 | 4 | 5 | 6 | 13 | 14 => true
    _ => false
  }
}

///|
fn unicode_name_platform(platform : Int32, encoding : Int32) -> Bool {
  platform == 0 ||
  (platform == 3 && (encoding == 0 || encoding == 1 || encoding == 10))
}

///|
fn read_font_names(
  data : Bytes,
) -> (Array[FontNameRecord], Int32) raise GuardError {
  if data.length() > max_file_bytes {
    raise Unsupported("font exceeds the 32 MiB input limit")
  }
  let tables = sfnt_tables(data[:])
  guard tables.get(b"name") is Some(table) else { return ([], 0) }
  let format = u16(table, 0)
  if format != 0 && format != 1 {
    raise Unsupported("unsupported TrueType name table format")
  }
  let count = u16(table, 2)
  let storage = u16(table, 4)
  if count > 4096 {
    raise Unsupported("TrueType name table exceeds 4096 records")
  }
  let records_end = 6 + count * 12
  let language_count = if format == 1 { u16(table, records_end) } else { 0 }
  let directory_end = if format == 1 {
    records_end + 2 + language_count * 4
  } else {
    records_end
  }
  if storage < directory_end || storage > table.length() {
    raise Invalid("invalid TrueType name string storage offset")
  }
  let records : Array[FontNameRecord] = []
  let mut skipped = 0
  let mut decoded_bytes = 0
  for i in 0..<count {
    let record = 6 + i * 12
    let platform = u16(table, record)
    let encoding = u16(table, record + 2)
    let language = u16(table, record + 4)
    let id = u16(table, record + 6)
    let length = u16(table, record + 8)
    let offset = u16(table, record + 10)
    let raw = sfnt_view(table, storage + offset, length)
    if !relevant_name(id) {
      continue
    }
    if !unicode_name_platform(platform, encoding) || raw.length() == 0 {
      skipped += 1
      continue
    }
    decoded_bytes += length
    if decoded_bytes > 256 * 1024 {
      raise Unsupported("name metadata exceeds the 256 KiB decoding budget")
    }
    guard utf16_scalars(raw.to_owned()) is Some(scalars) else {
      raise Invalid("TrueType Unicode name record is not valid UTF-16BE")
    }
    let value = StringBuilder()
    for scalar in scalars {
      value.write_char(scalar.unsafe_to_char())
    }
    records.push({
      name_id: id,
      platform_id: platform,
      encoding_id: encoding,
      language_id: language,
      value: value.to_string(),
    })
  }
  (records, skipped)
}

///|
pub fn font_metadata_input_error(message : String) -> FontMetadata {
  {
    schema_version: 1,
    tool_version: version,
    outcome: "invalid_input",
    exit_code: 2,
    records: [],
    skipped_records: 0,
    message: Some(message),
  }
}

///|
/// Read Unicode family, version, copyright and license records verbatim.
/// The API supplies observed declarations for comparison with upstream licenses.
pub fn inspect_font_metadata(data : Bytes) -> FontMetadata {
  let (records, skipped_records) = read_font_names(data) catch {
    error =>
      return {
        schema_version: 1,
        tool_version: version,
        outcome: guard_code(error),
        exit_code: 2,
        records: [],
        skipped_records: 0,
        message: Some(guard_message(error)),
      }
  }
  let available = !records.is_empty()
  {
    schema_version: 1,
    tool_version: version,
    outcome: if available {
      "available"
    } else {
      "unavailable"
    },
    exit_code: if available {
      0
    } else {
      2
    },
    records,
    skipped_records,
    message: if available {
      None
    } else {
      Some("no supported Unicode name records")
    },
  }
}
