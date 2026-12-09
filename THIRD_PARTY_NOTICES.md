# Third-party notices

Printerator is under the MIT license, in [LICENSE](LICENSE), except for what
this file lists: the parts from francinette keep its MIT license, given below,
and the libraries in `vendor/` keep their own licenses.

## francinette

Many cases of the mandatory part, in `conversion_cases()` of
[pfmt/cases.py](pfmt/cases.py), come from the ft_printf tests of fsoares in
[francinette](https://github.com/xicodomingues/francinette), in
[tests/printf/fsoares/mandatory.c](https://github.com/xicodomingues/francinette/blob/master/tests/printf/fsoares/mandatory.c):
their formats and their values are taken as they are. These are the cases:

- `text/empty` and `text/control_characters`;
- the five cases of `percent`;
- `c/x`, `c/space_before`, `c/space_after`, `c/three` and `c/between`;
- `s/empty` to `s/between` (seven cases);
- `p/empty_string`, `p/null`, `p/negative`, `p/ulong_max` and `p/three`;
- for `d`, `i`, `u`, `x` and `X`: each value alone, `between_text` and
  `three`.

The other cases of Printerator are its own. francinette is under the MIT
license:

```text
MIT License

Copyright (c) 2021 Francisco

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
```

## The libraries in vendor/

textual, rich, platformdirs and typing_extensions are copied in `vendor/`,
each under its own license, in [vendor/LICENSES/](vendor/LICENSES/). See
[vendor/README.md](vendor/README.md).
