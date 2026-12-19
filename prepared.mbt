///|
/// A parsed baseline intended for repeated comparisons in one batch.
struct PreparedBaseline {
  scan : DocumentScan
}

///|
/// Parse once. An invalid baseline yields inconclusive reports on every check.
pub fn prepare_baseline(baseline : Bytes) -> PreparedBaseline {
  { scan: scan_document(baseline, "baseline"), }
}

///|
/// Check one candidate and return a report independent of prior calls.
pub fn PreparedBaseline::check(
  self : PreparedBaseline,
  candidate : Bytes,
  align_by_position~ : Bool = false,
) -> Report {
  let report = compare_scans(
    self.scan,
    scan_document(candidate, "candidate"),
    align_by_position,
  )
  // Error sites can originate in the retained scan. Detach their arrays
  // before exposing them to callers. Page results are already per call.
  let diagnostics = report.diagnostics.map(issue => {
    ..issue,
    stream: issue.stream.map(site => {
      ..site,
      form_path: site.form_path.map(path => path.copy()),
    }),
    baseline: issue.baseline.map(site => {
      ..site,
      actual_text: site.actual_text.map(t => { ..t, unicode: t.unicode.copy(), }),
      unicode: site.unicode.map(values => values.copy()),
      form_path: site.form_path.map(path => path.copy()),
    }),
  })
  { ..report, diagnostics, }
}
