# Liberation Sans 1.07.4 license correction

PDFTextGuard releases v0.0.1 through v0.1.1 included `LiberationSans-Regular.ttf`
with SHA-256
`f8ace1f892b2bd9dc1792ba7f097fa7588f84fed48321480e04de5390828221f`.
Its TrueType name records identify **Version 1.07.4**, copyright Red Hat, Inc.,
and the Liberation Fonts license. The previously supplied OFL text belonged
to the later Liberation font release line.

The font matches the Regular file in [PDF.js commit 4315a4be3168373e6c674fbf6723a20c50994f80](https://github.com/mozilla/pdf.js/tree/4315a4be3168373e6c674fbf6723a20c50994f80/external/standard_fonts)
byte for byte. That commit supplies the corrected [combined license](https://github.com/mozilla/pdf.js/blob/4315a4be3168373e6c674fbf6723a20c50994f80/external/standard_fonts/LICENSE_LIBERATION).

The applicable terms are GNU GPL version 2 together with the original
Liberation font exceptions, including the document embedding exception.
Here are the original, verbatim license materials and source distribution.

- [COPYING](COPYING) contains the GNU GPL v2 text.
- [License.txt](License.txt) contains the font license and exceptions.
- [LICENSE_LIBERATION](LICENSE_LIBERATION) contains the combined text preserved
  from the corrected PDF.js distribution.
- [AUTHORS](AUTHORS) accompanies the original source.
- [liberation-fonts-1.07.4.tar.gz](liberation-fonts-1.07.4.tar.gz) is the
  original 1.07.4 source distribution preserved in Debian's archive. It includes
  the SFD font sources and build scripts, including
  `src/LiberationSans-Regular.sfd`. SHA-256
  `ad98b7498dc2992f7f0868f79b65ce4a720a3acdb63ab3f1f1cb6881117a5406`.
  [Debian original source archive](https://archive.debian.org/debian/pool/main/f/fonts-liberation/fonts-liberation_1.07.4.orig.tar.gz)
  and [Fedora's original font license](https://fedoraproject.org/wiki/Licensing:LiberationFontLicense).

The source archive contains the same COPYING and License.txt bytes supplied here.
PDFTextGuard's own code is licensed under MIT. These materials and the earlier
Liberation Sans font are governed by their respective upstream terms.
