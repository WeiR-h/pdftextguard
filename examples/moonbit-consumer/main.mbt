///|
extern "js" fn set_exit_code(code : Int32) -> Unit =
  #| code => { process.exitCode = code; }

///|
fn compare_files(baseline : String, candidate : String) -> @guard.Report {
  let old = @fs.read_file_to_bytes(baseline) catch {
    _ => return @guard.input_error("baseline", "cannot read baseline PDF")
  }
  let current = @fs.read_file_to_bytes(candidate) catch {
    _ => return @guard.input_error("candidate", "cannot read candidate PDF")
  }
  @guard.check(old, current)
}

///|
fn main {
  let argv = @env.args()
  if argv.length() == 4 && argv[2] == "--pdf-fonts" {
    let report = try {
      @guard.inspect_pdf_fonts(@fs.read_file_to_bytes(argv[3]))
    } catch {
      _ => @guard.inventory_input_error("cannot read PDF")
    }
    println(@json.to_json(report).stringify(indent=2))
    set_exit_code(report.exit_code)
    return
  }
  if argv.length() >= 5 && argv[2] == "--series" {
    let baseline = @fs.read_file_to_bytes(argv[3]) catch {
      _ => {
        let report = @guard.input_error("baseline", "cannot read baseline PDF")
        println(@json.to_json([report]).stringify())
        set_exit_code(2)
        return
      }
    }
    let prepared = @guard.prepare_baseline(baseline)
    let reports : Array[@guard.Report] = []
    let mut status = 0
    for i in 4..<argv.length() {
      let report = try {
        prepared.check(@fs.read_file_to_bytes(argv[i]))
      } catch {
        _ => @guard.input_error("candidate", "cannot read candidate PDF")
      }
      reports.push(report)
      if report.exit_code > status {
        status = report.exit_code
      }
    }
    println(@json.to_json(reports).stringify())
    set_exit_code(status)
    return
  }
  if argv.length() == 4 && argv[2] == "--font-info" {
    let report = try {
      @guard.inspect_font_metadata(@fs.read_file_to_bytes(argv[3]))
    } catch {
      _ => @guard.font_metadata_input_error("cannot read font file")
    }
    println(@json.to_json(report).stringify(indent=2))
    set_exit_code(report.exit_code)
    return
  }
  let report = if argv.length() == 4 {
    compare_files(argv[2], argv[3])
  } else {
    @guard.input_error(
      "command",
      "usage: moon run --target js . -- BASELINE.pdf CANDIDATE.pdf",
    )
  }
  println(@json.to_json(report).stringify(indent=2))
  set_exit_code(report.exit_code)
}
