///|
/// Use the public library directly, including when Python is unavailable.
/// A whole-file hash and a decoded font hash establish different facts.
fn read_audit_json(name : String) -> Json raise {
  @json.parse(
    @fs.read_file_to_string("verification/" + name),
    reject_duplicate_keys=true,
  )
}

///|
fn audit_sha256(path : String) -> String raise {
  @crypto.bytes_to_hex_string(@crypto.sha256(@fs.read_file_to_bytes(path)))
}

///|
test "the two active fonts and the retired font have distinct provenance" {
  guard read_audit_json("assets/license-lock.json")
    is {
      "files": files,
      "liberation": {
        "font": String(font),
        "licenseFile": String(license),
        "license": "OFL-1.1",
        "nameVersion": "Version 2.1.5",
        ..
      },
      "quote": {
        "font": { "version": "1.510", "licenseSha256": String(quote_hash), .. },
        "licenseFile": String(quote_license),
        ..
      },
      "legacyLiberation": {
        "fontSha256": String(retired_hash),
        "nameVersion": "Version 1.07.4",
        "gplText": String(gpl),
        "exceptionText": String(exception),
        "combinedLicense": String(combined),
        "sourceArchive": String(source),
        ..
      },
      ..
    } else {
    fail("Incomplete font provenance in license-lock.json")
  }
  let hashes : Map[String, String] = @json.from_json(files)
  assert_true(hashes[font] != retired_hash)
  assert_eq(hashes[quote_license], quote_hash)
  assert_true(hashes[license] != hashes[combined])
  assert_true(hashes[gpl] != hashes[exception])
  for path in [font, license, quote_license, gpl, exception, combined, source] {
    assert_eq(audit_sha256(path), hashes[path])
  }
  let legacy = @fs.read_file_to_string(combined)
  assert_true(legacy.contains("GNU GENERAL PUBLIC LICENSE"))
  assert_true(
    legacy.contains(
      "As a special exception, if you create a document which uses this font",
    ),
  )
}

///|
test "all reviewed exports agree with the locked font inventory and its limits" {
  guard read_audit_json("assets/license-lock.json")
    is {
      "files": files,
      "embeddedPrograms": programs,
      "liberation": { "fixtures": latin, .. },
      "quote": { "fixtures": quotes, .. },
      ..
    } else {
    fail("Missing fixture list or embedded font hashes")
  }
  guard read_audit_json("acceptance-results.json")
    is { "inventoryMatrix": { "inconclusive": reasons, .. }, .. } else {
    fail("Missing inventory expectations")
  }
  let hashes : Map[String, String] = @json.from_json(files)
  let subsets : Map[String, String] = @json.from_json(programs)
  let blocked : Map[String, String] = @json.from_json(reasons)
  let exports : Array[String] = @json.from_json(latin)
  let quotations : Array[String] = @json.from_json(quotes)
  assert_eq(exports.length(), 50)
  assert_eq(quotations.length(), 4)
  assert_eq(subsets.length(), 50)
  assert_eq(blocked.length(), 14)
  let seen : Map[String, Bool] = Map([])
  let origins : Map[String, Bool] = Map([])
  let mut complete = 0
  for name in exports + quotations {
    assert_false(seen.contains(name))
    seen[name] = true
    let path = "verification/fixtures/" + name
    let report = @pdftextguard.inspect_pdf_fonts(@fs.read_file_to_bytes(path))
    assert_eq(report.pdf_sha256, Some(hashes[path]))
    match blocked.get(name) {
      Some(reason) => {
        assert_eq(report.exit_code, 2)
        assert_eq(report.outcome, "inconclusive")
        assert_eq(report.message, Some(reason))
      }
      None => {
        assert_eq(report.exit_code, 0)
        assert_eq(report.outcome, "complete")
        assert_eq(report.message, None)
        assert_false(report.fonts.is_empty())
        complete += 1
      }
    }
    // Even a partial report must not attribute a font to the wrong family.
    for item in report.fonts {
      assert_eq(subsets.get(name), Some(item.sha256))
      assert_true(item.distinct_gids > 0 && item.distinct_gids <= item.draws)
      assert_true(item.decoded_bytes > 0 && !item.pages.is_empty())
      let mut previous = 0
      for page in item.pages {
        assert_true(previous < page && page <= report.page_count)
        previous = page
      }
      let is_quote = quotations.contains(name)
      if origins.get(item.sha256) is Some(known) {
        assert_eq(known, is_quote)
      }
      origins[item.sha256] = is_quote
    }
  }
  assert_eq(complete, 40)
  assert_eq(origins.length(), 6)
  for path, _ in hashes {
    if path.has_suffix(".pdf") {
      assert_true(
        seen.contains(
          path.strip_prefix("verification/fixtures/").unwrap().to_owned(),
        ),
      )
    }
  }
}
