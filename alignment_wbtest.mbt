///|
test "nearby positions across positive and negative cells use exact tolerance" {
  for origin in [-2.0, -0.02, 0.0, 0.02, 2.0] {
    let p = identity.translate(origin - 0.004, origin + 0.004)
    let q = identity.translate(origin + 0.004, origin - 0.004)
    let index : PositionIndex = { cells: Map([]), }
    index.cells.set((cell(p.x), cell(p.y)), [0, 1])
    let found = index.first_near(q, i => i == 1 && same_pose(p, q))
    assert_eq(found, Some(1))
    let far = q.translate(0.004, 0.0)
    assert_eq(index.first_near(far, _ => same_pose(p, far)), None)
  }
}

///|
test "matrix composition keeps local text offsets after page rotation" {
  let rotate : Matrix = { a: 0, b: 1, c: -1, d: 0, x: 400, y: 20, }
  let offset = rotate.translate(10.0, 15.0)
  assert_eq(offset.x, 385.0)
  assert_eq(offset.y, 30.0)
  assert_true(
    exact_pose(offset, rotate.multiply(identity.translate(10.0, 15.0))),
  )
  assert_true(!same_pose(rotate, { ..rotate, b: -1.0, }))
  assert_true(same_bounds([0.0, 0.0, 100.0], [0.01, 0.0, 100.0]))
  assert_true(!same_bounds([0.0, 0.0], [0.0, 0.0, 100.0]))
  assert_true(!same_bounds([0.0, 0.0], [0.0, 0.0101]))
}

///|
test "a later blocked page survives the diagnostic detail limit" {
  let findings : Findings = {
    entries: [],
    pages: [{ codes: [], blocked: false, }, { codes: [], blocked: false, }],
    omitted: 0,
    blocked: false,
    aligned: 0,
    compared: 0,
    changed: 0,
    position_aligned_pages: 0,
  }
  for _ in 0..<80 {
    findings.add(note("mapping_changed", "both", "mapping", page=1))
  }
  findings.block(note("unaligned_page", "both", "bounds", page=2))
  assert_eq(findings.entries.length(), 80)
  assert_eq(findings.omitted, 1)
  assert_true(findings.blocked)
  assert_true(!findings.pages[0].blocked)
  assert_true(findings.pages[1].blocked)
  assert_eq(findings.pages[0].codes, ["mapping_changed"])
  assert_eq(findings.pages[1].codes, ["unaligned_page"])
}
