# Third-party components

JuPedSim's own source code is licensed under the LGPL-3.0-or-later, see
[LICENSE](LICENSE). The packages we distribute, both the wheels and the source
package, also contain the components listed here. Some parts of CGAL are
licensed under the GPL-3.0-or-later. Distributing a JuPedSim package, also as
part of a product, is therefore subject to the GPL.

The full licence texts are in [LICENSES](LICENSES), in the licence files of the
components and at the end of this file.

## Compiled into the wheels

| Component | Licence | Licence text |
|---|---|---|
| CGAL: 2D and 3D triangulations, arrangements, Boolean set operations, visibility, polygon mesh processing, surface mesh, surface mesh shortest path, AABB tree and the packages they use | GPL-3.0-or-later | `LICENSES/GPL-3.0-or-later.txt` |
| CGAL: kernels, number types, intersections, CORE and other foundation packages | LGPL-3.0-or-later | `LICENSES/LGPL-3.0-or-later.txt` |
| Boost | BSL-1.0 | `LICENSES/BSL-1.0.txt` |
| Perfetto SDK | Apache-2.0 | `LICENSES/Apache-2.0.txt` |
| fmt | MIT | `third-party/fmt/LICENSE` |
| pybind11 | BSD-3-Clause | `third-party/pybind11/LICENSE` |
| pybind11: `function_ref.h`, from LLVM | Apache-2.0 WITH LLVM-exception | `LICENSES/Apache-2.0.txt`, `LICENSES/LLVM-exception.txt` |
| Rust standard library | MIT OR Apache-2.0 | `LICENSES/Apache-2.0.txt` |
| Rust crates approx, cxx, geo, geo-types, hash32, heapless, link-cplusplus, log, num-traits, robust, rstar, smallvec, stable_deref_trait, thiserror | Apache-2.0 (approx), MIT OR Apache-2.0 (all others) | `LICENSES/Apache-2.0.txt` |
| Rust crates float_next_after, geographiclib-rs, libm | MIT | below |
| Rust crate byteorder | Unlicense OR MIT | used under the Unlicense, which sets no conditions |
| Rust crate foldhash | Zlib | below |

CGAL is also available under a commercial licence from GeometryFactory.
JuPedSim uses it under the open source licences above.

To list the Rust crates again after a dependency change, run in
`libfloorfield`:

    cargo tree -e normal,no-proc-macro --target all --prefix none -f "{p} {l}"

## Only in the source package

The source package contains the sources of the C++ components above, including
parts of CGAL that JuPedSim does not use, and two build tools. Each file states
its licence, or the component has a licence file.

| Component | Licence | Licence text |
|---|---|---|
| GoogleTest | BSD-3-Clause | `third-party/googletest/LICENSE` |
| Corrosion | MIT | `third-party/corrosion/LICENSE` |
| Single CGAL files | MIT, BSL-1.0, CC0-1.0 or GPL-2.0-or-later | `third-party/cgal/LICENSES` |

## Licence texts of the Rust crates

### float_next_after

    MIT License

    Copyright (c) 2020 Scripta Qumranica Electronica

    Created by Bronson Brown-deVost

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

### geographiclib-rs

    MIT License

    Copyright (c) 2019

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

### libm

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

    This Rust library contains the following copyrights:

        Copyright (c) 2018 Jorge Aparicio

    Portions of this software are derived from third-party works licensed under
    terms compatible with the above MIT license:

    * musl libc https://www.musl-libc.org/. This library contains the following
      copyright:

          Copyright © 2005-2020 Rich Felker, et al.

    * The CORE-MATH project https://core-math.gitlabpages.inria.fr/. CORE-MATH
      routines are available under the MIT license on a per-file basis.

    The musl libc COPYRIGHT file also includes the following notice relevant to
    math portions of the library:

    ------------------------------------------------------------------------------
    Much of the math library code (src/math/* and src/complex/*) is
    Copyright © 1993,2004 Sun Microsystems or
    Copyright © 2003-2011 David Schultz or
    Copyright © 2003-2009 Steven G. Kargl or
    Copyright © 2003-2009 Bruce D. Evans or
    Copyright © 2008 Stephen L. Moshier or
    Copyright © 2017-2018 Arm Limited
    and labelled as such in comments in the individual source files. All
    have been licensed under extremely permissive terms.
    ------------------------------------------------------------------------------

    Copyright notices are retained in src/* files where relevant.

### foldhash

    Copyright (c) 2024 Orson Peters

    This software is provided 'as-is', without any express or implied warranty. In
    no event will the authors be held liable for any damages arising from the use of
    this software.

    Permission is granted to anyone to use this software for any purpose, including
    commercial applications, and to alter it and redistribute it freely, subject to
    the following restrictions:

    1. The origin of this software must not be misrepresented; you must not claim
        that you wrote the original software. If you use this software in a product,
        an acknowledgment in the product documentation would be appreciated but is
        not required.

    2. Altered source versions must be plainly marked as such, and must not be
        misrepresented as being the original software.

    3. This notice may not be removed or altered from any source distribution.
