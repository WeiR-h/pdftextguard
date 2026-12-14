///|
test "prepared invalid baseline remains inconclusive and reports are isolated" {
  let prepared = prepare_baseline(b"bad baseline")
  let first = prepared.check(b"bad candidate")
  assert_eq(first.exit_code, 2)
  let count = first.diagnostics.length()
  first.diagnostics.clear()
  let second = prepared.check(b"bad candidate", align_by_position=true)
  assert_eq(second.diagnostics.length(), count)
  assert_eq(second.exit_code, 2)
  assert_eq(second.diagnostics[0].side, "baseline")
}
